#!/usr/bin/env python3
"""
Monta dados/relatorio-wealth-2026-12.json, o Relatório Wealth/FtM de Dezembro
na ordem pedida por ele em 04/12/2026: mercado de ações, mercado de crédito
(com IA), Fed e condições financeiras, atividade, emprego, inflação, ouro e
petróleo; no fim, a parte Brasil (wealth_dezembro_brasil.py, pedida em 05/12).

Uso:
    python3 scripts/wealth_dezembro.py

Só biblioteca padrão. Rodado à mão. A maior parte dos gráficos reaproveita as
funções do Relatório de Novembro (cenario_novembro), da análise do FOMC
(cenario_fomc) e da Missão Global Miami (missao_miami), rodadas de novo com o
dado de hoje. O texto e os comentários ficam em textos/relatorio-wealth-2026-12.md
e textos/comentarios/relatorio-wealth-2026-12.md (aplicar_texto, no fim).

DE ONDE VEM O QUE É NOVO AQUI

  - Ata do FOMC de 27-28/10/2026 (federalreserve.gov): os trechos são
    conferidos palavra por palavra contra a página do Fed; se algum sumir, o
    script para.
  - FedWatch: a tabela das próximas reuniões é a do CME, copiada à mão (o CME
    bloqueia acesso automático). O histórico da reunião de dezembro é
    calculado aqui pelo método do CME, com os futuros de fed funds de novembro
    (ZQX26, sem reunião no mês: dá a taxa de partida) e de dezembro (ZQZ26), do
    Yahoo Finance. Conferência: o último dia e os de 1 semana e 1 mês antes
    contra os números que o próprio CME mostra (até 3 p.p.).
  - Curva do Tesouro: arquivo diário do Tesouro dos EUA (cenario_fomc).
  - CAPE: planilha do Robert Shiller (shillerdata.com), pelo projeto local
    pe-eua (dados/sp500_pl.csv). O multpl.com, que ele usa, publica a mesma
    série, mas recusa conexão daqui.
  - Expectativa de lucro: FactSet Earnings Insight semanal, pelo projeto local
    pe-eua (dados/factset_semanal.json, montado por factset_semanal.py).
  - Emissão de ações: Federal Reserve (Equity Issuance and Retirement, emissão
    bruta trimestral de empresas americanas) sobre o M2 (FRED M2SL, média do
    trimestre). É a série por trás do gráfico do WSJ (Capital Economics).
  - Nvidia: fechamento diário da API da Nasdaq, conferido contra o Yahoo.
  - Volatilidade realizada: S&P 500 e Nasdaq Composite do Yahoo desde 1990
    (fechamento), conferidos contra o FRED; percentil sobre os dias fora de
    recessão (USREC, NBER).
  - Ouro: futuro do Comex (GC=F, Yahoo), conferido contra a média mensal do
    Banco Mundial (a do gave.py). DXY: ICE (DX-Y.NYB, Yahoo).
  - Brent: FRED (DCOILBRENTEU). Ormuz: FMI PortWatch (travessias diárias).
"""
import csv
import datetime
import io
import json
import math
import os
import re
import statistics
import time
import sys
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import cenario_fomc as cf                                     # noqa: E402
import cenario_novembro as cn                                 # noqa: E402
import missao_miami as mm                                     # noqa: E402
import wealth_dezembro_brasil as wb                           # noqa: E402

NOME = "relatorio-wealth-2026-12"
SAIDA = os.path.join(RAIZ, "dados", NOME + ".json")
ASSUNTO = "Relatório Wealth/FtM de Dezembro"
GRUPO = "Análise de Cenário"
PROJETOS = os.path.dirname(RAIZ)
HOJE = datetime.date.today().isoformat()

BRANCO, AZUL, VERMELHO, VERDE = "#FFFFFF", "#4F81BD", "#C0504D", "#9BBB59"
AZUL_ESCURO, AZUL_CLARO, VINHO, CINZA = "#1F497D", "#8EB4E3", "#632523", "#8a8a86"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
serie, br, fred, desde = cf.serie, cf.br, cf.fred, cf.desde


def rot_dia(d):
    return "%s/%s/%s" % (d[8:10], d[5:7], d[:4])


def ultimo_ate(s, d):
    ks = [k for k in s if k <= d]
    return s[max(ks)] if ks else None


# ================================================================ dados de mercado

_YAHOO = {}


def yahoo(ticker, ini="2025-01-01"):
    """{dia: fechamento}. O dia de hoje fica de fora: até o fechamento ele é intradia.
    Baixa desde 1990 uma vez por ticker (o Yahoo devolve 429 se pedir muito) e corta aqui."""
    if ticker not in _YAHOO:
        p1 = int(datetime.datetime(1990, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
        url = ("https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=%d&period2=%d&interval=1d"
               % (urllib.request.quote(ticker), p1, int(datetime.datetime.now().timestamp()) + 86400))
        ultimo = None
        for espera in (0, 20, 60, 120):
            time.sleep(espera)
            try:
                _YAHOO[ticker] = json.loads(cf.baixar(url, headers={"User-Agent": "Mozilla/5.0"}, tentativas=1))
                break
            except RuntimeError as e:
                ultimo = e
        else:
            raise ultimo
    r = _YAHOO[ticker]["chart"]["result"][0]
    out = {}
    for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        if c is None:
            continue
        d = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).date().isoformat()
        if ini <= d < HOJE:
            out[d] = c
    if len(out) < 20:
        raise RuntimeError("Yahoo %s: só %d pontos" % (ticker, len(out)))
    return out


def nasdaq_fechamentos(simbolo, ini):
    url = ("https://api.nasdaq.com/api/quote/%s/historical?assetclass=stocks&fromdate=%s&todate=%s&limit=9999"
           % (simbolo, ini, HOJE))
    linhas = json.loads(cf.baixar(url, headers=UA))["data"]["tradesTable"]["rows"]
    out = {}
    for l in linhas:
        m, d, a = l["date"].split("/")
        k = "%s-%s-%s" % (a, m, d)
        if k < HOJE:
            out[k] = float(l["close"].replace("$", "").replace(",", ""))
    return out


def conferir(nome, a, b, tol_pct):
    """Dois fornecedores da mesma série: aborta se algum dia em comum diferir mais que tol_pct %."""
    comuns = sorted(set(a) & set(b))
    if len(comuns) < 10:
        raise RuntimeError("%s: só %d dias em comum entre as fontes" % (nome, len(comuns)))
    pior = max(comuns, key=lambda k: abs(a[k] / b[k] - 1))
    dif = 100 * abs(a[pior] / b[pior] - 1)
    if dif > tol_pct:
        raise RuntimeError("%s: as fontes diferem %.2f%% em %s (%.2f × %.2f)" % (nome, dif, pior, a[pior], b[pior]))
    print("  %s: %d dias conferidos, maior diferença %.2f%% (%s)" % (nome, len(comuns), dif, pior))


# ================================================================ 0. calendário

# Datas e números conferidos nas fontes de cada evento (pedido dele em 04/12/2026: desde
# 09/11, a gravação da última apresentação da carteira). Os números dos indicadores são os
# mesmos dos gráficos desta página. "agendado" = ainda não aconteceu. Trocar a cada revisão.
CALENDARIO = [
    ("2026-11-09", "Nvidia", "Reportagens sobre o caso de Jensen Huang com uma executiva investigada por "
                             "suspeita de espionagem chinesa; ele admite o relacionamento (8 e 9/11)"),
    ("2026-11-10", "Indicador", "CPI de outubro: núcleo +0,3% no mês"),
    ("2026-11-10", "Fed", "Waller, em Londres: alta de 0,25 em dezembro, e de 0,50 se o núcleo do CPI viesse "
                          "em 0,3% ou mais"),
    ("2026-11-12", "Nvidia", "Huang renuncia; a diretora financeira, Colette Kress, assume interinamente"),
    ("2026-11-17", "Indicador", "Varejo de outubro: +0,2% no mês"),
    ("2026-11-17", "Balanço", "Home Depot; Nvidia (receita de US$ 115,8 bi no 3º tri fiscal, +103% em um ano)"),
    ("2026-11-18", "Fed", "Ata da reunião de outubro: quase todos veem novas altas como apropriadas"),
    ("2026-11-18", "Balanço", "Target; Anthropic fixa o preço do IPO em US$ 83, acima da faixa de US$ 70 a 78"),
    ("2026-11-19", "Balanço", "Walmart; estreia da Anthropic na Nasdaq: fecha a US$ 97,17 (+17%)"),
    ("2026-11-20", "Mercado", "Reportagem sobre a SEC e a contabilidade da Nvidia: a ação cai 14%, o S&P 500 "
                              "3,7% e o VIX vai a 35,9"),
    ("2026-11-23", "Nvidia", "O conselho reconduz Huang à presidência; a investigação continua"),
    ("2026-11-25", "Indicador", "PIB do 3º tri, 2ª estimativa: 4,3% anualizado (era 3,4%); PCE de outubro: "
                                "3,84% em 12 meses"),
    ("2026-11-27", "Cripto", "Chamath Palihapitiya publica ensaio sobre a IA quebrar a criptografia do "
                             "bitcoin; Michael Saylor e Adam Back rebatem"),
    ("2026-12-01", "Indicador", "PMI da manufatura do ISM: 55,4; JOLTS de outubro: 7,74 milhões de vagas"),
    ("2026-12-01", "Balanço", "Marvell"),
    ("2026-12-02", "Balanço", "Salesforce"),
    ("2026-12-03", "Indicador", "PMI de serviços do ISM: 55,8; pedidos de seguro-desemprego: 181 mil"),
    ("2026-12-01", "Nvidia", "Huang depõe a portas fechadas a comissões da Câmara sobre o caso"),
    ("2026-12-03", "Cripto", "Amazon, Anthropic, Apple, Cloudflare, Google, Microsoft, OpenAI e Oracle pedem a migração "
                             "rápida para a criptografia pós-quântica; o bitcoin cai de US$ 58,9 mil (02/12) para "
                             "US$ 45,2 mil (04/12)"),
    ("2026-12-04", "Indicador", "Payroll de novembro: −6 mil vagas; desemprego em 4,0%"),
    ("2026-12-04", "Crédito", "BIS: o boom de investimento em IA passa a ser financiado com dívida em moeda estrangeira"),
    ("2026-12-09", "Fed", "Decisão do FOMC (agendado)"),
    ("2026-12-10", "Indicador", "CPI de novembro (agendado)"),
    ("2026-12-16", "Indicador", "Varejo de novembro (agendado)"),
    ("2026-12-23", "Indicador", "PIB do 3º tri, 3ª estimativa (agendado)"),
]
DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
CORES_TIPO = {"Crédito": AZUL_CLARO, "Fed": AZUL_CLARO, "Indicador": None, "Balanço": VERDE, "Nvidia": VERMELHO, "Mercado": VERMELHO,
              "Cripto": AZUL_CLARO}


def tabela_calendario():
    linhas = []
    for d, tipo, ev in sorted(CALENDARIO, key=lambda x: x[0]):
        futuro = d > HOJE
        cel_tipo = dict(t=tipo, forte=True)
        if CORES_TIPO.get(tipo):
            cel_tipo["cor"] = CORES_TIPO[tipo]
        linhas.append([dict(t="%s/%s" % (d[8:], d[5:7]), forte=True),
                       dict(t=DIAS[datetime.date.fromisoformat(d).weekday()]), cel_tipo,
                       dict(t=ev, **({"cor": CINZA} if futuro else {}))])
    return dict(id="calendario-eua", tipo="tabela", titulo="Calendário dos EUA desde 09/11/2026",
                subtitulo="Indicadores, Fed, balanços e eventos de mercado; em cinza, o que ainda vai acontecer",
                fonte="BLS, BEA, Census, ISM, Federal Reserve, empresas e imprensa (Reuters, TechCrunch, CNBC)",
                colunas=[dict(rot="Data"), dict(rot="Dia"), dict(rot="Tipo"), dict(rot="Evento")],
                linhas=linhas)


# ================================================================ PCE acima da meta e VIX × spreads
# (pedido dele em 04/12/2026)

def mes_n(a, b):
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7]) + 1


def grafico_pce_acima_meta():
    """PCE e núcleo em 12 meses desde 1960, com faixas nos meses de PCE acima de 2%."""
    cheio, nucleo = (cf.desde(cf.var(fred(sid)), "1960-01") for sid in ("PCEPI", "PCEPILFE"))
    ks = sorted(cheio)
    faixas, ini, ant = [], None, None
    for k in ks:
        if cheio[k] > 2 and ini is None:
            ini = k
        if cheio[k] <= 2 and ini is not None:
            faixas.append((ini, ant))
            ini = None
        ant = k
    if ini is not None:
        faixas.append((ini, ks[-1]))
    atual = faixas[-1]
    if atual[1] != ks[-1]:
        raise RuntimeError("PCE: o último mês não está acima de 2%; revisar o subtítulo")
    n = mes_n(*atual)
    maiores = sorted(faixas, key=lambda f: -mes_n(*f))
    print("  PCE acima de 2%%: %d meses seguidos (%s a %s); maiores: %s"
          % (n, atual[0], atual[1], ", ".join("%s a %s (%d)" % (a, b, mes_n(a, b)) for a, b in maiores[:4])))
    sombras = [dict(de=a, ate=b) for a, b in faixas]
    meta = lambda d: mm.linha_fixa("Meta de 2%", CINZA, 2.0, d)                   # noqa: E731
    series = lambda ini: [meta(cf.desde(cheio, ini)),                              # noqa: E731
                          serie("Núcleo do PCE", AZUL, cf.desde(nucleo, ini), 2, largura=3, rotulo=True),
                          serie("PCE", BRANCO, cf.desde(cheio, ini), 2, largura=4, rotulo=True)]
    return dict(id="pce-acima-meta", titulo="PCE e núcleo em 12 meses e a meta de 2% do Fed",
                subtitulo="%%; faixas cinza = meses com o PCE acima de 2%%; sequência atual: %d meses, desde %s"
                          % (n, cf.rot_mes(atual[0])),
                unidade="pct1", buracoMax=2, sombras=sombras, fonte="BEA (via FRED: PCEPI e PCEPILFE) e FtM",
                variantes=[dict(rot="Desde 2012 (meta explícita de 2%)", series=series("2012-01")),
                           dict(rot="Desde 1960", series=series("1960-01"))])


def _ols_simples(y, x):
    mx, my = statistics.mean(x), statistics.mean(y)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sum((a - mx) ** 2 for a in x)
    return my - b * mx, b


def _corr(a, b):
    ma, mb = statistics.mean(a), statistics.mean(b)
    return (sum((x - ma) * (y - mb) for x, y in zip(a, b))
            / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)))


def grafico_salario_real():
    """Ganho médio por hora (todos os empregados do setor privado, BLS) em 12 meses, nominal e
    descontado pelo núcleo do PCE (pedido dele em 04/12/2026)."""
    ahe, pce = fred("CES0500000003"), fred("PCEPILFE")
    nom = cf.var(ahe)
    real = {k: 100 * ((1 + nom[k] / 100) / (pce[k] / pce[cf.mes_mais(k, -12)]) - 1)
            for k in nom if k in pce and cf.mes_mais(k, -12) in pce}
    un, ur = max(nom), max(real)
    print("  salário por hora %s: %.2f%% em 12 meses; real pelo núcleo do PCE %s: %.2f%%" % (un, nom[un], ur, real[ur]))
    return dict(id="eua-salario-real", titulo="Ganho médio por hora nos EUA: nominal e real, em 12 meses",
                subtitulo="%; empregados do setor privado; real = descontado o núcleo do PCE; faixas cinza = "
                          "recessões (NBER)", unidade="pct1", buracoMax=2, sombras=cf.recessoes(),
                fonte="BLS e BEA (via FRED: CES0500000003 e PCEPILFE) e FtM",
                series=[mm.linha_fixa("Zero", CINZA, 0.0, nom),
                        serie("Nominal", AZUL, nom, 2, largura=3, rotulo=True),
                        serie("Real (núcleo do PCE)", BRANCO, real, 2, largura=4, rotulo=True)])


