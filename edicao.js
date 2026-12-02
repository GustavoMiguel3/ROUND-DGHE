// Edição de valores direto na tabela: clique, digite e confirme com Enter (Esc cancela).
import { api, aviso } from "./util.js";

const CHAVE_NOME = "round_usr";

export const nomeSalvo = () => localStorage.getItem(CHAVE_NOME) || "";
export const salvarNome = (nome) => localStorage.setItem(CHAVE_NOME, nome);

/** Liga a edição em todas as células de valor (td.v) dentro de `raiz`. */
export function ativarEdicao(raiz, { unidade, data, campos, aoTerminar }) {
  raiz.querySelectorAll("td.v").forEach((td) => {
    td.onclick = () => editar(td, unidade, data, campos.find((c) => c.campo_id == td.dataset.id), aoTerminar);
  });
}

function criarControle(campo) {
  const atual = campo.valor_num != null ? campo.valor_num : campo.valor_texto ?? "";
  let el;
  if (campo.tipo === "simnao") {
    el = document.createElement("select");
    ["", "Sim", "Não", "Não informado"].forEach((o) => el.add(new Option(o || "(vazio)", o)));
  } else {
    el = document.createElement("input");
    if (campo.tipo === "numero" || campo.tipo === "tempo") {
      el.inputMode = "decimal";
      el.placeholder = campo.tipo === "tempo" ? "minutos" : "";
    }
  }
  el.value = atual;
  return el;
}

function editar(td, unidade, data, campo, aoTerminar) {
  if (td.querySelector("input,select")) return;
  if (td.classList.contains("lock")) return aviso("Registro de hoje fechado. Abre às 10h00 e fecha às 11h00.");

  const el = criarControle(campo);
  td.innerHTML = "";
  td.appendChild(el);
  el.focus();

  let encerrado = false;
  const salvar = async () => {
    if (encerrado) return;
    encerrado = true;
    try {
      await api("/api/registro", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ unidade: unidade.codigo, data, campo_id: campo.campo_id, valor: el.value, usuario: nomeSalvo() }),
      });
      aviso("Alteração salva.");
    } catch (erro) {
      aviso(erro.message);
    }
    aoTerminar();
  };
  el.onkeydown = (e) => {
    if (e.key === "Enter") salvar();
    if (e.key === "Escape") { encerrado = true; aoTerminar(); }
  };
  el.onblur = salvar;
  if (el.tagName === "SELECT") el.onchange = salvar;
}
