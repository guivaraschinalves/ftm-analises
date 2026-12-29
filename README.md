# FtM Análises

Análises de macroeconomia, finanças, economia monetária e política econômica,
uma por assunto, com os gráficos desenhados no navegador, sem build:
`index.html` + `app.js` + `styles.css`, e **um arquivo de dados por assunto** em
`dados/`.

**No ar:** <https://guivaraschinalves.github.io/ftm-analises/>. A página abre na
lista de análises, agrupadas e com busca (por nome, grupo, data ou título de
gráfico). Um link com `#` abre direto na análise ou no gráfico.

## Onde está cada análise

A ordem é a da página (lista `FONTES` no `app.js`): por grupo e, dentro dele,
da mais recente para a mais antiga. **Assinantes** marca as que também saem no
ftm.app.br; quem decide isso é a lista `PUBLICAR` do repositório `lps-ftm`, e
análise nova **não** entra lá sozinha.

| Grupo | Análise | Dados (`dados/`) | Script (`scripts/`) | Texto (`textos/`) | Assinantes |
|---|---|---|---|---|---|
| Análise de Cenário | 18/12/26: Relatório de Política Monetária e contas externas | `rpm-contas-externas-dezembro.json` | `rpm_contas_externas_dezembro.py` | `rpm-contas-externas-dezembro.md` | sim |
| Análise de Cenário | 18/12/26: O BCE e o Banco do Japão sobem juros, o Banco da Inglaterra segura | `bce-boe-dezembro.json` | `bce_boe_dezembro.py` | `bce-boe-dezembro.md` | não |
| Análise de Cenário | 10/12/26: O mundo sobe juros | `mundo-sobe-juros.json` | `mundo_sobe_juros.py` | `mundo-sobe-juros.md` | sim |
| Análise de Cenário | 09/12/26: Decisão do FOMC | `cenario-2026-12-09-fomc.json` | `cenario_fomc_dezembro.py` | (sem texto) | não |
| Análise de Cenário | Relatório Wealth/FtM de Dezembro | `relatorio-wealth-2026-12.json` | `wealth_dezembro.py` (+ `wealth_dezembro_brasil.py`) | `relatorio-wealth-2026-12.md` e `comentarios/` | sim |
| Análise de Cenário | Cenário BR e EUA 16/11/26 | `leituras-de-ciclo.json` | `leituras_ciclo.py` (sai junto com `missao_miami.py`) | (o da Missão) | sim |
| Análise de Cenário | Relatório Wealth/FtM de Novembro | `cenario-2026-11-08.json` | `cenario_novembro.py` | `cenario-2026-11-08.md` e `comentarios/` | sim |
| Análise de Cenário | 28/10/26: Decisão do FOMC | `cenario-2026-10-28-fomc.json` | `cenario_fomc.py` | `cenario-2026-10-28-fomc.md` e `comentarios/` | sim |
| O Ciclo Econômico | Os quatro quadrantes de Charles Gave | `gave.json` | `gave.py` (**sozinho**, todo dia) | (sem texto) | sim |
| Eventos | Missão Global Miami | `missao-global-miami.json` | `missao_miami.py` (+ `missao_china.py`, `missao_di.py`, `missao_fiscal.py`, `missao_desequilibrios.py`) | `missao-global-miami.md` | não |
| Análises Variadas | Lucro no exterior e imposto das empresas dos EUA | `impostos-empresas-eua.json` | `impostos_empresas_eua.py`, `cingapura.py`, `fiscal_irlanda_cingapura.py`, `micron.py`, `nvidia_cingapura.py`, `fact_paraisos.py` | (sem texto) | não |
| Análises Variadas | 12 anos de Lula | `lula-12-anos.json` | `lula_12_anos.py` | (sem texto) | não |
| Análises Variadas | China Shock 2.0 | `china-shock-uk.json` | `china_shock_uk.py` | (sem texto) | sim |
| Análises Variadas | Gasto público | `gasto-publico.json` | `gasto_publico.py` | (sem texto) | não |
| Análises Variadas | Migração na Europa | `migracao-europa.json` | `migracao_europa.py` | `migracao-europa.md` | não |
| Análises Variadas | Ministros da Fazenda | `ministros-fazenda.json` | `ministros_fazenda.py` | (sem texto) | sim |
| Análises Variadas | Petróleo, derivados e comércio exterior | `petroleo.json` | `petroleo.py` (+ `petroleo_extra.py`) | `petroleo.md` | não |
| Análises Variadas | Argentina | `argentina.json` | `argentina.py` | (sem texto) | sim |
| Análises Variadas | Promessas de gasto e o resultado primário de 2027 | `orcamento-2027.json` | `orcamento_2027.py` | `orcamento-2027.md` | não |
| Análises Variadas | Midterms de 2026 nos EUA | `midterms-2026.json` | `midterms.py` (+ `midterms_*.py`) | (sem texto) | sim |
| Análises Variadas | Ueno Bank | `ueno-bank.json` | `ueno_bank.py` | `ueno-bank.md` | sim |
| Análises Variadas | A bolsa nas eleições presidenciais | `eleicoes.json` | `eleicoes.py` | (sem texto) | sim |
| Análises Variadas | A defasagem dos combustíveis | `defasagem-combustiveis.json` | `defasagem_combustiveis.py` | `defasagem-combustiveis.md` | não |