def grafico_vix_spreads():
    """VIX contra os spreads de high yield e grau de investimento (ICE, só desde dez/2023 no FRED) e
    contra o Baa da Moody's sobre o Treasury de 10 anos (desde 1990, média mensal)."""
    vix, hy, ig, baa = (fred(s, False) for s in ("VIXCLS", "BAMLH0A0HYM2", "BAMLC0A0CM", "BAA10Y"))
    ks = sorted(set(vix) & set(hy) & set(ig))
    a, b = _ols_simples([hy[k] for k in ks], [vix[k] for k in ks])
    expl = {k: a + b * vix[k] for k in ks}
    for nome, s in (("HY", hy), ("IG", ig)):
        x, y = [vix[k] for k in ks], [s[k] for k in ks]
        dx, dy = [x[i] - x[i - 1] for i in range(1, len(x))], [y[i] - y[i - 1] for i in range(1, len(y))]
        print("  VIX × %s (%s a %s): correlação nível %.2f, variação diária %.2f"
              % (nome, ks[0], ks[-1], _corr(x, y), _corr(dx, dy)))
    u = ks[-1]
    print("  HY %s: %.2f; explicado pelo VIX (%.2f + %.3f × %.1f) %.2f; diferença %.2f"
          % (u, hy[u], a, b, vix[u], expl[u], hy[u] - expl[u]))

    def mensal(s):
        m = {}
        for k, v in s.items():
            if k >= "1990-01-01":
                m.setdefault(k[:7], []).append(v)
        return {k: statistics.mean(v) for k, v in m.items() if k < HOJE[:7]}
    vm, bm = mensal(vix), mensal(baa)
    km = sorted(set(vm) & set(bm))
    print("  VIX × Baa mensal (%s a %s): correlação %.2f" % (km[0], km[-1], _corr([vm[k] for k in km], [bm[k] for k in km])))
    par = lambda nome, cor, s, dados_vix, casas=2: [                                   # noqa: E731
        serie("VIX", BRANCO, dados_vix, 2, largura=3, rotulo=True),
        serie(nome, cor, s, casas, largura=4, rotulo=True, dir=True)]
    return mm.direita(dict(
        id="vix-spreads", titulo="VIX e spreads de crédito corporativo nos EUA",
        subtitulo="VIX em pontos; spreads em pontos percentuais sobre o Treasury, no eixo da direita; ICE BofA "
                  "diário desde dez/2023 (limite do FRED)",
        unidade="pts", unidade2="pp", diario=True, buracoMax=6, eixo={"zero": False},
        fonte="Cboe, ICE BofA e Moody's (via FRED: VIXCLS, BAMLH0A0HYM2, BAMLC0A0CM e BAA10Y) e FtM",
        variantes=[
            dict(rot="VIX e high yield", series=par("Spread do high yield", VERMELHO, {k: hy[k] for k in ks},
                                                    {k: vix[k] for k in ks})),
            dict(rot="VIX e grau de investimento", series=par("Spread do grau de investimento", AZUL,
                                                              {k: ig[k] for k in ks}, {k: vix[k] for k in ks})),
            dict(rot="high yield: observado e explicado pelo VIX", unidade="pp", unidade2=None, series=[
                serie("Explicado pelo VIX (regressão desde dez/2023)", CINZA, expl, 2, largura=3, rotulo=True),
                serie("Spread do high yield", VERMELHO, {k: hy[k] for k in ks}, 2, largura=4, rotulo=True)]),
            dict(rot="VIX e Baa da Moody's desde 1990, mensal", diario=False, buracoMax=2, sombras=cf.recessoes(),
                 series=par("Baa menos Treasury de 10 anos", AZUL_CLARO, bm, vm))]))


# ================================================================ 1. ata do Fed

ATA_URL = "https://www.federalreserve.gov/monetarypolicy/fomcminutes20261028.htm"
# (tema, trecho em inglês, tradução); o trecho tem de estar na ata, palavra por palavra
ATA = [
    ("Próximos passos",
     "almost all participants judged that, under their baseline outlooks for inflation and the labor market, further "
     "action to raise the target range for the federal funds rate",
     "quase todos os participantes avaliaram que, nos seus cenários-base de inflação e de mercado de trabalho, novas "
     "altas da meta dos fed funds provavelmente seriam apropriadas"),
    ("Alta maior em dezembro",
     "A couple of participants noted that an increase of more than 25 basis points could warrant consideration at the "
     "next meeting if incoming inflation data were unfavorable.",
     "dois participantes disseram que uma alta de mais de 0,25 ponto poderia ser considerada na próxima reunião se a "
     "inflação viesse ruim"),
    ("Os votos pela alta",
     "could have supported no change in the federal funds rate provided that it was clearly understood by market "
     "participants that further tightening was likely",
     "quem preferia subir os juros teria aceitado a manutenção, desde que o mercado entendesse que novas altas eram "
     "prováveis"),
    ("Inflação persistente",
     "A few participants observed that inflation could prove more persistent than anticipated, in which case a shift "
     "to a more restrictive policy stance could become necessary.",
     "alguns participantes notaram que a inflação pode ser mais persistente do que o previsto, e aí uma política mais "
     "restritiva seria necessária"),
]


def grafico_ata():
    import html as h
    t = cf.baixar(ATA_URL, headers={"User-Agent": "Mozilla/5.0"}).decode("utf-8", "ignore")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    t = re.sub(r"\s+", " ", h.unescape(re.sub(r"<[^>]+>", " ", t)))
    for tema, trecho, _ in ATA:
        if trecho not in t:
            raise RuntimeError("ata do FOMC: o trecho de '%s' não está na página do Fed" % tema)
    print("  ata do FOMC: %d trechos conferidos na página do Fed" % len(ATA))
    return dict(id="fed-ata-trechos", painel="lista", umaColuna=True, cor=AZUL,
                titulo="Ata da reunião do FOMC de 27 e 28/10/2026: trechos",
                subtitulo="Publicada em 18/11/2026; trecho original e tradução",
                fonte="Federal Reserve (minutes of the FOMC, October 27-28, 2026)",
                link=ATA_URL, rotuloLink="Ler a ata",
                itens=[dict(t=tema, d="“%s” (%s)" % (trecho, trad)) for tema, trecho, trad in ATA])


# CME FedWatch, copiado à mão da página do CME em 03/12/2026 ("data as of 3 Dec 2026
# 02:36:40 CT"): probabilidades condicionais de cada intervalo depois de cada reunião.
# Trocar a cada consulta.
FEDWATCH_DATA = "03/12/2026"
FEDWATCH_FAIXAS = [375, 400, 425, 450, 475, 500, 525, 550]
FEDWATCH = [("09/12/2026", [0.0, 91.5, 8.5, 0.0, 0.0, 0.0, 0.0, 0.0]),
            ("27/01/2027", [0.0, 24.3, 69.5, 6.3, 0.0, 0.0, 0.0, 0.0]),
            ("17/03/2027", [0.0, 6.4, 36.2, 52.8, 4.6, 0.0, 0.0, 0.0]),
            ("28/04/2027", [0.0, 4.1, 25.4, 46.7, 22.2, 1.7, 0.0, 0.0]),
            ("09/06/2027", [0.0, 2.5, 16.9, 38.2, 31.9, 9.8, 0.7, 0.0]),
            ("28/07/2027", [0.0, 2.2, 15.1, 35.6, 32.7, 12.5, 1.8, 0.1]),
            ("15/09/2027", [0.0, 2.0, 14.0, 33.8, 33.0, 14.3, 2.8, 0.2]),
            ("17/11/2027", [0.3, 3.9, 17.2, 33.6, 30.0, 12.5, 2.3, 0.2])]
# o que o CME mostra para a reunião de 9/12 (sem mudança, +0,25, +0,50), em datas passadas
FEDWATCH_HISTORICO = {"2026-12-02": (0.0, 92.5, 7.5), "2026-11-25": (3.0, 97.0, 0.0),
                      "2026-11-03": (22.6, 77.4, 0.0)}


def tabela_fedwatch():
    for data, ps in FEDWATCH:
        if abs(sum(ps) - 100) > 0.3:
            raise RuntimeError("FedWatch %s soma %.1f%%" % (data, sum(ps)))
    usadas = [i for i in range(len(FEDWATCH_FAIXAS)) if any(ps[i] >= 0.5 for _, ps in FEDWATCH)]
    faixa = lambda b: "%s a %s" % (br(b / 100, 2), br((b + 25) / 100, 2))          # noqa: E731
    linhas = []
    for data, ps in FEDWATCH:
        mx = max(ps)
        linhas.append([dict(t=data[:6] + data[8:], forte=True)] + [
            dict(t=br(ps[i], 1), **(dict(forte=True, cor=AZUL_CLARO) if ps[i] == mx else {})) for i in usadas])
    return dict(id="fed-fedwatch", tipo="tabela", titulo="Probabilidades para os juros nas próximas reuniões do Fed",
                subtitulo="Probabilidade de cada intervalo da meta dos fed funds (%% ao ano) depois de cada reunião, "
                          "em %%; em destaque, o mais provável; meta atual de 3,75%% a 4,00%%; consulta de %s"
                          % FEDWATCH_DATA,
                fonte="CME FedWatch", link="https://www.cmegroup.com/markets/interest-rates/cme-fedwatch-tool.html",
                rotuloLink="Ver no CME",
                colunas=[dict(rot="Reunião")] + [dict(rot=faixa(FEDWATCH_FAIXAS[i]), num=True) for i in usadas],
                linhas=linhas)


def grafico_prob_dezembro():
    """Probabilidade de cada decisão em 9/12, pelo método do CME FedWatch: a taxa
    média de novembro (sem reunião) é a de partida; a de dezembro mistura 9
    dias da taxa velha (1 a 9/12) e 22 da nova (a decisão vale a partir de 10/12)."""
    ini = "2026-09-17"                                           # dia seguinte à reunião de setembro
    dez = yahoo("ZQZ26.CBT", ini)
    try:
        nov = yahoo("ZQX26.CBT", ini)
    except RuntimeError:
        # o contrato de novembro venceu e saiu do Yahoo: ele liquida pela média da fed funds
        # efetiva de novembro (FRED DFF), que vira a taxa de partida de todos os dias
        dff = [v for k, v in fred("DFF", False).items() if k[:7] == "2026-11"]
        if len(dff) != 30:
            raise RuntimeError("DFF de novembro incompleta (%d dias)" % len(dff))
        r_nov = sum(dff) / len(dff)
        print("  AVISO: ZQX26 fora do Yahoo (vencido); taxa de partida = média da DFF de novembro, %.4f%%" % r_nov)
        # antes da reunião de 28/10, o contrato de novembro ainda embutia uma alta em outubro:
        # com a taxa fixa, o gráfico só vale do dia seguinte à reunião em diante
        nov = {k: 100 - r_nov for k in dez if k >= "2026-10-29"}
    sem, um, dois = {}, {}, {}
    for d in sorted(dez):
        p_nov = ultimo_ate(nov, d)
        if p_nov is None:
            continue
        r0, media = 100 - p_nov, 100 - dez[d]
        nova = (media * 31 - r0 * 9) / 22
        mudanca = (nova - r0) * 100                              # pontos-base
        if mudanca >= 25:
            p50 = min(1.0, (mudanca - 25) / 25)
            sem[d], um[d], dois[d] = 0.0, 100 * (1 - p50), 100 * p50
        elif mudanca >= 0:
            p25 = mudanca / 25
            sem[d], um[d], dois[d] = 100 * (1 - p25), 100 * p25, 0.0
        else:
            raise RuntimeError("FedWatch: futuros apontam corte em %s (%.1f pb); o gráfico não prevê isso" % (d, mudanca))
    # a tabela de hoje do CME contra o último fechamento calculado
    for d, (a, b, c) in list(FEDWATCH_HISTORICO.items()) + [(max(sem), tuple(FEDWATCH[0][1][:3]))]:
        k = max(x for x in sem if x <= d)
        err = max(abs(sem[k] - a), abs(um[k] - b), abs(dois[k] - c))
        if err > 3:
            raise RuntimeError("FedWatch %s: calculado %.1f/%.1f/%.1f, CME %.1f/%.1f/%.1f"
                               % (k, sem[k], um[k], dois[k], a, b, c))
        print("  FedWatch %s: calculado %.1f/%.1f/%.1f, CME %.1f/%.1f/%.1f" % (k, sem[k], um[k], dois[k], a, b, c))
    pico = max(dois, key=dois.get)
    print("  alta de 0,50 em 9/12: pico de %.0f%% em %s; último %.0f%% (%s)"
          % (dois[pico], pico, dois[max(dois)], max(dois)))
    return dict(id="fed-prob-dezembro", titulo="Probabilidade de cada decisão na reunião do Fed de 9/12/2026",
                subtitulo="Em %%, implícita nos futuros de fed funds de novembro e dezembro, pelo método do CME "
                          "FedWatch; pico da alta de 0,50 ponto: %s%% em %s"
                          % (br(dois[pico], 0), rot_dia(pico)),
                unidade="pct0", diario=True, buracoMax=6, eixo={"min": 0, "max": 100},
                fonte="CME Group (futuros ZQX26 e ZQZ26, via Yahoo Finance) e FtM",
                eventos=[dict(em="2026-10-28", rot="Reunião de outubro"),
                         dict(em="2026-11-10", rot="CPI de outubro e fala de Waller"),
                         dict(em="2026-11-18", rot="Ata")],
                series=[serie("Sem mudança", CINZA, sem, 1, largura=3),
                        serie("Alta de 0,25 ponto", AZUL, um, 1, largura=3, rotulo=True),
                        serie("Alta de 0,50 ponto", VERMELHO, dois, 1, largura=6, rotulo=True)])


# ================================================================ 2. atividade

# econvitals.org, "Figure 1. Increase in Investment During Three Booms": números do
# próprio gráfico (BEA e cálculos do autor), copiados da imagem que ele mandou em
# 03/12/2026. Não há série aberta com a divisão entre feito nos EUA e importado.
TRES_BOOMS = [("Telecom e computadores, 1991 a 2000", 0.7, 0.2), ("Imóveis, 2000 a 2005", 1.8, 0.2),
              ("IA, 2023 a 2026", 0.3, 1.1)]


def grafico_tres_booms():
    return dict(id="investimento-tres-booms", painel="colunas", unidade="pp",
                titulo="Aumento do investimento em três booms: feito nos EUA e importado",
                subtitulo="Pontos percentuais do PIB; computadores, equipamento de comunicação e estruturas "
                          "(1991 a 2000), residencial (2000 a 2005), computadores, equipamento de comunicação e "
                          "data centers (2023 a 2026)",
                fonte="econvitals.org (BEA e cálculos do autor)", link="https://econvitals.org",
                rotuloLink="econvitals.org",
                periodos=[p for p, _, _ in TRES_BOOMS],
                series=[dict(nome="Feito nos EUA", cor=AZUL, v=[a for _, a, _ in TRES_BOOMS]),
                        dict(nome="Importado", cor=VERMELHO, v=[b for _, _, b in TRES_BOOMS])])


# ================================================================ 4. inflação

def cpi_com_diferenca(g):
    """CPI cheio e núcleo com a diferença (cheio menos núcleo) em barras, no mesmo
    eixo (pedido dele em 04/12/2026): mostra o peso de alimentos e energia."""
    s = {x["nome"]: dict(x["dados"]) for x in g["series"]}
    cheio, nucleo = s["CPI cheio"], s["Núcleo"]
    dif = {k: cheio[k] - nucleo[k] for k in cheio if k in nucleo and cheio[k] is not None and nucleo[k] is not None}
    u = max(dif)
    print("  CPI cheio menos núcleo %s: %.2f p.p. (%.2f - %.2f)" % (u, dif[u], cheio[u], nucleo[u]))
    cores = {"CPI cheio": BRANCO, "Núcleo": AZUL}
    series = [dict(x, cor=cores[x["nome"]]) for x in g["series"]]
    g = dict(g, series=[serie("Cheio menos núcleo, p.p.", VERMELHO, dif, 2, tipo="barra")] + series)
    g["subtitulo"] = ("% em 12 meses; núcleo = sem alimentos e energia; barras = cheio menos núcleo, em pontos "
                      "percentuais; faixas cinza = recessões (NBER)")
    return g


def grafico_inflacao_implicita():
    dez, cinco = (desde(fred(s, False), "2024-01-01") for s in ("T10YIE", "T5YIE"))
    u = max(dez)
    print("  inflação implícita %s: 10 anos %.2f%%, 5 anos %.2f%%" % (u, dez[u], cinco[max(cinco)]))
    return dict(id="eua-inflacao-implicita", titulo="Inflação implícita nos títulos do Tesouro americano: 5 e 10 anos",
                subtitulo="% ao ano, diário; taxa do título nominal menos a do indexado à inflação (TIPS)",
                unidade="%", diario=True, buracoMax=6, eixo={"zero": False},
                fonte="Federal Reserve (via FRED: T5YIE e T10YIE)",
                eventos=[dict(em="2026-03-02", rot="Início da guerra")],
                series=[serie("5 anos", AZUL, cinco, 2, largura=3, rotulo=True),
                        serie("10 anos", BRANCO, dez, 2, largura=4, rotulo=True)])


# ================================================================ 5. crédito

CURVA_DATAS = [("2025-12-31", "31/12/2025", CINZA), ("2026-10-28", "28/10/2026 (reunião do Fed)", AZUL)]


