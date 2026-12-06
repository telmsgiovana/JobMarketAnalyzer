"""Exporta as vagas do dashboard para CSV, para o Power BI ler.

O Power BI nao tem conector para Turso (SQLite por HTTP), entao o pipeline
ganha um passo de saida: le o banco e escreve um extrato pequeno.

Saem dois ficheiros:

    vagas_pt.csv         uma linha por vaga
    habilidades_pt.csv   uma linha por par vaga-habilidade

Sao dois porque uma vaga pede varias habilidades: Python e SQL e Spark nao
cabem numa celula. No Power BI ligam-se pela coluna `chave`, numa relacao de
um para muitos.

Roda com:  python -m dashboard.exportar
"""

import csv
from pathlib import Path
from urllib.parse import quote_plus

from database.db import conectar
from transform.habilidades import extrair
from transform.localizacao import zona_metropolitana

PASTA = Path(__file__).parent / "dados"
DESTINO_VAGAS = PASTA / "vagas_pt.csv"
DESTINO_HABILIDADES = PASTA / "habilidades_pt.csv"

# A chave que liga os dois ficheiros. A chave primaria da tabela sao tres
# colunas juntas, e o Power BI relaciona por uma so: entao colam-se com um
# separador que nao aparece nos valores.
CHAVE = "source || '|' || company || '|' || id"

# O mesmo filtro nas duas consultas, escrito uma vez. Se os filtros fossem
# diferentes, o ficheiro de habilidades teria linhas de vagas que nao existem
# no outro, e a relacao no Power BI ficava com orfaos.
FILTRO = """
    country = 'PT'
      AND cargo_normalizado IS NOT NULL
      AND cargo_normalizado <> 'outra area'
      AND estado_duplicado <> 'duplicada'
"""

# as colunas que vem do SELECT, pela ordem dele
COLUNAS_SQL = [
    "chave", "empresa", "titulo", "area", "cidade", "regime",
    "fonte", "primeira_vez", "ultima_vez", "link_vaga",
]

# as duas calculadas aqui em Python, depois da consulta
CABECALHO_VAGAS = COLUNAS_SQL + ["zona", "link_glassdoor"]

# Cidades com barra propria no grafico, por terem vagas suficientes sem
# pertencerem a area metropolitana nenhuma. O valor e o nome da barra, que
# pode juntar mais de uma cidade.
ZONAS_PROPRIAS = {
    "Braga": "Braga",
    # distrito de Braga, nao e area metropolitana oficial: agrupamento nosso
    "Vila Nova de Famalicão": "Braga",
    "Aveiro": "Aveiro",
}

# "nao disponivel": a informacao falta na origem. O mesmo rotulo na zona e
# no regime, para o dashboard dizer a mesma coisa da mesma maneira.
SEM_DADOS = "N/D"
OUTRA_ZONA = "Outro"

# date() corta a hora das datas. Com a hora atras, o Power BI le a coluna como
# texto e perde-se o eixo de tempo.
#
# COALESCE devolve o primeiro valor que nao e NULL: nem todas as fontes
# preenchem hosted_url, algumas so tem apply_url.
#
# cargo_normalizado IS NOT NULL tem de estar explicito. NULL <> 'outra area'
# nao da verdadeiro em SQL, da NULL, e a vaga cairia fora do ficheiro em
# silencio. Acontece a cada coleta nova, antes de o normalizar correr.
CONSULTA_VAGAS = f"""
SELECT {CHAVE},
       company,
       title,
       cargo_normalizado,
       location_normalized,
       workplace_type_normalized,
       source,
       date(first_seen),
       date(last_seen),
       COALESCE(hosted_url, apply_url)
  FROM vagas
 WHERE {FILTRO}
 ORDER BY first_seen DESC
"""

CONSULTA_DESCRICOES = f"""
SELECT {CHAVE}, description_clean
  FROM vagas
 WHERE {FILTRO}
   AND description_clean IS NOT NULL
"""


