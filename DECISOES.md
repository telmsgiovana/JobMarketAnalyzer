# Decisões técnicas

Registro das escolhas de arquitetura do projeto e do porquê de cada uma.

## Roadmap

| Sprint | Tema | Estado |
|--------|------|--------|
| 1 | Conector Lever (API) | ✅ concluído |
| 2 | Banco de dados SQLite | ✅ concluído |
| 3 | Automação com GitHub Actions + banco na nuvem | ✅ concluído |
| 4 | Conector Greenhouse | ✅ concluído |
| 5 | Conector SmartRecruiters (paginação + detalhe por vaga) | ✅ concluído |
| 6 | Web scraping (BeautifulSoup) | ✅ concluído |
| 7 | Playwright (sites com JavaScript) | ✅ concluído |
| 8 | Limpeza de dados | ✅ concluído |
| 9 | Dashboard Power BI + deploy | em curso |
| 10 | Camada de dados em Azure Blob Storage | pendente |
| 11 | ML (classificador de senioridade, clustering) | pendente |
| 12 | Extração de skills com LLM | pendente |
| 13 | Agente analista (tool use + SQL) | pendente |
| 14 | Extras (série temporal, agente mentor, busca semântica) | pendente |

Depois do roadmap, fora deste repositório: miniprojetos de Data Factory e de Spark,
com dados grandes o suficiente para os justificarem. O porquê está na secção
"Onde o Azure entra, e onde não entra".

Marco de empregabilidade: fim do Sprint 9 — dashboard público no CV.

Motivo do SmartRecruiters: empresas grandes em Portugal (ex: Natixis) usam essa plataforma.
Cobertura local importa mais que volume, porque o objetivo é emprego lá.

## Decisões técnicas já tomadas

- **Schema único** em `SCHEMA.md`. Todo conector retorna esse formato.
- **Chave única**: `source + company + id`.
- **Datas**: sempre ISO 8601 em UTC.
- **`raw_json`**: guardar o JSON original de cada vaga, para reprocessar sem recoletar.
- **Campos derivados** (skills, senioridade) não entram no schema do conector —
  vão em tabela separada nas fases de análise.
- **Limpeza de HTML** fica para o Sprint 8, não nos conectores. O conector da Greenhouse
  só faz `html.unescape()` no `content`, para deixar as duas fontes no mesmo estado.
- **Campos que uma fonte não tem** ficam `None`. O schema é união das fontes, não interseção.
  A Greenhouse não fornece `country`, `team`, `commitment` nem `workplace_type`.
- **`data/*.json` e o banco** não sobem para o git.
- **Banco na nuvem: Turso** (SQLite hospedado). Escolhido pelo espaço gratuito de 5 GB
  e por manter o mesmo SQL do SQLite local. Migração para Postgres fica como exercício futuro.
- **`raw_json` guardado comprimido** com `gzip` em coluna `BLOB`. Reduziu o banco de
  145 MB para 65 MB. Ler de volta com `ler_raw_json()`.
- **Gravação em lote** (`TAMANHO_LOTE = 45`): um `INSERT` com várias linhas por requisição.
  Pela rede, um `execute` por vaga levava 27 min; em lote, 3 min.
- **Credenciais**: `.env` local (fora do git) e *secrets* no GitHub Actions.
  Os nomes das variáveis são iguais nos dois: `TURSO_URL` e `TURSO_TOKEN`.
- **Coleta automática**: `.github/workflows/coleta.yml`, todo dia às 06:00 UTC,
  com botão de execução manual (`workflow_dispatch`).
- **SmartRecruiters**: a listagem é paginada (`offset`/`limit`, teto de 100) e a descrição
  só existe no detalhe de cada vaga (padrão N+1). O filtro por país roda **antes** do loop
  de detalhes — corta ~88% das requisições.
- **Filtro por país no SmartRecruiters** (`PAISES = ["pt", "br"]`): a exceção à regra de
  coletar tudo. O motivo é custo de rede, não relevância, e o campo é estrutural.
- **Seções da descrição** (`SECOES`): só `jobDescription` e `qualifications`.
  `companyDescription` e `additionalInformation` são boilerplate.
