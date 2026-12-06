"""Extrai pais e cidade do texto livre que vem no campo location_raw.

Cada fonte escreve a localizacao do seu jeito:

    "Lisboa, PT"                         -> deloitte
    "Lisbon, Lisbon, Portugal"           -> itjobs
    "India, Bengaluru (Hybrid)"          -> greenhouse (pais primeiro)
    "Portugal, Lisbon, Lisbon; Romania"  -> microsoft (varias localizacoes)
    "Massachusetts - Boston"             -> smartrecruiters (estado - cidade)

Em vez de uma regra por fonte, o texto e partido em pedacos e cada pedaco e
procurado em dois dicionarios: um de paises e outro de cidades. O que nao for
reconhecido fica de fora, e e isso que a funcao relatorio() mostra.
"""

import re
import unicodedata

# ---------------------------------------------------------------- paises
# chave: nome como aparece nos dados, ja sem acentos e em minusculas
# valor: codigo ISO 3166-1 alpha-2, o mesmo formato que as fontes ja usam
PAISES = {
    "portugal": "PT", "pt": "PT",
    "brazil": "BR", "brasil": "BR", "br": "BR",
    "united states": "US", "usa": "US", "us": "US", "u.s.": "US",
    "estados unidos": "US", "united states of america": "US",
    "united kingdom": "GB", "uk": "GB", "england": "GB", "scotland": "GB",
    "wales": "GB", "great britain": "GB",
    "ireland": "IE", "spain": "ES", "espana": "ES", "iberia": "ES",
    "germany": "DE", "alemanha": "DE", "deutschland": "DE",
    "france": "FR", "switzerland": "CH", "netherlands": "NL",
    "italy": "IT", "italia": "IT", "romania": "RO",
    "mexico": "MX", "australia": "AU", "south africa": "ZA",
    "turkey": "TR", "turkiye": "TR", "tr": "TR",
    "nl": "NL", "jp": "JP", "mx": "MX",
    "saudi arabia": "SA", "united arab emirates": "AE", "uae": "AE",
    "belgium": "BE", "poland": "PL", "israel": "IL", "sweden": "SE",
    "austria": "AT", "greece": "GR", "denmark": "DK", "finland": "FI",
    "norway": "NO", "chile": "CL", "hungary": "HU", "luxembourg": "LU",
    "estonia": "EE", "bulgaria": "BG", "croatia": "HR",
    "czechia": "CZ", "czech republic": "CZ",
    "argentina": "AR", "colombia": "CO", "slovenia": "SI",
    "new zealand": "NZ", "nigeria": "NG", "kenya": "KE", "japan": "JP",
    "canada": "CA", "india": "IN", "china": "CN", "serbia": "RS",
    "south korea": "KR", "korea": "KR", "singapore": "SG",
    "malaysia": "MY", "indonesia": "ID", "philippines": "PH",
    "thailand": "TH", "taiwan": "TW", "vietnam": "VN", "hong kong": "HK",
    "russia": "RU", "ukraine": "UA", "belarus": "BY", "kazakhstan": "KZ",
    "uzbekistan": "UZ", "kyrgyzstan": "KG", "azerbaijan": "AZ",
    "armenia": "AM", "lithuania": "LT", "latvia": "LV", "iceland": "IS",
    "slovakia": "SK", "cyprus": "CY", "malta": "MT", "albania": "AL",
    "north macedonia": "MK", "bosnia": "BA", "montenegro": "ME",
    "moldova": "MD", "suriname": "SR", "peru": "PE", "uruguay": "UY",
    "ecuador": "EC", "morocco": "MA", "egypt": "EG", "ghana": "GH",
    "ethiopia": "ET", "angola": "AO", "mozambique": "MZ",
    "cambodia": "KH", "laos": "LA", "nepal": "NP", "pakistan": "PK",
    "bangladesh": "BD", "sri lanka": "LK", "mongolia": "MN",
    "jordan": "JO", "kuwait": "KW", "qatar": "QA", "bahrain": "BH",
    "oman": "OM", "lebanon": "LB", "afghanistan": "AF", "myanmar":"MM",
    "madagascar": "MG",
}

