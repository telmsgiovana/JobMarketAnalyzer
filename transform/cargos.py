"""Classifica a vaga numa categoria de cargo, a partir do titulo.

As fontes devolvem tudo o que a empresa tem aberto: vendas, recursos humanos,
suporte, frontend. So 12% das vagas recolhidas sao de dados e IA. Sem separar
isso, qualquer numero do dashboard fala do mercado errado.

O titulo e o unico campo que existe em todas as vagas. O `department` esta
preenchido em 77% e o `team` em 46%, e nenhum dos dois cobre o ITJobs, que e a
maior fonte portuguesa. Dai classificar pelo titulo.

Mesmo metodo de transform/localizacao.py: procurar pedacos conhecidos dentro do
texto, em vez de uma regra por fonte.

As categorias saem numa coluna propria, `cargo_normalizado`. O titulo original
fica intacto.

Roda com:  python -m transform.cargos
"""

import re
import unicodedata

from database.db import conectar

# Ordem importa: a primeira categoria que casar e a escolhida.
#
# "Principal AI/ML Scientist & Engineer" casa com ML e com Data Scientist. Fica
# ML porque e o que a vaga faz. Por isso as categorias mais especificas vem
# antes das mais gerais, e a leitura e de cima para baixo.
CARGOS = [
    # Anotacao e qualidade de dados. Vem primeiro porque "AI Data Annotator"
    # casaria com ML pela palavra "AI". So conta quando o titulo diz "data":
    # "Menu Annotation Contributor" e rotulagem de ementas, nao e esta area.
    ("Anotacao de dados", r"""
        data\s*annotat | ai\s*data | data\s*quality | data\s*stew |
        annotation\s*(specialist|analyst)\s*-?\s*data
    """),

    # Analytics aplicado a outra area do negocio: e consultoria ou marketing,
    # nao engenharia de dados. Separado para nao inflar as categorias tecnicas.
    ("Analytics de negocio", r"""
        (marketing|people|hr|fund|game|business|global|commercial|sales|client|ua)
        \s*analytics
    """),

    ("Prompt / GenAI", r"prompt\s*engineer | gen\s*-?\s*ai | generative\s*ai"),

    ("ML / AI Engineer", r"""
        machine\s*learning | mlops | deep\s*learning | \bnlp\b | computer\s*vision |
        \bml\s*(engineer|ops|scientist|developer) |
        \bai\s*[/&-]?\s*ml |                       # "AI/ML", "AI & ML", "AI ML"
        \bai\s*(engineer|developer|architect|scientist|research) |
        artificial\s*intelligence\s*(engineer|developer|scientist) |
        \bllm\b
    """),

    # IA aplicada a produto, estrategia e consultoria. E procura real no mercado
    # de IA, mas pede competencias diferentes de quem treina modelos: separada
    # para nao inflar a categoria de engenharia.
    ("IA - produto e consultoria", r"""
        \bai\b .* (product\s*manager|product\s*owner|consultant|strategy|solution|
                   architect|advisor|lead|specialist) |
        (product\s*manager|product\s*owner|consultant|strategy|solution\s*architect)
        .* \bai\b |
        artificial\s*intelligence | intelig[êe]ncia\s*artificial
    """),

    ("Data Platform / Architect", r"""
        data\s*platform | data\s*architect | arquitet[oa]\s*de\s*dados |
        data\s*warehouse | data\s*lake | databricks | snowflake
    """),

    ("Data Engineer", r"""
        data\s*engineer | engenheir[oa]\s*de\s*dados | \betl\b | big\s*data |
        dataops | data\s*ops
    """),

    ("Data Scientist", r"data\s*scien | cientista\s*de\s*dados | research\s*scientist"),

    ("Analytics Engineer / BI", r"""
        analytics\s*engineer | data\s*analytics | \bbi\b | business\s*intelligence |
        power\s*bi | tableau | looker | qlik | \bdbt\b
    """),

    ("Data Analyst", r"""
        data\s*analyst | analista\s*de\s*dados | business\s*analyst |
        analista\s*de\s*neg[óo]cio
    """),

    ("Data Governance", r"data\s*govern | governan[çc]a\s*de\s*dados | data\s*manag"),
]

# re.VERBOSE permite escrever o padrao com espacos e comentarios, para os
# dicionarios acima ficarem legiveis. Com ele, \s* e obrigatorio onde ha espaco.
REGRAS = [(nome, re.compile(padrao, re.IGNORECASE | re.VERBOSE))
          for nome, padrao in CARGOS]

FORA_DA_AREA = "outra area"


def sem_acento(texto):
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in normalizado if not unicodedata.combining(c))


def classificar(titulo):
    """Devolve a categoria do cargo. Vaga de outra area devolve 'outra area'."""
    if not titulo:
        return FORA_DA_AREA

    # compara com e sem acento: "engenheiro de dados" e "cientista de dados"
    # aparecem escritos das duas formas
    limpo = sem_acento(titulo)

    for nome, regra in REGRAS:
        if regra.search(titulo) or regra.search(limpo):
            return nome

    return FORA_DA_AREA


def marcar_cargos(conn):
    """Classifica os titulos distintos e grava a categoria de cada vaga.

    Trabalha sobre titulos distintos, nao sobre vagas: ha milhares de vagas
    para menos titulos diferentes, e a classificacao so depende do titulo.
    """
    titulos = conn.execute("""
        SELECT DISTINCT title FROM vagas
        WHERE title IS NOT NULL AND cargo_normalizado IS NULL
    """).fetchall()

    por_categoria = {}
    for (titulo,) in titulos:
        por_categoria.setdefault(classificar(titulo), []).append(titulo)

    # um UPDATE por categoria, com os titulos todos dentro de um IN
    for categoria, lista in por_categoria.items():
        for i in range(0, len(lista), 200):
            pedaco = lista[i:i + 200]
            marcas = ", ".join("?" * len(pedaco))
            conn.execute(
                f"UPDATE vagas SET cargo_normalizado = ? WHERE title IN ({marcas})",
                [categoria] + pedaco,
            )
    conn.commit()

    return conn.execute("""
        SELECT cargo_normalizado, COUNT(*) FROM vagas GROUP BY 1 ORDER BY 2 DESC
    """).fetchall()


def titulos_por_reconhecer(conn, quantos=20):
    """Titulos classificados como 'outra area' que mais se repetem.

    Serve para apanhar categorias em falta: se um cargo de dados aparecer aqui
    muitas vezes, falta uma regra para ele.
    """
    return conn.execute("""
        SELECT title, COUNT(*) n FROM vagas
        WHERE cargo_normalizado = ?
        GROUP BY title ORDER BY n DESC LIMIT ?
    """, (FORA_DA_AREA, quantos)).fetchall()


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    conn = conectar()
    for categoria, quantas in marcar_cargos(conn):
        print(f"{str(categoria):<28} {quantas}")
    conn.close()