Análise nova: o script grava `dados/<nome>.json` com `"grupo"`, e o arquivo
entra na `FONTES` do `app.js`, no grupo certo e no topo dele.

## Mapa das pastas

| Pasta | O que tem |
|---|---|
| raiz | o site (`index.html`, `app.js`, `styles.css`) e três páginas avulsas de uma análise só, que abrem direto nela: `argentina.html`, `gasto-publico.html` e `ministros-fazenda.html` |
| `dados/` | **só o que o site lê**: um JSON por análise e `ordens/` (a ordem dos gráficos gravada pela própria página) |
| `insumos/` | o que os scripts guardam ou o que chegou à mão: cópia do arquivo de Yale (`.cache-gave/`), agregado do Comex Stat (`.cache-comex/`), mapa dos EUA (`.cache-atlas/`), tabelas da Petrobras em PDF e planilha do Ipeadata |
| `scripts/` | um gerador por análise (tabela acima) e os utilitários: `auditar.py` (conferência do JSON), `xls.py` (leitor de .xls antigo), `texto_assunto.py` e `aplicar_texto.py` (costuram `textos/` no JSON), `exportar_md.py` (análise em Markdown), `html_avulso.py` (análise num HTML só), `infografico_byd.py` (imagem da Missão) e `relatorio/` (slides em PDF) |
| `textos/` | a prosa de cada análise (ver abaixo), `comentarios/` (um comentário por gráfico nas análises de cenário) e `arquivo/` (rascunhos antigos, fora do site) |
| `planilhas/` | planilhas de petróleo e combustíveis, com scripts e README próprios |
| `assets/` | imagens, logos e fundos usados pelas análises |

## Fontes de cada análise