# estados e provincias: aparecem sozinhos, sem o nome do pais junto
REGIOES = {
    # Estados Unidos
    "alabama": "US", "arizona": "US", "california": "US", "colorado": "US",
    "connecticut": "US", "dc": "US", "delaware": "US", "florida": "US",
    "georgia": "US", "idaho": "US", "illinois": "US", "indiana": "US",
    "iowa": "US", "kansas": "US", "kentucky": "US", "louisiana": "US",
    "maryland": "US", "massachusetts": "US", "michigan": "US",
    "minnesota": "US", "missouri": "US", "nebraska": "US", "nevada": "US",
    "new jersey": "US", "new mexico": "US", "new york": "US",
    "north carolina": "US", "ohio": "US", "oklahoma": "US", "oregon": "US",
    "pennsylvania": "US", "south carolina": "US", "tennessee": "US",
    "texas": "US", "utah": "US", "virginia": "US", "washington": "US",
    "wisconsin": "US",
    "ca": "US", "ny": "US", "nj": "US", "tx": "US", "wa": "US", "or": "US",
    "va": "US", "ma": "US", "il": "US", "az": "US", "co": "US", "ga": "US",
    "nc": "US", "oh": "US", "pa": "US", "fl": "US", "mi": "US", "mn": "US",
    "mo": "US", "ut": "US", "wi": "US", "in": "US", "tn": "US", "id": "US",
    # Canada
    "british columbia": "CA", "quebec": "CA", "ontario": "CA",
    "alberta": "CA",
    # Brasil
    "sao paulo": "BR", "parana": "BR", "santa catarina": "BR",
    "minas gerais": "BR", "rio de janeiro": "BR", "rio grande do sul": "BR",
    "bahia": "BR", "pernambuco": "BR", "ceara": "BR", "para": "BR",
    "goias": "BR", "maranhao": "BR", "piaui": "BR", "distrito federal": "BR",
    "sp": "BR", "pr": "BR", "sc": "BR", "mg": "BR", "rj": "BR", "rs": "BR",
    "ba": "BR", "pe": "BR", "ce": "BR", "df": "BR", "go": "BR", "mt": "BR",
    # Portugal
    "acores": "PT", "azores": "PT", "madeira": "PT",
}

