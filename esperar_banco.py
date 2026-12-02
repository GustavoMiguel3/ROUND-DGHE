"""Espera o banco (porta 3306) ficar pronto. Usado pelo iniciar.bat."""
import socket, sys, time

fim = time.time() + 45
while time.time() < fim:
    try:
        socket.create_connection(("127.0.0.1", 3306), 2).close()
        time.sleep(2)          # folga para o servidor terminar de subir
        sys.exit(0)
    except OSError:
        time.sleep(1)
sys.exit(1)
