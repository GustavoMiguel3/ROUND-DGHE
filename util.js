// Funções de apoio: seletor, formatação, datas, chamadas à API e aviso na tela.

export const $ = (seletor) => document.querySelector(seletor);

/** Escapa texto antes de colocá-lo em HTML. */
export const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/** Número no padrão brasileiro; vazio vira "–". */
export const fmt = (x, casas = 0) =>
  x == null ? "–" : Number(x).toLocaleString("pt-BR", { maximumFractionDigits: casas, minimumFractionDigits: casas });

export const dataBR = (iso) => iso.split("-").reverse().join("/");

const DIAS_SEMANA = ["DOM", "SEG", "TER", "QUA", "QUI", "SEX", "SÁB"];
export const diaDaSemana = (iso) => DIAS_SEMANA[new Date(iso + "T12:00:00").getDay()];

export function somaDias(iso, n) {
  const d = new Date(iso + "T12:00:00");
  d.setDate(d.getDate() + n);
  return d.toISOString().slice(0, 10);
}

/** Chama a API do servidor; em caso de erro lança uma exceção com a mensagem do servidor. */
export async function api(caminho, opcoes) {
  const resposta = await fetch(caminho, opcoes);
  const dados = await resposta.json();
  if (!resposta.ok) throw new Error(dados.erro || "Erro");
  return dados;
}

export function aviso(texto) {
  const el = $("#toast");
  el.textContent = texto;
  el.style.display = "block";
  clearTimeout(el._timer);
  el._timer = setTimeout(() => (el.style.display = "none"), 3500);
}
