# Round Diário DGHE — site com banco de dados MySQL

Painel interativo da rede de urgência e emergência (6 UPAs, HMJCF, HCS e UESM), feito a partir da
planilha "2026 Round Diário DGHE" e no estilo do infográfico semanal.

## Como rodar
1. Ligue o MySQL (no XAMPP: botão **Start** do módulo MySQL).
2. Se o seu MySQL tem senha, coloque-a em `config.py` (campo "password"). Padrão do XAMPP: usuário `root`, sem senha.
3. No terminal, dentro desta pasta:

        pip install -r requirements.txt
        python importar_xlsx.py --reset
        python app.py

4. Abra http://localhost:8000

O banco **`db_round_dghe`** é criado automaticamente com as tabelas
`unidades`, `campos`, `registros` e `auditoria`.

## Atalhos (Windows)
* `iniciar.bat` — liga o banco (MariaDB portátil em D:\mariadb), liga o site e abre o navegador.
  Se o MariaDB estiver em outra pasta, edite a linha `set "MARIADB=..."` do arquivo.
* `parar.bat` — desliga o site e o banco.
* Não clique dentro das janelas minimizadas "Banco MariaDB" e "Site Round DGHE": no Windows, isso pausa o programa.

## Ver o banco no MySQL Workbench
Nova conexão: host `localhost`, porta `3306`, usuário `root`. Abra o schema **db_round_dghe**.
A tabela principal é `registros` (um valor por unidade, dia e campo); `campos` descreve cada item da planilha.
As correções feitas no site aparecem na hora, e o histórico fica em `auditoria`.

## Importação da planilha
* `python importar_xlsx.py --reset` — apaga as tabelas e importa tudo (perde as correções feitas pelo site).
* `python importar_xlsx.py --unidades uesm,eugenio-de-melo` — reimporta só essas unidades; as outras ficam como estão.
  Códigos: hmjcf, hcs, uesm, campo-dos-alemaes, novo-horizonte, alto-da-ponte, putim, eugenio-de-melo, sao-francisco-xavier.
* `python importar_xlsx.py --conferir` — compara quantos valores a planilha tem e quantos estão no banco, por unidade.
* Valores digitados em formato errado na planilha (ex.: "10;00", "00:07" numa contagem, "00:18:00.000" como texto) são
  corrigidos na leitura; cada correção fica listada em `correcoes_importacao.txt`.

## Regras
* Janela diária: o registro do dia atual só pode ser criado/alterado entre 10h00 e 11h00 (horário de Brasília).
  Para testar fora do horário: defina `JANELA_LIVRE=1` antes de `python app.py`.
* Correção de erros: dias anteriores podem ser corrigidos a qualquer momento; datas futuras são bloqueadas.
  Toda alteração é gravada em `auditoria`.
* Cada Hospital/UPA tem sua aba, com os campos do dia, indicadores do período e gráfico.
* Atenção: `python importar_xlsx.py --reset` apaga as tabelas e recarrega a planilha, perdendo as correções feitas pelo site.

## Estrutura
* config.py — dados de conexão com o MySQL
* db.py — conexão e tabelas (MySQL)
* importar_xlsx.py — lê a planilha (leitura/normalização) e grava no banco; opções --reset, --unidades, --conferir
* app.py — API JSON, regra das 10h–11h, edição
* iniciar.bat / parar.bat / esperar_banco.py / diagnostico.py — atalhos e teste de conexão (Windows)
* static/index.html — estrutura da página
* static/css/estilos.css — estilos (organizado em seções numeradas)
* static/js/main.js — início, menu, cabeçalho e ligação com a API
* static/js/visoes.js — telas (rede e cada unidade); devolve HTML
* static/js/edicao.js — edição de valores na tabela
* static/js/grafico.js — gráfico de evolução
* static/js/util.js — funções de apoio (formatação, datas, chamadas à API)

Obs.: a data da UPA Alto da Ponte em 24/11 estava como texto inválido (":00" na planilha); o importador a trata como 24/11.
