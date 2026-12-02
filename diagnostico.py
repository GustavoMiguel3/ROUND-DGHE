"""Teste rápido: mostra, passo a passo, se o MariaDB/MySQL está ligado e respondendo."""
import socket, sys

print("1) Procurando o servidor na porta 3306...", flush=True)
s = socket.socket(); s.settimeout(5)
try:
    s.connect(("127.0.0.1", 3306)); print("   OK: porta aberta.", flush=True)
except Exception as e:
    print("   FALHOU:", e)
    print("   -> O servidor NAO esta ligado. Inicie o mysqld e espere 'ready for connections'.")
    sys.exit(1)
finally:
    s.close()

import pymysql
print("2) Conectando e pedindo a versao (espera ate 10 segundos)...", flush=True)
try:
    c = pymysql.connect(host="127.0.0.1", port=3306, user="root", password="", connect_timeout=10, read_timeout=10)
    cur = c.cursor(); cur.execute("SELECT VERSION()")
    print("   OK: servidor", cur.fetchone()[0], flush=True)
except Exception as e:
    print("   FALHOU:", e)
    print("   -> O servidor aceitou a conexao mas nao respondeu. Provavelmente esta PAUSADO:")
    print("      clique na janela do mysqld e aperte Enter (ou Esc). Se nao resolver, feche-o e inicie de novo.")
    sys.exit(1)

print("3) Bancos existentes:", flush=True)
cur.execute("SHOW DATABASES")
bancos = [r[0] for r in cur.fetchall()]
print("  ", ", ".join(bancos))
if "db_round_dghe" in bancos:
    cur.execute("SELECT COUNT(*) FROM db_round_dghe.registros")
    print("   db_round_dghe existe, registros:", cur.fetchone()[0])
else:
    print("   db_round_dghe ainda nao existe (sera criado pelo importar_xlsx.py).")
print("Tudo certo: pode rodar  python -u importar_xlsx.py --reset")