# ---------------------------------------------------------------- cidades
# chave: cidade sem acentos e em minusculas, porque e comparada com o texto
#        que passou pelo sem_acento()
# valor: (nome a gravar, pais) com acentos, porque este e o nome que aparece
#        no dashboard. A chave serve para comparar, o valor para mostrar.
# os nomes portugueses ficam em portugues: "Lisbon" e gravado como "Lisboa"
CIDADES = {
    "lisboa": ("Lisboa", "PT"), "lisbon": ("Lisboa", "PT"),
    "porto": ("Porto", "PT"), "oporto": ("Porto", "PT"),
    "braga": ("Braga", "PT"), "aveiro": ("Aveiro", "PT"),
    "coimbra": ("Coimbra", "PT"), "faro": ("Faro", "PT"),
    "leiria": ("Leiria", "PT"), "setubal": ("Setúbal", "PT"),
    "viseu": ("Viseu", "PT"), "castelo branco": ("Castelo Branco", "PT"),
    "evora": ("Évora", "PT"), "santarem": ("Santarém", "PT"),
    "braganca": ("Bragança", "PT"), "guarda": ("Guarda", "PT"),
    "portalegre": ("Portalegre", "PT"), "beja": ("Beja", "PT"),
    "viana do castelo": ("Viana do Castelo", "PT"),
    "guimaraes": ("Guimarães", "PT"), "matosinhos": ("Matosinhos", "PT"),
    "maia": ("Maia", "PT"), "oeiras": ("Oeiras", "PT"),
    "porto salvo": ("Oeiras", "PT"), "lagoas park": ("Oeiras", "PT"),
    "paco de arcos": ("Oeiras", "PT"), "ermesinde": ("Ermesinde", "PT"),
    "ovar": ("Ovar", "PT"), "cacia": ("Aveiro", "PT"),
    "oia": ("Oliveira do Bairro", "PT"), "mozelos": ("Santa Maria da Feira", "PT"),
    "lousado": ("Vila Nova de Famalicão", "PT"), "sequeira": ("Braga", "PT"),
    "ribeirao": ("Vila Nova de Famalicão", "PT"), "baltar": ("Paredes", "PT"),
    "sao joao": ("Aveiro", "PT"), "funchal": ("Funchal", "PT"),
    "ponta delgada": ("Ponta Delgada", "PT"), "recarei": ("Paredes", "PT"),

    "sao paulo": ("São Paulo", "BR"), "campinas": ("Campinas", "BR"),
    "joinville": ("Joinville", "BR"), "sorocaba": ("Sorocaba", "BR"),
    "curitiba": ("Curitiba", "BR"), "jundiai": ("Jundiaí", "BR"),
    "itatiba": ("Itatiba", "BR"), "pomerode": ("Pomerode", "BR"),
    "ouro preto": ("Ouro Preto", "BR"), "belo horizonte": ("Belo Horizonte", "BR"),
    "rio de janeiro": ("Rio de Janeiro", "BR"), "porto alegre": ("Porto Alegre", "BR"),
    "brasilia": ("Brasília", "BR"), "goiania": ("Goiânia", "BR"),
    "fortaleza": ("Fortaleza", "BR"), "teresina": ("Teresina", "BR"),
    "uberlandia": ("Uberlândia", "BR"), "betim": ("Betim", "BR"),
    "barueri": ("Barueri", "BR"), "limeira": ("Limeira", "BR"),
    "itupeva": ("Itupeva", "BR"), "itapevi": ("Itapevi", "BR"),
    "londrina": ("Londrina", "BR"), "mariana": ("Mariana", "BR"),
    "camacari": ("Camaçari", "BR"), "parauapebas": ("Parauapebas", "BR"),
    "imperatriz": ("Imperatriz", "BR"), "canaa dos carajas": ("Canaã dos Carajás", "BR"),
    "cabo de santo agostinho": ("Cabo de Santo Agostinho", "BR"),
    "sao goncalo do amarante": ("São Gonçalo do Amarante", "BR"),
    "sao jose dos pinhais": ("São José dos Pinhais", "BR"),
    "campina grande do sul": ("Campina Grande do Sul", "BR"),

    "new york": ("New York", "US"), "new york city": ("New York", "US"),
    "manhattan": ("New York", "US"), "brooklyn": ("New York", "US"),
    "san francisco": ("San Francisco", "US"),
    "san francisco bay area": ("San Francisco", "US"),
    "seattle": ("Seattle", "US"), "austin": ("Austin", "US"),
    "boston": ("Boston", "US"), "chicago": ("Chicago", "US"),
    "denver": ("Denver", "US"), "atlanta": ("Atlanta", "US"),
    "philadelphia": ("Philadelphia", "US"), "los angeles": ("Los Angeles", "US"),
    "san diego": ("San Diego", "US"), "san ramon": ("San Ramon", "US"),
    "santa clara": ("Santa Clara", "US"), "sunnyvale": ("Sunnyvale", "US"),
    "cupertino": ("Cupertino", "US"), "pleasanton": ("Pleasanton", "US"),
    "irving": ("Irving", "US"), "dallas": ("Dallas", "US"),
    "houston": ("Houston", "US"), "raleigh": ("Raleigh", "US"),
    "columbus": ("Columbus", "US"), "kansas city": ("Kansas City", "US"),
    "minneapolis": ("Minneapolis", "US"), "madison": ("Madison", "US"),
    "indianapolis": ("Indianapolis", "US"), "nashville": ("Nashville", "US"),
    "scottsdale": ("Scottsdale", "US"), "arlington": ("Arlington", "US"),
    "redmond": ("Redmond", "US"), "portland": ("Portland", "US"),
    "salt lake city": ("Salt Lake City", "US"), "boise": ("Boise", "US"),
    "lyndhurst": ("Lyndhurst", "US"), "newark": ("Newark", "US"),
    "princeton": ("Princeton", "US"), "radnor": ("Radnor", "US"),
    "muskegon": ("Muskegon", "US"), "pittsburgh": ("Pittsburgh", "US"),
    "miami": ("Miami", "US"), "woodbury": ("Woodbury", "US"),
    "washington dc": ("Washington", "US"),

    "london": ("London", "GB"), "manchester": ("Manchester", "GB"),
    "cambridge": ("Cambridge", "GB"), "oxford": ("Oxford", "GB"),
    "leeds": ("Leeds", "GB"), "reading": ("Reading", "GB"),
    "berkshire": ("Reading", "GB"),
    "dublin": ("Dublin", "IE"), "cork": ("Cork", "IE"),
    "madrid": ("Madrid", "ES"), "barcelona": ("Barcelona", "ES"),
    "galicia": ("Galicia", "ES"),
    "paris": ("Paris", "FR"), "berlin": ("Berlin", "DE"),
    "munich": ("Munich", "DE"), "frankfurt": ("Frankfurt", "DE"),
    "cologne": ("Cologne", "DE"), "koln": ("Cologne", "DE"),
    "milan": ("Milan", "IT"), "rome": ("Rome", "IT"),
    "amsterdam": ("Amsterdam", "NL"), "venray": ("Venray", "NL"),
    "brussels": ("Brussels", "BE"), "zurich": ("Zurich", "CH"),
    "bern": ("Bern", "CH"), "basel": ("Basel", "CH"),
    "vienna": ("Vienna", "AT"), "stockholm": ("Stockholm", "SE"),
    "kista": ("Stockholm", "SE"), "oslo": ("Oslo", "NO"),
    "copenhagen": ("Copenhagen", "DK"), "hellerup": ("Copenhagen", "DK"),
    "espoo": ("Espoo", "FI"), "uusimaa": ("Espoo", "FI"),
    "warsaw": ("Warsaw", "PL"), "cracow": ("Krakow", "PL"),
    "krakow": ("Krakow", "PL"), "wroclaw": ("Wroclaw", "PL"),
    "poznan": ("Poznan", "PL"), "bucharest": ("Bucharest", "RO"),
    "cluj-napoca": ("Cluj-Napoca", "RO"), "budapest": ("Budapest", "HU"),
    "prague": ("Prague", "CZ"), "zagreb": ("Zagreb", "HR"),
    "riga": ("Riga", "LV"), "tallinn": ("Tallinn", "EE"),
    "vilnius": ("Vilnius", "LT"), "athens": ("Athens", "GR"),
    "attica": ("Athens", "GR"), "thessaloniki": ("Thessaloniki", "GR"),
    "valetta": ("Valletta", "MT"), "valletta": ("Valletta", "MT"),
    "sarajevo": ("Sarajevo", "BA"), "belgrade": ("Belgrade", "RS"),

    "tel aviv": ("Tel Aviv", "IL"), "jerusalem": ("Jerusalem", "IL"),
    "kiryat ono": ("Kiryat Ono", "IL"), "dubai": ("Dubai", "AE"),
    "amman": ("Amman", "JO"), "cairo": ("Cairo", "EG"),
    "nairobi": ("Nairobi", "KE"), "luanda": ("Luanda", "AO"),
    "addis ababa": ("Addis Ababa", "ET"),

    "tokyo": ("Tokyo", "JP"), "osaka": ("Osaka", "JP"),
    "hiroshima": ("Hiroshima", "JP"), "seoul": ("Seoul", "KR"),
    "busan": ("Busan", "KR"), "beijing": ("Beijing", "CN"),
    "shanghai": ("Shanghai", "CN"), "dalian": ("Dalian", "CN"),
    "suzhou": ("Suzhou", "CN"), "chengdu": ("Chengdu", "CN"),
    "jinan": ("Jinan", "CN"), "taipei": ("Taipei", "TW"),
    "singapore": ("Singapore", "SG"), "kuala lumpur": ("Kuala Lumpur", "MY"),
    "manila": ("Manila", "PH"), "phnom penh": ("Phnom Penh", "KH"),
    "vientiane": ("Vientiane", "LA"), "katmandu": ("Kathmandu", "NP"),
    "kathmandu": ("Kathmandu", "NP"), "islamabad": ("Islamabad", "PK"),
    "colombo": ("Colombo", "LK"), "ho chi minh city": ("Ho Chi Minh City", "VN"),
    "bengaluru": ("Bengaluru", "IN"), "bangalore": ("Bengaluru", "IN"),
    "chennai": ("Chennai", "IN"), "hyderabad": ("Hyderabad", "IN"),
    "mumbai": ("Mumbai", "IN"), "new delhi": ("New Delhi", "IN"),
    "delhi": ("New Delhi", "IN"), "gurgaon": ("Gurgaon", "IN"),

    "toronto": ("Toronto", "CA"), "montreal": ("Montreal", "CA"),
    "quebec city": ("Quebec City", "CA"), "vancouver": ("Vancouver", "CA"),
    "mexico city": ("Mexico City", "MX"), "bogota": ("Bogota", "CO"),
    "buenos aires": ("Buenos Aires", "AR"), "santiago": ("Santiago", "CL"),
    "lima": ("Lima", "PE"), "sydney": ("Sydney", "AU"),
    "melbourne": ("Melbourne", "AU"),
    "moscow": ("Moscow", "RU"), "perm": ("Perm", "RU"),
    "vladivostok": ("Vladivostok", "RU"), "minsk": ("Minsk", "BY"),
    "kiev": ("Kyiv", "UA"), "kyiv": ("Kyiv", "UA"),
    "baku": ("Baku", "AZ"), "tbilisi": ("Tbilisi", "GE"),
    "istanbul": ("Istanbul", "TR"), "capital": ("Copenhagen", "DK"),
    "noord-holland": ("Amsterdam", "NL"),
    "tashkent": ("Tashkent", "UZ"), "jizzakh": ("Jizzakh", "UZ"),
    "hong kong": ("Hong Kong", "HK"),
}

