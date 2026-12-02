"""Configuração da conexão com o MySQL.

Padrão do XAMPP: usuário root, SEM senha. Se o seu MySQL tem senha, troque o valor de "password"
abaixo (ou defina a variável de ambiente MYSQL_PASSWORD).
"""
import os

MYSQL = {
    "host": os.environ.get("MYSQL_HOST", "localhost"),
    "port": int(os.environ.get("MYSQL_PORT", "3306")),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", ""),      # <- coloque a senha aqui, se houver
    "database": os.environ.get("MYSQL_DATABASE", "db_round_dghe"),
}