- **Scrapers em `scrapers/`, conectores em `connectors/`.** A separação é só de origem:
  os dois devolvem o mesmo schema, e nada depois deles sabe a diferença.
- **`main.py` isola cada fonte** num `try`. Com oito fontes — quatro delas scrapers, que
  quebram quando o site muda o design — uma falha não pode derrubar a coleta inteira.
  A execução termina verde mesmo com falhas; o erro aparece no log e no resumo final.
- **`explorar.py`**: ferramenta de diagnóstico. Agrupa os elementos de uma tag por classe
  e ordena por frequência — a classe que se repete muitas vezes costuma ser a dos dados.
- **Ao raspar, procurar o contêiner da vaga inteira**, não o elemento do título. Na Deloitte
  isso resolveu a duplicação (2 links por vaga) e deu acesso a local e data nas células
  vizinhas; na LTPlabs separou vagas de títulos de seção.
- **`ld+json`**: alguns sites publicam os dados em `<script type="application/ld+json">`
  (padrão schema.org). Vale conferir antes de raspar tags. Na LTPlabs existe, mas raspamos
  as tags de propósito, para exercitar a técnica.
- **Respeitar o `robots.txt`**, incluindo `Crawl-delay` (o ITJobs pede 1 segundo) e as
  reservas de uso declaradas.
- **Fonte que devolve zero é tratada como suspeita**, não como resultado. O `main.py`
  avisa no log. Scraper não quebra quando o site muda: devolve vazio em silêncio, e sem
  esse aviso a falha passaria semanas despercebida.
- **Um scraper precisa funcionar no ambiente da automação, não só localmente.**
  O Landing.jobs trazia 50 vagas na máquina local e zero no GitHub Actions — o site
  responde diferente conforme a origem do pedido. Foi removido por isso.
- **Vaga publicada em duas fontes entra duas vezes**, porque `source` faz parte da chave.
  É proposital: permite comparar fontes. Deduplicar entre fontes é assunto do Sprint 8.
- **Playwright só quando não há alternativa.** Ele abre um navegador de verdade: cada
  página custa segundos em vez de milissegundos, e o workflow precisa instalar ~190 MB
  de navegador antes de rodar. Só vale quando o HTML chega vazio e não existe API nem
  `ld+json` — caso da NTT Data (Salesforce Aura).
- **Navegar por clique quando a URL não muda.** Na NTT Data a paginação não altera o
  endereço, então o scraper clica no botão seguinte. O seletor
  `a.paginate_button.current + a.paginate_button` pega o irmão logo depois do botão
  atual, e o loop termina quando ele deixa de existir — sem depender de saber o total.
- **Quando a classe não distingue campos, usar o rótulo.** Na NTT Data a mesma classe
  serve para "Especialização" e "Modalidade de trabalho"; o scraper separa pelo texto
  antes dos dois-pontos.
- **Playwright é o último recurso, e a vistoria confirma.** Dos quatro sites analisados
  em bloco (Revolut, Microsoft, Critical Software, Caixa Mágica), só **um** precisava
  mesmo dele: dois tinham API por trás e um está bloqueado. Partir direto para o
  navegador teria custado trabalho e dado resultado pior.
- **Seguir o link externo revela a plataforma.** O site da Critical Software só tinha um
  botão "See Open Positions" apontando para `critical-software.breezy.hr` — e o Breezy
  expõe `{empresa}.breezy.hr/json`. Mesmo caminho que levou do PrimeIT ao key.work.
- **API pública também tem limite.** A da Microsoft devolve 429 depois de poucas chamadas
  seguidas; o conector espera e tenta de novo, aumentando a espera a cada tentativa.
- **Proteção anti-bot é um não.** O Revolut usa Cloudflare, que barra até navegador
  automatizado. Contornar seria ignorar uma recusa explícita do site.
- Scripts rodam **a partir da raiz do projeto** (`python connectors/lever.py`).
- **Normalização em `transform/`, nunca nos conectores.** O conector grava o que a fonte
  mandou; `transform/` arruma depois. Assim dá para mudar a regra e reprocessar tudo sem
  recoletar, e o original continua no banco para conferir.