| Assunto | Dados | De onde vêm |
|---|---|---|
| **Lucro no exterior e imposto das empresas dos EUA** | `dados/impostos-empresas-eua.json` | IRS, Statistics of Income, relatórios país a país (Form 8975, tabelas 1A e 1B, `{aa}it01acbc.xlsx` e `{aa}it01bcbc.xlsx`, anos fiscais 2016 a 2023; o cabeçalho diz milhares, mas os valores estão em dólares); SEC, XBRL dos 10-K das Mag7 e das oito empresas da figura 5 do Aspen Economic Strategy Group (companyfacts); OCDE, Corporate Tax Statistics (`DSD_TAX_CIT@DF_CIT`); OMB, Historical Tables 2.1, 2.3 e 10.1 (orçamento FY2027; trocar a URL no próximo orçamento); Tesouro, Monthly Treasury Statement tabela 4 (Fiscal Data) e PIB do FRED (`GDP`); SingStat, Table Builder (`M060171`, `M060231`, `M060241`, `M014871`, `M700051` e `T010001`), na planilha `insumos/cingapura/balanco-de-pagamentos-cingapura.xlsx`; fluxo de investimento direto por país em `insumos/investimento-direto/fluxo-id-eua-e-singapura.xlsx`: BEA, U.S. Direct Investment Abroad (financial transactions, 1982 a 2025), e SingStat `M085761` (2015 a 2025); `scripts/impostos_empresas_eua.py`, rodado à mão, e `scripts/cingapura.py`, que troca só a seção de Cingapura e o gráfico do fluxo dos EUA; contas públicas da Irlanda e de Cingapura em `insumos/fiscal-irlanda-cingapura/irlanda-singapura-fiscal.xlsx` (Conselho Fiscal da Irlanda, Revenue, CSO `NA001` e `GFA13`, Eurostat, SingStat `M130501`, `M130181`, `M130661` e `M014871`, e Ministério das Finanças de Cingapura), com `scripts/fiscal_irlanda_cingapura.py`, que troca só essa seção; impostos da Micron em Cingapura em `insumos/micron/incentivos-fiscais.csv` (10-K) e `insumos/micron/arrecadacao-cingapura-eua.csv` (SingStat `M130501`, câmbio do Fed no FRED `EXSIUS` e Monthly Treasury Statement), com `scripts/micron.py`, que troca só essa seção; paraísos fiscais em `insumos/fact-coalition/reducao-imposto-paraisos.csv` (FACT Coalition, tabela de 17/12/2026, licença CC BY-NC-SA 4.0: uso não comercial, com crédito), com `scripts/fact_paraisos.py`, que troca só essa seção |
| **Midterms de 2026 nos EUA** | `dados/midterms-2026.json` | Digitados de House Press Gallery, Senado e NGA (composição de antes da votação de 03/11/2026); mapa do us-atlas (Census Bureau); "Os resultados" lê a apuração da CNN (`scripts/midterms_resultados.py`); "As midterms de outros presidentes" lê as tabelas de midterms e de vetos da UCSB (`scripts/midterms_historia.py`); "O custo de vida" baixa FRED (sem User-Agent), BLS e o Wage Growth Tracker do Fed de Atlanta (`scripts/midterms_economia.py`); "Os motivos da virada" baixa Michigan (tabelas 2 e 5b), a boca de urna da CNN e a aprovação da UCSB (`scripts/midterms_motivos.py`); `scripts/midterms.py [--atualizar]`, rodado à mão |
| **A bolsa nas eleições presidenciais** | `dados/eleicoes.json` | Baixados da API aberta do Ipeadata (Ibovespa diário desde 1993); `scripts/eleicoes.py`, rodado à mão |
| **Os quatro quadrantes de Charles Gave** | `dados/gave.json` | Shiller (Yale), FRED, Banco Mundial e Ken French; `scripts/gave.py`, **sozinho** todo dia |
| **Análise de Cenário: 09/12/26 - Decisão do FOMC** (seção "Numa visão austríaca") | `dados/cenario-2026-12-09-fomc.json` | FRED (PCE, M1, M2, poupança, conta do Tesouro no Fed, fed funds e ativos do Fed) e BEA (tabela 2.4.4U, para a difusão do PCE); TMS de Rothbard-Salerno montada no script; `scripts/cenario_fomc_dezembro.py`, rodado à mão |
| **Análise de Cenário: 28/10/26 - Decisão do FOMC** | `dados/cenario-2026-10-28-fomc.json` | FRED, BLS, Fed de San Francisco, ISM (investing.com), Tesouro (MTS e TIC), Census e BIS; `scripts/cenario_fomc.py`, rodado à mão |
| **A defasagem dos combustíveis** | `dados/defasagem-combustiveis.json` | Montados a partir das planilhas de [`planilhas/`](planilhas/); `scripts/defasagem_combustiveis.py`, rodado à mão |
| **Migração na Europa** | `dados/migracao-europa.json` | Eurostat (`demo_pjan`, `demo_gind`, `migr_imm8`, `migr_emi2`, `migr_imm5prv`, `migr_emi3nxt`, `migr_pop3ctb`, `migr_imm3ctb`, `nama_10_gdp`), ONU via OWID, Penn World Table, Banco Mundial (`NE.GDI.FTOT.ZS`), Henley & Partners (2025) e HMRC (`NONDOMTABLES.ods`); `scripts/migracao_europa.py`, rodado à mão |
| **Gasto público** (também na página própria `gasto-publico.html`) | `dados/gasto-publico.json` | FMI, World Economic Outlook pela API SDMX (`GGX_NGDP`, `PPPPC`, `PPPGDP`, `LP`, com `GGX` e `NGDP` na conferência); série longa do FMI via Our World in Data (`historical-gov-spending-gdp`); consumo e investimento do governo geral nas contas da OCDE (`DSD_NASEC10@DF_TABLE12`, `P3` e `P51G`) sobre o PIB nominal do Banco Mundial (`NY.GDP.MKTP.CN`, conferido contra `NE.CON.GOVT.ZS`); crédito ao setor não financeiro do BIS (`WS_TC`, governo, famílias e empresas); taxa bruta de reposição da aposentadoria da OCDE (Pensions at a Glance: API `DSD_PAG@DF_PRR` e `DF_DPS` para a edição corrente, edições de 2011 a 2023 em `PRR_EDICOES`, extraídas das tabelas oficiais); `scripts/gasto_publico.py`, rodado à mão |
| **Argentina** (também na página própria `argentina.html`) | `dados/argentina.json` | Ámbito: risco país (`riesgopais`), dólar blue (`dolar/informal`) e oficial (`dolar/oficial`), conferidos contra o ArgentinaDatos; BCRA, API de Estadísticas v4.0 (reservas brutas, var. 1; inflação, var. 27 e 28 como conferência); planilha de Reservas Internacionais e Liquidez em Moeda Estrangeira do BCRA pela API SDMX do FMI (`IMF.STA/IRFCL`, ativos e drenos de curto prazo, reserva líquida); INDEC (`serie_ipc_divisiones.csv`, IPC nacional); base monetária e M2 nas séries mensais do BCRA (variáveis 1606 a 1622), conferidas contra o FMI (`MFS_CBS`), em dólares pelo câmbio do BCRA (var. 5) e, antes de mar/2002, do FMI (`ER`); Brasil para comparar nas variações em 12 meses: BCB/SGS 1788 (base) e 27810 (M2), com identidades e a base conferida contra o FMI (`MFS_MA`); PIB trimestral (`sh_oferta_demanda_*.xls`, original e dessazonalizado) e EMAE (`sh_emae_mensual_base2004.xls`) direto do INDEC; balanço de pagamentos trimestral do INDEC (via FMI, `IMF.STA/BOP`, conferido contra a API de séries do governo argentino, conjunto 160.2) com os sinais e cores do BP do FtM Dados; ativos do BCRA pelo balanço histórico do BCRA (`balbcrhis.xls`, Cuadro I-2, baixado do site do BCRA e lido por `scripts/xls.py`); `scripts/argentina.py`, rodado à mão |
| **Ministros da Fazenda** (também na página própria `ministros-fazenda.html`) | `dados/ministros-fazenda.json` | BCB/SGS: NFSP do setor público consolidado em 12 meses, % do PIB (primário `5793`, nominal `5727`, conferidos pela identidade com os juros `5760`), dívida bruta do governo geral pela metodologia usada até 2007 (`4502` / PIB 12m `4382`, conferida contra a `4537`), IPCA em 12 meses (`13522`, refeito pela variação mensal `433`, e meses acima da meta `13521` e do intervalo do CMN), meta da Selic (`432`) e PTAX de venda (`1`, conferida contra a `3696`); tabela final com a média no mandato de cada indicador, ministros nas colunas (primário e nominal pelo fluxo `4649`/`4583` sobre o PIB mensal `4380`, conferido contra a `4382`); primário e nominal por mês de mandato em R$ bilhões reais (fluxo mensal `4649` e `4583` a preços do último IPCA, somado em 12 meses e conferido contra `5793`/`5727` com o PIB `4382`); gráfico de receita líquida e despesa primária do governo central em % do PIB, acumuladas em 12 meses, depois do nominal (RTN, tabela 1.1, sobre o PIB `4382`); tabela Levy × Trabuco (Levy na véspera da posse contra o último dado), com receita líquida e despesa primária do governo central em 12 meses sobre o PIB `4382` (RTN, tabela 1.1, conferidas pelo primário acima da linha); do FtM Dados (lidos do clone local em `~/projetos/ftm-dados`, ou `FTM_DADOS`, porque o repositório é privado): câmbio pela PPC com base única em jun/1994 e dólar de mercado (`dados/moedas.json`, conferidos contra a PTAX média e contra o IPCA ÷ CPI-U do FRED `CPIAUCNS`, este conferido contra o FMI `IMF.STA/CPI`), juro real ex post da taxa básica (`dados/juros.json`, refeito pela Selic `4390` e IPCA `433`) e fatores condicionantes da dívida bruta no conceito FMI (`dados/fiscal.json`, conferidos contra a variação da nossa dívida, com as cores da paleta oficial); rating das três agências (moeda estrangeira, moeda local e perspectiva de cada anúncio, uma agência por vez como no Poder & Mercado, com marcadores do tipo de série `"pontos"` do motor) lido do `dados/indicadores.json` do [poder-e-mercado](https://github.com/guivaraschinalves/poder-e-mercado); retratos em `assets/ministros/` (Wikimedia Commons: Agência Brasil, Palácio do Planalto, FMI, Ministério da Fazenda, Ministério da Indústria e Governo de SP). Cada gráfico tem a faixa e o retrato de cada ministro (`"ministros"` no JSON) e os presidentes abaixo do eixo X (`"presidentes"`); ; seção do Levy do anúncio (27/11/2014) à saída: câmbio, Ibovespa do SGS `7` (conferido contra o Yahoo; em dois dias isolados vale o SGS), meta da Selic e dívida bruta mensal, com a posse marcada e a variação total no último ponto (`"variacoes"` na série); o motor também tem a opção `"revelar"` (gráfico que se completa um passo por vez), hoje sem uso; `scripts/ministros_fazenda.py`, rodado à mão |

O assunto **Petróleo, derivados e comércio exterior** junta, ainda sem texto,
os gráficos de petróleo, derivados, contas externas e pauta do comércio exterior: `dados/petroleo.json`, montado por
`scripts/petroleo.py` (rodado à mão) a partir dos arquivos anuais do **Comex
Stat**, da produção de petróleo e das refinarias da **ANP**, do refino mundial
da **JODI**, das contas nacionais do **IBGE** (SIDRA), do IC-Br em dólar do
**SGS**, do Brent do **FRED** e das planilhas de oferta de
[`planilhas/`](planilhas/). As contas e as armadilhas de cada fonte estão no
cabeçalho de `scripts/petroleo.py` e de `scripts/petroleo_extra.py`. O agregado
mensal do Comex fica em `insumos/.cache-comex/` (versionado, 2 MB): sem ele a
primeira rodada baixa 5 GB e leva uma hora.

Fora do site, em **[`planilhas/`](planilhas/)**, ficam sete planilhas de
petróleo, derivados e Petrobras: oferta de diesel e de gasolina, defasagem
contra o PPI, composição do preço na bomba e o modelo contábil do represamento
no IPCA. Elas não alimentam gráfico nenhum daqui, são material de análise, e
têm o próprio [README](planilhas/README.md).

O motor de desenho é o mesmo do [ftm-dados](https://github.com/guivaraschinalves/ftm-dados):

- **Página inicial e índice**: a página abre na lista das análises, por grupo,
  com uma busca que acha também os gráficos de dentro delas. O botão
  **Índice**, no topo, lista as análises e as seções da que está aberta.
- **Tela cheia** — da página inteira (botão na lateral) e de um gráfico só
  (botão **Tela cheia** no cartão). Ali os controles viram um menu de
  hambúrguer e somem sozinhos depois de uns segundos parados.
- **Anotar à mão** — no gráfico ampliado, ligue **Desenhar** e arraste para
  rabiscar por cima; o **Baixar PNG** do visor sai com as anotações dentro.
- **Modo escuro/claro**, **baixar** (PNG, JPG, PDF, SVG e CSV, em tamanho de
  apresentação 16:9 ou de Instagram) e **período** (Tudo / 20 / 10 / 5 / 2 / 1
  ano) como no ftm-dados.

## Como mudar o texto de uma análise

A prosa não mora no código. Ela fica em **[`textos/`](textos/)**, um arquivo
por assunto, e dá para editar pelo editor do próprio GitHub, no navegador ou
no celular. Ao salvar, a Action **Publica o texto** costura o texto novo no
JSON de `dados/` e o site sai atualizado sozinho.

O formato é pobre de propósito, e são cinco regras:

| | |
|---|---|
| `# Título` | o nome do assunto, uma vez no topo |
| `## Título` | abre uma seção; `##` sozinho é uma seção **sem** título, que não aparece no índice |
| `chave: nome` | liga a seção aos gráficos que o script monta para ela |
| `fonte: id \| rótulo \| url` | uma linha por fonte |
| `[trecho](fonte:id)` | sublinha o trecho e puxa a fonte para a margem, na altura dele, com uma linha de chamada |
| `figura: id \| arquivo \| legenda \| crédito \| url` | declara uma imagem; `[figura:id]` num parágrafo sozinho é onde ela entra |

No corpo: linha em branco separa parágrafo e `**assim**` fica em negrito. Nada
mais. Não é Markdown de verdade, e é melhor assim, porque o que o site aceita
é exatamente isto.

**O que a Action NÃO faz:** ela não recalcula número nenhum. Não abre
planilha, não baixa PDF da Petrobras, não consulta o SIDRA. Roda em segundos e
nunca quebra porque uma fonte saiu do ar. Quando os números mudarem, rode o
gerador completo à mão:

```bash
python scripts/defasagem_combustiveis.py
```

## Para acrescentar um assunto

1. `scripts/<assunto>.py` gera `dados/<assunto>.json` (só biblioteca padrão,
   como os outros repos);
2. acrescente o arquivo à lista `FONTES` no começo de `app.js` — **a ordem ali é
   a ordem da página**;
3. um passo novo em `.github/workflows/atualizar.yml`, se o dado se atualiza
   sozinho;
4. uma linha na tabela deste README.

O formato do JSON:

```jsonc
{
  "assunto": "Taxa de 10 anos dos EUA",   // o nome retrátil do menu
  "fonte": "FRED (…) e FtM",              // vai no rodapé e no canto do gráfico
  "referencia": "2026-09-25",             // AAAA-MM-DD ou AAAA-MM: até quando vai o dado
  "atualizado": "2026-09-29",
  "apresentacao": "…",                    // parágrafo de abertura do assunto (opcional)
  "secoes": [{
    "titulo": "História",
    "graficos": [{
      "id": "eua-10a",                    // âncora do link no menu
      "titulo": "…", "subtitulo": "…",
      "unidade": "%",                      // "%", "bi" (R$ bilhões) ou "anos"
      "diario": true,                      // eixo X em dias; sem isso, mensal
      "intradiario": true,                 // eixo X em blocos de 15 min (chave "AAAA-MM-DDTHH:MM")
      "eventos": [{ "em": "2026-09-16T14:00", "rot": "Fed sobe o juro",
                    "quando": "16 de setembro, 14h", "texto": "…" }],
      "series": [{ "nome": "10 anos", "cor": "#FFFFFF",
                   "dados": [["1962-01-02", 4.06]],
                   "rotulo": true,          // valor do último ponto na ponta da linha
                   "legenda": false }],     // linha única não precisa de legenda
      "nota": "…"                          // linha de texto embaixo do cartão
    }]
  }]
}
```

Outras opções que o `app.js` entende, todas herdadas do ftm-dados: `variantes`
(recortes do mesmo cartão, um por vez — o recorte escolhido entra no subtítulo,
então a imagem baixada diz qual é), `categorias` (eixo X de rótulos, não de
tempo), `tipo: "barra"` (empilhada), `eixo: {min, max}`, `buracoMax`, `passoX`,
`periodoPadrao` e `barra`.

`index.html` chama `app.js?v=N` e `styles.css?v=N`: **suba o N** a cada mudança
de código, senão quem já visitou o site continua vendo a versão em cache.

## Testar localmente

```bash
python3 -m http.server 8000   # http://localhost:8000
```

## Estrutura

```
index.html  styles.css  app.js
assets/     fundo.jpg (fundo dos slides do FtM), logo-ftm.svg, favicon.svg
dados/      um JSON por assunto (gerado pelos scripts)
scripts/    um gerador por assunto; gave.py roda sozinho na Action
.github/workflows/atualizar.yml
```

### Cartão de tabela, e as duas marcações da nota

Nem todo achado é uma linha ou uma barra. `tipo: "tabela"` no gráfico troca o
SVG por uma tabela HTML dentro do mesmo `.frame`: `colunas` é a lista de
cabeçalhos (`{rot, num}` — `num` alinha à direita e usa algarismos de largura
fixa, para as casas decimais caírem umas sobre as outras) e `linhas` é uma lista
de listas, com cada célula em texto ou `{t, cor, forte}`. Tabela não tem tela
cheia nem PNG — não há desenho para ampliar nem para rasterizar —, mas o **CSV
sai igual** ao de qualquer cartão.

A **nota** passou a aceitar duas marcações, e só duas: linha em branco separa
parágrafo e `**assim**` fica em negrito. É o bastante para definir um termo
técnico no meio da explicação sem o texto virar um bloco só, e de propósito não
é Markdown — não quero abrir a porta a HTML vindo do arquivo de dados.

### Índice lateral

A partir de 1300px de largura, uma coluna fixa à esquerda lista as seções do
assunto aberto, como o painel de navegação do Word; os gráficos aparecem só
embaixo da seção em que o leitor está, e o item da vez acende com a rolagem.
Com ele, o texto fica centrado com 280px livres de cada lado e as notas de
fonte passam para a margem direita (ou voltam para o fim da seção, no assunto
que tem comentários). Abaixo de 1300px some e fica o "Índice" da barra.

### Mapa por estado, hemiciclo e distritos

Três desenhos sem eixo, nascidos com as midterms, todos com a moldura de
sempre e a dica de cada peça no `<title>`:

- `tipo: "estados"`: mapa dos EUA pintado por estado. As formas vão **uma vez
  só**, em `formas` no topo do arquivo de dados (`{UF: {d, c}}`, na tela de
  975 x 610 do us-atlas, `c` é onde vai o rótulo); o cartão lista `estados`
  com `uf`, `cor` (ou `int`, de 0 a 1, na `cor` do cartão), `rot` e `dica`.
  Estado sem cor fica no cinza de "fora". Os de `foraDoMapa` têm o rótulo numa
  coluna à direita.
- `tipo: "hemiciclo"`: uma bolinha por cadeira; `grupos` = `[{nome, n, cor,
  apagado}]`, da esquerda para a direita; `cor: "vazio"` é vaga (só contorno);
  `maioria` e `centro` (dois textos) são opcionais.
- `tipo: "dispersao"`: `pontos` = `[{x, y, ate, rot, cor, destaque, nota, dica}]`,
  `eixoX`/`eixoY` com `rot` e `unidade`, e `reta` (`{a, b, de, ate}`) para a
  tendência. Os rótulos procuram um lado livre; quem não couber fica só na dica.
- Barras com `agrupadas: true` ficam lado a lado na categoria em vez de
  empilhadas; `valores: true` escreve o número na ponta de cada uma.
- `tipo: "distritos"`: a mesma grade de `eleitores` (uma letra por eleitor,
  `partidos` diz nome e cor de cada letra) partida em `paineis`, cada um com
  o número do distrito de cada eleitor. O fundo do distrito tem a cor de quem
  vence nele.

## Análise de Cenário

**Comentários (só na análise de cenário)**: escritos em
`textos/comentarios/cenario-2026-10-28-fomc.md`, um bloco por gráfico:

```
## Votos dissidentes no FOMC
Texto do comentário, com **negrito** se precisar.

Outro parágrafo.
```

**Pelo próprio site:** cada gráfico da análise de cenário tem, à direita, a
aba "Comentar" / "Comentário". Abre, escreve, "Salvar": o site grava neste
mesmo arquivo pela API do GitHub. Na primeira gravação ele pede uma chave do
GitHub (token *fine-grained* com **Contents: Read and write** só no
ftm-analises), que fica no `localStorage` do navegador
(`ftm_analises_github`). Até a Action publicar, o navegador de quem escreveu
mostra a versão nova (`ftm_analises_comentarios_pendentes`, 15 min).

O `##` é o título do gráfico como aparece no site (ou o id dele). Editou e deu
push (dá pelo próprio GitHub, até do celular), a Action "Publica o texto"
costura no JSON e o comentário aparece à direita do gráfico, num painel que
abre e fecha. Título que não casa com nenhum gráfico faz a Action falhar e
listar os títulos certos. Apagar o bloco apaga o comentário.

**Votos dissidentes do FOMC**: planilha de Thornton e Wheelock que o St. Louis
Fed mantém (`fomc_dissents_data.xlsx`, desde 1936; baixa só **sem**
User-Agent de navegador, como o FRED). Reunião que a planilha ainda não tem
entra à mão em `DISSIDENTES_MANUAL` no `cenario_fomc.py`, lida do comunicado;
a planilha ganha quando trouxer a data.

Um retrato da economia numa data, um arquivo por cenário. O campo `"grupo":
"Análise de Cenário"` no JSON junta esses assuntos sob um cabeçalho no índice
e põe o nome do grupo acima do título do artigo. O próximo cenário é outro
arquivo com o mesmo `grupo`, acrescentado ao fim de `FONTES`.

O primeiro, **28/10/26 - Decisão do FOMC**, sai de `scripts/cenario_fomc.py` e
tem nove seções: inflação, mercado de trabalho, atividade, moeda, contas do
governo, crédito, data centers, fluxo de capital e juros. As fontes e as
armadilhas de cada uma estão no cabeçalho do script. As principais:

- **FRED sem User-Agent, uma série por pedido.** Num lote, um id que não existe
  derruba o lote inteiro com 404.
- **CPI em 12 meses pelo índice sem ajuste sazonal**, que é o oficial. Com
  ajuste, set/26 dá 4,0% em vez de 3,7%.
- **ISM** não está mais no FRED: vem do gráfico de eventos do investing.com,
  com a data da divulgação (o mês de referência é o anterior).
- **TIC**: dois arquivos emendados, o antigo (`s1_globl`, de 1977 a jan/2023)
  e o novo (SLT, de fev/2023 em diante). Bate com o investimento em carteira do
  balanço de pagamentos (correlação de 0,90 nos totais anuais), menos em 2020,
  quando a compra foi de T-bills, que são de curto prazo.
- **Breakeven do payroll** segue o método do St. Louis Fed: crescimento da
  população de 16+ × participação × (1 − desemprego) × razão entre o emprego do
  payroll e o da pesquisa domiciliar. A população é a realizada, sem os meses
  de janeiro, que trazem o ajuste anual do Census. A faixa cinza é a
  estimativa do próprio St. Louis Fed para 2026 (15 a 87 mil).
- **CPI e PCE por componente** vêm dos Excels do Fed de San Francisco; o link
  muda a cada atualização e o script o acha na página.

Duas opções novas no `app.js` vieram com ele: `sombras` (faixas de fundo,
`[{de, ate}]`, usadas para as recessões do NBER) e as unidades `mil`, `h` e `pb` (pontos-base).
Depois veio `eixoDireita` (uma chave de unidade): o eixo da direita repete a
mesma escala com outra unidade, um para um. É o gráfico dos ativos do Fed, com US$
trilhões à esquerda e % à direita. A série que usa a unidade da direita leva
`unidade` própria, que vale para o rótulo do último ponto e para a caixa do mouse.

## Os quatro quadrantes de Charles Gave

`python3 scripts/gave.py` grava `dados/gave.json` (roda na Action diária). É o
método do livro *The General Theory of Portfolio Construction* (Charles Gave,
Gavekal, 2024), capítulos 3, 4 e 6: cada razão contra a própria média móvel de
7 anos (84 meses), +1 acima e -1 abaixo.

| Razão | Eixo |
|---|---|
| S&P 500 / WTI | eficiência energética (direita ou esquerda) |
| retorno total do título de 10 anos / ouro | moeda boa ou ruim (baixo ou cima) |
| S&P 500 / ouro | mercado de alta ou de baixa |
| ouro / WTI | antecede recessões (cap. 6) |

Fontes: S&P 500 e juro longo do Shiller (Yale, até ago/2023; o arquivo parou
ali) emendados com SP500 e GS10 do FRED (a diferença nos meses comuns é zero);
WTISPLC do FRED; ouro do `datasets/gold-prices` (Pink Sheet do Banco Mundial
desde 1960, média anual antes). O retorno total do título é calculado do juro
(título ao par, vendido um mês depois ao juro novo). O mês corrente fica de
fora. A cópia do arquivo de Yale fica em `dados/.cache-gave/` para quando o
site não responder.

A seção "A carteira de Gave" simula, desde jan/1970 e com rebalanceamento
mensal, a permanente de Browne (25% em ações, título, ouro e caixa), a de três
ativos (título ou ouro pela regra), a com energia e a Browne dinâmica. Caixa é
o TB3MS; ações de energia, a carteira "Enrgy" das 12 indústrias do Ken French
(o XLE só começa em 1998); dividendos do Shiller até jun/2023 e, depois, o
último rendimento. Os retornos reais batem com o livro (4,1 / 5,6 / 5,1 / 6,4%
contra 4,1 / 5,5 / ~5 / 6,1%); volatilidade e queda saem menores porque os
preços são médias mensais. Out/2025 não tem CPI e é interpolado.

## A bolsa nas eleições presidenciais

`python3 scripts/eleicoes.py` baixa da API OData aberta do Ipeadata (sem chave)
e grava `dados/eleicoes.json`. Não entra na Action: a amostra só muda de quatro
em quatro anos.

| Série | O que é |
|---|---|
| `GM366_IBVSP366` | Ibovespa, fechamento diário, desde 27/04/1993 |
| `GM366_IBVSPV366` | Ibovespa, volatilidade — **só conferência**, ver abaixo |

São 9 eleições e **15 turnos já realizados**, contra 8.315 pregões de base.
1994 e 1998 foram decididas no 1º turno (não têm segundo); o 2º turno de 2026
está marcado para 25/10 e ainda não aconteceu.

**Janela que não fechou vira `None`, e o gráfico não desenha o ponto.** O 1º
turno de 2026 tem dois pregões de vida: a reação dele existe, a volatilidade dos
21 pregões seguintes não, e o retorno de 60 pregões muito menos. Ele aparece no
gráfico da reação e some dos outros três — cada um filtra por conta própria, e
as notas dizem por quê. Inventar a conta com os dias que há seria comparar um
mês com dois dias.

### Quatro decisões de método que mudam o resultado

- **A volatilidade do Ipea não entra nas contas.** Ela é desvio-padrão móvel de
  ~21 pregões — o script confere isso a cada rodada (correlação 1,000 com o
  nosso cálculo) e aborta se deixar de ser. Como olha um mês para trás, no dia
  seguinte à eleição ela ainda é quase toda feita de dias anteriores a ela. A
  volatilidade usada aqui é recalculada dos fechamentos, com janelas
  explícitas.
- **A janela do 2º turno se sobrepõe ao 1º.** Os turnos distam 13 a 18 pregões,
  então "os 21 pregões antes do 2º turno" incluem o 1º turno e sua agitação.
  Comparar esse "antes" contaminado com um "depois" limpo faz a volatilidade
  parecer cair por construção: na janela suja ela cai em **5 de 6** segundas
  voltas, na limpa em **3 de 6**. O gráfico mostra os dois recortes.
- **Tudo é normalizado pelo desvio-padrão do próprio ano.** Um movimento de 3%
  em 1994, quando a bolsa andava 3,9% por dia, não é o mesmo que 3% em 2010,
  quando andava 1,3%. Sem essa correção os anos 1990 dominam qualquer média.
- **Nada de teste t.** Com 6 a 8 casos por grupo, os testes são de sinal
  (binomial) e de permutação, que não supõem formato de distribuição. As
  comparações de retorno são contra a distribuição de **todas** as janelas do
  mesmo tamanho desde 1993, por percentil.

### O que a análise achou — e o que não achou

Não existe: direção previsível (8/15 altas, p=1,00), volatilidade elevada antes
da eleição (8/14 acima do normal do ano, p=0,79), rali entre os turnos (+1,45%
contra base de +2,18%) nem retorno anormal em qualquer janela de −60 a +60
pregões (percentis 46 a 58).

Existe: o dia seguinte é um dia grande (mediana de 1,42 desvios-padrão do ano;
só 13% dos pregões do ano se mexem mais), e **o 1º turno de 2026 é o maior
movimento da série** — +7,70%, ou +6,06 desvios-padrão, quase o dobro do recorde
anterior (+3,28 dp em 2018) e, o principal, **a agitação sobe
quando o 1º turno não resolve a disputa** — razão de 1,27 contra 0,92 nas
votações que definiram o presidente, permutação p=0,029. A incerteza se resolve
quando o presidente é definido, não quando há eleição.

### O ano eleitoral partido em dois

Dois cartões respondem "quanto rendeu até a eleição e quanto depois dela": o
ano é cortado na **véspera do 1º turno**, e os anos sem eleição levam o mesmo
corte de calendário (a véspera do 1º domingo de outubro) para servir de régua.

Nas duas metades os números são quase iguais — **+5,4%** contra **+7,1%** até a
votação, **+5,8%** contra **+5,0%** depois. A coluna do ano todo parece dizer
outra coisa (**+1,0%** nos anos de eleição contra **+19,9%** nos demais), mas a
diferença **não resiste ao teste**: por permutação ela aparece em 43% das vezes
só por acaso. São sete anos completos, dois deles de crise (1998 e 2002).

**1994 fica fora destes dois cartões.** Do fim de 1993 à véspera da eleição o
índice subiu **1.360%** — isso é a inflação do ano em que o Real estreou, não o
mercado; em termos reais ele caiu. Um número desses não divide eixo com +6%, e
qualquer média que o inclua vira um número sobre 1994. Nos outros cartões ele
continua, porque lá a medida é de um dia e a inflação de um fim de semana é
irrelevante.

### Por que não há gráfico do preço em torno da eleição

Porque não há o que mostrar. O retorno acumulado em qualquer janela ao redor da
votação cai entre os percentis 46 e 58 de todas as janelas do mesmo tamanho —
indistinguível de um trecho qualquer da série. Desenhar o caminho médio do
índice produziria uma linha serrilhada que o leitor leria como padrão, e os
testes negam que haja um. O gráfico de caminho é o da **volatilidade**, que é
onde a diferença aparece e que é lisa por construção.