# pedacos que nao sao lugar nenhum: regime de trabalho, marcas, blocos vagos
RUIDO = {
    "remote", "hybrid", "onsite", "on-site", "flexible", "multiple locations",
    "worldwide", "global", "international", "europe", "emea", "apac", "cis",
    "americas", "latin america", "warehouse", "off-white", "browns retail",
    "", "-",
}

# "Lisboa, PT +4 mais…" -> o sufixo indica mais localizacoes, nao e um lugar
SUFIXO_MAIS = re.compile(r"\+\s*\d+\s*mais.*$", re.IGNORECASE)

# "Porto District" e "Luanda Province" sao o mesmo lugar que "Porto" e "Luanda"
ADMINISTRATIVO = re.compile(
    r"^(distrito de |district of )|( district| province| county| region)$"
)

# "PT Lisboa", "US New York": algumas fontes colam o codigo do pais na frente
PREFIXO_PAIS = re.compile(r"^(pt|us|uk|br|jp|nl|mx|de|fr|es|it|ca|in)\s+(.+)$")


def sem_acento(texto):
    """Tira acentos e poe em minusculas, para comparar com as chaves."""
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in normalizado if not unicodedata.combining(c)).lower()


def partir(texto):
    """Parte o texto livre nos pedacos que podem ser cidade, estado ou pais."""
    limpo = SUFIXO_MAIS.sub("", texto)
    limpo = re.sub(r"[()\[\]]", ",", limpo)          # "(Hybrid)" vira pedaco proprio
    limpo = re.sub(r"[;•|/]| - | ou | OR ", ",", limpo)
    pedacos = []
    for pedaco in limpo.split(","):
        pedaco = sem_acento(pedaco).strip(" .&")
        pedaco = ADMINISTRATIVO.sub("", pedaco).strip()
        if pedaco.startswith("remote "):
            pedaco = pedaco[len("remote "):].strip()

        prefixo = PREFIXO_PAIS.match(pedaco)
        if prefixo and prefixo.group(2) not in PAISES:
            pedacos.append(prefixo.group(1))
            pedaco = prefixo.group(2)

        if pedaco and pedaco not in RUIDO:
            pedacos.append(pedaco)
    return pedacos