- **O valor original nunca é sobrescrito.** Cada campo arrumado vai para uma coluna
  própria: `workplace_type` → `workplace_type_normalized`, `location_raw` → `country` e
  `location_normalized`, `full_description` → `description_clean`.
- **`workplace_type` em quatro categorias**: `remoto`, `hibrido`, `presencial`,
  `desconhecido`. O `NULL` precisa de um `UPDATE` só dele, com `IS NULL` — em SQL,
  `coluna = NULL` nunca dá verdadeiro.
- **Localização resolvida por dicionário de pedaços, não por regra por fonte.** O
  `location_raw` vem em formatos incompatíveis (`"Lisboa, PT"`, `"India, Bengaluru"`,
  `"Massachusetts - Boston"`, cinco países separados por `;`). O texto é partido e cada
  pedaço é procurado em `PAISES`, `REGIOES` e `CIDADES`. Cobriu 800 das 816 vagas sem país.
- **País em ISO 3166-1 alpha-2** (`PT`, `BR`), que é o formato que as fontes já usavam.
  O nome por extenso varia ("United States", "USA", "Estados Unidos"); a sigla não.
- **Quando a vaga lista vários países, Portugal ganha, depois Brasil.** É o recorte do
  projeto, não uma verdade sobre a vaga.
- **O `country` da fonte vale mais que o extraído do texto**: o `UPDATE` tem
  `AND country IS NULL`.
- **O que não for reconhecido é impresso no fim, não ignorado.** Um valor novo
  (`Presencial 100%`) ficou semanas sem normalizar em silêncio. `relatorio()` lista os
  pedaços desconhecidos por frequência.
- **Normalização é idempotente e incremental**: rodar de novo não estraga nada, e a
  limpeza de HTML só toca nas linhas com `description_clean IS NULL` — na coleta diária
  trata só as vagas novas.
- **HTML das descrições limpo com BeautifulSoup**, em lotes de 200 (são 220 MB de texto).
  `get_text(separator="\n")` é obrigatório: sem ele, `<li>Python</li><li>SQL</li>` vira
  `PythonSQL`. Corta ~60% do tamanho.
- **Normalização roda no workflow logo depois da coleta**, como passo separado. Vaga
  recolhida hoje e normalizada só quando alguém lembrar de rodar à mão deixa buracos.
- **`executemany` do `turso_serverless` faz um pedido HTTP por linha.** Para 36 mil
  descrições dava horas. As gravações em massa vão num comando só, com as linhas dentro
  de um `VALUES` e o cruzamento pelo `rowid` (ver `gravar_descricoes()`): 200 linhas em
  0,7 s em vez de 300 s.
- **Agregador fora: a jobgether saiu da lever.** Era 85% do banco (34 720 de 41 052
  linhas), republicava vagas das outras empresas da própria lista e criava **uma linha
  por localização** — um emprego chegava a 103 linhas. Portugal era 7% do banco; sem ela
  é 49%. As linhas antigas foram apagadas, já que a fonte não volta a trazê-las.
  Perderam-se ~2500 vagas brasileiras: a resposta é uma fonte brasileira a sério, não um
  agregador.
- **Duplicados marcam-se, não se apagam** (`estado_duplicado`): `unica`, `principal`,
  `duplicada`, `indeterminada`. Para contar sem repetidos: `WHERE estado_duplicado
  <> 'duplicada'`.
- **A prova de duplicado é a descrição, não o título.** Mesmo título e mesma empresa não
  chegam — a empresa pode precisar de duas pessoas para a mesma função. Dois anúncios com
  o texto caractere a caractere igual são o mesmo anúncio. Sem descrição para comparar,
  a linha fica `indeterminada` em vez de ser tratada como duplicado.
- **Dos duplicados sobrevive o mais recente** (`first_seen` maior, desempate pelo
  `rowid`): o que interessa ao dashboard é o anúncio que está vivo agora.
- **Toda a duplicação é dentro da mesma fonte**, nenhuma entre fontes: as plataformas
  cobrem universos de empregadores diferentes e nem o nome da empresa coincide.
