"""Importa a planilha '2026 Round Diário DGHE' para o banco MySQL/MariaDB.

Uso:
    python importar_xlsx.py --reset                      apaga tudo e importa todas as unidades
    python importar_xlsx.py --unidades uesm,eugenio-de-melo   reimporta só essas unidades (as outras ficam como estão)
    python importar_xlsx.py --conferir                   compara a quantidade de valores: planilha x banco

Cada aba da planilha é uma unidade: linhas = campos, colunas = dias (a partir da coluna C).
Valores digitados em formato errado (ex.: "10;00", "00:07" numa contagem) são corrigidos na leitura;
cada correção é listada em correcoes_importacao.txt.
"""
import argparse, os, re, datetime as dt
from openpyxl import load_workbook
from db import um, executa, executa_muitos, garantir_banco, recriar_tabelas

PASTA = os.path.dirname(os.path.abspath(__file__))
PLANILHA_PADRAO = os.path.join(PASTA, "dados", "2026_Round_Diario_DGHE.xlsx")
ARQUIVO_CORRECOES = os.path.join(PASTA, "correcoes_importacao.txt")

# ============================================================== 1. UNIDADES E CHAVES
UNIDADES = [  # aba da planilha, código, nome, tipo
    ("HM", "hmjcf", "HMJCF", "Hospital"),
    ("HCS", "hcs", "HCS", "Hospital"),
    ("UESM", "uesm", "UESM", "Saúde mental"),
    ("UPA CAMPO", "campo-dos-alemaes", "Campo dos Alemães", "UPA"),
    ("UPA NH", "novo-horizonte", "Novo Horizonte", "UPA"),
    ("UPA A PONTE", "alto-da-ponte", "Alto da Ponte", "UPA"),
    ("UPA PUTIM", "putim", "Putim", "UPA"),
    ("UPA EM", "eugenio-de-melo", "Eugênio de Melo", "UPA"),
    ("UPA SFX", "sao-francisco-xavier", "São Francisco Xavier", "UPA"),
]

# "chave" = nome curto que o site usa para achar o campo. Casa pelo INÍCIO do rótulo (minúsculo).
CHAVES_COMUNS = [
    ("hora do registro", "hora"), ("responsável pelo registro", "responsavel"),
    ("evento sentinela", "sentinela"), ("acidente ocupacional", "cat"),
    ("alguma reclamação grave", "reclamacao"), ("detalhamento de evento", "detalhe_evento"),
    ("total de atendimentos pediátricos ontem", "atend_ped"),
    ("total de atendimentos clínicos ontem", "atend_clin"),
    ("tempo de espera pediátrico ontem", "espera_ped"),
    ("tempo de espera médico ontem", "espera_med"),
    ("tempo de espera para atendimento médico (verde)", "espera_verde"),
    ("quantidade de pacientes aguardando atendimento médico", "aguardando"),
    ("abertura de fast track", "fast_track"), ("alerta epidemiológico", "alerta_epi"),
    ("pacientes com ideação ou tentativa", "suicidio"),
    ("nº de pacientes em observação - adulto", "obs_adulto"),
    ("observação adulto - total", "obs_adulto"),
    ("nº de pacientes com mais de 24 horas em observação", "obs24"),
    ("pacientes intubados há mais de 24", "intub24"),
    ("nº de pacientes aguardando transferências - siresp", "siresp"),
    ("box adulto - pacientes há mais de 24", "box24"),
    ("existe equipamento", "equip_indisp"), ("equipamento ou serviço afetado", "equip_qual"),
    ("inservíveis", "inserviveis"), ("escala médica", "escala_medica"),
]
# A aba da UESM tem rótulos próprios (porta psiquiátrica, leitos, observação...).
CHAVES_UESM = [
    ("total de atendimentos psiquiátricos adultos ontem", "psi_atend_adulto"),
    ("total de atendimentos psiquiátricos pediátricos ontem", "psi_atend_ped"),
    ("tempo de espera psiquiátrico adulto ontem", "psi_espera_adulto"),
    ("tempo de espera psiquiátrico pediátrico ontem", "psi_espera_ped"),
    ("pacientes aguardando atendimento", "aguardando"),
    ("tempo de espera médico", "espera_atual"),
    ("atendimentos por autoextermínio", "autoextermino"),
    ("pacientes com ideação suicida", "suicidio_ideacao"),
    ("pacientes com tentativa de suicídio", "suicidio_tentativa"),
    ("adulto masculino - leitos", "leito_adulto_m"), ("adulto feminino - leitos", "leito_adulto_f"),
    ("adolescente masculino - leitos", "leito_adol_m"), ("adolescente feminino - leitos", "leito_adol_f"),
    ("dependência química adulto masculino", "leito_dq_adulto_m"),
    ("dependência química infantojuvenil masculino", "leito_dq_infantil_m"),
    ("dependência química infantojuvenil feminino", "leito_dq_infantil_f"),
    ("nº de pacientes adultos em observação", "obs_adulto"),
    ("nº de pacientes em observação há mais de 24 horas", "obs24"),
    ("nº de pacientes de alta aguardando abrigo ou família", "alta_abrigo"),
    ("nº de pacientes aguardando transferências", "siresp"),
]

