"""Extrai as competencias tecnicas pedidas, a partir da descricao da vaga.

Ao contrario das outras normalizacoes, esta nao grava no banco. Uma vaga pede
varias habilidades, entao nao cabe numa coluna: precisaria de uma tabela nova,
com uma linha por par vaga-habilidade. E as regras aqui mudam a cada afinacao,
o que obrigaria a reescrever essa tabela de cada vez.

Fica funcao pura: entra texto, sai lista. Quem precisar grava onde quiser.

O cuidado central e a fronteira de palavra. Uma busca ingenua por 'excel'
apanha 158 'excellent' nas 602 vagas portuguesas de dados, contra 37 usos
verdadeiros do Excel. O \b do regex marca o limite entre letra e nao-letra,
e resolve esse caso.

Roda com:  python -m transform.habilidades
"""

import re
from collections import Counter

from database.db import conectar

# (nome a mostrar, categoria, padrao)
#
# O padrao e sempre ancorado: \b nas pontas, ou escape para os simbolos que
# \b nao sabe limitar (c++, c#, .net).
HABILIDADES = [
    # --- linguagens
    ("Python",      "Linguagem", r"\bpython\b"),
    ("SQL",         "Linguagem", r"\bt-?sql\b | \bpl/?sql\b | \bsql\b"),
    ("R",           "Linguagem", r"(?<![\w&]) r (?![\w&]) (?=[,;.\)/]|\s+(e|and|ou|or)\b)"),
    ("Scala",       "Linguagem", r"\bscala\b"),
    ("Java",        "Linguagem", r"\bjava\b(?!\s*script)"),
    ("JavaScript",  "Linguagem", r"\bjava\s*script\b | \btypescript\b"),
    ("C++",         "Linguagem", r"c\+\+"),
    ("C#",          "Linguagem", r"c\# | \.net\b"),
    ("Go",          "Linguagem", r"\bgolang\b"),
    ("SAS",         "Linguagem", r"\bsas\b"),
    ("MATLAB",      "Linguagem", r"\bmatlab\b"),

    # --- visualizacao e BI
    ("Power BI",    "BI",        r"\bpower\s*bi\b"),
    ("Tableau",     "BI",        r"\btableau\b"),
    ("Looker",      "BI",        r"\blooker\b"),
    ("Qlik",        "BI",        r"\bqlik\w*"),
    ("Excel",       "BI",        r"\bexcel\b"),

    # --- nuvem e plataformas
    ("AWS",         "Nuvem",     r"\baws\b | amazon\s*web\s*services"),
    ("Azure",       "Nuvem",     r"\bazure\b"),
    ("GCP",         "Nuvem",     r"\bgcp\b | google\s*cloud"),
    ("Databricks",  "Nuvem",     r"\bdatabricks\b"),
    ("Snowflake",   "Nuvem",     r"\bsnowflake\b"),

    # --- engenharia de dados
    ("Spark",       "Engenharia", r"\bspark\b | \bpyspark\b"),
    ("Airflow",     "Engenharia", r"\bairflow\b"),
    ("Kafka",       "Engenharia", r"\bkafka\b"),
    ("dbt",         "Engenharia", r"\bdbt\b"),
    ("ETL",         "Engenharia", r"\betl\b | \belt\b"),
    ("Hadoop",      "Engenharia", r"\bhadoop\b"),
    ("Docker",      "Engenharia", r"\bdocker\b"),
    ("Kubernetes",  "Engenharia", r"\bkubernetes\b | \bk8s\b"),
    ("Terraform",   "Engenharia", r"\bterraform\b"),
    ("Git",         "Engenharia", r"\bgit\b | \bgithub\b | \bgitlab\b"),

    # --- aprendizagem automatica
    ("TensorFlow",  "ML",        r"\btensor\s*flow\b"),
    ("PyTorch",     "ML",        r"\bpy\s*torch\b"),
    ("scikit-learn","ML",        r"scikit\s*-?\s*learn | \bsklearn\b"),
    ("NLP",         "ML",        r"\bnlp\b | natural\s*language\s*processing"),
    # sem a sigla "CV": em Portugal e curriculo, e eram 92 dos 98 acertos
    ("Computer Vision", "ML",    r"computer\s*vision | vis[aã]o\s*computacional"),
    ("MLOps",       "ML",        r"\bml\s*ops\b | \bmlops\b"),
    ("LLM",         "ML",        r"\bllms?\b | large\s*language\s*model"),

    # --- bases de dados
    ("PostgreSQL",  "Base de dados", r"\bpostgre\w*"),
    ("MySQL",       "Base de dados", r"\bmy\s*sql\b"),
    ("SQL Server",  "Base de dados", r"sql\s*server"),
    ("Oracle",      "Base de dados", r"\boracle\b"),
    ("MongoDB",     "Base de dados", r"\bmongo\w*"),
    ("Elasticsearch", "Base de dados", r"\belastic\s*search\b"),
]

REGRAS = [(nome, categoria, re.compile(padrao, re.IGNORECASE | re.VERBOSE))
          for nome, categoria, padrao in HABILIDADES]


def extrair(texto):
    """Devolve as habilidades encontradas no texto, como lista de (nome, categoria).

    Cada habilidade aparece no maximo uma vez, por mais que o texto a repita:
    interessa se a vaga pede Python, nao quantas vezes escreveu a palavra.
    """
    if not texto:
        return []
    return [(nome, categoria) for nome, categoria, regra in REGRAS
            if regra.search(texto)]


def contar(conn, pais="PT"):
    """Conta quantas vagas pedem cada habilidade. Serve para afinar as regras."""
    linhas = conn.execute("""
        SELECT description_clean FROM vagas
        WHERE country = ?
          AND cargo_normalizado IS NOT NULL
          AND cargo_normalizado <> 'outra area'
          AND estado_duplicado <> 'duplicada'
          AND description_clean IS NOT NULL
    """, (pais,)).fetchall()

    contagem = Counter()
    for (texto,) in linhas:
        for nome, _ in extrair(texto):
            contagem[nome] += 1
    return len(linhas), contagem


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    conn = conectar()
    total, contagem = contar(conn)
    conn.close()

    print(f"{total} vagas portuguesas de dados e IA com descricao\n")
    categoria = {nome: cat for nome, cat, _ in HABILIDADES}
    for nome, n in contagem.most_common():
        pct = 100 * n / total
        print(f"{nome:<16} {categoria[nome]:<15} {n:>4}  {pct:>5.1f}%")