- **A classificação de duplicados não é incremental** — uma vaga única hoje ganha cópia
  amanhã. Corre inteira, mas toda dentro do banco (funções de janela), sem texto a viajar.
- **Descrição do ITJobs em passo separado** (`scrapers/itjobs_detalhes.py`), não dentro do
  scraper: assim é incremental de graça (procura o que está sem descrição, ~80 por dia em
  vez de 1095), continua de onde parou se falhar, e respeita o `Crawl-delay: 1` sem reler
  todos os dias o que não mudou.
- **Ler o `ld+json` da página em vez de raspar tags.** O ITJobs publica `JobPosting`
  (schema.org) em cada vaga, com `description`, `datePosted` e `employmentType` — três
  campos que a listagem não tinha. O desenho do site muda; o `ld+json` existe para ser
  lido por máquinas e muda muito menos.
- **Vaga cuja página não abre fica com `full_description` vazia (`""`, não `NULL`).**
  É assim que o passo sabe que já tentou e não insiste todos os dias.
- **O `raw_json` pagou-se.** Os salários do ITJobs estavam guardados lá desde o início,
  em texto; `transform/salario.py` separou-os em `salary_min`/`salary_max` sem pedir nada
  ao site outra vez.

## Pausa de outubro: quota de leitura do Turso

A 22 de outubro de 2026 a conta do Turso foi bloqueada por exceder a quota do plano
gratuito. O projeto ficou parado até 1 de novembro, quando o ciclo de faturação reinicia.

Os números do painel no dia do bloqueio:

| | valor | limite do plano gratuito |
|---|---|---|
| linhas lidas | 1 432 612 954 | 1 000 000 000 por mês |
| linhas escritas | 551 619 | folgado |
| armazenamento | 113,54 MB | 5 GB |

Só as leituras estouraram, e numa tabela de 6332 linhas. A causa foi a gravação em lote
das descrições, escrita para resolver outro problema: o `executemany` fazia um pedido HTTP
por linha e as 36 mil descrições levariam horas. A solução juntou 200 linhas num comando
só, com um `VALUES` cruzado pelo `rowid`.

Ficou rápida e cara. Nenhuma das colunas filtradas tem índice, por isso cada comando
percorre a tabela inteira. Duzentas linhas por lote, 40 mil linhas por varrimento, cerca
de 180 lotes: dá a ordem de grandeza dos 1,4 mil milhões.

O que fica registado disto:

- **Medir o custo, não só o tempo.** A otimização foi medida em segundos por lote e
  passou no teste. Ninguém olhou para quantas linhas o banco lia para as entregar.
- **Criar índices nas colunas que entram em `WHERE`**: `description_clean`,
  `estado_duplicado`, `source`. Sem índice, filtrar é ler tudo.
- **Conferir o plano com `EXPLAIN QUERY PLAN` antes de correr sobre a tabela toda.**
  Ele diz se o banco vai fazer `SCAN`, que lê todas as linhas, ou `SEARCH`, que salta
  direto às que interessam.
- **Explorar numa cópia local, não no banco remoto.** As consultas de diagnóstico do
  Sprint 8 (agrupar por empresa, por título, por fonte) correram todas contra o Turso e
  gastaram quota. Num SQLite no disco seriam gratuitas. O Turso fica para a coleta
  escrever e para o dashboard ler.
- **O agendamento do workflow foi desativado** durante o bloqueio, para a coleta não
  falhar todos os dias nem consumir quota assim que a conta voltasse.

Consequência nos dados: dez dias sem coleta. As vagas que abriram e fecharam nesse
intervalo não ficaram registadas, e o `last_seen` das outras congelou. Não afeta
contagens; deixa um salto na série temporal do Sprint 13.

## Sprint 9: dashboard em Power BI

### Power BI em vez de Streamlit

O plano inicial era Streamlit. Mudou depois de contar as ferramentas citadas nas 602
descrições de vagas portuguesas de dados e IA que já estão no banco:

| Ferramenta | Vagas | % |
|-----------|------:|--:|
| Power BI | 94 | 16% |
| Tableau | 27 | 4% |
| Looker | 8 | 1% |
| Qlik | 7 | 1% |
| Streamlit | 2 | 0,3% |

