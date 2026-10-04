"""Tira a marcacao HTML da descricao da vaga e deixa so o texto.

O que vem guardado em full_description nas fontes lever, smartrecruiters,
greenhouse e primeit e a pagina da vaga tal como o navegador a recebe:

    <p style="margin-top: 12pt;"><strong>Remote, North America</strong></p>

Dali interessa "Remote, North America". O resto diz como desenhar, nao o que
a vaga pede, e so atrapalha quem for procurar competencias no texto depois.
"""

import re

from bs4 import BeautifulSoup

# tags cujo conteudo nao e texto da vaga nenhum
INVISIVEIS = ["script", "style", "noscript"]

# tres ou mais linhas em branco seguidas viram duas
LINHAS_VAZIAS = re.compile(r"\n{3,}")

# espacos e tabs repetidos no meio da linha viram um espaco
ESPACOS = re.compile(r"[ \t\xa0]+")


def limpar_html(texto):
    """Devolve so o texto visivel. Texto sem HTML passa praticamente igual."""
    if not texto:
        return texto

    sopa = BeautifulSoup(texto, "html.parser")
    for tag in sopa(INVISIVEIS):
        tag.decompose()

    # separator="\n" impede que palavras de tags vizinhas se colem:
    # "<li>Python</li><li>SQL</li>" sem isso daria "PythonSQL"
    limpo = sopa.get_text(separator="\n")

    linhas = [ESPACOS.sub(" ", linha).strip() for linha in limpo.split("\n")]
    return LINHAS_VAZIAS.sub("\n\n", "\n".join(linhas)).strip()
