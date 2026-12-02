// Telas do site. Cada função recebe dados e DEVOLVE HTML (texto); quem coloca na página é o main.js.
import { esc, fmt } from "./util.js";

const LIMITE_VERDE_MIN = 120;                       // referência do Protocolo de Manchester
const ehUesm = (u) => u.codigo === "uesm";

// ------------------------------------------------------------------ blocos reutilizáveis
export const secao = (n, titulo, nota = "") =>
  `<div class="sec"><i>${n}</i><h2>${titulo}</h2><em>${nota}</em></div>`;

const kpi = ({ titulo, valor, unidade = "", nota = "", alerta = false }) =>
  `<div class="kpi ${alerta ? "al" : ""}"><small>${titulo}</small>` +
  `<div class="n">${valor}${unidade ? `<span>${unidade}</span>` : ""}</div><p>${nota}</p></div>`;

const kpis = (lista) => `<div class="kpis">${lista.join("")}</div>`;

const stat = (valor, texto, alerta = false) =>
  `<div class="stat ${alerta ? "al" : ""}"><b>${valor}</b><span>${texto}</span></div>`;

// ================================================================== TELA: VISÃO GERAL DA REDE
export function htmlRede(U) {
  const soma = (k) => U.reduce((total, u) => total + (u[k] || 0), 0);
  const portas = U.filter((u) => !ehUesm(u) && u.atend_dia != null);         // unidades com porta clínica/pediátrica
  const volume = portas.reduce((t, u) => t + u.atend_dia, 0);
  const esperaMedia = volume ? portas.reduce((t, u) => t + (u.espera_med || 0) * u.atend_dia, 0) / volume : null;
  const maiorEspera = portas.filter((u) => u.espera_med != null).sort((a, b) => b.espera_med - a.espera_med)[0];
  const acimaDoLimite = portas.filter((u) => u.verde_max > LIMITE_VERDE_MIN);
  const uesm = U.find(ehUesm);

  let n = 1;
  const partes = [
    kpis([
      kpi({ titulo: "Atendimentos na porta", valor: fmt(volume), unidade: "/dia", nota: "UPAs, HMJCF e HCS · clínicos + pediátricos" }),
      kpi({ titulo: "Espera médica", valor: fmt(esperaMedia), unidade: "min", nota: "média ponderada da rede" }),
      kpi({ titulo: "Aguardando SIRESP", valor: fmt(soma("siresp_pacdia")), unidade: "pac.-dia", nota: "soma no período" }),
      kpi({ titulo: "Intubados > 24 h", valor: fmt(soma("intub24_dias")), unidade: "registros", nota: "unidade-dia com ≥1 caso", alerta: soma("intub24_dias") > 0 }),
      kpi({ titulo: "Eventos sentinela", valor: fmt(soma("sentinelas")), alerta: soma("sentinelas") > 0,
            nota: `${fmt(soma("cat"))} acidente(s) com CAT · ${fmt(soma("reclamacoes"))} reclamação(ões) grave(s)` }),
    ]),
    secao(n++, "Porta de entrada", "média por dia registrado"),
    tabelaPorta(U, portas, maiorEspera, acimaDoLimite),
    secao(n++, "Observação, regulação e filas"),
    tabelaObservacao(U),
  ];
  if (uesm && uesm.dias) partes.push(secao(n++, "Saúde mental · UESM", "média por dia registrado"), cartoesUesm(uesm));
  partes.push(
    secao(n++, "Segurança, recursos e alertas", "ocorrências do período"),
    blocoAlertas(U, soma),
    `<p class="foot">Fonte: planilha “2026 Round Diário DGHE”, carregada em banco de dados. Médias consideram apenas os dias preenchidos. ` +
    `Departamento de Gestão Hospitalar e de Emergências · SMS São José dos Campos.</p>`
  );
  return partes.join("");
}

function tabelaPorta(U, portas, maiorEspera, acimaDoLimite) {
  const maxAtend = Math.max(...portas.map((u) => u.atend_dia), 1);
  const ordenadas = [...U].sort((a, b) => (b.atend_dia ?? -1) - (a.atend_dia ?? -1));
  const texto =
    (maiorEspera ? `<b>${esc(maiorEspera.nome)}</b> tem a maior espera médica da rede, <b>${fmt(maiorEspera.espera_med)} min</b> em média. ` : "") +
    (acimaDoLimite.length
      ? `Unidades acima de ${LIMITE_VERDE_MIN} min para pacientes verdes: ${acimaDoLimite.map((u) => `<b>${esc(u.nome)}</b> (${fmt(u.verde_max)} min)`).join(", ")}.`
      : `Nenhuma unidade passou de ${LIMITE_VERDE_MIN} min de espera para pacientes verdes.`);
  return `<p class="lede">${texto}</p><div class="card" style="overflow:auto"><table>
    <tr><th>Unidade</th><th>Atendimentos por dia</th><th>Espera médica</th><th>Verde (máx.)</th><th>Aguardando (máx.)</th><th>Fast track</th></tr>
    ${ordenadas.map((u) => linhaPorta(u, maxAtend)).join("")}</table>
    <p class="und" style="margin-top:8px"><span style="color:var(--navy2)">■</span> clínicos <span style="color:var(--teal2)">■</span> pediátricos ·
    UESM: psiquiátricos adulto/pediátrico · clique numa unidade para detalhar</p></div>`;
}

