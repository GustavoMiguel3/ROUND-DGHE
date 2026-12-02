"""Servidor do Round Diário DGHE (Python + MySQL/MariaDB).

Executar:  python app.py          -> http://localhost:8000
Variáveis: JANELA_LIVRE=1 (ignora o horário 10h-11h), PORT
"""
import os, json, re, mimetypes, datetime as dt
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote
from zoneinfo import ZoneInfo
from db import consulta, um, executa, garantir_banco

TZ = ZoneInfo("America/Sao_Paulo")
ABRE, FECHA = dt.time(10, 0), dt.time(11, 0)          # janela diária de registro
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
# Alguns Windows mapeiam .js como text/plain, o que impede o navegador de carregar os módulos do site.
for _ext, _tipo in ((".js", "text/javascript"), (".css", "text/css"), (".html", "text/html")):
    mimetypes.add_type(_tipo, _ext)

# ---------------------------------------------------------------- utilidades
def agora(): return dt.datetime.now(TZ)

def janela():
    n = agora()
    livre = os.environ.get("JANELA_LIVRE") == "1"
    aberta = livre or ABRE <= n.time() < FECHA
    return {"aberta": aberta, "livre": livre, "agora": n.strftime("%Y-%m-%d %H:%M"),
            "hoje": n.date().isoformat(), "abre": "10:00", "fecha": "11:00"}

def unidades():
    return consulta("SELECT id,codigo,nome,tipo,ordem FROM unidades ORDER BY ordem")

def uid_de(codigo):
    r = um("SELECT id FROM unidades WHERE codigo=%s", (codigo,))
    return r["id"] if r else None

def ultima_data():
    """Último dia (até hoje) com registros em pelo menos 5 unidades; assim uma data solta numa aba não desloca o painel."""
    r = um("""SELECT data d FROM registros WHERE data<=%s GROUP BY data
              HAVING COUNT(DISTINCT unidade_id)>=5 ORDER BY data DESC LIMIT 1""", (janela()["hoje"],))
    if not r:
        r = um("SELECT MAX(data) d FROM registros WHERE data<=%s", (janela()["hoje"],))
    return r["d"] if r else None

def valores_chave(uid, chave, ini, fim):
    """{data: valor} (numérico ou texto) de um campo identificado pela chave."""
    q = """SELECT r.data, r.valor_num, r.valor_texto FROM registros r
           JOIN campos c ON c.id=r.campo_id WHERE r.unidade_id=%s AND c.chave=%s AND r.data BETWEEN %s AND %s
           ORDER BY r.data"""
    return {r["data"]: (r["valor_num"] if r["valor_num"] is not None else r["valor_texto"]) for r in consulta(q, (uid, chave, ini, fim))}

def soma_chaves(uid, chaves, ini, fim):
    """{data: soma} de vários campos numéricos (ex.: ideação + tentativa de suicídio)."""
    total = {}
    for ch in chaves:
        for d, v in valores_chave(uid, ch, ini, fim).items():
            if isinstance(v, (int, float)):
                total[d] = total.get(d, 0) + v
    return total

def media(d):
    v = [x for x in d.values() if isinstance(x, (int, float))]
    return sum(v) / len(v) if v else None

def extras_uesm(uid, ini, fim):
    """Indicadores próprios da UESM (porta psiquiátrica, leitos, alta/transferência)."""
    leitos = []
    campos = consulta("SELECT chave, rotulo FROM campos WHERE unidade_id=%s ORDER BY ordem", (uid,))
    for c in (c for c in campos if (c["chave"] or "").startswith("leito_")):
        leitos.append({"rotulo": c["rotulo"].replace(" - leitos disponíveis", ""),
                       "media": media(valores_chave(uid, c["chave"], ini, fim))})
    alta, transf = valores_chave(uid, "alta_abrigo", ini, fim), valores_chave(uid, "siresp", ini, fim)
    return {"psi_espera_adulto": media(valores_chave(uid, "psi_espera_adulto", ini, fim)),
            "psi_espera_ped": media(valores_chave(uid, "psi_espera_ped", ini, fim)),
            "leitos": leitos,
            "alta_abrigo_max": max([x for x in alta.values() if isinstance(x, (int, float))], default=None),
            "transferencia_max": max([x for x in transf.values() if isinstance(x, (int, float))], default=None)}