def extrair(texto):
    """Devolve (pais, cidade) a partir do location_raw. Qualquer um pode ser None.

    Regras:
    - Portugal e Brasil ganham prioridade quando a vaga lista varios paises,
      porque sao os mercados que interessam ao projeto.
    - A cidade escolhida e a primeira reconhecida que pertenca ao pais escolhido.
    """
    if not texto:
        return None, None

    pedacos = partir(texto)
    paises = []
    cidades = []

    for pedaco in pedacos:
        if pedaco in PAISES:
            paises.append(PAISES[pedaco])
        elif pedaco in REGIOES:
            paises.append(REGIOES[pedaco])
        elif pedaco in CIDADES:
            nome, pais = CIDADES[pedaco]
            cidades.append((nome, pais))
            paises.append(pais)

    pais = None
    if "PT" in paises:
        pais = "PT"
    elif "BR" in paises:
        pais = "BR"
    elif paises:
        pais = paises[0]

    cidade = None
    for nome, pais_da_cidade in cidades:
        if pais_da_cidade == pais:
            cidade = nome
            break

    return pais, cidade


def relatorio(valores):
    """Lista os pedacos que nenhum dicionario reconheceu, do mais comum ao menos.

    Serve para manter os dicionarios em dia: quando uma fonte comeca a mandar
    um lugar novo, ele aparece aqui em vez de ficar NULL em silencio.
    """
    from collections import Counter

    desconhecidos = Counter()
    for texto, vezes in valores:
        for pedaco in partir(texto or ""):
            if pedaco not in PAISES and pedaco not in REGIOES and pedaco not in CIDADES:
                desconhecidos[pedaco] += vezes
    return desconhecidos.most_common()