def chave_de(rotulo, aba):
    r = rotulo.strip().lower()
    listas = ([CHAVES_UESM] if aba == "UESM" else []) + [CHAVES_COMUNS]
    for lista in listas:
        for prefixo, chave in lista:
            if r.startswith(prefixo):
                return chave
    return None

def tipo_de(padrao):
    p = (padrao or "").strip().lower()
    if p.startswith("hora"): return "hora"
    if p.startswith("sim"): return "simnao"
    if p.startswith("quantidade"): return "numero"
    if p.startswith("tempo"): return "tempo"      # guardado em minutos
    return "texto"                                  # Nome, Texto breve, Lista/Texto, Data e hora

# ============================================================== 2. NORMALIZAÇÃO DOS VALORES
RE_HORA = re.compile(r"^\s*(\d{1,2})\s*(?:[:;.,hH]\s*(\d{1,2})?)?\s*$")                     # 10h00  10;00  10:0
RE_DURACAO = re.compile(r"^\s*(\d{1,3})\s*[:;.,]\s*(\d{0,2})(?:\s*[:;.,]\s*\d{0,2}(?:[.,]\d+)?)?\s*$")  # 00:18:00.000  0;00  00:0
RE_LIXO = re.compile(r"^[\W_]+$")                                                            # ":"  "-"  "."

def _minutos(v):
    """timedelta ou time -> minutos inteiros."""
    if isinstance(v, dt.timedelta): return round(v.total_seconds() / 60)
    return v.hour * 60 + v.minute

