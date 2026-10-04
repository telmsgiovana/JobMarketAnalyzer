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
| 8 | Limpeza de dados | 🚧 em andamento |
| 9 | Dashboard Streamlit + deploy | pendente |
| 10 | ML (classificador de senioridade, clustering) | pendente |
| 11 | Extração de skills com LLM | pendente |
| 12 | Agente analista (tool use + SQL) | pendente |
| 13 | Extras (série temporal, agente mentor, busca semântica) | pendente |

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

## Alvos de scraping — diagnóstico já feito

Fluxo de decisão usado em cada site: (1) o HTML tem as vagas? → BeautifulSoup.
(2) Existe requisição escondida com JSON? (DevTools → Network → Fetch/XHR → Ctrl+F
com um título de vaga) → `requests` direto. (3) Só aparece com JavaScript → Playwright.
Antes de qualquer coisa, conferir o `robots.txt`.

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