def resumo(ini, fim):
    """Indicadores por unidade no período (equivale aos cartões do infográfico)."""
    out = []
    for u in unidades():
        i = u["id"]
        clin, ped = valores_chave(i, "atend_clin", ini, fim), valores_chave(i, "atend_ped", ini, fim)
        total = {d: clin[d] + ped[d] for d in clin if d in ped and isinstance(clin[d], (int, float)) and isinstance(ped[d], (int, float))}
        psi_a, psi_p = valores_chave(i, "psi_atend_adulto", ini, fim), valores_chave(i, "psi_atend_ped", ini, fim)
        esp, verde = valores_chave(i, "espera_med", ini, fim), valores_chave(i, "espera_verde", ini, fim)
        agu, obs = valores_chave(i, "aguardando", ini, fim), valores_chave(i, "obs_adulto", ini, fim)
        sir, o24 = valores_chave(i, "siresp", ini, fim), valores_chave(i, "obs24", ini, fim)
        ft = valores_chave(i, "fast_track", ini, fim)
        dias = um("SELECT COUNT(DISTINCT data) n FROM registros WHERE unidade_id=%s AND data BETWEEN %s AND %s", (i, ini, fim))["n"]
        num = lambda d: [x for x in d.values() if isinstance(x, (int, float))]
        if u["codigo"] == "uesm":      # porta psiquiátrica: soma adulto + pediátrico
            total = {d: psi_a[d] + psi_p.get(d, 0) for d in psi_a if isinstance(psi_a[d], (int, float))}
            esp = valores_chave(i, "psi_espera_adulto", ini, fim)
        extras = extras_uesm(i, ini, fim) if u["codigo"] == "uesm" else {}
        out.append({**u, **extras, "dias": dias,
            "atend_dia": media(total), "atend_clin": media(clin), "atend_ped": media(ped),
            "psi_adulto": media(psi_a), "psi_ped": media(psi_p),
            "espera_med": media(esp), "verde_max": max(num(verde), default=None),
            "aguardando_max": max(num(agu), default=None), "obs_adulto": media(obs),
            "obs24_max": max(num(o24), default=None), "siresp_pacdia": sum(num(sir)) if sir else None,
            "fast_track_dias": sum(1 for x in ft.values() if str(x).lower() == "sim"), "fast_track_total": len(ft),
            "intub24_dias": sum(1 for x in valores_chave(i, "intub24", ini, fim).values() if isinstance(x, (int, float)) and x > 0),
            "suicidio": sum(soma_chaves(i, ("suicidio", "suicidio_ideacao", "suicidio_tentativa"), ini, fim).values()),
            "cat": sum(num(valores_chave(i, "cat", ini, fim))),
            "reclamacoes": sum(1 for x in valores_chave(i, "reclamacao", ini, fim).values() if str(x).lower() == "sim"),
            "sentinelas": sum(1 for x in valores_chave(i, "sentinela", ini, fim).values() if str(x).lower() == "sim"),
            "equip_dias": sum(1 for x in valores_chave(i, "equip_indisp", ini, fim).values() if str(x).lower() == "sim")})
    return out

def dia_unidade(uid, data):
    q = """SELECT c.id campo_id, c.secao, c.subsecao, c.rotulo, c.tipo, c.capacidade, c.chave,
                  r.valor_num, r.valor_texto, COALESCE(r.editado,0) editado
           FROM campos c LEFT JOIN registros r ON r.campo_id=c.id AND r.data=%s WHERE c.unidade_id=%s ORDER BY c.ordem"""
    return consulta(q, (data, uid))

def serie(uid, campo_id, ini, fim):
    q = "SELECT data, valor_num v FROM registros WHERE unidade_id=%s AND campo_id=%s AND data BETWEEN %s AND %s AND valor_num IS NOT NULL ORDER BY data"
    return consulta(q, (uid, campo_id, ini, fim))

