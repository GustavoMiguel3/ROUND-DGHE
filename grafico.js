// Gráfico de linha (SVG) da evolução de um campo numérico.
import { fmt, dataBR } from "./util.js";

export function htmlGrafico(serie) {
  if (serie.length < 2) return '<p class="und">Dados insuficientes para o gráfico.</p>';
  const L = 900, A = 220, margem = 36;
  const max = Math.max(...serie.map((p) => p.v), 1);
  const x = (i) => margem + (i * (L - margem - 12)) / (serie.length - 1);
  const y = (v) => A - 24 - (v / max) * (A - 50);
  const linha = serie.map((p, i) => `${x(i)},${y(p.v)}`).join(" ");
  const pontos = serie
    .map((p, i) => `<circle cx="${x(i)}" cy="${y(p.v)}" r="3" fill="#12506f"><title>${dataBR(p.data)}: ${fmt(p.v, 1)}</title></circle>`)
    .join("");
  return `<svg viewBox="0 0 ${L} ${A}" width="100%" role="img" aria-label="Evolução do campo selecionado">
    <line x1="${margem}" x2="${L - 8}" y1="${y(0)}" y2="${y(0)}" stroke="#dfe5e9"/>
    <text x="2" y="${y(max) + 4}">${fmt(max)}</text><text x="2" y="${y(0) + 4}">0</text>
    <polyline points="${linha}" fill="none" stroke="#12506f" stroke-width="2.4"/>${pontos}
    <text x="${margem}" y="${A - 5}">${dataBR(serie[0].data)}</text>
    <text x="${L - 60}" y="${A - 5}">${dataBR(serie[serie.length - 1].data)}</text></svg>`;
}