def grafico_curva():
    curva = cf.curva_tesouro(2025)
    curva.update(cf.curva_tesouro(2026))
    hoje = max(curva)
    prazos = [p for p in cf.PRAZOS if all(p[0] in curva[d] for d, _, _ in CURVA_DATAS) and p[0] in curva[hoje]]
    pos = lambda m: round(cf.CASAS_EIXO * m / 360)                                   # noqa: E731
    cats, longos = [""] * (cf.CASAS_EIXO + 1), [""] * (cf.CASAS_EIXO + 1)
    for _, m, rot in prazos:
        cats[pos(m)], longos[pos(m)] = rot, cf.NOMES_PRAZO[m]
    pts = lambda r: {pos(m): r[k] for k, m, _ in prazos}                              # noqa: E731
    curvas = [serie(rot, cor, pts(curva[d]), 2, largura=3, rotulo=True) for d, rot, cor in CURVA_DATAS]
    curvas.append(serie(rot_dia(hoje), BRANCO, pts(curva[hoje]), 2, largura=5, rotulo=True))
    difs = [dict(rot="variação desde %s, pontos-base" % rot.split(" ")[0], unidade="pb", series=[
        serie("%s menos %s" % (rot_dia(hoje), rot.split(" ")[0]), VERMELHO,
              {pos(m): 100 * (curva[hoje][k] - curva[d][k]) for k, m, _ in prazos}, 0, tipo="barra", legenda=False)])
        for d, rot, _ in CURVA_DATAS]
    a, b = curva[CURVA_DATAS[1][0]], curva[hoje]
    print("  curva %s: 2a %.2f→%.2f, 10a %.2f→%.2f, 30a %.2f→%.2f (desde 28/10)"
          % (hoje, a["2 Yr"], b["2 Yr"], a["10 Yr"], b["10 Yr"], a["30 Yr"], b["30 Yr"]))
    return dict(id="treasuries-curva", titulo="Curva de juros do Tesouro americano",
                subtitulo="Taxa de cada prazo, %% ao ano; eixo: prazo em anos; %s contra 28/10/2026 e 31/12/2025"
                          % rot_dia(hoje),
                categorias=cats, categoriasLongas=longos, esparso=True, buracoMax=cf.CASAS_EIXO, barra=4,
                fonte="Tesouro dos EUA (Daily Treasury Par Yield Curve, via FRED) e FtM",
                variantes=[dict(rot="as curvas", unidade="%", eixo={"zero": False}, series=curvas)] + difs)


def grafico_spread_ig():
    """Réplica, com dado aberto, do Bloomberg Global Agg Corporate OAS do post
    que ele mandou: grau de investimento nos EUA e nos emergentes, 12 meses."""
    ini = "%d-%s" % (int(HOJE[:4]) - 1, HOJE[5:])
    eua = desde(fred("BAMLC0A0CM", False), ini)
    emg = desde(fred("BAMLEMIBHGCRPIOAS", False), ini)
    for nome, s in (("EUA", eua), ("emergentes", emg)):
        mn = min(s, key=s.get)
        print("  spread IG %s: %.2f em %s; mínimo %.2f em %s" % (nome, s[max(s)], max(s), s[mn], mn))
    return dict(id="spreads-ig-12m", titulo="Spread de crédito corporativo grau de investimento: EUA e emergentes",
                subtitulo="Pontos percentuais sobre os títulos de governo, diário, últimos 12 meses; ICE BofA, "
                          "ajustado por opções", unidade="pp", diario=True, buracoMax=6, eixo={"zero": False},
                fonte="ICE BofA (via FRED: BAMLC0A0CM e BAMLEMIBHGCRPIOAS)",
                series=[serie("Emergentes, grau de investimento", AZUL, emg, 2, largura=3, rotulo=True),
                        serie("EUA, grau de investimento", BRANCO, eua, 2, largura=4, rotulo=True)])


BIG_TECH = os.path.join(PROJETOS, "credito-big-tech")


# Spreads por rating (pedido dele em 04/12/2026: CCC abrindo contra o resto do high yield e um
# indicador de default por classe). O FRED só publica os índices da ICE desde dez/2023.
RATINGS = [("AAA", "BAMLC0A1CAAA"), ("AA", "BAMLC0A2CAA"), ("A", "BAMLC0A3CA"), ("BBB", "BAMLC0A4CBBB"),
           ("BB", "BAMLH0A1HYBB"), ("B", "BAMLH0A2HYB"), ("CCC e abaixo", "BAMLH0A3HYC"),
           ("High yield (todos)", "BAMLH0A0HYM2")]
RECUPERACAO = 0.40          # convenção de mercado: o credor recupera 40% num default
BASE_SPREAD = "2025-12-31"


def graficos_spreads_rating():
    sp = {n: fred(sid, False) for n, sid in RATINGS}
    bb, b, ccc = sp["BB"], sp["B"], sp["CCC e abaixo"]
    dif = {k: ccc[k] - bb[k] for k in ccc if k in bb}
    u = max(ccc)
    print("  CCC %.2f, B %.2f, BB %.2f (%s); CCC menos BB %.2f (era %.2f em %s)"
          % (ccc[u], b[u], bb[u], u, dif[u], dif[max(k for k in dif if k <= BASE_SPREAD)], BASE_SPREAD))
    g1 = dict(id="spreads-hy-rating", titulo="Spread do high yield americano: CCC menos BB",
              subtitulo="Pontos percentuais, diário, desde dez/2023; diferença entre os spreads sobre o Treasury dos "
                        "títulos CCC e abaixo e dos BB; ICE BofA, ajustado por opções",
              unidade="pp", diario=True, buracoMax=6, fonte="ICE BofA (via FRED: BAMLH0A3HYC e BAMLH0A1HYBB) e FtM",
              series=[serie("CCC menos BB", VERMELHO, dif, 2, largura=4, rotulo=True, legenda=False)])
    linhas = []
    for n, _ in RATINGS:
        s = sp[n]
        a, h = s[max(k for k in s if k <= BASE_SPREAD)], s[max(s)]
        pd = lambda v: 100 * (v / 100) / (1 - RECUPERACAO)                       # noqa: E731
        linhas.append([dict(t=n, forte=True), dict(t=br(a, 2), num=True), dict(t=br(h, 2), num=True),
                       dict(t=br(pd(a), 1) + "%", num=True),
                       dict(t=br(pd(h), 1) + "%", num=True, **({"cor": VERMELHO} if pd(h) > pd(a) * 1.25 else {}))])
    g2 = dict(id="default-implicito", tipo="tabela",
              titulo="Spread e probabilidade de default implícita por rating nos EUA",
              subtitulo="Default implícito ao ano = spread ÷ (1 − 40%% de recuperação), probabilidade neutra ao risco "
                        "(inclui prêmios de risco e de liquidez, não só a perda esperada); %s contra %s; em vermelho, "
                        "alta de mais de 25%%" % (rot_dia(max(ccc)), rot_dia(BASE_SPREAD)),
              fonte="ICE BofA (via FRED) e FtM",
              colunas=[dict(rot="Rating"), dict(rot="Spread %s" % rot_dia(BASE_SPREAD)[:5] + "/25", num=True),
                       dict(rot="Spread hoje", num=True), dict(rot="Default implícito %s" % rot_dia(BASE_SPREAD)[:5] +
                                                              "/25", num=True),
                       dict(rot="Default implícito hoje", num=True)],
              linhas=linhas)
    return [g1, g2]


# Alavancagem um ano antes, pelo mesmo cálculo da análise da Apple (credito-big-tech/calcular.py,
# com os balanços já baixados da SEC). A CoreWeave fica de fora: os trimestres antigos dela na SEC
# vêm incompletos (dívida de US$ 5 a 10 bi contra US$ 66 bi hoje).
EVOLUCAO = ["Apple", "Microsoft", "Alphabet", "Amazon", "Meta", "Oracle"]


def _notas_moodys():
    import importlib.util
    spec = importlib.util.spec_from_file_location("gerar_html_bt", os.path.join(BIG_TECH, "gerar_html.py"))
    gh = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gh)
    return gh.NOTAS


def tabela_alavancagem_evolucao():
    global NOTAS_MOODYS
    NOTAS_MOODYS = _notas_moodys()
    import importlib.util
    argv = sys.argv[:]
    sys.argv = [argv[0], "--cache"]
    try:
        spec = importlib.util.spec_from_file_location("calcular_bt", os.path.join(BIG_TECH, "calcular.py"))
        c = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(c)
        orig = c.Fatos.fim
        res = {}
        for atras in (0, 4):
            def fim(self, atras=atras):
                ends = sorted({x["end"] for x in self.serie("OperatingIncomeLoss") if x["start"]})
                return ends[-1 - atras]
            c.Fatos.fim = fim
            for nome in EVOLUCAO:
                r = c.calcular(nome, c.EMPRESAS[nome])
                res.setdefault(nome, []).append(r)
        c.Fatos.fim = orig
    finally:
        sys.argv = argv
    hoje_bt = {x["empresa"]: x for x in json.load(open(os.path.join(BIG_TECH, "dados", "indicadores.json"),
                                                       encoding="utf-8"))}
    linhas = []
    for nome in EVOLUCAO:
        ant, atu = res[nome][1], res[nome][0]
        if abs(atu["pecas"]["divida_total"] - hoje_bt[nome]["pecas"]["divida_total"]) > 1e6:
            raise RuntimeError("alavancagem %s: o cálculo de hoje não bate com o indicadores.json" % nome)
        da, du = ant["pecas"]["divida_total"] / 1e9, atu["pecas"]["divida_total"] / 1e9
        fa, fu = 100 * ant["indices"]["fcf_divida"], 100 * atu["indices"]["fcf_divida"]
        ea, eu = ant["indices"]["divida_ebitda"], atu["indices"]["divida_ebitda"]
        # dívida líquida: desconta caixa e títulos de dívida (caixa_total do calcular.py)
        liq = lambda r: (r["pecas"]["divida_total"] - r["pecas"]["caixa_total"]) / r["pecas"]["ebitda"]  # noqa: E731
        la, lu = liq(ant), liq(atu)
        if abs(atu["pecas"]["divida_total"] - atu["pecas"]["caixa_total"]
               - (hoje_bt[nome]["pecas"]["divida_total"] - hoje_bt[nome]["pecas"]["caixa_total"])) > 1e6:
            raise RuntimeError("alavancagem %s: a dívida líquida não bate com o indicadores.json" % nome)
        pior = lambda a, b: {"cor": VERMELHO} if b else {}                       # noqa: E731
        nota = NOTAS_MOODYS[nome]
        # cada medida numa coluna só, "2025 → 2026", para a tabela caber sem rolagem
        seta = lambda a, b: "%s → %s" % (a, b)                                    # noqa: E731
        linhas.append([dict(t=nome, forte=True), dict(t=nota["atual"], forte=True), dict(t=nota["persp"]),
                       dict(t=seta(br(da, 0), br(du, 0)), num=True, **pior(da, du > da * 1.25)),
                       dict(t=seta(br(ea, 1) + "x", br(eu, 1) + "x"), num=True, **pior(ea, eu > ea * 1.25)),
                       dict(t=seta(br(la, 1) + "x", br(lu, 1) + "x"), num=True),
                       dict(t=seta(br(fa, 0) + "%", br(fu, 0) + "%"), num=True, **pior(fa, fu < fa * 0.75))])
        print("  %s %s→%s: dívida %.0f→%.0f, dív/EBITDA %.2f→%.2f, dív líq/EBITDA %.2f→%.2f (caixa líq. %.0f→%.0f bi), "
              "FCF/dív %.0f%%→%.0f%%"
              % (nome, ant["fim"], atu["fim"], da, du, ea, eu, la, lu,
                 (ant["pecas"]["caixa_total"] - ant["pecas"]["divida_total"]) / 1e9,
                 (atu["pecas"]["caixa_total"] - atu["pecas"]["divida_total"]) / 1e9, fa, fu))
    return dict(id="ia-alavancagem-evolucao", tipo="tabela",
                titulo="Nota de crédito da Moody's e alavancagem das big techs: último balanço e um ano antes",
                subtitulo="Nota da dívida sênior sem garantia; dívida com arrendamentos; dívida/EBITDA, dívida líquida "
                          "(menos caixa e títulos de dívida)/EBITDA e fluxo de caixa livre/dívida dos 12 meses até o balanço "
                          "de set/2026 (Oracle: ago/2026), contra um ano antes (2025 → 2026); em vermelho, piora de mais de 25%",
                fonte="Balanços na SEC e FtM",
                colunas=[dict(rot="Empresa"), dict(rot="Moody's"), dict(rot="Perspectiva"),
                         dict(rot="Dívida, US$ bi", num=True), dict(rot="Dív./EBITDA", num=True),
                         dict(rot="Dív. líq./EBITDA", num=True), dict(rot="FCF/dívida", num=True)],
                linhas=linhas)