function linhaPorta(u, maxAtend) {
  const uesm = ehUesm(u);
  const barraA = uesm ? u.psi_adulto : u.atend_clin;
  const barraB = uesm ? u.psi_ped : u.atend_ped;
  const largura = Math.max(6, ((u.atend_dia || 0) / maxAtend) * 100);
  const espera = uesm ? u.psi_espera_adulto : u.espera_med;
  const verde = uesm ? "n/a"
    : u.verde_max > LIMITE_VERDE_MIN ? `<span class="bad">${fmt(u.verde_max)} min</span>`
    : `${fmt(u.verde_max)} <small>min</small>`;
  const fastTrack = u.fast_track_total ? `${u.fast_track_dias}/${u.fast_track_total} d` : "–";
  return `<tr class="link" data-a="${u.codigo}">
    <td><b>${esc(u.nome)}</b><span class="und">${esc(u.tipo)} · ${u.dias} dias</span></td>
    <td style="text-align:left"><div style="display:flex;gap:10px;align-items:center">
      <b style="min-width:62px">${fmt(u.atend_dia)}<small>/dia</small></b>
      <div class="bar" style="width:${largura}%"><i style="flex:${barraA || 0}"></i><i style="flex:${barraB || 0}"></i></div></div></td>
    <td><b>${fmt(espera)}</b> <small>min</small></td><td>${verde}</td>
    <td>${fmt(u.aguardando_max)} <small>pac.</small></td><td>${fastTrack}</td></tr>`;
}

function tabelaObservacao(U) {
  const linhas = U.map((u) => `<tr class="link" data-a="${u.codigo}"><td><b>${esc(u.nome)}</b></td>
    <td>${fmt(u.obs_adulto, 1)}</td>
    <td>${u.obs24_max > 0 ? `<span class="bad">${fmt(u.obs24_max)}</span>` : fmt(u.obs24_max)}</td>
    <td>${fmt(u.siresp_pacdia)}</td>
    <td>${u.intub24_dias ? `<span class="bad">${u.intub24_dias}</span>` : "0"}</td></tr>`).join("");
  return `<div class="card" style="overflow:auto"><table>
    <tr><th>Unidade</th><th>Obs. adulto (média/dia)</th><th>Obs. &gt; 24 h (pico)</th><th>SIRESP (pac.-dia)</th><th>Intubado &gt; 24 h (dias)</th></tr>
    ${linhas}</table></div>`;
}

function cartoesUesm(u) {
  const leitos = (u.leitos || []).map((l) => `<tr><td>${esc(l.rotulo)}</td><td><b>${fmt(l.media, 1)}</b></td></tr>`).join("");
  return `<div class="grid">
    <div class="card"><h3>Porta psiquiátrica</h3><div class="stats">
      ${stat(fmt(u.psi_adulto), "atendimentos adultos por dia")}
      ${stat(fmt(u.psi_ped, 1), "atendimentos pediátricos por dia")}
      ${stat(`${fmt(u.psi_espera_adulto)} min`, "espera adulto (média)")}
      ${stat(`${fmt(u.psi_espera_ped)} min`, "espera pediátrica (média)")}</div></div>
    <div class="card"><h3>Observação</h3><div class="stats">
      ${stat(fmt(u.obs_adulto, 1), "adultos em observação por dia")}
      ${stat(fmt(u.obs24_max), "pico com mais de 24 h em observação", u.obs24_max > 0)}
      ${stat(fmt(u.transferencia_max), "aguardando transferência (pico)")}
      ${stat(fmt(u.alta_abrigo_max), "alta aguardando abrigo ou família (pico)")}</div></div>
    <div class="card"><h3>Leitos disponíveis (média)</h3><table class="fields">${leitos}</table>
      <p class="und" style="margin-top:6px">Média 0 = sem vaga durante o período.</p></div></div>`;
}