# ---------------------------------------------------------------- edição
def salvar(body):
    uid, data, cid = uid_de(body.get("unidade")), body.get("data"), body.get("campo_id")
    if uid is None or not data or cid is None: return 400, {"erro": "Dados incompletos."}
    try: d = dt.date.fromisoformat(data)
    except ValueError: return 400, {"erro": "Data inválida."}
    j = janela()
    if d > dt.date.fromisoformat(j["hoje"]): return 403, {"erro": "Não é possível registrar datas futuras."}
    if d == dt.date.fromisoformat(j["hoje"]) and not j["aberta"]:
        return 403, {"erro": f"O registro de hoje só pode ser alterado entre {j['abre']} e {j['fecha']}."}
    campo = um("SELECT * FROM campos WHERE id=%s AND unidade_id=%s", (cid, uid))
    if not campo: return 404, {"erro": "Campo não encontrado."}
    bruto = body.get("valor")
    vn = vt = None
    if bruto not in (None, ""):
        s = str(bruto).strip()
        if campo["tipo"] in ("numero", "tempo"):
            try: vn = float(s.replace(",", "."))
            except ValueError: return 400, {"erro": "Informe um número."}
            if vn < 0: return 400, {"erro": "O valor não pode ser negativo."}
        else: vt = s[:500]
    antes = um("SELECT valor_num,valor_texto FROM registros WHERE unidade_id=%s AND data=%s AND campo_id=%s", (uid, data, cid))
    antes_s = None if not antes else (antes["valor_num"] if antes["valor_num"] is not None else antes["valor_texto"])
    if vn is None and vt is None:
        executa("DELETE FROM registros WHERE unidade_id=%s AND data=%s AND campo_id=%s", (uid, data, cid))
    else:
        executa("REPLACE INTO registros(unidade_id,data,campo_id,valor_num,valor_texto,editado,atualizado_em) VALUES(%s,%s,%s,%s,%s,1,%s)",
                (uid, data, cid, vn, vt, agora().strftime("%Y-%m-%d %H:%M:%S")))
    executa("INSERT INTO auditoria(ts,usuario,unidade,data,campo,antes,depois) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                (agora().strftime("%Y-%m-%d %H:%M:%S"), (body.get("usuario") or "anônimo")[:60], body["unidade"], data, campo["rotulo"],
                 None if antes_s is None else str(antes_s), None if (vn is None and vt is None) else str(vn if vn is not None else vt)))
    return 200, {"ok": True}

# ---------------------------------------------------------------- HTTP
class H(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; p = unquote(u.path)
        if p.startswith("/api/"):
            ud = ultima_data()
            fim = q.get("fim") or ud; ini = q.get("inicio") or (dt.date.fromisoformat(fim) - dt.timedelta(days=6)).isoformat()
            if p == "/api/janela": return self._json(200, janela())
            if p == "/api/meta": return self._json(200, {"unidades": unidades(), "ultima_data": ud, "janela": janela()})
            if p == "/api/resumo": return self._json(200, {"inicio": ini, "fim": fim, "unidades": resumo(ini, fim)})
            m = re.fullmatch(r"/api/unidade/([\w-]+)", p)
            if m:
                i = uid_de(m.group(1))
                if i is None: return self._json(404, {"erro": "Unidade não encontrada."})
                data = q.get("data") or ud
                datas = [r["data"] for r in consulta("SELECT DISTINCT data FROM registros WHERE unidade_id=%s ORDER BY data", (i,))]
                return self._json(200, {"data": data, "datas": datas, "campos": dia_unidade(i, data)})
            m = re.fullmatch(r"/api/serie/([\w-]+)/(\d+)", p)
            if m: return self._json(200, serie(uid_de(m.group(1)), int(m.group(2)), q.get("inicio") or "2000-01-01", q.get("fim") or "2100-01-01"))
            if p == "/api/auditoria":
                return self._json(200, consulta("SELECT * FROM auditoria ORDER BY id DESC LIMIT 100"))
            return self._json(404, {"erro": "Rota inexistente."})
        f = os.path.join(STATIC, "index.html" if p in ("/", "") else p.lstrip("/"))
        if not os.path.abspath(f).startswith(os.path.abspath(STATIC)) or not os.path.isfile(f):
            return self._json(404, {"erro": "Não encontrado."})
        b = open(f, "rb").read()
        self.send_response(200); self.send_header("Content-Type", (mimetypes.guess_type(f)[0] or "text/plain") + "; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def _corpo(self):
        try: return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError: return None

    def do_PUT(self):
        b = self._corpo()
        if b is None: return self._json(400, {"erro": "JSON inválido."})
        if self.path == "/api/registro": return self._json(*salvar(b))
        self._json(404, {"erro": "Rota inexistente."})

    def log_message(self, *a): pass

if __name__ == "__main__":
    garantir_banco()
    port = int(os.environ.get("PORT", 8000))
    print(f"Round DGHE em http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
