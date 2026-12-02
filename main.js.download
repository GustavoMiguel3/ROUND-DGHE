// Ponto de partida do site: estado, navegação, cabeçalho e ligação das telas com a API.
import { $, esc, api, somaDias, diaDaSemana, dataBR } from "./util.js";
import { htmlRede, htmlUnidade, campoSeriePadrao } from "./visoes.js";
import { ativarEdicao, nomeSalvo, salvarNome } from "./edicao.js";
import { htmlGrafico } from "./grafico.js";

const DIAS_PADRAO = 7;            // período inicial: últimos 7 dias com dados
const DIAS_NO_GRAFICO = 30;
const GRUPOS_DO_MENU = ["Hospital", "UPA", "Saúde mental"];

const estado = { meta: null, ini: null, fim: null, aba: "rede", data: null, campoSerie: null };

// ------------------------------------------------------------------ início
async function iniciar() {
  estado.meta = await api("/api/meta");
  if (!estado.meta.ultima_data) {
    $("#main").innerHTML = '<div class="card">O banco ainda está vazio. Rode <b>python importar_xlsx.py --reset</b> e atualize a página.</div>';
    return;
  }
  estado.fim = estado.meta.ultima_data;
  estado.ini = somaDias(estado.fim, -(DIAS_PADRAO - 1));
  estado.data = estado.fim;

  $("#ini").value = estado.ini;
  $("#fim").value = estado.fim;
  $("#ini").onchange = (e) => { estado.ini = e.target.value; renderizar(); };
  $("#fim").onchange = (e) => { estado.fim = e.target.value; estado.data = estado.fim; renderizar(); };

  montarMenu();
  atualizarJanela();
  setInterval(atualizarJanela, 30000);
  renderizar();
}

// ------------------------------------------------------------------ cabeçalho e menu
function montarMenu() {
  const botao = (codigo, nome) => `<button data-a="${codigo}">${esc(nome)}</button>`;
  const partes = [botao("rede", "Visão geral")];
  for (const tipo of GRUPOS_DO_MENU) {
    const lista = estado.meta.unidades.filter((u) => u.tipo === tipo);
    if (lista.length) partes.push('<span class="sep"></span>' + lista.map((u) => botao(u.codigo, u.nome)).join(""));
  }
  $("#nav").innerHTML = partes.join("");
  $("#nav").onclick = (e) => { if (e.target.dataset.a) irPara(e.target.dataset.a); };
}

function irPara(aba) {
  estado.aba = aba;
  estado.campoSerie = null;
  renderizar();
  window.scrollTo(0, 0);
}

async function atualizarJanela() {
  const j = await api("/api/janela");
  estado.meta.janela = j;
  const el = $("#janela");
  el.className = "janela " + (j.aberta ? "ab" : "fe");
  el.textContent = j.aberta
    ? (j.livre ? "Registro liberado (modo teste)" : "● Registro aberto até 11h00")
    : "● Registro fechado · abre às 10h00";
}

function desenharCabecalho() {
  let chips = "";
  for (let d = estado.ini, i = 0; i < 40 && d <= estado.fim; d = somaDias(d, 1), i++) {
    const ativo = d === estado.data && estado.aba !== "rede" ? "on" : "";
    chips += `<div class="chip ${ativo}">${diaDaSemana(d)}<b>${d.slice(8)}</b></div>`;
  }
  $("#chips").innerHTML = chips;
  $("#sub").textContent = `${dataBR(estado.ini)} a ${dataBR(estado.fim)} · ${estado.meta.unidades.length} unidades · retrato diário das 10h`;
}

// ------------------------------------------------------------------ telas
async function renderizar() {
  desenharCabecalho();
  document.querySelectorAll("#nav button").forEach((b) => b.classList.toggle("on", b.dataset.a === estado.aba));
  $("#main").innerHTML = '<p class="sub" style="color:var(--mut)">carregando…</p>';
  try {
    if (estado.aba === "rede") await telaRede();
    else await telaUnidade();
  } catch (erro) {
    $("#main").innerHTML = `<div class="card">Erro: ${esc(erro.message)}</div>`;
  }
}

const buscarResumo = () => api(`/api/resumo?inicio=${estado.ini}&fim=${estado.fim}`);

async function telaRede() {
  const resumo = await buscarResumo();
  $("#main").innerHTML = htmlRede(resumo.unidades);
  $("#main").querySelectorAll("tr.link").forEach((tr) => (tr.onclick = () => irPara(tr.dataset.a)));
}

async function telaUnidade() {
  const unidade = estado.meta.unidades.find((u) => u.codigo === estado.aba);
  const [dia, resumo] = await Promise.all([api(`/api/unidade/${unidade.codigo}?data=${estado.data}`), buscarResumo()]);
  const R = resumo.unidades.find((u) => u.codigo === unidade.codigo);
  if (estado.campoSerie == null) estado.campoSerie = campoSeriePadrao(dia.campos);

  $("#main").innerHTML = htmlUnidade({ unidade, R, campos: dia.campos, data: dia.data, janela: estado.meta.janela, campoSerie: estado.campoSerie });

  const usuario = $("#usr");
  usuario.value = nomeSalvo();
  usuario.onchange = () => salvarNome(usuario.value);
  $("#dia").onchange = (e) => { estado.data = e.target.value; renderizar(); };
  $("#prev").onclick = () => { estado.data = somaDias(estado.data, -1); renderizar(); };
  $("#next").onclick = () => { if (estado.data < estado.meta.janela.hoje) { estado.data = somaDias(estado.data, 1); renderizar(); } };
  $("#scampo").onchange = (e) => { estado.campoSerie = Number(e.target.value); desenharGrafico(unidade); };
  ativarEdicao($("#main"), { unidade, data: estado.data, campos: dia.campos, aoTerminar: renderizar });
  desenharGrafico(unidade);
}

async function desenharGrafico(unidade) {
  if (!estado.campoSerie) return;
  const inicio = somaDias(estado.fim, -(DIAS_NO_GRAFICO - 1));
  const serie = await api(`/api/serie/${unidade.codigo}/${estado.campoSerie}?inicio=${inicio}&fim=${estado.fim}`);
  const el = $("#graf");
  if (el) el.innerHTML = htmlGrafico(serie);
}

iniciar();