function blocoAlertas(U, soma) {
  const alerta = (n, cor, titulo, detalhe = "") =>
    `<div class="alert"><b class="n ${cor}">${n}</b><div><b>${titulo}</b>${detalhe ? `<br>${detalhe}` : ""}</div></div>`;
  const comSuicidio = U.filter((u) => u.suicidio > 0).sort((a, b) => b.suicidio - a.suicidio);
  const comEquipamento = U.filter((u) => u.equip_dias > 0);
  return `<div class="grid"><div class="card">
    ${alerta(soma("sentinelas"), soma("sentinelas") ? "r" : "g", "Eventos sentinela",
             soma("sentinelas") ? "Veja o detalhamento na aba de cada unidade." : "Nenhum evento sentinela registrado.")}
    ${alerta(fmt(soma("cat")), soma("cat") ? "r" : "g", "Acidentes ocupacionais com CAT")}
    ${alerta(soma("reclamacoes"), soma("reclamacoes") ? "o" : "g", "Reclamações graves")}
    ${alerta(fmt(soma("suicidio")), "o", "Pacientes com ideação ou tentativa de suicídio",
             comSuicidio.map((u) => `${esc(u.nome)} <b>${fmt(u.suicidio)}</b>`).join(" · ") || "–")}</div>
    <div class="card"><b>Equipamentos ou serviços críticos fora de operação</b>
    <p class="lede">${comEquipamento.length ? comEquipamento.map((u) => `${esc(u.nome)}: <b>${u.equip_dias}</b> dia(s)`).join(" · ") : "Nenhum registro."}</p></div></div>`;
}

// ================================================================== TELA: UMA UNIDADE
export const camposNumericos = (campos) => campos.filter((c) => c.tipo === "numero" || c.tipo === "tempo");

/** Campo do gráfico quando o usuário ainda não escolheu: espera médica, ou atendimentos psiquiátricos na UESM. */
export function campoSeriePadrao(campos) {
  const nums = camposNumericos(campos);
  for (const chave of ["espera_med", "psi_atend_adulto"]) {
    const achado = nums.find((c) => c.chave === chave);
    if (achado) return achado.campo_id;
  }
  return nums.length ? nums[0].campo_id : null;
}

export function htmlUnidade({ unidade: u, R, campos, data, janela: j, campoSerie }) {
  const bloqueado = data === j.hoje && !j.aberta;
  const grupos = agruparPorSecao(campos);
  return [
    kpis(ehUesm(u) ? kpisUesm(R) : kpisPadrao(R)),
    barraDoDia(data, j, bloqueado),
    cartoesDeCapacidade(campos),
    `<div class="grid">${grupos.map((g, i) => cartaoDeCampos(g, i + 1, bloqueado)).join("")}</div>`,
    secao(grupos.length + 1, "Evolução no período"),
    `<div class="card"><div class="dayb"><select id="scampo">${camposNumericos(campos).map((c) =>
      `<option value="${c.campo_id}" ${c.campo_id === campoSerie ? "selected" : ""}>${esc(c.rotulo.slice(0, 80))}</option>`).join("")}</select></div>
      <div id="graf"></div></div>`,
    `<p class="foot">Dados do banco de dados · registro diário das 10h às 11h.</p>`,
  ].join("");
}

function kpiOcorrencias(R) {
  const total = R.sentinelas + R.cat + R.reclamacoes;
  const suicidio = R.suicidio > 0 ? ` · ${fmt(R.suicidio)} ideação/tentativa de suicídio` : "";
  return kpi({ titulo: "Ocorrências", valor: total, alerta: total > 0,
               nota: `${R.sentinelas} sentinela · ${fmt(R.cat)} CAT · ${R.reclamacoes} reclamação${suicidio}` });
}

const kpisPadrao = (R) => [
  kpi({ titulo: "Atendimentos", valor: fmt(R.atend_dia), unidade: "/dia", nota: `${R.dias} dias registrados no período` }),
  kpi({ titulo: "Espera médica", valor: fmt(R.espera_med), unidade: "min", nota: "média do período" }),
  kpi({ titulo: "Espera verde (máx.)", valor: fmt(R.verde_max), unidade: "min", nota: "referência Manchester: 120 min", alerta: R.verde_max > LIMITE_VERDE_MIN }),
  kpi({ titulo: "Observação adulto", valor: fmt(R.obs_adulto, 1), nota: `média/dia · pico &gt;24 h: ${fmt(R.obs24_max)}` }),
  kpiOcorrencias(R),
];

