"""Copia a tabela do Turso para um SQLite no disco, para explorar de graca.

O plano gratuito do Turso cobra por linha lida. Em outubro de 2026 a conta foi
bloqueada com 1,4 mil milhoes de leituras, e boa parte disso foram consultas de
diagnostico: contar vagas por empresa, por titulo, por fonte. Perguntas que se
fazem dezenas de vezes seguidas enquanto se procura um padrao.

Com uma copia no disco, essas perguntas passam a custar zero e a responder na
hora. Cada papel fica claro:

    Turso   a coleta escreve, o dashboard le
    copia   exploracao, diagnostico, experiencias

A copia e descartavel. Fica em data/, que o .gitignore ja exclui, e refaz-se
correndo isto outra vez.

O raw_json fica de fora por omissao: sao ~65 MB comprimidos que raramente fazem
falta numa exploracao. Com --com-raw ele vem tambem.

Roda com:  python -m database.sincronizar
           python -m database.sincronizar --com-raw
"""

import sqlite3
import sys

from database.db import DB_PATH, SQL_CRIAR_TABELA, conectar
from database.indices import INDICES

# quantas linhas por pedido ao Turso
LOTE = 500


def colunas_a_copiar(com_raw):
    colunas = [
        "source", "company", "id", "title", "created_at", "country",
        "location_raw", "location_normalized", "department", "team",
        "commitment", "workplace_type", "salary_min", "salary_max",
        "salary_currency", "hosted_url", "apply_url", "full_description",
        "first_seen", "last_seen", "workplace_type_normalized",
        "description_clean", "estado_duplicado",
    ]
    return colunas + ["raw_json"] if com_raw else colunas


def ler_do_turso(conn, colunas):
    """Devolve as linhas em lotes, avancando pelo rowid.

    Paginar com OFFSET faria o banco contar desde o inicio a cada lote. Guardar
    o ultimo rowid e pedir os seguintes nao tem esse custo.
    """
    nomes = ", ".join(colunas)
    ultimo = 0

    while True:
        lote = conn.execute(
            f"SELECT rowid, {nomes} FROM vagas WHERE rowid > ? ORDER BY rowid LIMIT ?",
            (ultimo, LOTE),
        ).fetchall()

        if not lote:
            return

        ultimo = lote[-1][0]
        yield [tuple(linha)[1:] for linha in lote]


def sincronizar(com_raw=False):
    colunas = colunas_a_copiar(com_raw)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()          # copia nova de cada vez, sem restos da anterior

    local = sqlite3.connect(DB_PATH)
    local.execute(SQL_CRIAR_TABELA)

    marcas = ", ".join("?" * len(colunas))
    inserir = f"INSERT INTO vagas ({', '.join(colunas)}) VALUES ({marcas})"

    remoto = conectar()
    copiadas = 0
    for lote in ler_do_turso(remoto, colunas):
        local.executemany(inserir, lote)      # aqui executemany e barato: e local
        copiadas += len(lote)
        print(f"  {copiadas}")
    remoto.close()

    for nome, alvo in INDICES.items():
        local.execute(f"CREATE INDEX IF NOT EXISTS {nome} ON {alvo}")

    local.commit()
    local.close()

    print(f"{copiadas} vagas em {DB_PATH}")
    print(f"tamanho: {DB_PATH.stat().st_size / 1e6:.1f} MB")
    return copiadas


def conectar_local():
    """Para usar nas analises: conexao ao SQLite do disco, nao ao Turso."""
    return sqlite3.connect(DB_PATH)


if __name__ == "__main__":
    sincronizar(com_raw="--com-raw" in sys.argv)
