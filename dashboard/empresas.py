"""Nomes de empresa para mostrar no dashboard.

A coluna `company` guarda o identificador que a plataforma usa, porque e com
ele que o conector pede as vagas e porque faz parte da chave primaria da
tabela (source + company + id). A SmartRecruiters tem a Inetum registada como
"Inetum2", a Lever tem a Sword Health como "swordhealth".

Mudar isso no banco obrigaria a mudar o conector na mesma hora: com os dois
desalinhados, a coleta seguinte nao reconhecia as linhas antigas e inseria
tudo outra vez. Por isso a troca e so aqui, na camada que escreve o CSV.

Nomes que nao estao nesta lista saem como estao. Muitos ja vem certos das
fontes que publicam o nome a serio, como o ITJobs.
"""

NOMES = {
    # SmartRecruiters
    "Inetum2": "Inetum",
    "natixisinportugal": "Natixis in Portugal",
    "boschgroup": "Bosch",
    "devoteam": "Devoteam",
    "ceiia": "CEiiA",
    "continental": "Continental",

    # Lever
    "farfetch": "Farfetch",
    "swordhealth": "Sword Health",
    "pipedrive": "Pipedrive",
    "veeva": "Veeva",
    "xsolla": "Xsolla",
    "yuno": "Yuno",

    # Greenhouse
    "figma": "Figma",
    "gocardless": "GoCardless",
    "pandadoc": "PandaDoc",
    "iterable": "Iterable",
    "fluxon": "Fluxon",
    "enhesa": "Enhesa",
    "five9": "Five9",
    "singlestore": "SingleStore",

    # Breezy
    "critical-software": "Critical Software",
    "runtime-revolution": "Runtime Revolution",
    "bold": "Bold",

    # scrapers de site proprio
    "caixamagica": "Caixa Mágica",
    "deloitte": "Deloitte",
    "ltplabs": "LTPlabs",
    "microsoft": "Microsoft",
    "nttdata": "NTT Data",
    "primeit": "PrimeIT",
}


def nome_visivel(empresa):
    return NOMES.get(empresa, empresa)


# URL exato da pagina de avaliacoes no Glassdoor, para as empresas que mais
# contratam. O Glassdoor identifica cada empresa por um numero interno que nao
# se deduz do nome, e bloqueia recolha automatica: estes so se obtem a mao,
# procurando a empresa no site e copiando o endereco.
#
# Vale a pena so para as que aparecem muito no dashboard. As que nao estiverem
# aqui ficam com a procura, que da mais trabalho a quem clica mas funciona.
GLASSDOOR = {
    # "Inetum": "https://www.glassdoor.com/Overview/Working-at-Inetum-EI_IE...htm",
}