O Streamlit era mais cómodo, porque lê o Turso direto e publica de graça a partir do
GitHub. Mas o objetivo do projeto é emprego, e o mercado português pede Power BI 44
vezes mais. A comodidade não compensa.

Efeito colateral bom: a separação entre o Python, que recolhe e trata, e a ferramenta de
BI, que só mostra, é a divisão que existe nas empresas.

### Camada de exportação em CSV

O Power BI não tem conector para Turso, que é SQLite por HTTP. Em vez de contornar isso
com um driver ODBC, o pipeline ganhou um passo de saída, `dashboard/exportar.py`, que lê
o banco e escreve dois CSV. O GitHub Actions corre esse passo depois da normalização e
comita os ficheiros, e o Power BI lê-os pelo URL do GitHub.

Decisões dentro desse passo:

- **Uma linha por vaga, não contagens prontas.** Com as linhas individuais, o Power BI
  responde a perguntas que ainda não foram feitas, como vagas de Data Engineer no Porto
  em regime híbrido. Um ficheiro de contagens só responde à pergunta com que foi feito.
- **Dois ficheiros, não um.** Uma vaga pede várias competências, e isso não cabe numa
  célula. O `habilidades_pt.csv` tem uma linha por par vaga e competência, e liga-se ao
  `vagas_pt.csv` pela coluna `chave`, que cola `source`, `company` e `id`.
- **O mesmo filtro escrito uma vez, numa constante partilhada pelas duas consultas.** Com
  filtros diferentes, o ficheiro de competências teria linhas de vagas ausentes do outro,
  e a relação no Power BI ficaria com órfãos.
- **Codificação `utf-8-sig`.** O Power BI no Windows abre CSV como ANSI por omissão e
  estraga os acentos. A marca de três bytes no início faz com que reconheça UTF-8.

### Competências extraídas por função pura, sem tabela no banco

As outras normalizações gravam numa coluna. Esta não, por duas razões. Uma vaga tem
várias competências, logo precisaria de uma tabela nova. E as regras mudam a cada
afinação, o que obrigaria a reescrever essa tabela de cada vez. `transform/habilidades.py`
é só uma função que recebe texto e devolve a lista, e o export chama-a.

A regra central é a fronteira de palavra do regex. Duas medições mostram porquê:

- `LIKE '%excel%'` deu 195 vagas. 158 eram a palavra "excellent" ou "excellence". O Excel
  verdadeiro aparece em 37.
- O padrão da sigla `CV` deu 98 vagas de visão computacional. 92 eram "send your CV", que
  em Portugal é currículo. As verdadeiras são 8.

As mais pedidas em Portugal, nas 602 vagas com descrição: Python 261, SQL 259, Azure 149,
ETL 117, Git 103, AWS 99, Power BI 94, Spark 90. O Azure à frente do AWS é específico de
Portugal.

### Glassdoor por link de busca, não pela nota

A nota de cada empresa é conteúdo do Glassdoor, e republicá-la num dashboard público é
problema. Também não há API pública, e cruzar os nomes das empresas entre as duas bases
é um problema de resolução de entidades por si só. O export escreve um link de busca por
empresa, montado com `quote_plus`, e quem olha clica se quiser.

### Tempo que a vaga fica aberta ficou de fora

Medido para as vagas portuguesas de dados e IA: mediana de 9 dias nas 230 que abriram e
fecharam dentro do período observado. O número é um limite inferior e não entra no
dashboard, por três razões. As 131 ainda abertas não contam, e são as mais longas. Uma
vaga vista há pouco tempo não teve tempo de durar, o que puxa a média para baixo. E a
pausa de 17 de outubro a 4 de novembro estragou o `last_seen` de tudo o que fechou nesse
intervalo.

Entra em vez disso o número de vagas novas por semana, que usa só o `first_seen` e não
sofre com nada disto. Portugal abre entre 35 e 45 vagas novas de dados e IA por semana.
As semanas de arranque e de retoma aparecem altas porque trazem acervo acumulado, e as
duas semanas sem coleta ficam visíveis em vez de disfarçadas.

### Acentos nos nomes de cidade

