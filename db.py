"""Camada de banco de dados (MySQL / MariaDB) do Round Diário DGHE."""
import threading, datetime as dt, decimal
import pymysql
from config import MYSQL

_lock = threading.RLock()
_con = None

DDL = [
"""CREATE TABLE IF NOT EXISTS unidades(
  id INT PRIMARY KEY,
  codigo VARCHAR(40) NOT NULL UNIQUE,
  nome VARCHAR(80), tipo VARCHAR(30), aba VARCHAR(40), ordem INT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
"""CREATE TABLE IF NOT EXISTS campos(
  id INT AUTO_INCREMENT PRIMARY KEY,
  unidade_id INT NOT NULL,
  secao VARCHAR(120), subsecao VARCHAR(60), rotulo VARCHAR(300), tipo VARCHAR(20),
  capacidade INT NULL, chave VARCHAR(40) NULL, ordem INT,
  KEY ix_campos_chave(unidade_id, chave),
  FOREIGN KEY(unidade_id) REFERENCES unidades(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
"""CREATE TABLE IF NOT EXISTS registros(
  unidade_id INT NOT NULL,
  data DATE NOT NULL,
  campo_id INT NOT NULL,
  valor_num DOUBLE NULL,
  valor_texto TEXT NULL,
  editado TINYINT NOT NULL DEFAULT 0,
  atualizado_em DATETIME NULL,
  PRIMARY KEY(unidade_id, data, campo_id),
  KEY ix_reg_data(data),
  FOREIGN KEY(unidade_id) REFERENCES unidades(id),
  FOREIGN KEY(campo_id) REFERENCES campos(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
"""CREATE TABLE IF NOT EXISTS auditoria(
  id INT AUTO_INCREMENT PRIMARY KEY,
  ts DATETIME, usuario VARCHAR(60), unidade VARCHAR(40), data DATE,
  campo VARCHAR(300), antes VARCHAR(500), depois VARCHAR(500)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]
TABELAS = ["auditoria", "registros", "campos", "unidades"]     # ordem para apagar (chaves estrangeiras)

def _args(banco=True):
    a = dict(host=MYSQL["host"], port=MYSQL["port"], user=MYSQL["user"], password=MYSQL["password"],
             charset="utf8mb4", autocommit=True, connect_timeout=15, read_timeout=60, write_timeout=60)
    if banco: a["database"] = MYSQL["database"]
    return a

def _conn():
    global _con
    if _con is None:
        _con = pymysql.connect(**_args())
    else:
        _con.ping(reconnect=True)
    return _con

def _limpa(v):
    if isinstance(v, dt.datetime): return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, dt.date): return v.isoformat()
    if isinstance(v, decimal.Decimal): return float(v)
    if isinstance(v, dt.timedelta): return str(v)
    return v

def consulta(sql, p=()):
    """SELECT -> lista de dicionários (datas viram texto 'AAAA-MM-DD')."""
    with _lock:
        cur = _conn().cursor(pymysql.cursors.DictCursor)
        try:
            cur.execute(sql, p or None)
            return [{k: _limpa(v) for k, v in r.items()} for r in cur.fetchall()]
        finally:
            cur.close()

def um(sql, p=()):
    r = consulta(sql, p)
    return r[0] if r else None

def executa(sql, p=()):
    """INSERT/UPDATE/DELETE -> id gerado (quando houver)."""
    with _lock:
        cur = _conn().cursor()
        try:
            cur.execute(sql, p or None)
            return cur.lastrowid
        finally:
            cur.close()

def executa_muitos(sql, lista, bloco=200):
    """Grava muitas linhas de uma vez: blocos de INSERT/REPLACE com várias linhas, dentro de uma transação.
    `sql` deve ter o formato 'REPLACE INTO t(cols) VALUES (%s,%s,...)'."""
    cabeca, modelo = sql.split("VALUES", 1)
    modelo = modelo.strip()
    with _lock:
        con = _conn()
        con.begin()
        cur = con.cursor()
        try:
            for i in range(0, len(lista), bloco):
                parte = lista[i:i + bloco]
                cur.execute(cabeca + "VALUES " + ",".join([modelo] * len(parte)),
                            [v for linha in parte for v in linha])
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            cur.close()

def criar_tabelas():
    for s in DDL: executa(s)

def garantir_banco():
    """Cria o banco (se não existir) e as tabelas. Mostra instruções claras se o MySQL não responder."""
    try:
        c = pymysql.connect(**_args(banco=False))
        try:
            with c.cursor() as cur:
                cur.execute("CREATE DATABASE IF NOT EXISTS `%s` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci" % MYSQL["database"])
        finally:
            c.close()
        criar_tabelas()
    except pymysql.MySQLError as e:
        raise SystemExit(
            "\nNão foi possível conectar ao MySQL em %s:%s (usuário '%s').\n"
            "  1) Confirme que o MySQL está ligado (no XAMPP, clique em Start no módulo MySQL).\n"
            "  2) Se o usuário tiver senha, coloque-a em config.py (campo \"password\").\n"
            "  3) Se a janela do servidor foi clicada, ela pode estar PAUSADA: clique nela e aperte Enter.\n"
            "Detalhe do erro: %s\n" % (MYSQL["host"], MYSQL["port"], MYSQL["user"], e))

def recriar_tabelas():
    """Apaga TODAS as tabelas e recria vazias (usado por importar_xlsx.py --reset)."""
    garantir_banco()
    for t in TABELAS: executa("DROP TABLE IF EXISTS " + t)
    criar_tabelas()
