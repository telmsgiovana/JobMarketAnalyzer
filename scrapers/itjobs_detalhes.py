"""Preenche a descricao das vagas do ITJobs, abrindo a pagina de cada uma.

A listagem do ITJobs nao traz descricao — so titulo, empresa, local e
modalidade. A descricao esta na pagina da vaga, uma por vaga: e o padrao N+1,
o mesmo do SmartRecruiters.

Por isso e um passo separado da coleta, e nao parte do scrapers/itjobs.py:

- **e incremental de graca**: procura as linhas que ainda estao sem descricao,
  entao no dia a dia abre so as vagas novas (~80) em vez das 1095;
- **se falhar a meio, continua**: a execucao seguinte pega no que faltou;
- **e educado**: o robots.txt do ITJobs pede Crawl-delay: 1, e abrir 1095
  paginas por dia para reler texto que nao mudou seria abusar da permissao.

A pagina publica um bloco <script type="application/ld+json"> no formato
JobPosting (schema.org), que e o mesmo padrao que a LTPlabs usa. Ler dali e
mais seguro do que procurar tags: o site pode mudar o desenho, mas o ld+json
existe para ser lido por maquinas e muda muito menos.

De la saem tres campos que a listagem nao tinha:

    description      -> full_description
    datePosted       -> created_at
    employmentType   -> commitment

Vaga cuja pagina ja nao existe ou nao traz ld+json fica com full_description
vazia ("", nao NULL). E assim que o script sabe que ja tentou e nao insiste.

Roda com:  python -m scrapers.itjobs_detalhes
"""

import json
import sys

from bs4 import BeautifulSoup

from database.db import conectar
from scrapers.itjobs import baixar

# quantas vagas por execucao: a 1 segundo cada (Crawl-delay), 1500 sao ~25 min.
# Chega para a primeira passagem; depois sobram ~80 por dia.
LIMITE = 1500

# quantas linhas por ida ao banco
LOTE = 50


def extrair_ld_json(html):
    """Devolve o JobPosting da pagina, ou None se nao houver."""
    sopa = BeautifulSoup(html, "html.parser")

    for bloco in sopa.find_all("script", type="application/ld+json"):
        try:
            dados = json.loads(bloco.string or "")
        except json.JSONDecodeError:
            continue

        if isinstance(dados, dict) and dados.get("@type") == "JobPosting":
            return dados

    return None


# Caracteres que o JSON nao escapa mas que o splitlines() do Python trata como
# quebra de linha. O turso_serverless corta a resposta do banco com splitlines(),
# entao uma descricao com um destes rebenta a leitura de qualquer lote que a
# inclua: "invalid cursor entry: Unterminated string". Uma vaga do ITJobs trazia
# um U+2028 e bloqueou a normalizacao inteira.
SEPARADORES_INVISIVEIS = str.maketrans({
    "\x0b": " ",      # tabulacao vertical
    "\x0c": " ",      # avanco de pagina
    "\x85": " ",      # NEL
    " ": " ",    # separador de linha
    " ": " ",    # separador de paragrafo
})


def como_texto(valor):
    """O ld+json nem sempre e consistente: employmentType tanto vem como
    "FULL_TIME" quanto como ["FULL_TIME", "PART_TIME"]. O banco so guarda
    texto, numero ou NULL — uma lista rebenta na hora de gravar."""
    if isinstance(valor, list):
        valor = ", ".join(str(v) for v in valor) or None
    if isinstance(valor, str):
        return valor.translate(SEPARADORES_INVISIVEIS)
    return valor


def buscar_detalhe(url):
    """Devolve (descricao, data_publicacao, tipo_contrato) de uma vaga."""
    vaga = extrair_ld_json(baixar(url))
    if not vaga:
        return "", None, None

    return (
        como_texto(vaga.get("description")) or "",
        como_texto(vaga.get("datePosted")),
        como_texto(vaga.get("employmentType")),
    )


def pendentes(conn, limite):
    return conn.execute(
        """
        SELECT rowid, hosted_url FROM vagas
        WHERE source = 'itjobs' AND full_description IS NULL AND hosted_url IS NOT NULL
        ORDER BY first_seen DESC
        LIMIT ?
        """,
        (limite,),
    ).fetchall()


def gravar(conn, dados):
    """Grava um lote num comando so, cruzando pelo rowid.

    O mesmo motivo de transform/normalizar.py: executemany faz um pedido HTTP
    por linha. COALESCE deixa quieto o que ja estava preenchido.
    """
    marcas = ", ".join(["(?, ?, ?, ?)"] * len(dados))
    valores = [campo for linha in dados for campo in linha]

    conn.execute(
        f"""
        WITH novos(rowid_vaga, descricao, publicada, contrato) AS (VALUES {marcas})
        UPDATE vagas SET
            full_description = novos.descricao,
            created_at = COALESCE(vagas.created_at, novos.publicada),
            commitment = COALESCE(vagas.commitment, novos.contrato)
        FROM novos WHERE vagas.rowid = novos.rowid_vaga
        """,
        valores,
    )
    conn.commit()


def enriquecer(limite=LIMITE):
    conn = conectar()
    fila = pendentes(conn, limite)
    print(f"itjobs: {len(fila)} vagas sem descricao")

    lote, feitas, vazias = [], 0, 0
    for linha, url in fila:
        descricao, publicada, contrato = buscar_detalhe(url)
        if not descricao:
            vazias += 1

        lote.append((linha, descricao, publicada, contrato))

        if len(lote) >= LOTE:
            gravar(conn, lote)
            feitas += len(lote)
            lote = []
            print(f"  {feitas}/{len(fila)}")

    if lote:
        gravar(conn, lote)
        feitas += len(lote)

    conn.close()
    print(f"itjobs: {feitas} paginas lidas, {vazias} sem ld+json")
    return feitas


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    enriquecer()
