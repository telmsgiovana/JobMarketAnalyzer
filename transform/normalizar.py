"""Arruma os dados ja guardados: preenche as colunas normalizadas.

Nao busca nada novo. Le o que as fontes escreveram do seu jeito e grava uma
versao padronizada ao lado, deixando o original intacto:

    workplace_type      -> workplace_type_normalized
    location_raw        -> country (so onde falta) e location_normalized
    full_description    -> description_clean
    (vagas repetidas)   -> estado_duplicado

Roda com:  python -m transform.normalizar
"""

from database.db import conectar
from transform.cargos import marcar_cargos
from transform.descricao import limpar_html
from transform.duplicados import marcar_duplicados
from transform.localizacao import extrair, relatorio

# quantas descricoes por ida ao banco: sao textos grandes, e mandar as 36 mil
# de uma vez estoura a memoria e o tamanho do pedido
LOTE_DESCRICOES = 200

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

    So entram os valores que ainda tem alguma coluna por preencher. Depois da
    primeira passagem sobram os que nenhum dicionario reconhece, e esses nao
    geram UPDATE nenhum.
    """
    distintos = conn.execute("""
        SELECT location_raw, COUNT(*) FROM vagas
        WHERE location_raw IS NOT NULL
          AND (country IS NULL OR location_normalized IS NULL)
        GROUP BY 1
    """).fetchall()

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


def normalizar_descricao(conn):
    """Preenche description_clean com a descricao sem HTML.

    So mexe nas linhas que ainda estao por limpar, entao na coleta diaria
    trata apenas as vagas novas em vez de refazer as 36 mil.
    """
    # descricao que nunca teve HTML: copia direta, feita pelo proprio banco,
    # sem trazer o texto ate aqui
    conn.execute("""
        UPDATE vagas SET description_clean = full_description
        WHERE description_clean IS NULL
          AND full_description IS NOT NULL
          AND full_description NOT LIKE '%<%'
    """)
    conn.commit()

    limpas = 0
    while True:
        pendentes = conn.execute(
            """
            SELECT rowid, full_description FROM vagas
            WHERE description_clean IS NULL AND full_description IS NOT NULL
            LIMIT ?
            """,
            (LOTE_DESCRICOES,),
        ).fetchall()

        if not pendentes:
            break

        gravar_descricoes(conn, [(linha, limpar_html(texto)) for linha, texto in pendentes])
        conn.commit()

        limpas += len(pendentes)
        print(f"  descricoes limpas: {limpas}")

    return limpas


def gravar_descricoes(conn, dados):
    """Grava um lote de descricoes limpas num unico comando.

    `executemany` do turso_serverless manda um pedido HTTP por linha: a ~1,5 s
    cada, as 36 mil descricoes levariam horas. Aqui as linhas viajam todas
    juntas dentro de um VALUES, e o banco cruza pelo rowid.

    `rowid` e a numeracao interna que o SQLite da a cada linha. Serve de chave
    aqui porque e um valor so, em vez dos tres de (source, company, id).
    """
    marcas = ", ".join(["(?, ?)"] * len(dados))
    valores = [campo for linha in dados for campo in linha]

    conn.execute(
        f"""
        WITH novos(rowid_vaga, texto) AS (VALUES {marcas})
        UPDATE vagas SET description_clean = novos.texto
        FROM novos WHERE vagas.rowid = novos.rowid_vaga
        """,
        valores,
    )


def normalizar():
    conn = conectar()

    normalizar_workplace(conn)
    distintos = normalizar_localizacao(conn)
    conn.commit()

    normalizar_descricao(conn)

    cargos = marcar_cargos(conn)
    print("cargos de dados/IA:",
          sum(n for c, n in cargos if c != "outra area"), "de", sum(n for _, n in cargos))

    # depois da limpeza, porque a prova de duplicado e a descricao sem HTML
    estados = marcar_duplicados(conn)
    print("duplicados:", ", ".join(f"{e}: {n}" for e, n in estados))

    faltam = conn.execute("""
        SELECT COUNT(*) FILTER (WHERE workplace_type_normalized IS NULL),
               COUNT(*) FILTER (WHERE country IS NULL),
               COUNT(*) FILTER (WHERE location_normalized IS NULL),
               COUNT(*) FILTER (WHERE description_clean IS NULL)
        FROM vagas
    """).fetchall()[0]
    conn.close()

    print(f"sem workplace: {faltam[0]} | sem pais: {faltam[1]} "
          f"| sem cidade: {faltam[2]} | sem descricao limpa: {faltam[3]}")

    # lugares que nenhum dicionario reconheceu: entram aqui em vez de ficar
    # NULL em silencio, para serem acrescentados em transform/localizacao.py
    desconhecidos = relatorio(distintos)
    if desconhecidos:
        print("lugares por reconhecer:", desconhecidos[:15])

    print("normalizacao concluida")


if __name__ == "__main__":
    normalizar()