def tabela_notas_ia():
    """Nota da Moody's e alavancagem (análise da Apple, projeto credito-big-tech)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("gerar_html_bt", os.path.join(BIG_TECH, "gerar_html.py"))
    gh = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gh)
    ind = {x["empresa"]: x for x in json.load(open(os.path.join(BIG_TECH, "dados", "indicadores.json"),
                                                   encoding="utf-8"))}
    ordem = sorted((e for e in gh.NOTAS if gh.NOTAS[e]["atual"] and e in ind), key=lambda e: gh.nivel(gh.NOTAS[e]["atual"]))
    linhas = []
    for e in ordem:
        n, i = gh.NOTAS[e], ind[e]["indices"]
        grau = gh.nivel(n["atual"]) <= gh.ESCALA.index(gh.GRAU_INVEST)
        linhas.append([dict(t=e, forte=True), dict(t=n["atual"], forte=True, cor=None if grau else VERMELHO),
                       dict(t=n["persp"]),
                       dict(t=br(i["divida_ebitda"], 1) + "x", num=True),
                       dict(t=br(100 * i["fcf_divida"], 0) + "%", num=True,
                            **({"cor": VERMELHO} if i["fcf_divida"] < 0 else {}))])
    for l in linhas:
        if l[1].get("cor") is None:
            l[1].pop("cor")
    print("  notas da IA: %s" % ", ".join("%s %s" % (l[0]["t"], l[1]["t"]) for l in linhas))
    fins = sorted({ind[e]["fim"] for e in ordem})
    return dict(id="ia-notas-alavancagem", tipo="tabela",
                titulo="Nota de crédito da Moody's e alavancagem: big techs e empresas de IA",
                subtitulo="Dívida sênior sem garantia (CoreWeave: nota corporativa); dívida e fluxo de caixa livre "
                          "dos últimos 12 meses até o balanço de %s a %s; em vermelho, abaixo do grau de "
                          "investimento ou fluxo negativo" % (rot_dia(fins[0]), rot_dia(fins[-1])),
                fonte="Moody's, balanços na SEC e FtM",
                colunas=[dict(rot="Empresa"), dict(rot="Nota"), dict(rot="Perspectiva"),
                         dict(rot="Dívida / EBITDA", num=True), dict(rot="Fluxo de caixa livre / dívida", num=True)],
                linhas=linhas)


# ================================================================ 6. ações

PE_EUA = os.path.join(PROJETOS, "pe-eua", "dados")


def grafico_cape():
    linhas = list(csv.DictReader(open(os.path.join(PE_EUA, "sp500_pl.csv"), encoding="utf-8")))
    cape = {l["mes"]: float(l["cape_shiller"]) for l in linhas if l.get("cape_shiller")}
    u = max(cape)
    media = statistics.mean(cape.values())
    pico2000 = max((v, k) for k, v in cape.items() if "1999" <= k[:4] <= "2000")
    acima = sorted((v, k) for k, v in cape.items() if v >= cape[u])
    print("  CAPE %s: %.1f; média desde %s %.1f; pico de 2000 %.1f (%s); meses iguais ou acima: %d"
          % (u, cape[u], min(cape)[:4], media, pico2000[0], pico2000[1], len(acima)))
    return dict(id="sp500-cape", titulo="CAPE do S&P 500 (P/L de Shiller)",
                subtitulo="Preço ÷ média de 10 anos do lucro por ação, ambos descontada a inflação; mensal, desde "
                          "%s; linha pontilhada = média da série (%s); faixas cinza = recessões (NBER)" % (min(cape)[:4], br(media, 1)),
                unidade="x1", buracoMax=3, sombras=cf.recessoes(), fonte="Robert Shiller (Yale, shillerdata.com) e FtM",
                series=[mm.linha_fixa("Média", CINZA, round(media, 1), cape),
                        serie("CAPE", BRANCO, cape, 1, largura=4, rotulo=True)])


def grafico_lucro_esperado():
    d = json.load(open(os.path.join(PE_EUA, "factset_semanal.json"), encoding="utf-8"))
    anos = {"2026": {}, "2027": {}}
    for k, v in d.items():
        for a in anos:
            if v and a in v.get("cy", {}):
                anos[a][k] = v["cy"][a]
    for a, s in anos.items():
        if len(s) < 10:
            raise RuntimeError("FactSet: só %d leituras do CY %s" % (len(s), a))
        print("  lucro esperado CY %s: %s %.1f%% → %s %.1f%% (%d relatórios)"
              % (a, min(s), s[min(s)], max(s), s[max(s)], len(s)))
    return dict(id="sp500-lucro-esperado", titulo="Crescimento esperado do lucro do S&P 500 em 2026 e 2027",
                subtitulo="Variação anual do lucro por ação esperada pelos analistas, em %; uma leitura por relatório "
                          "semanal da FactSet", unidade="pct1", diario=True, buracoMax=60,
                fonte="FactSet (Earnings Insight) e FtM",
                series=[serie("2027", AZUL, anos["2027"], 1, largura=3, rotulo=True),
                        serie("2026", BRANCO, anos["2026"], 1, largura=4, rotulo=True)])


# FactSet Earnings Insight de 20/11/2026: crescimento do lucro no 3º trimestre de 2026,
# esperado em 30/09 e realizado (S&P 500: "blended"; Mag 7: todas já publicaram).
# Trocar a cada relatório.
LUCRO_3T = [("S&P 500", 29.1, 32.9), ("Tecnologia", 63.8, 72.7), ("Magnificent 7", 33.6, 27.0)]
LUCRO_3T_DATA = "20/11/2026"


def grafico_lucro_3t():
    return dict(id="sp500-lucro-3t", tipo="ranking", unidade="pct1",
                titulo="Crescimento do lucro no 3º trimestre de 2026: esperado e realizado",
                subtitulo="Lucro por ação sobre o mesmo trimestre de 2025, em %%; esperado em 30/09/2026 e realizado "
                          "até %s (FactSet)" % LUCRO_3T_DATA,
                fonte="FactSet (Earnings Insight de %s)" % LUCRO_3T_DATA,
                itens=[x for n, e, r in LUCRO_3T for x in ([n + ": esperado", e, CINZA], [n + ": realizado", r,
                                                                                          AZUL if r >= e else VERMELHO])])


EFA = "https://www.federalreserve.gov/releases/efa/equity-issuance-retirement-quarterly-historical.csv"


def grafico_emissao_acoes():
    txt = cf.baixar(EFA, headers={"User-Agent": "Mozilla/5.0"}).decode("utf-8-sig")
    bruta = {}
    for l in csv.DictReader(io.StringIO(txt)):
        a, q = l["Date"].split(":Q")
        bruta["%s-%02d" % (a, 3 * int(q))] = float(l["Issuance, Gross"])
        liq, ret = float(l["Issuance, Net"]), float(l["Retirement, Gross"])
        if abs(float(l["Issuance, Gross"]) - ret - liq) > 0.02:
            raise RuntimeError("emissão de ações %s: bruta − retirada ≠ líquida" % l["Date"])
    m2 = fred("M2SL")
    pct = {}
    for k, v in bruta.items():
        meses = [cf.mes_mais(k, -2), cf.mes_mais(k, -1), k]
        if all(m in m2 for m in meses):
            pct[k] = 100 * v / (sum(m2[m] for m in meses) / 3)
    u = max(pct)
    pico = max((v, k) for k, v in pct.items() if k <= "2001-12")
    print("  emissão bruta de ações/M2 %s: %.2f%% (US$ %.0f bi); pico até 2001 %.2f%% (%s)"
          % (u, pct[u], bruta[u], pico[0], pico[1]))
    return dict(id="emissao-acoes-m2", titulo="Emissão bruta de ações nos EUA em % do M2",
                subtitulo="Trimestral; emissão bruta de ações de empresas americanas sobre o M2 médio do trimestre; "
                          "faixas cinza = recessões (NBER)", unidade="%", buracoMax=3, sombras=cf.recessoes(),
                fonte="Federal Reserve (Equity Issuance and Retirement; M2 via FRED) e FtM",
                series=[serie("Emissão bruta / M2", BRANCO, pct, 2, largura=4, rotulo=True)])


PICO_ACOES = "2026-10-06"
EVENTOS_ACOES = [dict(em="2026-11-03", rot="Midterms"), dict(em="2026-11-12", rot="Huang renuncia"),
                 dict(em="2026-11-20", rot="Reportagem sobre a SEC"), dict(em="2026-11-23", rot="Huang volta")]


def grafico_queda_acoes():
    out = []
    for sid, nome, cor in (("SP500", "S&P 500", BRANCO), ("NASDAQCOM", "Nasdaq Composite", AZUL),
                           ("NASDAQ100", "Nasdaq 100", VERMELHO)):
        s = desde(fred(sid, False), "2026-09-01")
        b0 = s[PICO_ACOES]
        out.append(serie(nome, cor, {k: 100 * v / b0 for k, v in s.items()}, 2, largura=4 if cor == BRANCO else 3,
                         rotulo=True))
        print("  %s desde %s: %.1f%% (%s)" % (nome, PICO_ACOES, 100 * (s[max(s)] / b0 - 1), max(s)))
    return dict(id="acoes-queda", titulo="Índices de ações nos EUA desde o pico de 06/10/2026",
                subtitulo="Base 100 no fechamento de 06/10/2026, diário", unidade="pts", diario=True, buracoMax=6,
                eixo={"zero": False}, fonte="S&P Dow Jones Indices e Nasdaq (via FRED) e FtM",
                eventos=EVENTOS_ACOES, series=out)


def grafico_nvidia():
    nas = nasdaq_fechamentos("NVDA", "2026-01-01")
    conferir("Nvidia (Nasdaq × Yahoo)", nas, yahoo("NVDA", "2026-01-01"), 0.5)
    u = max(nas)
    pico = max(nas, key=nas.get)
    print("  Nvidia %s: US$ %.2f; pico US$ %.2f em %s (%.1f%%)" % (u, nas[u], nas[pico], pico,
                                                                  100 * (nas[u] / nas[pico] - 1)))
    return dict(id="nvidia-preco", titulo="Ação da Nvidia em 2026", subtitulo="US$ por ação, fechamento diário",
                unidade="usd", diario=True, buracoMax=6, eixo={"zero": False},
                fonte="Nasdaq (conferido com o Yahoo Finance)",
                eventos=[dict(em="2026-11-12", rot="Huang renuncia"), dict(em="2026-11-17", rot="Resultado do 3º tri"),
                         dict(em="2026-11-20", rot="Reportagem sobre a SEC"), dict(em="2026-11-23", rot="Huang volta")],
                series=[serie("Nvidia", BRANCO, nas, 2, largura=4, rotulo=True)])


def vol_realizada(px, n=21):
    ks = sorted(px)
    r = [(ks[i], math.log(px[ks[i]] / px[ks[i - 1]])) for i in range(1, len(ks))]
    return {r[i][0]: statistics.stdev([x for _, x in r[i - n + 1:i + 1]]) * math.sqrt(252) * 100
            for i in range(n - 1, len(r))}


def grafico_volatilidade():
    rec = {k for k, v in fred("USREC").items() if v == 1}
    series, notas = [], []
    for tk, sid, nome, cor in (("^GSPC", "SP500", "S&P 500", BRANCO), ("^IXIC", "NASDAQCOM", "Nasdaq Composite", AZUL)):
        px = yahoo(tk, "1990-01-01")
        conferir("%s (Yahoo × FRED, desde 2015)" % nome, desde(px, "2015-01-01"), fred(sid, False), 0.5)
        v = vol_realizada(px)
        exp = [x for d, x in v.items() if d[:7] not in rec]
        u = max(v)
        pct = 100 * sum(x < v[u] for x in exp) / len(exp)
        med = statistics.median(exp)
        notas.append("%s: %s%%, acima de %s%% dos dias fora de recessão desde 1990 (mediana %s%%)"
                     % (nome, br(v[u], 1), br(pct, 0), br(med, 1)))
        print("  vol. realizada %s %s: %.1f%%, percentil %.0f nas expansões, mediana %.1f%%" % (nome, u, v[u], pct, med))
        recorte = desde(v, "2018-01-01")
        series.append(mm.linha_fixa("Mediana fora de recessão: %s (%s%%)" % (nome, br(med, 1)), cor, round(med, 1), recorte))
        series.append(serie(nome, cor, recorte, 1, largura=4 if cor == BRANCO else 3, rotulo=True))
    return dict(id="acoes-vol-realizada", titulo="Volatilidade realizada do S&P 500 e do Nasdaq",
                subtitulo="Desvio-padrão dos retornos diários de 21 pregões, anualizado, em %; pontilhado = mediana "
                          "dos dias fora de recessão desde 1990; faixas cinza = recessões (NBER)",
                unidade="pct1", diario=True, buracoMax=6, sombras=cf.recessoes(True),
                fonte="S&P Dow Jones Indices e Nasdaq (Yahoo Finance, conferido com o FRED) e FtM",
                series=series[2:] + series[:2])


def grafico_vix():
    vix = desde(fred("VIXCLS", False), "2025-01-01")
    vxn = desde(fred("VXNCLS", False), "2025-01-01")
    print("  VIX %s: %.1f (máx. de 2026 %.1f); VXN %.1f" % (max(vix), vix[max(vix)],
                                                             max(v for k, v in vix.items() if k >= "2026"), vxn[max(vxn)]))
    return dict(id="ia-vix", titulo="Volatilidade implícita do S&P 500 (VIX) e do Nasdaq 100 (VXN)",
                subtitulo="Pontos, diário", unidade="pts", diario=True, buracoMax=6, fonte="Cboe (via FRED)",
                eventos=mm.VIX_EVENTOS + [dict(em="2026-11-20", rot="Reportagem sobre a SEC")],
                series=[serie("VXN (Nasdaq 100)", AZUL, vxn, 2, largura=3, rotulo=True),
                        serie("VIX (S&P 500)", BRANCO, vix, 2, largura=4, rotulo=True)])


def ouro_diario():
    ouro = yahoo("GC=F", "2025-01-01")
    import gave
    mensal = gave.ouro()
    medias = {}
    for k, v in ouro.items():
        medias.setdefault(k[:7], []).append(v)
    comuns = [m for m in sorted(mensal) if m in medias and len(medias[m]) >= 15][-6:]
    if not comuns:
        raise RuntimeError("ouro: nenhum mês em comum entre o Yahoo e o Banco Mundial")
    pior = max(abs(statistics.mean(medias[m]) / mensal[m] - 1) for m in comuns)
    if pior > 0.03:
        raise RuntimeError("ouro: média mensal do Yahoo difere %.1f%% da do Banco Mundial" % (100 * pior))
    print("  ouro: média mensal do Yahoo × Banco Mundial em %s, maior diferença %.1f%%" % (comuns, 100 * pior))
    return ouro


def grafico_juro_real_dolar(ouro):
    tips = desde(fred("DFII10", False), "2025-12-31")
    dxy = desde(yahoo("DX-Y.NYB", "2025-12-01"), "2025-12-31")
    conferir_dxy = desde(fred("DTWEXBGS", False), "2025-12-31")      # o dólar amplo do Fed, só para ver a direção
    u, ud = max(tips), max(dxy)
    print("  juro real 10a %.2f%% (%s); DXY %.1f (%s); dólar amplo do Fed %+.1f%% no ano"
          % (tips[u], u, dxy[ud], ud, 100 * (conferir_dxy[max(conferir_dxy)] / conferir_dxy[min(conferir_dxy)] - 1)))
    if (dxy[ud] > dxy[min(dxy)]) != (conferir_dxy[max(conferir_dxy)] > conferir_dxy[min(conferir_dxy)]):
        raise RuntimeError("DXY e dólar amplo do Fed andaram em direções opostas no ano: conferir o Yahoo")
    o = desde(ouro, "2025-12-31")
    return mm.direita(dict(id="juro-real-dolar-ouro", titulo="Juro real de 10 anos, dólar (DXY) e ouro em 2026",
                subtitulo="Diário; juro real = taxa do título de 10 anos indexado à inflação (TIPS), % ao ano, no "
                          "eixo da direita", unidade="pts", unidade2="%", diario=True, buracoMax=6,
                fonte="Federal Reserve (via FRED: DFII10), ICE (DXY) e Comex (ouro), via Yahoo Finance, e FtM",
                eixo={"zero": False}, variantes=[
                    dict(rot="DXY e juro real", series=[
                        serie("DXY", AZUL, dxy, 2, largura=3, rotulo=True),
                        serie("Juro real de 10 anos", BRANCO, tips, 2, largura=4, rotulo=True, dir=True)]),
                    dict(rot="Ouro e juro real", unidade="usd", series=[
                        serie("Ouro, US$ por onça", VERMELHO, o, 0, largura=3, rotulo=True),
                        serie("Juro real de 10 anos", BRANCO, tips, 2, largura=4, rotulo=True, dir=True)])]))


# ================================================================ 7. ouro

def grafico_ouro_preco(ouro):
    o = desde(ouro, "2025-01-01")
    pico = max(o, key=o.get)
    print("  ouro (preço) %s: US$ %.0f; pico US$ %.0f em %s" % (max(o), o[max(o)], o[pico], pico))
    return dict(id="ouro-preco", titulo="Preço do ouro", subtitulo="US$ por onça, fechamento diário (futuro do Comex)",
                unidade="usd", diario=True, buracoMax=6, eixo={"zero": False},
                fonte="Comex (via Yahoo Finance, conferido com o Banco Mundial)",
                eventos=[dict(em="2026-01-29", rot="Recorde"), dict(em="2026-10-30", rot="30/10"),
                         dict(em="2026-11-20", rot="20/11")],
                series=[serie("Ouro", VERMELHO, o, 0, largura=4, rotulo=True)])


def grafico_demanda_ouro():
    """Demanda de ouro por tipo, do ftm-dados (planilha do World Gold Council, baixada à mão)."""
    gs = mm.graficos_ftm_dados("dados/reservas.json")
    x = mm.adaptar(json.loads(json.dumps(gs["ouro-balanco"])))
    x["unidade"] = "int"
    ult = max(p[0] for v in [x] + x.get("variantes", []) for sr in v.get("series") or [] for p in sr["dados"])
    x["subtitulo"] = "Em toneladas, por trimestre, até o %sº trimestre de %s" % (int(ult[5:7]) // 3, ult[:4])
    x["id"] = "ouro-demanda"
    cores = {"Joias": AZUL_CLARO, "Tecnologia": CINZA, "Investimento": AZUL, "Bancos centrais": VERDE,
             "Balcão (OTC)": VERMELHO, "Mineração": AZUL, "Ouro reciclado": VERDE}
    for v in [x] + x.get("variantes", []):
        for sr in v.get("series") or []:
            if sr["nome"] in cores:
                sr["cor"] = cores[sr["nome"]]
    print("  demanda de ouro (ftm-dados) até %s" % ult)
    return x


def grafico_ouro_real(ouro):
    o = desde(ouro, "2025-01-01")
    tips = desde(fred("DFII10", False), "2025-01-01")
    pico = max(o, key=o.get)
    print("  ouro %s: US$ %.0f; pico US$ %.0f em %s (%.1f%%)" % (max(o), o[max(o)], o[pico], pico,
                                                               100 * (o[max(o)] / o[pico] - 1)))
    return mm.direita(dict(id="ouro-juro-real", titulo="Ouro e juro real de 10 anos", eixo={"zero": False},
                subtitulo="Diário; ouro em US$ por onça (futuro do Comex); juro real = taxa do TIPS de 10 anos, %% ao "
                          "ano, no eixo da direita; pico do ouro em %s" % rot_dia(pico),
                unidade="usd", unidade2="%", diario=True, buracoMax=6,
                fonte="Comex (via Yahoo Finance, conferido com o Banco Mundial) e Federal Reserve (via FRED: DFII10)",
                series=[serie("Ouro", VERMELHO, o, 0, largura=4, rotulo=True),
                        serie("Juro real de 10 anos", BRANCO, tips, 2, largura=3, rotulo=True, dir=True)]))


def tabela_dias_queda(ouro):
    sp = desde(fred("SP500", False), "2026-09-30")
    dgs10 = fred("DGS10", False)
    dxy = yahoo("DX-Y.NYB", "2026-09-01")
    ks = sorted(sp)
    linhas = []
    for a, b in zip(ks, ks[1:]):
        r = 100 * (sp[b] / sp[a] - 1)
        if r > -1.5 or not all(x in ouro for x in (a, b)) or not all(x in dgs10 for x in (a, b)):
            continue
        ro = 100 * (ouro[b] / ouro[a] - 1)
        rt = 100 * (dgs10[b] - dgs10[a])
        rd = 100 * (dxy[b] / dxy[a] - 1) if a in dxy and b in dxy else None
        cor = lambda v: VERMELHO if v < 0 else VERDE                                      # noqa: E731
        linhas.append([dict(t=rot_dia(b), forte=True), dict(t=br(r, 1, True) + "%", num=True, cor=VERMELHO),
                       dict(t=br(ro, 1, True) + "%", num=True, cor=cor(ro)),
                       dict(t=br(rt, 0, True) + " pb", num=True),
                       dict(t=(br(rd, 1, True) + "%") if rd is not None else "n.d.", num=True)])
        print("  %s: S&P %+.1f%%, ouro %+.1f%%, 10 anos %+.0f pb" % (b, r, ro, rt))
    return dict(id="ouro-dias-queda", tipo="tabela",
                titulo="S&P 500, ouro, Treasury de 10 anos e dólar nos dias de queda forte da bolsa",
                subtitulo="Pregões desde 01/10/2026 com queda do S&P 500 de 1,5% ou mais; variação no dia; a taxa do "
                          "Treasury em pontos-base (queda da taxa = alta do preço do título)",
                fonte="S&P Dow Jones Indices e Federal Reserve (via FRED), Comex e ICE (via Yahoo Finance) e FtM",
                colunas=[dict(rot="Dia"), dict(rot="S&P 500", num=True), dict(rot="Ouro", num=True),
                         dict(rot="Treasury 10 anos", num=True), dict(rot="DXY", num=True)],
                linhas=linhas)


# ================================================================ 8. petróleo

def grafico_brent():
    b = desde(fred("DCOILBRENTEU", False), "2025-06-01")
    pico = max(b, key=b.get)
    print("  Brent %s: US$ %.2f; pico US$ %.2f em %s" % (max(b), b[max(b)], b[pico], pico))
    for e in EVENTOS_BRENT:
        k = max(x for x in b if x <= e["em"])
        print("    %s (%s): US$ %.2f" % (e["rot"], k, b[k]))
    return dict(id="brent", titulo="Preço do petróleo Brent", subtitulo="US$ por barril, diário (spot, Europa)",
                unidade="usd-bbl", diario=True, buracoMax=8, eixo={"zero": False},
                fonte="EIA (via FRED: DCOILBRENTEU)",
                eventos=EVENTOS_BRENT,
                series=[serie("Brent", BRANCO, b, 2, largura=4, rotulo=True)])


PORTWATCH = ("https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0/"
             "query?where=portname%%3D%%27Strait%%20of%%20Hormuz%%27%%20AND%%20date%%3E%%3D%%27%s%%27"
             "&outFields=date,n_tanker,n_total&orderByFields=date&resultOffset=%d&resultRecordCount=1000&f=json")


def grafico_ormuz():
    tot, pet, off = {}, {}, 0
    while True:
        r = json.loads(cf.baixar(PORTWATCH % ("2025-01-01", off)))
        fs = r.get("features", [])
        for f in fs:
            a = f["attributes"]
            tot[a["date"]], pet[a["date"]] = a["n_total"], a["n_tanker"]
        if not r.get("exceededTransferLimit") or not fs:
            break
        off += len(fs)
    if len(tot) < 300:
        raise RuntimeError("PortWatch: só %d dias de Ormuz" % len(tot))

    def mm7(s):
        ks = sorted(s)
        return {ks[i]: sum(s[k] for k in ks[i - 6:i + 1]) / 7 for i in range(6, len(ks))
                if (datetime.date.fromisoformat(ks[i]) - datetime.date.fromisoformat(ks[i - 6])).days == 6}
    t7, p7 = mm7(tot), mm7(pet)
    antes = statistics.mean(v for k, v in tot.items() if "2025-01-01" <= k <= "2025-12-31")
    u = max(t7)
    print("  Ormuz %s: %.1f navios/dia (média de 7 dias), petroleiros %.1f; média de 2025 %.0f"
          % (u, t7[u], p7[u], antes))
    return dict(id="ormuz-travessias", titulo="Travessias diárias de navios no Estreito de Ormuz",
                subtitulo="Número de navios por dia, média móvel de 7 dias; média de 2025: %s navios por dia"
                          % br(antes, 0),
                unidade="int", diario=True, buracoMax=8, fonte="FMI (PortWatch) e FtM",
                link="https://portwatch.imf.org/pages/cb5856222a5b4105adc6ee7e880a1730", rotuloLink="Ver no PortWatch",
                eventos=[dict(em="2026-03-02", rot="Início da guerra")],
                series=[serie("Petroleiros", AZUL, p7, 1, largura=3, rotulo=True),
                        serie("Todos os navios", BRANCO, t7, 1, largura=4, rotulo=True)])


# ================================================================ pedidos de 04/12/2026 (tarde)
# Ordem nova da página: ações, crédito, Fed (com condições financeiras), atividade, emprego,
# inflação, ouro e petróleo.

MINIMA_ACOES = "2026-11-20"         # fechamento mais baixo do S&P 500 e do Nasdaq desde o pico


def grafico_valor_mercado():
    """O gráfico da análise da Nvidia (scripts/nvidia.py), rodado com o dado de hoje. A barra
    semanal da semana corrente é intradia: fica de fora."""
    import nvidia as nv
    g = nv.valor_de_mercado()
    corte = (datetime.date.fromisoformat(HOJE) - datetime.timedelta(days=6)).isoformat()
    for s in g["series"]:
        s["dados"] = [d for d in s["dados"] if d[0] < corte]
        print("  valor de mercado %s, última semana completa %s: US$ %.2f tri"
              % (s["nome"], s["dados"][-1][0], s["dados"][-1][1]))
    g["subtitulo"] = ("US$ trilhões, semanal (só semanas completas); preço vezes as ações em circulação da capa de "
                      "cada balanço")
    return g


def graficos_setores():
    """Índices Nasdaq US Benchmark por indústria (ICB) e o S&P 500, do pico de 06/10 e da mínima
    de 20/11 até o último fechamento comum a todos."""
    s = {nome: fred(sid, False) for sid, nome in [("SP500", "S&P 500")] + cn.SETORES}
    fim = min(max(x) for x in s.values())
    itens = {}
    for chave, base in (("pico", PICO_ACOES), ("min", MINIMA_ACOES)):
        lst = []
        for nome, x in s.items():
            v = cn.variacao(x, base, fim)
            lst.append([nome, round(v, 1), BRANCO if nome == "S&P 500" else (VERMELHO if v < 0 else VERDE)])
        lst.sort(key=lambda i: -i[1])
        itens[chave] = lst
        print("  setores de %s a %s: %s" % (base, fim, ", ".join("%s %+.1f%%" % (a, b) for a, b, _ in lst)))
    return dict(id="acoes-setores", tipo="ranking", sinal=True, unidade="pct1",
                titulo="Ações nos EUA por setor: variação desde o pico de 06/10/2026",
                subtitulo="%%, até %s; índices Nasdaq US Benchmark por indústria (ICB), SOX e chips de IA (PHLX)"
                          % rot_dia(fim),
                fonte="Nasdaq e S&P Dow Jones Indices (via FRED) e FtM", itens=itens["pico"],
                variantes=[dict(rot="desde o pico de 06/10", itens=itens["pico"]),
                           dict(rot="desde a mínima de 20/11", itens=itens["min"],
                                titulo="Ações nos EUA por setor: variação desde a mínima de 20/11/2026")])


def drawdown(px):
    pico, out = 0.0, {}
    for k in sorted(px):
        pico = max(pico, px[k])
        out[k] = 100 * (px[k] / pico - 1)
    return out


def grafico_drawdown():
    """Drawdown: distância do recorde histórico de fechamento, calculada desde 1990."""
    ndx = yahoo("^NDX", "1990-01-01")
    conferir("Nasdaq 100 (Yahoo × FRED, desde 2015)", desde(ndx, "2015-01-01"), fred("NASDAQ100", False), 0.5)
    series = []
    for tk, nome, cor in (("^GSPC", "S&P 500", BRANCO), ("^NDX", "Nasdaq 100", AZUL)):
        dd = drawdown(yahoo(tk, "1990-01-01"))
        u = max(dd)
        print("  drawdown %s %s: %.1f%%; pior desde 2025: %.1f%%"
              % (nome, u, dd[u], min(v for k, v in dd.items() if k >= "2025")))
        series.append(serie(nome, cor, desde(dd, "2025-01-01"), 1, largura=4 if cor == BRANCO else 3, rotulo=True))
    return dict(id="acoes-drawdown", titulo="Drawdown do S&P 500 e do Nasdaq 100",
                subtitulo="%, queda do fechamento diário em relação ao maior fechamento até o dia", unidade="pct1",
                diario=True, buracoMax=6,
                fonte="S&P Dow Jones Indices e Nasdaq (Yahoo Finance, conferido com o FRED) e FtM",
                series=series[::-1])


def _betainc(a, b, x):
    """Beta incompleta regularizada I_x(a, b) (frações contínuas de Lentz)."""
    if x <= 0 or x >= 1:
        return 0.0 if x <= 0 else 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x > (a + 1) / (a + b + 2):
        return 1 - _betainc(b, a, 1 - x)
    tiny, c, d = 1e-300, 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        for num in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
                    -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1 + num * d
            d = 1 / (d if abs(d) > tiny else tiny)
            c = 1 + num / c
            c = c if abs(c) > tiny else tiny
            h *= d * c
        if abs(d * c - 1) < 1e-14:
            break
    return math.exp(lb) * h / a


def _p_t(t, gl):
    """p bicaudal da t de Student."""
    return _betainc(gl / 2, 0.5, gl / (gl + t * t))


def _p_txt(p):
    return "< 0,001" if p < 0.001 else "= " + br(p, 3)


def _ols_robusto(y, x):
    """Regressão simples com erros-padrão convencional, HC1 e HC3 (White), teste de Breusch-Pagan
    (LM = n·R² de e² sobre x, qui-quadrado com 1 g.l.) e Goldfeld-Quandt (terços extremos de x)."""
    n = len(x)
    a, b = _ols_simples(y, x)
    mx = statistics.mean(x)
    sxx = sum((v - mx) ** 2 for v in x)
    e = [yi - a - b * xi for xi, yi in zip(x, y)]
    s2 = sum(v * v for v in e) / (n - 2)
    h = [1 / n + (xi - mx) ** 2 / sxx for xi in x]
    hc0 = sum((xi - mx) ** 2 * ei ** 2 for xi, ei in zip(x, e)) / sxx ** 2
    hc3 = sum((xi - mx) ** 2 * (ei / (1 - hi)) ** 2 for xi, ei, hi in zip(x, e, h)) / sxx ** 2
    out = dict(a=a, b=b, ep=math.sqrt(s2 / sxx), ep_hc1=math.sqrt(hc0 * n / (n - 2)), ep_hc3=math.sqrt(hc3))
    for k in ("", "_hc1", "_hc3"):
        out["p" + k] = _p_t(b / out["ep" + k], n - 2)
    e2 = [v * v for v in e]
    bp = n * _corr(x, e2) ** 2
    out.update(bp=bp, p_bp=math.erfc(math.sqrt(bp / 2)))
    ordem = sorted(range(n), key=lambda i: x[i])
    k = n // 3
    grupos = []
    for idx in (ordem[:k], ordem[-k:]):
        xa, ya = [x[i] for i in idx], [y[i] for i in idx]
        aa, bb = _ols_simples(ya, xa)
        grupos.append(sum((yy - aa - bb * xx) ** 2 for xx, yy in zip(xa, ya)) / (k - 2))
    f = max(grupos) / min(grupos)
    out.update(gq=f, p_gq=min(1.0, 2 * _betainc((k - 2) / 2, (k - 2) / 2, (k - 2) / (k - 2 + (k - 2) * f))))
    return out


def grafico_drawdown_retorno():
    """Um ponto por ano: maior queda dentro do ano (preço, do maior ao menor fechamento posterior,
    partindo do fim do ano anterior) e retorno total do ano (com dividendos, ^SP500TR)."""
    px, tr = yahoo("^GSPC", "1990-01-01"), yahoo("^SP500TR", "1990-01-01")
    anos = sorted({k[:4] for k in tr})
    pontos, xs, ys = [], [], []
    for a in anos[1:]:
        ant = str(int(a) - 1)
        f0p, f0t = max(k for k in px if k[:4] == ant), max(k for k in tr if k[:4] == ant)
        dias = sorted(k for k in px if k[:4] == a)
        f1t = max(k for k in tr if k[:4] == a)
        seq = {f0p: px[f0p]}
        seq.update({k: px[k] for k in dias})
        mdd = min(drawdown(seq).values())
        ret = 100 * (tr[f1t] / tr[f0t] - 1)
        rp = 100 * (px[dias[-1]] / px[f0p] - 1)
        parcial = a == HOJE[:4]
        if not parcial and not 0 <= ret - rp <= 4.5:
            raise RuntimeError("S&P 500 %s: retorno total %.1f%% contra preço %.1f%%: dividendo fora do normal" % (a, ret, rp))
        p = dict(x=round(mdd, 1), y=round(ret, 1), n=a + (" (até %s)" % rot_dia(dias[-1])[:5] if parcial else ""))
        if parcial:
            p.update(destaque=True, rot=a, cor=VERMELHO, nota="%s%%, queda de %s%%" % (br(ret, 1), br(-mdd, 1)))
        else:
            xs.append(mdd)
            ys.append(ret)
            if mdd < -25 or ret < -15 or ret > 30:
                p["rot"] = a
        pontos.append(p)
    a_, b_ = _ols_simples(ys, xs)
    r = _corr(xs, ys)
    inf = _ols_robusto(ys, xs)
    if abs(inf["b"] - b_) > 1e-9:
        raise RuntimeError("drawdown × retorno: inclinação da regressão robusta difere da simples")
    print("  inclinação %.3f; erro-padrão convencional %.3f (p %.4f), HC1 %.3f (p %.4f), HC3 %.3f (p %.4f); "
          "Breusch-Pagan LM %.2f (p %.3f); Goldfeld-Quandt (mais queda × menos queda) F %.2f (p %.3f)"
          % (inf["b"], inf["ep"], inf["p"], inf["ep_hc1"], inf["p_hc1"], inf["ep_hc3"], inf["p_hc3"],
             inf["bp"], inf["p_bp"], inf["gq"], inf["p_gq"]))
    print("  drawdown × retorno total do S&P 500 (%s a %s, %d anos): r = %.2f; retorno = %.1f + %.2f × queda; "
          "mediana da queda %.1f%%" % (anos[1], anos[-2], len(xs), r, a_, b_, statistics.median(xs)))
    pontos.sort(key=lambda q: 1 if q.get("destaque") else 0)
    return dict(id="sp500-drawdown-retorno", tipo="dispersao",
                titulo="S&P 500: maior queda dentro do ano e retorno total do ano",
                subtitulo="%%, um ponto por ano de %s a %s; queda do maior ao menor fechamento no ano; retorno com "
                          "dividendos; em vermelho, %s até agora" % (anos[1], anos[-2], HOJE[:4]),
                fonte="S&P Dow Jones Indices (S&P 500 e S&P 500 Total Return, via Yahoo Finance) e FtM",
                pontoPadrao=dict(cor=AZUL, opacidade=0.8),
                dicaModelo=["{n}", "Maior queda no ano: {x:1}%", "Retorno total: {y:1}%"],
                eixoX=dict(unidade="pct1", rot="Maior queda dentro do ano, %", zero=False),
                eixoY=dict(unidade="pct1", rot="Retorno total do ano, %", zero=False),
                legenda=[dict(rot="Anos completos (%d)" % len(xs), cor=AZUL),
                         dict(rot=HOJE[:4] + " até agora", cor=VERMELHO),
                         dict(rot="Tendência linear (r = %s)" % br(r, 2).replace("-", "−"), cor="linha:" + BRANCO)],
                reta=dict(a=round(a_, 3), b=round(b_, 4), de=round(min(xs), 1), ate=round(max(xs), 1), cor=BRANCO),
                nota=("Reta por mínimos quadrados: retorno = %s + %s × queda. Erro-padrão da inclinação: %s pelo cálculo "
                      "convencional e %s robusto à heterocedasticidade (HC3, White com correção para amostra pequena); "
                      "com ele, a inclinação %s (p %s). Teste de Breusch-Pagan para heterocedasticidade: p = %s."
                      % (br(a_, 1), br(b_, 2), br(inf["ep"], 2), br(inf["ep_hc3"], 2),
                         "segue significativa" if inf["p_hc3"] < 0.05 else "deixa de ser significativa a 5%",
                         _p_txt(inf["p_hc3"]), br(inf["p_bp"], 2))),
                pontos=pontos)


def grafico_vix_ig_revelar():
    """VIX contra o spread do grau de investimento, desenhado até 30/09 e com o botão de animar
    dali em diante (pedido dele: a abertura entre os dois e o VIX indo atrás)."""
    vix, ig = (desde(fred(s, False), "2026-06-01") for s in ("VIXCLS", "BAMLC0A0CM"))
    ks = sorted(set(vix) & set(ig))
    for d in ("2026-09-30", ks[-1]):
        k = max(x for x in ks if x <= d)
        print("  VIX × IG %s: VIX %.1f, spread IG %.2f" % (k, vix[k], ig[k]))
    return mm.direita(dict(
        id="vix-ig-animado", titulo="VIX e spread do grau de investimento nos EUA desde junho de 2026",
        subtitulo="Diário; VIX em pontos; spread em pontos percentuais sobre o Treasury, no eixo da direita",
        unidade="pts", unidade2="pp", diario=True, buracoMax=6, eixo={"zero": False},
        revelar=dict(unidade="Dia", inicio="2026-09-30", animar=250),
        fonte="Cboe e ICE BofA (via FRED: VIXCLS e BAMLC0A0CM) e FtM",
        eventos=[dict(em="2026-09-30", rot="30/09")],
        series=[serie("VIX", BRANCO, {k: vix[k] for k in ks}, 2, largura=3, rotulo=True),
                serie("Spread do grau de investimento", AZUL, {k: ig[k] for k in ks}, 2, largura=4, rotulo=True,
                      dir=True)]))


def grafico_nfci():
    """Índice de condições financeiras do Fed de Chicago: desvios-padrão contra a média desde 1971;
    positivo = mais apertado que a média. Conferência: o NFCI é a média ponderada dos três
    subíndices, então o sinal da variação do NFCI acompanha a soma das variações deles."""
    nfci, anfci = fred("NFCI", False), fred("ANFCI", False)
    sub = {n: fred(s, False) for s, n in (("NFCIRISK", "Risco"), ("NFCICREDIT", "Crédito"),
                                          ("NFCILEVERAGE", "Alavancagem"))}
    u = max(nfci)
    base = max(k for k in nfci if k <= "2026-10-03")
    acima = [k for k, v in sub["Crédito"].items() if v > 0]
    ult_pos = max((k for k in acima if k < "2026-10-01"), default=None)
    print("  NFCI %s: %.3f (era %.3f em %s); ajustado %.3f; risco %.3f, crédito %.3f, alavancagem %.3f; "
          "crédito positivo antes de out/2026 pela última vez em %s"
          % (u, nfci[u], nfci[base], base, anfci[max(anfci)], sub["Risco"][u], sub["Crédito"][u],
             sub["Alavancagem"][u], ult_pos))
    zero = lambda d: mm.linha_fixa("Média desde 1971", CINZA, 0.0, d)                        # noqa: E731
    return dict(id="nfci", titulo="Índice de condições financeiras do Fed de Chicago (NFCI)",
                subtitulo="Desvios-padrão em relação à média desde 1971; acima de zero = condições mais apertadas que "
                          "a média; semanal; faixas cinza = recessões (NBER)",
                unidade="n2", diario=True, buracoMax=10, sombras=cf.recessoes(True),
                fonte="Federal Reserve Bank of Chicago (via FRED: NFCI, ANFCI, NFCIRISK, NFCICREDIT e NFCILEVERAGE)",
                variantes=[
                    dict(rot="NFCI desde 1971", series=[zero(nfci), serie("NFCI", BRANCO, nfci, 3, largura=3,
                                                                          rotulo=True)]),
                    dict(rot="NFCI e ajustado ao ciclo, desde 2024", series=[
                        zero(desde(nfci, "2024-01-01")),
                        serie("Ajustado ao ciclo e à inflação (ANFCI)", AZUL, desde(anfci, "2024-01-01"), 3, largura=3,
                              rotulo=True),
                        serie("NFCI", BRANCO, desde(nfci, "2024-01-01"), 3, largura=4, rotulo=True)]),
                    dict(rot="subíndices, desde 2024", series=[zero(desde(nfci, "2024-01-01"))] + [
                        serie(n, c, desde(sub[n], "2024-01-01"), 3, largura=3, rotulo=True)
                        for n, c in (("Risco", AZUL), ("Crédito", VERMELHO), ("Alavancagem", VERDE))])])


SFFED = "https://www.frbsf.org/wp-content/uploads/"


def _xlsx_linhas(conteudo, aba):
    """Linhas de uma aba de .xlsx só com a biblioteca padrão: [(coluna, valor), ...] por linha."""
    import zipfile
    z = zipfile.ZipFile(io.BytesIO(conteudo))
    ss = [re.sub(r"<[^>]+>", "", x) for x in re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode(), re.S)]
    out = []
    for r in re.findall(r"<row[^>]*>(.*?)</row>", z.read("xl/worksheets/%s.xml" % aba).decode(), re.S):
        cel = {}
        for col, tipo, v in re.findall(r'<c r="([A-Z]+)\d+"[^>]*?(?: t="(\w+)")?[^>]*>(?:<f>.*?</f>)?<v>(.*?)</v>', r):
            cel[col] = ss[int(v)] if tipo == "s" else v
        out.append(cel)
    return out


def grafico_incerteza_juros():
    """Incerteza de mercado sobre o juro curto (Bauer, Lakdawala e Mueller; SF Fed): desvio-padrão
    neutro ao risco da taxa futura, de opções e futuros (SOFR desde out/2022). Diário desde 1990,
    da planilha; conferido contra o CSV do gráfico do site (desde 2020)."""
    linhas = _xlsx_linhas(cf.baixar(SFFED + "market-based-monetary-policy-uncertainty-data.xlsx",
                                    headers={"User-Agent": "Mozilla/5.0"}), "sheet2")
    cab = linhas[0]
    if [cab.get(c) for c in "BCDE"] != ["6 months", "12 months", "18 months", "24 months"]:
        raise RuntimeError("SF Fed, incerteza: colunas mudaram: %s" % cab)
    d0 = datetime.date(1899, 12, 30)
    s = {h: {} for h in ("6", "12", "24")}
    for l in linhas[1:]:
        if "A" not in l:
            continue
        k = (d0 + datetime.timedelta(days=int(float(l["A"])))).isoformat()
        for h, c in (("6", "B"), ("12", "C"), ("24", "E")):
            if l.get(c):
                s[h][k] = float(l[c])
    csv_ = list(csv.DictReader(io.StringIO(cf.baixar(SFFED + "chart1-market-based-monetary-policy-uncertainty.csv",
                                                     headers={"User-Agent": "Mozilla/5.0"}).decode("utf-8-sig"))))
    dif = max(abs(float(r["12 months"]) - s["12"][r["Date"]]) for r in csv_ if r["Date"] in s["12"])
    if dif > 1e-6:
        raise RuntimeError("SF Fed, incerteza: planilha e CSV diferem %.6f" % dif)
    um = s["12"]
    u = max(um)
    pct = 100 * sum(v < um[u] for v in um.values()) / len(um)
    maior = max((k for k in um if um[k] >= um[u] and k < u), default=None)
    print("  incerteza de juros 12 meses %s: %.2f p.p. (percentil %.0f desde 1990; fim de 2025 %.2f; "
          "pico de 2023 %.2f); último dia com valor igual ou maior: %s"
          % (u, um[u], pct, um[max(k for k in um if k <= "2025-12-31")],
             max(v for k, v in um.items() if k[:4] == "2023"), maior))
    return dict(id="sffed-incerteza-juros", titulo="Incerteza do mercado sobre o juro de curto prazo nos EUA",
                subtitulo="Desvio-padrão da taxa de juros curta esperada daqui a 6, 12 e 24 meses, em pontos "
                          "percentuais, implícito em futuros e opções; diário",
                unidade="pp", diario=True, buracoMax=6, sombras=cf.recessoes(True),
                fonte="Federal Reserve Bank of San Francisco (Bauer, Lakdawala e Mueller, 2022; CME) e FtM",
                link="https://www.frbsf.org/research-and-insights/data-and-indicators/market-based-monetary-policy-uncertainty/",
                rotuloLink="Ver no SF Fed",
                variantes=[
                    dict(rot="desde 2024", series=[
                        serie("24 meses", AZUL_CLARO, desde(s["24"], "2024-01-01"), 2, largura=2, rotulo=True),
                        serie("6 meses", AZUL, desde(s["6"], "2024-01-01"), 2, largura=3, rotulo=True),
                        serie("12 meses", BRANCO, desde(um, "2024-01-01"), 2, largura=4, rotulo=True)]),
                    dict(rot="12 meses, desde 1990", series=[
                        mm.linha_fixa("Mediana desde 1990 (%s)" % br(statistics.median(um.values()), 2), CINZA,
                                      round(statistics.median(um.values()), 2), um),
                        serie("12 meses", BRANCO, um, 2, largura=3, rotulo=True)])])


def grafico_proxy_funds():
    """Proxy funds rate do SF Fed: a taxa de fed funds equivalente às condições financeiras (12
    variáveis: juros, hipotecas, spreads). Conferência: a coluna de fed funds efetiva do arquivo
    contra a EFFR do FRED no mesmo dia (tolerância de 0,05)."""
    linhas = list(csv.DictReader(io.StringIO(cf.baixar(SFFED + "proxy-funds-rate-chart1-data.csv",
                                                       headers={"User-Agent": "Mozilla/5.0"}).decode("utf-8-sig"))))
    if set(linhas[0]) != {"Date", "Effective funds rate", "Proxy funds rate"}:
        raise RuntimeError("SF Fed, proxy funds rate: colunas mudaram: %s" % list(linhas[0]))
    proxy = {l["Date"]: float(l["Proxy funds rate"]) for l in linhas if l["Proxy funds rate"]}
    efetiva = {l["Date"]: float(l["Effective funds rate"]) for l in linhas if l["Effective funds rate"]}
    diaria = fred("EFFR", False)
    effr = {}                    # o arquivo é semanal: média dos 7 dias corridos até a data (fim de semana
    for k in efetiva:            # com a taxa do último dia útil), como a série semanal do Fed
        if "2015-01-01" <= k <= max(diaria):
            dias = [(datetime.date.fromisoformat(k) - datetime.timedelta(days=i)).isoformat() for i in range(7)]
            effr[k] = statistics.mean(ultimo_ate(diaria, d) for d in dias)
    comuns = sorted(effr)
    pior = max(comuns, key=lambda k: abs(efetiva[k] - effr[k]))
    if abs(efetiva[pior] - effr[pior]) > 0.05:
        raise RuntimeError("proxy funds rate: fed funds do arquivo %.2f contra EFFR %.2f em %s"
                           % (efetiva[pior], effr[pior], pior))
    u = max(proxy)
    gap = {k: proxy[k] - efetiva[k] for k in proxy if k in efetiva}
    maior = max((k for k in gap if gap[k] >= gap[u] and k < "2026-01-01"), default=None)
    print("  proxy funds rate %s: %.2f%% contra efetiva %.2f%% (diferença %.2f; %d dias conferidos com a EFFR, "
          "maior diferença %.2f); antes de 2026, última vez com diferença igual ou maior: %s"
          % (u, proxy[u], efetiva[u], gap[u], len(comuns), abs(efetiva[pior] - effr[pior]), maior))
    return dict(id="sffed-proxy-funds", titulo="Fed funds efetiva e taxa equivalente às condições financeiras",
                subtitulo="% ao ano, semanal; proxy funds rate = a taxa de fed funds compatível com juros longos, "
                          "hipotecas e spreads de crédito (SF Fed)",
                unidade="%", diario=True, buracoMax=10, sombras=cf.recessoes(True),
                fonte="Federal Reserve Bank of San Francisco (proxy funds rate) e Federal Reserve (via FRED: EFFR)",
                link="https://www.frbsf.org/research-and-insights/data-and-indicators/proxy-funds-rate/",
                rotuloLink="Ver no SF Fed",
                series=[serie("Fed funds efetiva", AZUL, efetiva, 2, largura=3, rotulo=True),
                        serie("Proxy funds rate", BRANCO, proxy, 2, largura=4, rotulo=True)])


def tabela_ouro_periodos(ouro):
    """O ouro e o que costuma movê-lo, em trechos do ano: do recorde a 30/09, outubro, de 31/10 à
    mínima das ações (20/11) e dali até o último dia."""
    tips, dgs2 = fred("DFII10", False), fred("DGS2", False)
    dxy, sp = yahoo("DX-Y.NYB", "2025-12-01"), fred("SP500", False)
    rec = max((k for k in ouro if k >= "2026-01-01"), key=ouro.get)
    fim = min(max(ouro), max(tips), max(dxy), max(sp), max(dgs2))
    trechos = [(rec, "2026-09-30"), ("2026-09-30", "2026-10-30"), ("2026-10-30", MINIMA_ACOES), (MINIMA_ACOES, fim),
               (rec, fim)]
    linhas = []
    for a, b in trechos:
        v = lambda s: (ultimo_ate(s, a), ultimo_ate(s, b))                                   # noqa: E731
        o, t, d, x, y = v(ouro), v(tips), v(dxy), v(sp), v(dgs2)
        r = [100 * (o[1] / o[0] - 1), 100 * (t[1] - t[0]), 100 * (y[1] - y[0]), 100 * (d[1] / d[0] - 1),
             100 * (x[1] / x[0] - 1)]
        cor = lambda w: VERMELHO if w < 0 else VERDE                                        # noqa: E731
        linhas.append([dict(t="%s a %s" % (rot_dia(a), rot_dia(b)), forte=True),
                       dict(t=br(r[0], 1, True) + "%", num=True, cor=cor(r[0]), forte=True),
                       dict(t=br(r[1], 0, True) + " pb", num=True), dict(t=br(r[2], 0, True) + " pb", num=True),
                       dict(t=br(r[3], 1, True) + "%", num=True), dict(t=br(r[4], 1, True) + "%", num=True)])
        print("  ouro %s a %s: ouro %+.1f%%, juro real %+.0f pb, 2 anos %+.0f pb, DXY %+.1f%%, S&P %+.1f%%"
              % (a, b, *r))
    linhas[-1][0]["t"] = "Do recorde até %s" % rot_dia(fim)
    return dict(id="ouro-periodos", tipo="tabela",
                titulo="Ouro, juro real, juro de 2 anos, dólar e S&P 500 desde o recorde do ouro",
                subtitulo="Variação em cada trecho; juros em pontos-base; ouro no futuro do Comex; recorde de "
                          "fechamento em %s" % rot_dia(rec),
                fonte="Comex e ICE (via Yahoo Finance), Federal Reserve e S&P Dow Jones Indices (via FRED) e FtM",
                colunas=[dict(rot="Trecho"), dict(rot="Ouro", num=True), dict(rot="Juro real 10 anos", num=True),
                         dict(rot="Treasury 2 anos", num=True), dict(rot="DXY", num=True),
                         dict(rot="S&P 500", num=True)],
                linhas=linhas)


# Brent: datas conferidas na cronologia da Wikipedia ("2026–present world oil market
# chronology", com citações de Reuters e CNBC) e na CNBC de 21/04/2026. Trocar a cada revisão.
EVENTOS_BRENT = [dict(em="2026-03-02", rot="Início da guerra"),
                 dict(em="2026-04-08", rot="Cessar-fogo"),
                 dict(em="2026-04-13", rot="Bloqueio naval dos EUA"),
                 dict(em="2026-06-24", rot="Petroleiros voltam a Ormuz"),
                 dict(em="2026-07-23", rot="Ataques a petroleiros"),
                 dict(em="2026-09-09", rot="Escalada EUA × Irã"),
                 dict(em="2026-11-03", rot="Midterms"),
                 dict(em="2026-11-10", rot="Trump: guerra perto do fim")]


# ================================================================ ouro: o arcabouço do World Gold Council
# Gold Market Commentary de outubro de 2026 ("Where floor art thou", publicado em 05/11/2026):
# PDF que ele mandou. Números copiados do PDF (tabelas 2 e 3 e limites da figura 1). Trocar a cada edição.
WGC_URL = "https://www.gold.org/goldhub/research/gold-market-commentary-october-2026"
WGC_LIMITES = {"dist": -6.81, "dxy": 1.62, "pos": -1.38}     # figura 1: 30% mais extremos dos meses de baixa
WGC_DATA = "2026-10-28"                                      # data dos indicadores no comentário
WGC_EM_28_10 = {"dist": True, "dxy": True, "pos": False}     # "two of the three conditions are in place"
WGC_FIBONACCI = 3857                                         # retração de 38,2% da alta desde 2015
WGC_HISTORICO = [("Todos os meses de baixa", 24, 3.2, 63), ("Pelo menos 2 das 3 condições", 10, 4.2, 90),
                 ("As 3 condições", 5, 9.8, 100)]
WGC_EPISODIOS = [("out/2008", 28.2), ("mai/2012", 8.4), ("nov/2015", 16.3), ("dez/2016", 8.9), ("set/2022", 9.8)]
WGC_2011 = [("Juro real de 10 anos (TIPS), %", "0,1", "2,6"),
            ("Spread do high yield sobre o Treasury de 10 anos, p.p.", "7,6", "3,3"),
            ("Dólar, câmbio real efetivo (índice)", "82,3", "106"),
            ("Correlação entre ações e títulos, 52 semanas", "−0,6", "0,2"),
            ("Inflação esperada em 10 anos (Fed de Cleveland), %", "1,6", "2,7"),
            ("Risco geopolítico (índice GPR)", "68", "156"),
            ("Compras líquidas dos bancos centrais, toneladas por ano", "~500", "~800"),
            ("Saldo do orçamento dos EUA, % do PIB", "−8", "−6"),
            ("Desemprego nos EUA, %", "9", "4")]
CFTC = ("https://publicreporting.cftc.gov/resource/72hh-3qpy.json?$where=cftc_contract_market_code=%270886"
        "91%27%20AND%20report_date_as_yyyy_mm_dd%3E=%272023-01-01%27&$order=report_date_as_yyyy_mm_dd&$limit=5000")


def _zscore(s, n):
    ks = sorted(s)
    return {ks[i]: (s[ks[i]] - statistics.mean(s[k] for k in ks[i - n + 1:i + 1]))
            / statistics.stdev(s[k] for k in ks[i - n + 1:i + 1]) for i in range(n - 1, len(ks))}


_IND_OURO = {}


def indicadores_ouro(ouro):
    """Réplica das três condições do WGC: ouro contra a média de 200 dias (%), DXY em z-score de 52
    semanas e posição especulativa (gestores + não reportáveis, líquida, sobre o contrato em aberto,
    CFTC, ouro na Comex) em z-score de 52 semanas. Conferência: em 28/10 a réplica tem de dar o
    mesmo quadro que o WGC publicou (duas condições sim, posicionamento não)."""
    if _IND_OURO:
        return _IND_OURO
    o = {k: v for k, v in ouro.items()}
    if min(o) > "2025-01-01":
        o.update({k: v for k, v in yahoo("GC=F", "2024-01-01").items() if k not in o})
    ks = sorted(o)
    mm200 = {ks[i]: statistics.mean(o[k] for k in ks[i - 199:i + 1]) for i in range(199, len(ks))}
    dist = {k: 100 * (o[k] / mm200[k] - 1) for k in mm200}
    dxy = _zscore(yahoo("DX-Y.NYB", "2024-01-01"), 252)
    pos = {}
    for r in json.loads(cf.baixar(CFTC)):
        oi = float(r["open_interest_all"])
        pos[r["report_date_as_yyyy_mm_dd"][:10]] = (
            float(r["m_money_positions_long_all"]) - float(r["m_money_positions_short_all"])
            + float(r["nonrept_positions_long_all"]) - float(r["nonrept_positions_short_all"])) / oi
    if len(pos) < 100:
        raise RuntimeError("CFTC: só %d semanas do ouro" % len(pos))
    zpos = _zscore(pos, 52)
    ind = {"dist": dist, "dxy": dxy, "pos": zpos}
    dispara = lambda c, v: v <= WGC_LIMITES[c] if c != "dxy" else v >= WGC_LIMITES[c]          # noqa: E731
    for c, s in ind.items():
        v = ultimo_ate(s, WGC_DATA)
        if dispara(c, v) != WGC_EM_28_10[c]:
            raise RuntimeError("ouro, condição %s em %s: réplica %.2f não bate com o WGC" % (c, WGC_DATA, v))
    _IND_OURO.update(ind=ind, mm200=mm200, ouro=o, dispara=dispara)
    print("  ouro, réplica do WGC em %s: %s" % (WGC_DATA, ", ".join("%s %.2f" % (c, ultimo_ate(s, WGC_DATA))
                                                                  for c, s in ind.items())))
    return _IND_OURO


def grafico_ouro_200d(ouro):
    i = indicadores_ouro(ouro)
    o, mm200 = desde(i["ouro"], "2025-01-01"), desde(i["mm200"], "2025-01-01")
    env = {k: 0.9 * v for k, v in mm200.items()}
    u = max(o)
    dist = i["ind"]["dist"]
    pior = min((k for k in dist if k >= "2026"), key=dist.get)
    print("  ouro %s: US$ %.0f, média de 200 dias US$ %.0f (%.1f%%); maior distância %.1f%% em %s"
          % (u, o[u], mm200[u], dist[u], dist[pior], pior))
    return dict(id="ouro-200d", titulo="Ouro, média de 200 dias e faixa de 10% abaixo dela",
                subtitulo="US$ por onça, diário (futuro do Comex); linha pontilhada = suporte de Fibonacci apontado "
                          "pelo World Gold Council (US$ %s)" % br(WGC_FIBONACCI, 0).replace(",", "."),
                unidade="usd", diario=True, buracoMax=6, eixo={"zero": False},
                fonte="Comex (via Yahoo Finance), World Gold Council (suporte de Fibonacci) e FtM",
                series=[mm.linha_fixa("Suporte de Fibonacci (WGC)", CINZA, WGC_FIBONACCI, o),
                        serie("10% abaixo da média de 200 dias", VERMELHO, env, 0, largura=2, traco="pontilhado"),
                        serie("Média de 200 dias", AZUL, mm200, 0, largura=3, rotulo=True),
                        serie("Ouro", BRANCO, o, 0, largura=4, rotulo=True)])


def tabela_ouro_condicoes(ouro):
    i = indicadores_ouro(ouro)
    nomes = {"dist": ("Ouro abaixo da média de 200 dias", "%", "abaixo de %s%%"),
             "dxy": ("Dólar (DXY) forte contra as últimas 52 semanas", " desvios", "acima de %s desvios"),
             "pos": ("Posição especulativa em futuros baixa", " desvios", "abaixo de %s desvios")}
    linhas, datas = [], []
    for c in ("dist", "dxy", "pos"):
        s = i["ind"][c]
        u = max(s)
        datas.append(u)
        v0, v1 = ultimo_ate(s, WGC_DATA), s[u]
        sim = i["dispara"](c, v1)
        nome, un, lim = nomes[c]
        linhas.append([dict(t=nome, forte=True), dict(t=lim % br(WGC_LIMITES[c], 2), num=True),
                       dict(t=br(v0, 1 if un == "%" else 2) + un.strip().replace("desvios", ""), num=True),
                       dict(t=br(v1, 1 if un == "%" else 2) + un.strip().replace("desvios", ""), num=True,
                            forte=True),
                       dict(t="sim (%s)" % rot_dia(u)[:5] if sim else "não (%s)" % rot_dia(u)[:5], forte=True,
                            cor=VERDE if sim else VERMELHO)])
        print("  condição %s: 28/10 %.2f, %s %.2f, %s" % (c, v0, u, v1, "dispara" if sim else "não dispara"))
    zp = i["ind"]["pos"]
    mn = min((k for k in zp if k >= "2026-10-01"), key=zp.get)
    print("  posicionamento: mínimo desde outubro %.2f em %s" % (zp[mn], mn))
    return dict(id="ouro-condicoes-piso", tipo="tabela",
                titulo="As três condições do World Gold Council para um piso do ouro",
                subtitulo="Réplica da FtM; limite = 30% mais extremos dos meses de baixa desde 2005 (WGC); desvios = "
                          "desvios-padrão em relação às últimas 52 semanas",
                fonte="World Gold Council (critério e limites), Comex, ICE e CFTC (via Yahoo Finance e CFTC) e FtM",
                link=WGC_URL, rotuloLink="Ler o comentário do WGC",
                colunas=[dict(rot="Condição"), dict(rot="Dispara quando", num=True), dict(rot="Em 28/10", num=True),
                         dict(rot="Hoje", num=True), dict(rot="Disparou")],
                linhas=linhas)


def tabela_ouro_piso_historico():
    linhas = [[dict(t=n, forte=True), dict(t=str(q), num=True), dict(t=br(m, 1) + "%", num=True),
               dict(t="%d%%" % p, num=True)] for n, q, m, p in WGC_HISTORICO]
    linhas += [[dict(t="  " + d, cor=CINZA), dict(t=""), dict(t=br(r, 1) + "%", num=True, cor=CINZA), dict(t="")]
               for d, r in WGC_EPISODIOS]
    return dict(id="ouro-piso-historico", tipo="tabela",
                titulo="Retorno do ouro em 3 meses depois das condições do World Gold Council",
                subtitulo="Meses de tendência de baixa (média de 50 dias abaixo da de 200) desde 2005; em cinza, os "
                          "cinco casos com as três condições",
                fonte="World Gold Council (Gold Market Commentary, outubro de 2026)", link=WGC_URL,
                rotuloLink="Ler o comentário do WGC",
                colunas=[dict(rot="Condição"), dict(rot="Casos", num=True), dict(rot="Mediana em 3 meses", num=True),
                         dict(rot="Positivos", num=True)],
                linhas=linhas)


def tabela_ouro_2011():
    return dict(id="ouro-2011-hoje", tipo="tabela", titulo="Ouro: o quadro de setembro de 2011 e o de outubro de 2026",
                subtitulo="Comparação do World Gold Council entre o pico de 2011, antes de uma queda de vários anos, e "
                          "hoje; dados de 30/09/2011 e 28/10/2026",
                fonte="World Gold Council (Gold Market Commentary, outubro de 2026), com dados da Bloomberg",
                link=WGC_URL, rotuloLink="Ler o comentário do WGC",
                colunas=[dict(rot="Variável"), dict(rot="Set/2011", num=True), dict(rot="Out/2026", num=True)],
                linhas=[[dict(t=a, forte=True), dict(t=b, num=True), dict(t=c, num=True, forte=True)]
                        for a, b, c in WGC_2011])


# ================================================================ montagem

def graficos_eua():
    g = {}
    novembro = cn.fomc()
    g["fed-ativos-juros-pce"] = mm.balanco_fed_pce()
    # atividade
    g["ism-pmi"] = mm.ultimos_5_anos(novembro["pmi"])
    pe = mm.adaptar(json.loads(json.dumps(mm.graficos_ftm_dados("dados/pib-eua.json")["pib-eua-contribuicoes"])))
    for k in ("periodoPadrao", "selecao"):
        pe.pop(k, None)
    pe.update(barra=3, fonte=pe.get("fonte") or "BEA")
    g["pib-eua-contribuicoes"] = mm.ultimos_5_anos(pe, barra=0.8)
    g["pib-eua-investimento-ti"] = mm.adaptar(json.loads(json.dumps(
        mm.graficos_ftm_dados("dados/pib-eua.json")["pib-eua-investimento-ti"])))
    g["construcao-datacenters-fabricas"] = novembro["datacenters"]
    import missao_desequilibrios                              # Coreia e Taiwan: o equipamento da IA importado
    g.update({x["id"]: x for x in missao_desequilibrios.graficos_asia()})
    # emprego
    trab = mm.graficos_ftm_dados("dados/trabalho-eua.json")
    for i in ("eua-seguro-desemprego", "eua-jolts", "eua-payroll-breakeven"):
        g[i] = mm.adaptar(json.loads(json.dumps(trab[i])))
    # pedidos iniciais: eixo até 1.000 mil (o pico da pandemia, 6 milhões, achata o resto);
    # duplo clique no gráfico mostra a escala inteira (pedido dele em 04/12/2026)
    sd = g["eua-seguro-desemprego"]
    iniciais = next(v for v in sd["variantes"] if v["rot"].startswith("Pedidos iniciais, mil"))
    iniciais["limiteEixo"] = 1000
    sd["periodoPadrao"] = "10"
    # JOLTS: taxas de contratação, pedidos de demissão e demissões ao lado das vagas por
    # desempregado (pedido dele em 04/12/2026)
    jo = g["eua-jolts"]
    taxas = {nome: desde(fred(sid), "2000-12") for sid, nome in
             (("JTSHIR", "Contratações"), ("JTSQUR", "Pedidos de demissão"), ("JTSLDR", "Demissões pela empresa"))}
    u = max(taxas["Contratações"])
    print("  JOLTS %s: contratações %.1f%%, pedidos de demissão %.1f%%, demissões %.1f%%"
          % (u, taxas["Contratações"][u], taxas["Pedidos de demissão"][u], taxas["Demissões pela empresa"][u]))
    g["eua-jolts"] = dict({k: v for k, v in jo.items() if k not in ("series", "unidade", "subtitulo")},
                          titulo="Vagas abertas por desempregado e fluxos do mercado de trabalho (JOLTS)",
                          subtitulo="Com ajuste sazonal", sombras=cf.recessoes(), variantes=[
                              dict(rot="vagas abertas por desempregado", unidade=jo["unidade"], series=jo["series"]),
                              dict(rot="taxas de contratação e de demissão, % do emprego", unidade="pct1", series=[
                                  serie(n, c, taxas[n], 1, largura=3 if c != BRANCO else 4, rotulo=True)
                                  for n, c in (("Pedidos de demissão", AZUL), ("Demissões pela empresa", VERMELHO),
                                               ("Contratações", BRANCO))])])
    # desemprego: só o U-3 (pedido dele em 04/12/2026)
    u = novembro["u6"]
    u3 = [x for x in u["variantes"][0]["series"] if "U-3" in x["nome"]]
    if len(u3) != 1:
        raise RuntimeError("desemprego dos EUA: série do U-3 não encontrada")
    g["eua-u3-u6"] = dict({k: v for k, v in u.items() if k != "variantes"}, titulo="Taxa de desemprego (U-3)",
                          subtitulo="% da força de trabalho, com ajuste sazonal", series=u3)
    # inflação
    infl = {x["id"]: x for x in cf.graficos_inflacao(com_ppi=False)}
    g["cpi-cheio-nucleo"] = cpi_com_diferenca(mm.cpi_com_outubro_estimado(infl["cpi-cheio-nucleo"]))
    g["cpi-componentes"] = mm.cpi_componentes_com_outubro_estimado(infl["cpi-componentes"])
    pce = novembro["pce"]
    for grupo in [pce] + pce.get("variantes", []):
        if "series" in grupo:
            grupo["series"] = [x for x in grupo["series"] if "Cleveland" not in x["nome"]]
    g["pce-nucleos"] = pce
    # crédito
    g["treasuries-5-10-30"] = grafico_treasuries_longo()
    credito = {x["id"]: x for x in cf.graficos_credito()}
    sp = credito["spreads-credito"]
    next(v for v in sp["variantes"] if v["rot"] == "High yield")["eixo"] = {"min": 2}
    g["spreads-credito"] = sp
    g["ia-divida"] = credito["ia-divida"]
    g["ia-cds-bloomberg"] = credito["ia-cds-bloomberg"]
    recolorir(g)
    return g


# Cores da paleta oficial (o laranja com verde e os tons fora da paleta não passam no auditor)
CORES = {"pce-nucleos": {"Núcleo do PCE": AZUL, "Supercore (serviços sem energia e moradia)": VERMELHO,
                         "Média aparada do PCE (Dallas)": VERDE}}


def recolorir(g):
    for gid, cores in CORES.items():
        achou = set()
        for v in [g[gid]] + g[gid].get("variantes", []):
            for x in v.get("series") or []:
                if x["nome"] in cores:
                    x["cor"] = cores[x["nome"]]
                    achou.add(x["nome"])
        if achou != set(cores):
            raise RuntimeError("cores: %s sem as séries %s" % (gid, set(cores) - achou))


SECOES = [
    ("Calendário", "calendario-eua", "EUA"),
    ("Mercado de ações", "acoes-queda", None),
    ("", "nvda-valor-mercado", None),
    ("", "vix-spreads", None),
    ("", "fed-fedwatch", None),
    ("Lucros e valuation", "acoes-setores", None),
    ("", "sp500-lucro-esperado", None),
    ("", "sp500-lucro-3t", None),
    ("", "sp500-pl", None),
    ("", "sp500-cape", None),
    ("Mercado de crédito", "vix-ig-animado", None),
    ("", "spreads-hy-rating", None),
    ("", "default-implicito", None),
    ("", "ia-spreads-ig-gs", None),
    ("", "ia-alavancagem-evolucao", None),
    ("", "bis-ia-fx", None),
    ("", "treasuries-5-10-30", None),
    ("Fed", "treasuries-curva", None),
    ("", "pce-acima-meta", None),
    ("Ata do Fed", "fed-ata-trechos", None),
    ("Atividade", "ism-pmi", None),
    ("", "vendas-finais-privadas", None),
    ("", "pib-eua-contribuicoes", None),
    ("", "investimento-tres-booms", None),
    ("", "coreia-cc", None),
    ("", "taiwan-cc", None),
    ("Inflação", "cpi-cheio-nucleo", None),
    ("", "pce-nucleos", None),
    ("", "expectativas-inflacao", None),
    ("Petróleo", "brent", None),
    ("", "ormuz-travessias", None),
    ("Emprego", "eua-payroll-breakeven", None),
    ("", "eua-jolts", None),
    ("", "eua-salario-real", None),
    ("", "eua-u3-u6", None),
    ("Condições financeiras", "nfci", None),
    ("", "sffed-proxy-funds", None),
    ("", "sffed-incerteza-juros", None),
    ("Ouro", "ouro-preco", None),
    ("", "ouro-demanda", None),
    ("", "ouro-200d", None),
    ("", "ouro-condicoes-piso", None),
    ("", "-ouro-texto-final", None),         # só texto (id com "-" = seção sem gráfico)
    ("Bitcoin", "btc-preco", None),
    ("", "btc-mvrv", None),
] + wb.SECOES                                # parte Brasil (wealth_dezembro_brasil.py)


# ================================================================ plano do áudio de 05/12/2026
# Atividade (vendas finais privadas), renda e consumo (ECI, renda disponível e poupança),
# expectativas de inflação, lucro da tecnologia contra o preço, figuras de terceiros (Goldman,
# BIS e Dhaval Joshi) e bitcoin.

def trim_fim(d):
    """Chave trimestral do FRED (mês de início) vira o mês em que o trimestre termina."""
    return {"%s-%02d" % (k[:4], int(k[5:7]) + 2): v for k, v in d.items()}


def grafico_treasuries_longo():
    """Taxas de 5, 10 e 30 anos desde 1962 (o de 30 anos só existe desde 1977), diário, com a média do
    de 10 anos desde 1962 (pedido dele em 05/12/2026: horizonte mais longo)."""
    s5, s10, s30 = (fred(i, False) for i in ("DGS5", "DGS10", "DGS30"))
    media = statistics.mean(s10.values())
    u = max(s10)
    print("  Treasuries %s: 5a %.2f, 10a %.2f, 30a %.2f; média do 10a desde %s: %.2f"
          % (u, s5[max(s5)], s10[u], s30[max(s30)], min(s10)[:4], media))
    return dict(id="treasuries-5-10-30", titulo="Taxas dos títulos do Tesouro americano de 5, 10 e 30 anos",
                subtitulo="%% ao ano, diário, desde 1962 (30 anos desde 1977); pontilhado = média do de 10 anos desde "
                          "1962 (%s%%); faixas cinza = recessões (NBER)" % br(media, 1),
                unidade="%", diario=True, buracoMax=8, periodoPadrao="tudo", sombras=cf.recessoes(True),
                fonte="Federal Reserve (via FRED: DGS5, DGS10 e DGS30) e FtM",
                series=[mm.linha_fixa("Média do 10 anos desde 1962", CINZA, round(media, 2), s10),
                        serie("5 anos", AZUL, s5, 2, largura=2, rotulo=True),
                        serie("30 anos", VERMELHO, s30, 2, largura=2, rotulo=True),
                        serie("10 anos", BRANCO, s10, 2, largura=3, rotulo=True)])


def grafico_vendas_finais():
    nivel = trim_fim(fred("LB0000031Q020SBEA"))
    pib = trim_fim(fred("A191RL1Q225SBEA"))
    ks = sorted(nivel)
    anual = {ks[i]: 100 * ((nivel[ks[i]] / nivel[ks[i - 1]]) ** 4 - 1) for i in range(1, len(ks))}
    u = ks[-1]
    if abs(anual[u] - 5.8) > 0.15 and u == "2026-09":
        raise RuntimeError("vendas finais privadas 3T26: %.2f%%, o BEA publicou 5,8%%" % anual[u])
    print("  vendas finais reais a compradores privados domésticos %s: %.1f%% anualizado (PIB %.1f%%)"
          % (u, anual[u], pib[u]))
    return dict(id="vendas-finais-privadas",
                titulo="Vendas finais reais a compradores privados domésticos e PIB dos EUA",
                subtitulo="Variação sobre o trimestre anterior, anualizada, em %; vendas finais privadas = consumo "
                          "das famílias + investimento fixo privado", unidade="pct1", buracoMax=3, barra=0.8,
                fonte="BEA (via FRED: LB0000031Q020SBEA e A191RL1Q225SBEA) e FtM",
                series=[serie("Vendas finais a compradores privados domésticos", AZUL, desde(anual, "2022-01"), 1,
                              tipo="barra", valores=True),
                        serie("PIB", BRANCO, desde(pib, "2022-01"), 1, largura=4, rotulo=True)])


def grafico_eci():
    sal, ben = (cf.var(trim_fim(fred(s)), 12) for s in ("ECIWAG", "ECIBEN"))
    u = max(sal)
    print("  ECI %s: salários %.2f%%, benefícios %.2f%% em 12 meses" % (u, sal[u], ben[u]))
    return dict(id="eci-salarios-beneficios",
                titulo="Custo do trabalho nos EUA (ECI): salários e benefícios, em 12 meses",
                subtitulo="%; trabalhadores do setor privado; trimestral", unidade="pct1", buracoMax=3,
                sombras=cf.recessoes(), fonte="BLS (via FRED: ECIWAG e ECIBEN) e FtM",
                series=[serie("Benefícios", VERMELHO, desde(ben, "2015-01"), 2, largura=3, rotulo=True),
                        serie("Salários", BRANCO, desde(sal, "2015-01"), 2, largura=4, rotulo=True)])


def grafico_renda_poupanca():
    renda = cf.var(fred("DSPIC96"))
    poup = fred("PSAVERT")
    ur, up = max(renda), max(poup)
    print("  renda disponível real %s: %.2f%% em 12 meses; poupança %s: %.1f%%" % (ur, renda[ur], up, poup[up]))
    return dict(id="renda-poupanca", titulo="Renda disponível real e taxa de poupança das famílias nos EUA",
                subtitulo="Mensal, com ajuste sazonal", buracoMax=2, sombras=cf.recessoes(),
                fonte="BEA (via FRED: DSPIC96 e PSAVERT) e FtM", variantes=[
                    dict(rot="taxa de poupança, % da renda disponível", unidade="pct1", series=[
                        serie("Taxa de poupança", BRANCO, desde(poup, "2015-01"), 1, largura=4, rotulo=True)]),
                    dict(rot="renda disponível real, % em 12 meses", unidade="pct1", series=[
                        mm.linha_fixa("Zero", CINZA, 0.0, desde(renda, "2015-01")),
                        serie("Renda disponível real", AZUL, desde(renda, "2015-01"), 1, largura=4, rotulo=True)])])


def grafico_expectativas():
    def mensal(dd):
        m = {}
        for k, v in dd.items():
            m.setdefault(k[:7], []).append(v)
        return {k: statistics.mean(v) for k, v in m.items() if k < HOJE[:7]}
    f = mensal(fred("T5YIFR", False))
    cl10 = fred("EXPINF10YR")
    u, uc = max(f), max(cl10)
    print("  5y5y %s: %.2f%%; Cleveland 10 anos %s: %.2f%%" % (u, f[u], uc, cl10[uc]))
    return dict(id="expectativas-inflacao",
                titulo="Expectativas de inflação de longo prazo nos EUA: 5y5y e Fed de Cleveland",
                subtitulo="% ao ano, mensal; 5y5y = inflação implícita nos títulos do Tesouro para os 5 anos que "
                          "começam daqui a 5; Cleveland = modelo com juros, inflação e pesquisas, 10 anos",
                unidade="pct1", buracoMax=2, eixo={"zero": False},
                fonte="Federal Reserve e Fed de Cleveland (via FRED: T5YIFR e EXPINF10YR) e FtM",
                series=[mm.linha_fixa("Meta de 2%", CINZA, 2.0, desde(f, "2015-01")),
                        serie("Fed de Cleveland, 10 anos", AZUL, desde(cl10, "2015-01"), 2, largura=3, rotulo=True),
                        serie("5y5y", BRANCO, desde(f, "2015-01"), 2, largura=4, rotulo=True)])


# FactSet Earnings Insight de 04/12/2026: variação desde 30/09/2026. Trocar a cada relatório.
LUCRO_PRECO = [("Tecnologia: lucro esperado no 4º tri", 3.7), ("Tecnologia: preço", -14.4),
               ("S&P 500: lucro esperado em 12 meses", 4.8), ("S&P 500: preço", -3.2)]


def grafico_lucro_preco():
    return dict(id="tec-lucro-preco", tipo="ranking", sinal=True, unidade="pct1",
                titulo="Lucro esperado e preço desde 30/09/2026: setor de tecnologia e S&P 500",
                subtitulo="Variação em %; lucro esperado em dólares pelos analistas (tecnologia: 4º tri de 2026; "
                          "S&P 500: próximos 12 meses)", fonte="FactSet (Earnings Insight de 04/12/2026)",
                itens=[[n, v, VERDE if v >= 0 else VERMELHO] for n, v in LUCRO_PRECO])


FIGURAS = [
    # lucro projetado × PIB real da Yardeni no lugar da série da FactSet (pedido dele em 05/12/2026);
    # imagem copiada do site da Yardeni; trocar a cada atualização
    dict(id="sp500-lucro-esperado", tipo="figura", imagem="assets/wealth-dez/yardeni-lucro-pib.png",
         titulo="Lucro projetado do S&P 500 e PIB real dos EUA: variação em 12 meses",
         subtitulo="%; lucro projetado = média dos lucros por ação esperados pelos analistas para este ano e o "
                   "próximo, no eixo da direita; PIB real no da esquerda; faixas cinza = recessões",
         fonte="LSEG Datastream, Yardeni Research e BEA",
         link="https://yardeni.com/charts", rotuloLink="Ver na Yardeni"),
    # P/L projetado da Yardeni no lugar do feito aqui (pedido dele em 05/12/2026): imagem copiada
    # do site da Yardeni em 04/12/2026; trocar a cada atualização
    dict(id="sp500-pl", tipo="figura", imagem="assets/wealth-dez/yardeni-pl-projetado.png",
         titulo="P/L projetado do S&P 500 desde 1985",
         subtitulo="Preço ÷ lucro operacional esperado para as próximas 52 semanas, semanal; faixas vermelhas = "
                   "mercados de baixa (queda de 20% ou mais); azuis = correções (10% ou mais)",
         fonte="LSEG Datastream, Yardeni Research e Standard & Poor's",
         link="https://yardeni.com/charts/us-stock-market/stock-market-valuation/stock-market-p-e-ratios", rotuloLink="Ver na Yardeni"),
    dict(id="ia-spreads-ig-gs", tipo="figura", imagem="assets/wealth-dez/gs-ia-spreads-ig.png",
         titulo="Spreads do grau de investimento em dólar: empresas de IA e as demais",
         subtitulo="Pontos-base, de jan/2025 a nov/2026", fonte="iBoxx e Goldman Sachs, gráfico publicado no X",
         link="https://x.com/GlobalMktObserv/status/2120973789416628252", rotuloLink="Ver o post (12/11/26)"),
    dict(id="bis-ia-fx", tipo="figura", imagem="assets/wealth-dez/bis-ia-fx.jpg",
         titulo="Títulos e empréstimos em moeda estrangeira das empresas de IA",
         subtitulo="US$ bilhões, por moeda, no 1º semestre de 2024, 2025 e 2026",
         fonte="BIS (BIS Bulletin, 04/12/2026)", link="https://x.com/BIS_org/status/2128809043468636171",
         rotuloLink="Ver o post do BIS"),
    dict(id="ouro-ativos-financeiros", tipo="figura", imagem="assets/wealth-dez/joshi-ouro-ativos.png",
         titulo="Valor de mercado do ouro em proporção de ações, títulos e caixa",
         subtitulo="Desde 1975, escala logarítmica; linha horizontal = média de longo prazo (0,053)",
         fonte="Dhaval Joshi, gráfico publicado no X (20/11/2026)",
         link="https://x.com/DhavalVJoshi/status/2123739651135426811", rotuloLink="Ver o post"),
]


def graficos_bitcoin():
    gs = {x["id"]: x for x in mm.graficos_bitcoin()}
    for i in ("btc-preco", "btc-mvrv"):
        x = gs[i]
        for v in [x] + x.get("variantes", []):
            for sr in v.get("series") or []:
                if sr.get("nome") in ("MVRV", "Bitcoin"):
                    print("  %s %s: %s" % (i, sr["nome"], sr["dados"][-1]))
    # preço no eixo da direita do MVRV em escala log desde out/2010, como na Glassnode (pedido dele em 05/12/2026)
    cm = mm.coinmetrics()
    ini = "2010-10-01"
    mvrv_s = {k: v["mvrv"] for k, v in cm.items() if "mvrv" in v and ini <= k < HOJE}
    preco_s = [[k, round(cm[k]["preco"], 2) if cm[k]["preco"] < 100 else round(cm[k]["preco"], 0)]
               for k in sorted(cm) if "preco" in cm[k] and ini <= k < HOJE]
    mv = gs["btc-mvrv"]
    mv["titulo"] = "Bitcoin: MVRV e preço"
    mv["subtitulo"] = ("Valor de mercado ÷ valor realizado (vezes) e preço em US$ no eixo da direita "
                       "(escala logarítmica); linhas em 3,5 e 1")
    mv["series"] = [
        serie("MVRV", BRANCO, mvrv_s, 2, largura=3, rotulo=True),
        mm.linha_fixa("3,5", VERMELHO, 3.5, mvrv_s),
        mm.linha_fixa("1", AZUL, 1.0, mvrv_s),
        dict(nome="Preço do bitcoin, US$ (eixo da direita)", cor=AZUL_CLARO, dados=preco_s,
             largura=2, rotulo=True, dir=True),
    ]
    mv["unidade2"] = "usd"
    mv["eixo2"] = {"log": True}
    gs["btc-mvrv"] = mm.direita(mv)
    return [gs["btc-preco"], gs["btc-mvrv"]]


def escrever_texto():
    """O .md com uma seção por gráfico (sem prosa): é por ele que o texto e a
    ordem são editados depois. Só é criado se ainda não existir."""
    caminho = os.path.join(RAIZ, "textos", NOME + ".md")
    if not os.path.exists(caminho):
        linhas = ["# " + ASSUNTO, ""]
        for titulo, _, parte in SECOES:
            linhas.append("## " + titulo if titulo else "##")
            if parte:
                linhas.append("parte: " + parte)
            linhas.append("")
        with open(caminho, "w", encoding="utf-8") as f:
            f.write("\n".join(linhas))
        print("criado textos/%s.md" % NOME)
    com = os.path.join(RAIZ, "textos", "comentarios", NOME + ".md")
    if not os.path.exists(com):
        with open(com, "w", encoding="utf-8") as f:
            f.write("# Comentários: %s\n" % ASSUNTO)
        print("criado textos/comentarios/%s.md" % NOME)


def main():
    print("EUA (funções do Relatório de Novembro e da Missão)…")
    g = graficos_eua()
    print("Novos…")
    ouro = ouro_diario()
    for f in (tabela_calendario, grafico_ata, tabela_fedwatch, grafico_prob_dezembro, grafico_tres_booms, grafico_inflacao_implicita,
              grafico_curva, grafico_spread_ig, tabela_notas_ia, tabela_alavancagem_evolucao, grafico_cape, mm.grafico_pl_sp500,
              grafico_lucro_esperado, grafico_lucro_3t, grafico_queda_acoes, grafico_nvidia,
              grafico_volatilidade, grafico_vix, grafico_brent, grafico_ormuz):
        x = f()
        g[x["id"]] = x
    for f in (grafico_pce_acima_meta, grafico_vix_spreads, grafico_salario_real, grafico_valor_mercado,
              graficos_setores, grafico_drawdown, grafico_drawdown_retorno, grafico_vix_ig_revelar, grafico_nfci,
              grafico_proxy_funds, grafico_incerteza_juros):
        x = f()
        g[x["id"]] = x
    for f in (tabela_ouro_piso_historico, tabela_ouro_2011):
        x = f()
        g[x["id"]] = x
    for x in graficos_spreads_rating():
        g[x["id"]] = x
    for f in (grafico_vendas_finais, grafico_eci, grafico_renda_poupanca, grafico_expectativas, grafico_lucro_preco):
        x = f()
        g[x["id"]] = x
    for x in FIGURAS + graficos_bitcoin():
        g[x["id"]] = x
    g["ouro-demanda"] = grafico_demanda_ouro()
    for f in (grafico_juro_real_dolar, grafico_ouro_real, tabela_dias_queda, tabela_ouro_periodos, grafico_ouro_200d,
              tabela_ouro_condicoes, grafico_ouro_preco):
        x = f(ouro)
        g[x["id"]] = x
    # na abertura das ações, só o recorte do grau de investimento (pedido dele em 05/12/2026)
    vs = g["vix-spreads"]
    ig = next(v for v in vs["variantes"] if v["rot"] == "VIX e grau de investimento")
    g["vix-spreads"] = dict({k: v for k, v in vs.items() if k != "variantes"},
                            **{k: v for k, v in ig.items() if k != "rot"},
                            titulo="VIX e spread do grau de investimento nos EUA",
                            subtitulo="VIX em pontos; spread em pontos percentuais sobre o Treasury, no eixo da direita; "
                                      "ICE BofA, diário, desde dez/2023 (limite do FRED)")
    print("Brasil…")
    g.update(wb.graficos())
    faltam = [i for _, i, _ in SECOES if i not in g and not i.startswith("-")]
    if faltam:
        raise SystemExit("gráficos que ninguém gerou: %s" % ", ".join(faltam))
    secoes = []
    for titulo, i, parte in SECOES:
        if i.startswith("-"):
            s = dict(titulo=titulo, texto="", fontes=[], figuras=[], graficos=[])
        else:
            g[i].pop("comentario", None)
            s = dict(titulo=titulo, texto="", fontes=[], figuras=[], graficos=[g[i]])
        if parte:
            s["parte"] = parte
        secoes.append(s)
    doc = dict(atualizado=HOJE, referencia=HOJE, formato="artigo", grupo=GRUPO, assunto=ASSUNTO, marca="wealth",
               fonte="Federal Reserve, Fed de Chicago, Fed de San Francisco, CME, FRED, BEA, BLS, Tesouro dos EUA, "
                     "ICE BofA, FactSet, Robert Shiller, Moody's, SEC, Nasdaq, Yahoo Finance, EIA, FMI (PortWatch), "
                     "Banco Central do Brasil, IBGE, B3, ANBIMA, FGV, S&P Global e Ministério do Trabalho",
               reordenar="dados/ordens/%s.json" % NOME, secoes=secoes)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    print("gravado %s (%.0f KB, %d gráficos)" % (SAIDA, os.path.getsize(SAIDA) / 1024, len(secoes)))
    escrever_texto()
    import aplicar_texto
    if aplicar_texto.aplicar(NOME + ".md", NOME + ".json"):
        raise SystemExit("aplicar_texto avisou de problema (acima)")
    with open(SAIDA, encoding="utf-8") as f:
        ids = [x["id"] for s in json.load(f)["secoes"] for x in s["graficos"]]
    if ids != [i for _, i, _ in SECOES if not i.startswith("-")]:
        raise SystemExit("textos/%s.md fora do lugar: saiu %s" % (NOME, ids))


if __name__ == "__main__":
    main()