O dicionário de cidades em `transform/localizacao.py` tem a chave sem acentos, porque é
comparada com texto que passou pelo `sem_acento()`, e o valor com acentos, porque é o
nome que aparece no dashboard. Antes os dois estavam sem acentos, e saía "Vila Nova de
Famalicao". A correção arrumou 181 linhas já gravadas.

### Zonas em vez de cidades soltas

O gráfico de localização mostra cinco barras e não quinze. Lisboa e Porto
agrupam as cidades à volta, porque quem procura emprego no Porto candidata-se
em Matosinhos.

Do lado do Porto a lista é a Área Metropolitana oficial, 17 municípios. Do lado
de Lisboa é a Grande Lisboa, os 9 municípios a norte do Tejo, e não a Área
Metropolitana inteira: a AML inclui a Península de Setúbal, que fica do outro
lado do rio e não é o mesmo mercado para quem se candidata.

Braga e Aveiro ficam com barra própria por terem vagas suficientes, 37 e 19.
Vila Nova de Famalicão conta para Braga, e essa é a única regra inventada por
nós, sem divisão administrativa que a sustente. As restantes caem em "Outro",
que assim vale 12 em vez de 39.

As listas vivem em `transform/localizacao.py`, porque são conhecimento
geográfico. A escolha de que cidades ganham barra vive em
`dashboard/exportar.py`, porque é decisão de dashboard.

### Ausência de informação marcada com N/D

Zona, cidade e regime usam o mesmo rótulo, `N/D`, quando a informação falta na
origem. Não fica célula vazia nenhuma no CSV.

`N/D` e "Outro" são coisas diferentes e não se juntam: "Outro" é uma cidade
conhecida fora das barras, 12 vagas, e `N/D` é ausência de dados, 68 vagas.
Juntá-las faria a barra valer 80 e passar por resposta o que é falta de
informação.

### Coluna ativa: histórico e vagas abertas

O banco guarda tudo o que já passou desde agosto; o site de cada empresa mostra
o que está aberto hoje. Daí a Inetum aparecer com 98 vagas quando o site tem 58.

A coluna `ativa` marca com `sim` as vagas vistas na última coleta da sua fonte.
O dashboard mostra as duas vistas: quem mais publicou em três meses, e quem tem
vagas abertas agora. A diferença entre as duas é informação por si só. A
Devoteam mantém 46 das 58, a KCS IT mantém 1 das 20.

A comparação é feita por fonte, não contra a data de hoje. Um scraper que falhe
num dia deixaria todas as suas vagas com ar de fechadas.

### Nomes de empresa trocados na camada do CSV

A coluna `company` guarda o identificador da plataforma, porque é com ele que o
conector pede as vagas. A SmartRecruiters tem a Inetum registada como `Inetum2`,
a Lever tem a Sword Health como `swordhealth`.

A troca para nomes legíveis está em `dashboard/empresas.py` e aplica-se ao
escrever o CSV, não ao banco. O `company` faz parte da chave primária: mudá-lo
no banco sem mudar o conector na mesma hora faria a coleta seguinte não
reconhecer as linhas antigas e inserir tudo outra vez.

Efeito secundário: o link do Glassdoor passou a procurar "Inetum" em vez de
"Inetum2", e antes não encontrava nada.

### Semana guardada como data, não como número

A coluna `semana` guarda a segunda-feira da semana. Com `2026-11-23` o Power BI
ordena sozinho e desenha um eixo de tempo contínuo, onde as semanas sem coleta
aparecem como buraco. Com "semana 47" ordenaria por texto, e a semana 5 viria
depois da 47.

O cartão do dashboard usa a mediana das últimas 12 semanas completas, não a
média. Três semanas do período estão inflacionadas por acervo acumulado, as do
arranque em setembro e a da retoma em novembro. A média dessas 12 dá 50,7 e a
mediana dá 40,5. A mediana ignora o tamanho dos extremos, o que dispensa filtrar
as semanas estragadas à mão.

As semanas sem coleta não entram na conta porque não têm linhas. Se entrassem
como zero, diriam que o mercado parou, quando quem parou foi a coleta.