const kpisUesm = (R) => [
  kpi({ titulo: "Atendimentos psiq.", valor: fmt(R.atend_dia), unidade: "/dia", nota: `${fmt(R.psi_adulto)} adultos · ${fmt(R.psi_ped, 1)} pediátricos · ${R.dias} dias` }),
  kpi({ titulo: "Espera adulto", valor: fmt(R.psi_espera_adulto), unidade: "min", nota: `pediátrica: ${fmt(R.psi_espera_ped)} min` }),
  kpi({ titulo: "Aguardando atend. (máx.)", valor: fmt(R.aguardando_max), unidade: "pac.", nota: "pico no período" }),
  kpi({ titulo: "Observação adulto", valor: fmt(R.obs_adulto, 1), nota: `média/dia · pico &gt;24 h: ${fmt(R.obs24_max)}` }),
  kpiOcorrencias(R),
];

const barraDoDia = (data, j, bloqueado) => `<div class="dayb">
  <button id="prev">◀</button><input type="date" id="dia" value="${data}" max="${j.hoje}"><button id="next">▶</button>
  <span class="nota">${bloqueado ? "🔒 Hoje só pode ser editado das 10h às 11h." : "Clique em um valor para corrigir. Toda alteração fica registrada."}</span>
  <input id="usr" class="usuario" placeholder="Seu nome (para o histórico)"></div>`;

/** Campos com capacidade (ex.: observação do HMJCF) viram uma barra de ocupação. */
function cartoesDeCapacidade(campos) {
  const lista = campos.filter((c) => c.capacidade && c.valor_num != null);
  if (!lista.length) return "";
  return `<div class="grid" style="margin-bottom:14px">${lista.map((c) => {
    const pct = (c.valor_num / c.capacidade) * 100;
    return `<div class="card cap ${pct > 100 ? "over" : ""}"><h3>${esc(c.rotulo)}</h3>
      <b style="font-size:26px">${fmt(pct)}%</b> <span class="und" style="display:inline">${fmt(c.valor_num)} pacientes para ${c.capacidade} leitos</span>
      <div class="tr"><i style="width:${Math.min(100, pct)}%"></i></div></div>`;
  }).join("")}</div>`;
}

function agruparPorSecao(campos) {
  const grupos = [];
  for (const c of campos) {
    const nome = c.secao || "Geral";
    let g = grupos.find((x) => x.nome === nome);
    if (!g) grupos.push((g = { nome, campos: [] }));
    g.campos.push(c);
  }
  return grupos;
}

function cartaoDeCampos(grupo, numero, bloqueado) {
  let subsecaoAtual = "";
  const linhas = grupo.campos.map((c) => {
    let cabecalho = "";
    if (c.subsecao && c.subsecao !== subsecaoAtual) {
      subsecaoAtual = c.subsecao;
      cabecalho = `<tr class="sub"><td colspan="2">${esc(subsecaoAtual)}</td></tr>`;
    }
    const v = formatarValor(c);
    return `${cabecalho}<tr><td>${esc(c.rotulo)}</td>
      <td class="v ${v.vazio ? "vazio" : ""} ${c.editado ? "ed" : ""} ${bloqueado ? "lock" : ""}" data-id="${c.campo_id}"
          title="${c.editado ? "Valor corrigido manualmente" : ""}">${v.html}</td></tr>`;
  }).join("");
  return `<div class="card"><h3>${numero} · ${esc(grupo.nome)}</h3><table class="fields">${linhas}</table></div>`;
}

/** Texto exibido para o valor de um campo, conforme o tipo. */
export function formatarValor(c) {
  const num = c.valor_num, texto = c.valor_texto;
  if (num == null && texto == null) return { html: "—", vazio: true };
  if (c.tipo === "tempo") {
    const alerta = c.chave === "espera_verde" && num > LIMITE_VERDE_MIN ? ' <span class="bad">&gt;120</span>' : "";
    return { html: `${fmt(num)} min${alerta}` };
  }
  if (c.tipo === "numero") {
    return { html: fmt(num) + (c.capacidade ? ` <small style="color:var(--mut)">/ ${c.capacidade}</small>` : "") };
  }
  if (c.tipo === "simnao") return { html: `<span class="tag ${classeSimNao(c.chave, texto)}">${esc(texto)}</span>` };
  return { html: esc(texto) };
}

/** Cor da etiqueta Sim/Não: para a maioria dos campos "Sim" é ruim; em "escala médica" e "fast track" é bom. */
function classeSimNao(chave, texto) {
  const s = String(texto).toLowerCase();
  const simEhBom = chave === "escala_medica" || chave === "fast_track";
  if (s === "sim") return simEhBom ? "sim pos" : "sim";
  if (s === "não" || s === "nao") return simEhBom ? "sim" : "nao";
  return "ni";
}