def converter(v, tipo):
    """Devolve ((num, texto), correcao). (None, None) = vazio. `correcao` descreve o ajuste feito, se houve."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None, None
    if isinstance(v, str):
        v = v.strip()
        if RE_LIXO.match(v):
            return None, "ignorado (só pontuação)"

    if tipo == "numero":
        if isinstance(v, bool): return (None, str(v)), None
        if isinstance(v, (int, float)): return (float(v), None), None
        if isinstance(v, (dt.time, dt.timedelta)):           # contagem digitada como hora: 00:07 -> 7
            m = _minutos(v)
            if m < 60: return (float(m), None), f"contagem lida como hora ({v}) -> {m}"
            return None, f"contagem ilegível ({v}); ignorada"
        try: return (float(str(v).replace(",", ".")), None), "texto -> número"
        except ValueError: return (None, str(v)), None

    if tipo == "tempo":                                       # resultado em minutos
        if isinstance(v, (dt.time, dt.timedelta)): return (float(_minutos(v)), None), None
        if isinstance(v, (int, float)):                       # número solto = minutos (fração <1 = fração de dia)
            m = round(v * 1440) if 0 < v < 1 else round(v)
            return (float(m), None), (None if v == 0 else f"número {v} lido como {m} min")
        m = RE_DURACAO.match(str(v))
        if m:
            minutos = int(m.group(1)) * 60 + int(m.group(2) or 0)
            return (float(minutos), None), f"texto '{v}' -> {minutos} min"
        return (None, str(v)), None

    if tipo == "hora":
        if isinstance(v, (dt.time, dt.timedelta)):
            m = _minutos(v); return (None, f"{m // 60:02d}:{m % 60:02d}"), None
        if isinstance(v, (int, float)) and 0 <= v < 24 and float(v).is_integer():
            return (None, f"{int(v):02d}:00"), f"número {v} -> {int(v):02d}:00"
        m = RE_HORA.match(str(v))
        if m:
            h, mi = int(m.group(1)), int(m.group(2) or 0)
            txt = f"{h:02d}:{mi:02d}"
            return (None, txt), (None if txt == str(v) else f"'{v}' -> {txt}")
        return (None, str(v)), None

    if tipo == "simnao":
        s = str(v).strip()
        norm = {"sim": "Sim", "não": "Não", "nao": "Não", "n/a": "N/A", "não informado": "Não informado"}.get(s.lower(), s)
        return (None, norm), None

    if isinstance(v, (dt.datetime, dt.date)):
        return (None, v.strftime("%d/%m/%Y %H:%M")), None
    if isinstance(v, (dt.time, dt.timedelta)):
        m = _minutos(v); return (None, f"{m // 60:02d}:{m % 60:02d}"), None
    return (None, str(v).strip()), None

# ============================================================== 3. LEITURA DA PLANILHA (sem tocar no banco)
def _datas_da_aba(ws, aba, avisos):
    """{coluna: data}. Uma célula de data inválida (ex.: ':00') vira o dia seguinte ao anterior."""
    datas, anterior = {}, None
    for c in range(3, ws.max_column + 1):
        v = ws.cell(row=5, column=c).value
        if isinstance(v, dt.datetime):
            anterior = v.date(); datas[c] = anterior
        elif v is not None and anterior is not None:
            anterior += dt.timedelta(days=1); datas[c] = anterior
            avisos.append(f"{aba}: cabeçalho de data inválido {v!r} (coluna {c}) tratado como {anterior:%d/%m/%Y}")
    return datas

def ler_unidade(ws, aba):
    """Devolve (campos, avisos). Cada campo: dict com metadados e 'valores' = [(data_iso, num, texto)]."""
    avisos, campos = [], []
    datas = _datas_da_aba(ws, aba, avisos)
    secao = subsecao = ""
    for r in range(6, ws.max_row + 1):
        a, b = ws.cell(row=r, column=1).value, ws.cell(row=r, column=2).value
        if not isinstance(a, str) or not a.strip():
            continue                                            # linhas soltas com número na coluna A
        if b is None:                                           # cabeçalho de seção
            if a.strip().upper() in ("PORTA - ONTEM", "PORTA - HOJE", "ONTEM", "HOJE"): subsecao = a.strip()
            else: secao, subsecao = a.strip(), ""
            continue
        tipo = tipo_de(b)
        cap = re.search(r"(\d+)\s*leitos", str(b))
        campo = {"secao": secao, "subsecao": subsecao, "rotulo": a.strip()[:300], "tipo": tipo,
                 "capacidade": int(cap.group(1)) if cap else None, "chave": chave_de(a, aba), "ordem": r, "valores": []}
        for c, d in datas.items():
            bruto = ws.cell(row=r, column=c).value
            conv, correcao = converter(bruto, tipo)
            if correcao:
                avisos.append(f"{aba} {d:%d/%m/%Y} · {a.strip()[:55]}: {bruto!r} -> {correcao}")
            if conv:
                campo["valores"].append((d.isoformat(), conv[0], conv[1]))
        campos.append(campo)
    return campos, avisos

# ============================================================== 4. GRAVAÇÃO NO BANCO
SQL_REGISTRO = ("REPLACE INTO registros(unidade_id,data,campo_id,valor_num,valor_texto,editado,atualizado_em) "
                "VALUES(%s,%s,%s,%s,%s,0,%s)")

def gravar_unidade(uid, codigo, nome, tipo_u, aba, ordem, campos, limpar):
    if limpar:                                                  # reimportação: tira os dados antigos desta unidade
        executa("DELETE FROM registros WHERE unidade_id=%s", (uid,))
        executa("DELETE FROM campos WHERE unidade_id=%s", (uid,))
    executa("REPLACE INTO unidades(id,codigo,nome,tipo,aba,ordem) VALUES(%s,%s,%s,%s,%s,%s)",
            (uid, codigo, nome, tipo_u, aba, ordem))
    agora = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    linhas = []
    for c in campos:
        cid = executa("INSERT INTO campos(unidade_id,secao,subsecao,rotulo,tipo,capacidade,chave,ordem) "
                      "VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
                      (uid, c["secao"], c["subsecao"], c["rotulo"], c["tipo"], c["capacidade"], c["chave"], c["ordem"]))
        linhas += [(uid, d, cid, n, t, agora) for d, n, t in c["valores"]]
    executa_muitos(SQL_REGISTRO, linhas)                        # uma transação por unidade
    return len(linhas)

def importar(caminho, reset=False, selecao=None):
    print("Conectando ao banco de dados...", flush=True)
    if reset:
        recriar_tabelas()
    else:
        garantir_banco()
        if not selecao and um("SELECT COUNT(*) n FROM unidades")["n"]:
            raise SystemExit("O banco já tem dados. Opções:\n"
                             "  python importar_xlsx.py --reset                    (apaga tudo e recarrega)\n"
                             "  python importar_xlsx.py --unidades uesm,putim      (recarrega só essas unidades)")
    print("Conectado. Lendo a planilha...", flush=True)
    wb = load_workbook(caminho, data_only=True)
    todas = []
    for ordem, (aba, codigo, nome, tipo_u) in enumerate(UNIDADES):
        if selecao and codigo not in selecao:
            continue
        print(f"Importando {nome}...", end=" ", flush=True)
        campos, avisos = ler_unidade(wb[aba], aba)
        n = gravar_unidade(ordem + 1, codigo, nome, tipo_u, aba, ordem, campos, limpar=bool(selecao))
        print(f"{n} valores", flush=True)
        todas += avisos
    with open(ARQUIVO_CORRECOES, "w", encoding="utf-8") as f:
        f.write("\n".join(todas) + "\n")
    print(f"\nImportação concluída. {len(todas)} correção(ões)/aviso(s) de dados registrados em {os.path.basename(ARQUIVO_CORRECOES)}.")
    for a in todas[:12]: print("  -", a)
    if len(todas) > 12: print(f"  ... e mais {len(todas) - 12} no arquivo.")
    conferir(caminho, selecao)

def conferir(caminho, selecao=None):
    """Compara, por unidade, a quantidade de valores que a planilha tem com a que está no banco."""
    wb = load_workbook(caminho, data_only=True)
    print("\nConferência planilha x banco:")
    ok = True
    for ordem, (aba, codigo, nome, _) in enumerate(UNIDADES):
        if selecao and codigo not in selecao:
            continue
        campos, _ = ler_unidade(wb[aba], aba)
        esperado = sum(len(c["valores"]) for c in campos)
        no_banco = um("SELECT COUNT(*) n FROM registros WHERE unidade_id=%s", (ordem + 1,))["n"]
        ok &= esperado == no_banco
        print(f"  {nome:<22} planilha {esperado:>6}  banco {no_banco:>6}  {'OK' if esperado == no_banco else '<-- DIVERGENTE'}")
    print("Tudo certo." if ok else "ATENÇÃO: há unidades divergentes; rode a importação dessas unidades de novo.")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("planilha", nargs="?", default=PLANILHA_PADRAO)
    ap.add_argument("--reset", action="store_true", help="apaga todas as tabelas e importa tudo de novo")
    ap.add_argument("--unidades", help="códigos separados por vírgula (ex.: uesm,eugenio-de-melo)")
    ap.add_argument("--conferir", action="store_true", help="só compara planilha x banco")
    a = ap.parse_args()
    sel = {s.strip() for s in a.unidades.split(",")} if a.unidades else None
    if sel:
        invalidos = sel - {u[1] for u in UNIDADES}
        if invalidos:
            raise SystemExit("Código(s) desconhecido(s): " + ", ".join(sorted(invalidos)) +
                             "\nCódigos válidos: " + ", ".join(u[1] for u in UNIDADES))
    if a.conferir:
        garantir_banco(); conferir(a.planilha, sel)
    else:
        importar(a.planilha, reset=a.reset, selecao=sel)