### Business Analyst continua dentro de Data Analyst

Das 158 vagas classificadas como Data Analyst em Portugal, 113 têm Business
Analyst no título. Na Inetum isso faz a categoria valer 22 quando o site da
empresa mostra 11 vagas de Data Analyst.

A regra fica como está, por decisão consciente, mas o número está aqui escrito
para quem olhar para o gráfico mais tarde saber do que é feito.

### A cidade das vagas do ITJobs não existe para recuperar

54 vagas do ITJobs não têm localidade. O campo `detalhes` da listagem mostra só
o regime, e o `ld+json` da página de detalhe traz `jobLocation` apenas com
`addressCountry: PT`, sem `addressLocality`. O site não publica a cidade destas
vagas em sítio nenhum.

Dessas 54, as 32 remotas não deviam mesmo ter cidade. Ficam 22 com local físico
e sem cidade, 3,5% do total. Dava para adivinhar lendo a descrição à procura de
"Lisboa", e não compensa: um erro aí estraga o gráfico mais visto.

## Onde o Azure entra, e onde não entra

A escolha saiu de uma contagem nas 626 vagas portuguesas de dados e IA com descrição,
não de uma opinião sobre o que convém aprender:

| O que a vaga pede | Vagas | % |
|-------------------|------:|--:|
| Azure, de forma genérica | 152 | 24% |
| Databricks | 81 | 13% |
| Data Lake ou Blob Storage | 52 | 8% |
| Data Factory | 35 | 6% |
| Microsoft Fabric | 32 | 5% |
| Synapse | 23 | 4% |
| Azure SQL ou SQL Server | 22 | 4% |
| Azure DevOps | 16 | 3% |
| Azure OpenAI | 11 | 2% |
| Azure Machine Learning | 11 | 2% |
| Azure Functions | 1 | 0,2% |

O Azure aparece em mais vagas que o AWS, que está em 16%. E o que as vagas pedem é
armazenamento e movimento de dados, não treino de modelos: o Azure ML aparece em 2%.

### Sprint 10: Blob Storage, porque resolve um remendo real

Hoje o Power BI lê CSV comitados no git. Funciona, e é um remendo: o git guarda código,
não dados, e cada coleta diária acrescenta um commit de dados ao histórico. Já deu um
conflito entre a cópia local e a do GitHub Actions.

O Sprint 10 move esses ficheiros para um contentor de Blob Storage. O export passa a
enviar em vez de comitar, e o Power BI liga-se com o conector nativo e atualização
agendada.

É a peça mais pequena que é verdadeira: resolve um problema que o projeto tem, usa um
serviço que 8% das vagas pedem, e custa cêntimos. Numa entrevista a frase é "os dados
estavam a ir para o git, movi a camada de dados para Blob Storage", que é uma decisão
de engenharia, não um tutorial seguido.

### O que fica de fora, e porquê

**Azure Machine Learning no Sprint 11.** Os modelos deste projeto treinam em segundos
sobre 9 mil linhas. O Azure ML existe para treinos que não cabem numa máquina. Usá-lo
aqui seria passar o sprint a aprender grupos de recursos em vez de aprendizagem
automática, e marcaria 2% das vagas. O Sprint 11 faz-se com `scikit-learn`, local e no
GitHub Actions.

**Databricks e Spark neste repositório.** São o mais pedido depois do Azure genérico,
13%, e não cabem: o Spark existe para o que não cabe numa máquina, e aqui são 9 mil
linhas e 180 MB. Escrever PySpark sobre isso ensina a sintaxe e nada do motor, e numa
entrevista técnica sobre particionamento ou shuffles isso nota-se.

Ficam como miniprojeto separado, com um conjunto de dados público grande de verdade,
por exemplo as viagens de táxi de Nova Iorque em Parquet, o GitHub Archive ou o dump do
Stack Overflow. São os últimos da fila: o Spark é quase sempre um "nice to have" ao lado
de SQL e Python, que aparecem em 43% das vagas cada.

**Um projeto Azure à parte, em vez de dentro deste.** Sairia com forma de tutorial, que
é o que toda a gente faz para ter Azure no CV. O valor deste projeto é ser real, e uma
segunda frente aberta antes de a primeira estar publicada dá duas coisas a meio.