def glassdoor(empresa):
    """Monta o link de busca da empresa no Glassdoor.

    Nao devolve a nota: isso e conteudo deles. Devolve a busca, e quem olha
    o dashboard clica se quiser ver.

    quote_plus troca os caracteres que nao valem num URL: espaco vira '+',
    acento vira %XX. Sem isso, "Critical Software" partia o link.
    """
    return ("https://www.glassdoor.com/Search/results.htm?keyword="
            + quote_plus(empresa or ""))


def zona(cidade):
    """Agrupa a cidade na zona que aparece no grafico de localizacao.

    Seis valores possiveis: Lisboa, Porto, Braga, Aveiro, Outro e N/D.

    Lisboa e Porto incluem as areas metropolitanas inteiras, porque quem
    procura emprego no Porto candidata-se em Matosinhos. As restantes cidades
    juntam-se em "Outro": sozinhas sao barras de uma ou duas vagas, que nao
    se leem e enchem o grafico.

    Vaga sem cidade fica em N/D, nao em "Outro". Sao coisas diferentes:
    "Outro" e uma cidade conhecida fora das barras, e N/D e ausencia de
    informacao. Juntar as duas faria passar por resposta o que e falta de
    dados.

    O regime nao entra aqui. Uma vaga remota em Lisboa conta para Lisboa, e
    quem quiser ver so as remotas filtra pelo grafico de regime, que no Power
    BI cruza sozinho com este.
    """
    if not cidade:
        return SEM_DADOS
    if cidade in ZONAS_PROPRIAS:
        return ZONAS_PROPRIAS[cidade]
    return zona_metropolitana(cidade) or OUTRA_ZONA


def regime_visivel(regime):
    """Troca 'desconhecido' por N/D, para o rotulo ser igual ao da zona."""
    return SEM_DADOS if regime == "desconhecido" else regime


def escrever(destino, cabecalho, linhas):
    """Escreve um CSV.

    utf-8-sig e UTF-8 com uma marca de 3 bytes no inicio do ficheiro. O Power
    BI no Windows abre CSV como ANSI por omissao e estraga os acentos; com a
    marca, reconhece UTF-8 sozinho.

    O modulo csv trata das aspas: ha empresas com virgula no nome, e escrever
    o ficheiro a mao partia na primeira.
    """
    with open(destino, "w", newline="", encoding="utf-8-sig") as ficheiro:
        escritor = csv.writer(ficheiro)
        escritor.writerow(cabecalho)
        escritor.writerows(linhas)
    return len(linhas)


def exportar():
    conn = conectar()
    vagas = conn.execute(CONSULTA_VAGAS).fetchall()
    descricoes = conn.execute(CONSULTA_DESCRICOES).fetchall()
    conn.close()

    empresa = COLUNAS_SQL.index("empresa")
    cidade = COLUNAS_SQL.index("cidade")
    regime = COLUNAS_SQL.index("regime")

    arrumadas = []
    for linha in vagas:
        linha = list(linha)
        # a zona calcula-se antes de mexer na cidade: depois de la estar N/D,
        # a cidade ja nao e vazia e o zona() nao reconheceria a falta
        zona_da_vaga = zona(linha[cidade])
        linha[cidade] = linha[cidade] or SEM_DADOS
        linha[regime] = regime_visivel(linha[regime])
        arrumadas.append(linha + [zona_da_vaga, glassdoor(linha[empresa])])

    n_vagas = escrever(DESTINO_VAGAS, CABECALHO_VAGAS, arrumadas)

    pares = [(chave, nome, categoria)
             for chave, texto in descricoes
             for nome, categoria in extrair(texto)]
    n_pares = escrever(
        DESTINO_HABILIDADES, ["chave", "habilidade", "categoria"], pares,
    )

    return n_vagas, n_pares


if __name__ == "__main__":
    vagas, pares = exportar()
    print(f"{vagas} vagas em {DESTINO_VAGAS}")
    print(f"{pares} pares vaga-habilidade em {DESTINO_HABILIDADES}")
