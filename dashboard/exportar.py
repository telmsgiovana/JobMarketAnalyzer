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

CABECALHO_VAGAS = [
    "chave", "empresa", "titulo", "area", "cidade", "regime",
    "fonte", "primeira_vez", "ultima_vez", "link_vaga", "link_glassdoor",
]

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

    # indice da empresa dentro da linha, para o link do Glassdoor
    empresa = CABECALHO_VAGAS.index("empresa")
    n_vagas = escrever(
        DESTINO_VAGAS, CABECALHO_VAGAS,
        [list(linha) + [glassdoor(linha[empresa])] for linha in vagas],
    )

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