## Alvos de scraping — diagnóstico já feito

Antes de qualquer coisa, conferir o `robots.txt`.

Há duas ordens em jogo, e confundi-las leva a escolher mal.

**Ordem de preferência**, da fonte mais sólida para a mais frágil:

1. **API**. Dados estruturados que o site serve a programas. Não partem quando o
   desenho da página muda.
2. **`ld+json`**. Bloco `<script type="application/ld+json">` com os dados em
   schema.org, posto na página para os motores de busca lerem. Também estruturado, e
   muda muito menos que o HTML à volta dele.
3. **Tags HTML**. Frágil. Qualquer mudança de layout parte o scraper.
4. **Playwright**. Funciona em tudo, mas abre um navegador de verdade: segundos por
   página e ~190 MB de navegador a instalar no workflow. Último recurso.

**Ordem de diagnóstico**, do mais barato de verificar para o mais caro:

1. Pedir a página e ver o que vem. Mostra de uma vez se as vagas estão nas tags e se
   existe `ld+json`.
2. Procurar uma API: DevTools, separador Network, filtro Fetch/XHR, Ctrl+F com o
   título de uma vaga.
3. Se nada disso der, Playwright.

As duas ordens não coincidem. A API é o que mais se quer e o que dá mais trabalho a
encontrar, por isso o passo barato vem primeiro. **Daí a regra: procurar API ou
`ld+json` antes de raspar tags, mesmo quando as tags já funcionam.** Foi assim que o
scraper da Critical Software virou conector do Breezy.

| Site | Diagnóstico | Situação |
|------|-------------|----------|
| LTPlabs | estático, 15 vagas, todas de dados/IA | ✅ `scrapers/ltplabs.py` |
| Deloitte (`jobs.deloitte.pt/search/`) | estático, SuccessFactors, paginação `?startrow=` | ✅ `scrapers/deloitte.py` — 76 vagas |
| Landing.jobs | estático localmente, mas devolve página sem vagas para o IP do GitHub Actions | ❌ removido — funcionava só na máquina local |
| ITJobs | estático, portal; `Crawl-delay: 1` | ✅ `scrapers/itjobs.py` — 320 vagas, 61 empresas |
| PrimeIT | site é vitrine do key.work; API própria com `tenant-descriptor` | ✅ `connectors/primeit.py` |
| KPMG | Workday | investigar — um conector Workday serve dezenas de empresas |
| Microsoft | site em JavaScript, mas com **API REST** por trás (`/api/pcsx/search`) | ✅ `connectors/microsoft.py` — 5 vagas em PT; rate limit agressivo |
| NTT Data | Salesforce Aura, 100% JavaScript; 3 vagas por página, URL não muda | ✅ `scrapers/nttdata.py` — 54 vagas, com tecnologias |
| Critical Software | usa **Breezy HR**; `{empresa}.breezy.hr/json` devolve tudo | ✅ `connectors/breezy.py` |
| Caixa Mágica | vagas só aparecem depois de rolar a página, por JavaScript | ✅ `scrapers/caixamagica.py` — 27 vagas |
| Revolut | 436 vagas, mas protegido por Cloudflare — nem o Playwright passa | ❌ inviável |
| Capgemini, ICT Strypes | não identificado | testar DevTools |
| The Data Scientists | estático e permitido, mas **sem vagas abertas** | quando publicarem |

Notas de robots.txt:
- **ITJobs**: `Content-Signal: ai-train=no` — reserva de direitos sob a diretiva europeia
  de copyright. Coletar e analisar é permitido; treinar modelo com o conteúdo, não.
  Também bloqueia `ClaudeBot`, então o Claude não deve fazer requisições ao site —
  o scraper dela, sim.
- **Deloitte**: bloqueia só áreas de candidatura; `/search/` é permitido.
- **The Data Scientists**: `Crawl-delay: 10`.

## Convenções

- Commits: `feat:`, `fix:`, `docs:`, `chore:`
- Um commit por assunto
- Código e comentários em português, exceto nomes de campos do schema (inglês)
