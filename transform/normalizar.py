"""Arruma os dados ja guardados: preenche as colunas normalizadas.

Nao busca nada novo. Le o que as fontes escreveram do seu jeito e grava uma
versao padronizada ao lado, deixando o original intacto:

    workplace_type      -> workplace_type_normalized
    location_raw        -> country (so onde falta) e location_normalized

Roda com:  python -m transform.normalizar
"""

from database.db import conectar
from transform.localizacao import extrair, relatorio

workplace={"Híbrido":"hibrido",
            "Híbrido/Flexible":"hibrido",
            "Presencial":"presencial",
            "Remoto":"remoto",
            "hybrid":"hibrido",
            "on-site":"presencial",
            "Presencial 100%": "presencial",
            "onsite":"presencial",
            "remote":"remoto",
            "unspecified":"desconhecido"}


def normalizar_workplace(conn):
    for sujo,limpo in workplace.items():
        conn.execute(
            "UPDATE vagas SET workplace_type_normalized=? where workplace_type=?",
            (limpo,sujo),
        )

    conn.execute(
        "UPDATE vagas SET workplace_type_normalized=? where workplace_type is NULL",
        ("desconhecido",),
    )


def normalizar_localizacao(conn):
    """Preenche country e location_normalized a partir do location_raw.

    O trabalho e feito sobre os valores distintos, nao sobre as vagas: sao
    umas 500 formas diferentes de escrever o lugar para 37 mil vagas.
    """
    distintos = conn.execute(
        "SELECT location_raw, COUNT(*) FROM vagas WHERE location_raw IS NOT NULL GROUP BY 1"
    ).fetchall()

    paises = []
    cidades = []
    for texto, _ in distintos:
        pais, cidade = extrair(texto)
        if pais:
            paises.append((pais, texto))
        if cidade:
            cidades.append((cidade, texto))

    # country so onde a fonte nao mandou nada: o que ela mandou vale mais
    conn.executemany(
        "UPDATE vagas SET country = ? WHERE location_raw = ? AND country IS NULL",
        paises,
    )
    conn.executemany(
        "UPDATE vagas SET location_normalized = ? WHERE location_raw = ?",
        cidades,
    )

    return distintos


def normalizar():
    conn = conectar()

    normalizar_workplace(conn)
    distintos = normalizar_localizacao(conn)

    conn.commit()

    faltam = conn.execute("""
        SELECT COUNT(*) FILTER (WHERE workplace_type_normalized IS NULL),
               COUNT(*) FILTER (WHERE country IS NULL),
               COUNT(*) FILTER (WHERE location_normalized IS NULL)
        FROM vagas
    """).fetchall()[0]
    conn.close()

    print(f"sem workplace: {faltam[0]} | sem pais: {faltam[1]} | sem cidade: {faltam[2]}")

    # lugares que nenhum dicionario reconheceu: entram aqui em vez de ficar
    # NULL em silencio, para serem acrescentados em transform/localizacao.py
    desconhecidos = relatorio(distintos)
    if desconhecidos:
        print("lugares por reconhecer:", desconhecidos[:15])

    print("normalizacao concluida")


if __name__ == "__main__":
    normalizar()
