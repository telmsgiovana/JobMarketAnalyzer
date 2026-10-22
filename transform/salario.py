"""Preenche salary_min e salary_max das vagas do ITJobs ja guardadas.

O ITJobs mostra a faixa salarial na propria listagem ("Lisboa Hibrido
€35 000 - €40 000"), mas o scraper so guardava esse texto dentro do raw_json.
A partir de agora ele separa os numeros na hora da coleta; isto aqui e para as
vagas que entraram antes disso.

E o exemplo de para que serve guardar o raw_json: o dado sempre esteve no
banco, e deu para o recuperar sem voltar a pedir nada ao site.

So trata as linhas com salary_currency preenchido e salary_min vazio — ou
seja, as que tinham texto de salario mas nunca foram separadas. Depois de
correr uma vez, nao sobra nenhuma.

Roda com:  python -m transform.salario
"""

from database.db import conectar, ler_raw_json
from scrapers.itjobs import separar_salario

LOTE = 100


def pendentes(conn):
    return conn.execute("""
        SELECT rowid, raw_json FROM vagas
        WHERE source = 'itjobs'
          AND salary_currency IS NOT NULL
          AND salary_min IS NULL
          AND raw_json IS NOT NULL
    """).fetchall()


def gravar(conn, dados):
    marcas = ", ".join(["(?, ?, ?)"] * len(dados))
    valores = [campo for linha in dados for campo in linha]

    conn.execute(
        f"""
        WITH novos(rowid_vaga, minimo, maximo) AS (VALUES {marcas})
        UPDATE vagas SET salary_min = novos.minimo, salary_max = novos.maximo
        FROM novos WHERE vagas.rowid = novos.rowid_vaga
        """,
        valores,
    )


def preencher_salarios(conn):
    dados = []
    for linha, bruto in pendentes(conn):
        texto = ler_raw_json(bruto).get("detalhes")
        minimo, maximo = separar_salario(texto)
        if minimo is not None:
            dados.append((linha, minimo, maximo))

    for i in range(0, len(dados), LOTE):
        gravar(conn, dados[i:i + LOTE])
    conn.commit()

    return len(dados)


if __name__ == "__main__":
    conn = conectar()
    print(f"salarios preenchidos: {preencher_salarios(conn)}")
    conn.close()