# ------------------------------------------------- zonas metropolitanas
# Quem procura emprego no Porto candidata-se a vagas em Matosinhos, e quem
# procura em Lisboa candidata-se em Oeiras. Separar essas cidades espalha a
# mesma procura por varias barras do grafico e esconde o tamanho real dos
# dois mercados.
#
# Do lado de Lisboa a lista e a Grande Lisboa, os 9 municipios a norte do
# Tejo, e nao a Area Metropolitana inteira. A AML inclui tambem a Peninsula
# de Setubal (Almada, Seixal, Barreiro, Moita, Montijo, Alcochete, Palmela,
# Sesimbra e Setubal), que fica do outro lado do rio: oficialmente e a mesma
# area, para quem se candidata nao e o mesmo mercado.
#
# Do lado do Porto a lista e a Area Metropolitana oficial, os 17 municipios.
GRANDE_LISBOA = {
    "Lisboa", "Amadora", "Cascais", "Oeiras", "Sintra", "Odivelas",
    "Loures", "Mafra", "Vila Franca de Xira",
}

AMP = {
    "Arouca", "Espinho", "Gondomar", "Maia", "Matosinhos",
    "Oliveira de Azeméis", "Paredes", "Porto", "Póvoa de Varzim",
    "Santa Maria da Feira", "Santo Tirso", "São João da Madeira", "Trofa",
    "Vale de Cambra", "Valongo", "Vila do Conde", "Vila Nova de Gaia",
    # Ermesinde e freguesia de Valongo; o dicionario grava-a pelo nome proprio
    "Ermesinde",
}


def zona_metropolitana(cidade):
    """Devolve 'Lisboa' ou 'Porto' se a cidade pertencer a essa zona, senao None."""
    if cidade in GRANDE_LISBOA:
        return "Lisboa"
    if cidade in AMP:
        return "Porto"
    return None
