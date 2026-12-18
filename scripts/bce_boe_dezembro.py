#!/usr/bin/env python3
"""
Monta dados/bce-boe-dezembro.json, a análise "18/12/26 - O BCE e o Banco do
Japão sobem juros, o Banco da Inglaterra segura" (pedido dele em 17/12/2026,
refeita em 18/12 para juntar os três bancos centrais e encurtar): o IPC dos
países, os juros dos quatro grandes bancos centrais, o comparador de
comunicados (BCE, Banco da Inglaterra e Banco do Japão), o choque de energia,
a inflação ao produtor e ao consumidor no Japão e o iene contra os juros de 3
meses. Fica em rascunho (fora do PUBLICAR do lps-ftm) até ele liberar. A
versão longa (atividade, IA, governo, placar, condições financeiras) está no
commit fd19187.

Uso:
    python3 scripts/bce_boe_dezembro.py

Só biblioteca padrão. Rodado à mão: é o retrato de uma data.

OS COMUNICADOS NA ÍNTEGRA ficam em insumos/bce-boe-dezembro/ (BCE de
17/12/2026, Banco da Inglaterra da reunião encerrada em 16/12/2026 e, em boj/,
os do Banco do Japão de 2026, extraídos dos PDFs).

AS FONTES E AS CONTAS

  - IPC: BLS (CPI-U, FRED CPIAUCSL), Eurostat (HICP, prc_hicp_minr), ONS (MM23,
    D7G7) e Statistics Bureau do Japão (e-Stat, conferido com a OCDE).
  - Juros: BIS (WS_CBPOL) e taxa de depósito do BCE (FM). As decisões que o BIS
    ainda não trouxe entram pela constante BC_ANUNCIADAS; se a série já tiver a
    data e discordar, o script aborta. A conta "três dos quatro em dez dias"
    é refeita com o BIS desde 1999 (conferir_quatro_altas).
  - Energia: Yahoo (Brent BZ=F e TTF holandês TTF=F), Brent conferido contra o
    EIA (via FRED: DCOILBRENTEU).
  - Japão: CPI (e-Stat) e PPI do Banco do Japão (API). Juros de 3 meses: TIBOR
    diária, do CSV que insumos/bce-boe-dezembro/tibor/extrair_tibor.py monta
    com os PDFs da JBA TIBOR Administration, conferida com a média mensal da
    OCDE (FRED IR3TIB01JPM156N). Dólar-iene diário do Yahoo (JPY=X), conferido
    com o Fed (H.10, DEXJPUS). Diferença EUA menos Japão (2º botão do iene): título
    de 3 meses dos EUA (FRED DTB3) menos a TIBOR, e título de 2 anos dos EUA (FRED
    DGS2, conferido com o CSV diário do Tesouro americano) menos o JGB de 2 anos
    (Ministério das Finanças do Japão, jgbcme_all.csv + jgbcme.csv).
  - Comunicados: decisões de política monetária do BCE (press release), Monetary
    Policy Summary do Banco da Inglaterra e comunicados do Banco do Japão, desde
    2025. Conferência: a direção lida no texto (alta, corte, manutenção) bate com
    o título/decisão de cada página.
"""
import csv
import datetime
import html as html_mod
import io
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import cenario_fomc as cf                                     # noqa: E402
import migracao_europa as me                                  # noqa: E402
import missao_miami as mm                                     # noqa: E402
import mundo_sobe_juros as msj                                # noqa: E402
import wealth_dezembro as wd                                  # noqa: E402

NOME = "bce-boe-dezembro"
SAIDA = os.path.join(RAIZ, "dados", NOME + ".json")
ASSUNTO = "18/12/26 - O BCE e o Banco do Japão sobem juros, o Banco da Inglaterra segura"
GRUPO = "Análise de Cenário"
HOJE = datetime.date.today().isoformat()
INSUMOS = os.path.join(RAIZ, "insumos", NOME)

BRANCO, AZUL, VERMELHO, VERDE = "#FFFFFF", "#4F81BD", "#C0504D", "#9BBB59"
AZUL_ESC, AZUL_CL, VINHO, AMARELO, CINZA = "#1F497D", "#8EB4E3", "#632523", "#FFFF00", "#8a8a86"

serie, fred, br, desde = cf.serie, cf.fred, cf.br, cf.desde

BCE_PR = "https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261217~97b834c192.en.html"
ONS = "https://www.ons.gov.uk/file?uri="
ONS_MM23 = ONS + "/economy/inflationandpriceindices/datasets/consumerpriceindices/current/mm23.csv"

# Decisão anunciada que o BIS (WS_CBPOL) ainda não trouxe: (vigência, taxa, link).
# Trocar a cada decisão nova; quando o BIS alcançar a data, a entrada passa a ser só conferida.
BC_ANUNCIADAS = {"XM": ("2026-12-23", 2.75, BCE_PR),
                 "JP": ("2026-12-21", 1.5, "https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2026/k261218a.pdf")}
INI = "2019-01"

MESES_EN = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def ultimo(s):
    k = max(s)
    return k, s[k]


def a12(s, passos=12):
    """Variação % contra `passos` períodos antes (chaves 'AAAA-MM', mensais ou de fim de trimestre)."""
    out = {}
    for k, v in s.items():
        if len(k) != 7:
            continue
        a = cf.mes_mais(k, -passos)
        if a in s and s[a]:
            out[k] = 100 * (v / s[a] - 1)
    return out


# ================================================================ leitores

_ONS = {}


def ons(url):
    """{CDID: {período: valor}} de um CSV de dataset da ONS. Períodos: 'AAAA' (ano), 'AAAA-MM' (mês)
    e 'AAAA-MM' do último mês do trimestre ('2026 Q3' -> '2026-09')."""
    if url not in _ONS:
        txt = cf.baixar(url, headers=cf.NAVEGADOR).decode("utf-8-sig", "replace")
        linhas = list(csv.reader(io.StringIO(txt)))
        cdids = next(l for l in linhas[:3] if l and l[0] == "CDID")
        out = {c: {} for c in cdids[1:]}
        tri = {c: {} for c in cdids[1:]}
        for l in linhas:
            p = _periodo_ons(l[0] if l else "")
            if not p:
                continue
            destino = tri if "Q" in l[0] else out
            for c, v in zip(cdids[1:], l[1:]):
                v = v.strip()
                if v:
                    try:
                        destino[c][p] = float(v)
                    except ValueError:
                        pass
        for c in out:   # a linha trimestral só entra onde não há a mensal do mesmo mês
            for p, v in tri[c].items():
                out[c].setdefault(p, v)
        _ONS[url] = out
    return _ONS[url]


def _periodo_ons(t):
    t = t.strip()
    if re.fullmatch(r"\d{4}", t):
        return t
    m = re.fullmatch(r"(\d{4}) Q([1-4])", t)
    if m:
        return "%s-%02d" % (m.group(1), 3 * int(m.group(2)))
    m = re.fullmatch(r"(\d{4}) ([A-Z]{3})", t)
    if m and m.group(2) in MESES_EN:
        return "%s-%02d" % (m.group(1), MESES_EN[m.group(2)])
    return None


def es_periodo(t):
    """Período do Eurostat: '2026-Q3' -> '2026-09'; mês e ano ficam como estão."""
    m = re.fullmatch(r"(\d{4})-Q([1-4])", t)
    return "%s-%02d" % (m.group(1), 3 * int(m.group(2))) if m else t


def eurostat(codigo, chaves, **filtros):
    """{chave sem o tempo: {período: valor}}; `chaves` não inclui o tempo (vai por último)."""
    o, _ = me.eurostat(codigo, list(chaves) + ["time"], **filtros)
    out = {}
    for k, v in o.items():
        *c, t = k
        out.setdefault(c[0] if len(c) == 1 else tuple(c), {})[es_periodo(t)] = v
    if not out:
        raise RuntimeError("Eurostat %s sem dados para %r" % (codigo, filtros))
    return out


def bce(chave, inicio="2003"):
    d = mm.bce(chave, inicio)
    if len(d) != 1:
        raise RuntimeError("BCE %s: %d séries" % (chave, len(d)))
    s = list(d.values())[0]
    # trimestres do BCE vêm como '2026-Q4'
    return {es_periodo(k): v for k, v in s.items()}


# ================================================================ 1. juros

def completar(c, s):
    s = dict(s)
    fim = HOJE
    if c in BC_ANUNCIADAS:
        vig, taxa, _ = BC_ANUNCIADAS[c]
        if vig in s and abs(s[vig] - taxa) > 1e-9:
            raise RuntimeError("BIS %s em %s: %.2f, comunicado: %.2f" % (c, vig, s[vig], taxa))
        fim = max(fim, vig)
    d = datetime.date.fromisoformat(max(s)) + datetime.timedelta(days=1)
    velho = s[max(s)]
    while d.isoformat() <= fim:
        iso = d.isoformat()
        s[iso] = BC_ANUNCIADAS[c][1] if c in BC_ANUNCIADAS and iso >= BC_ANUNCIADAS[c][0] else velho
        d += datetime.timedelta(days=1)
    return s


# ================================================================ 2. energia e inflação

def grafico_energia():
    brent, ttf = wd.yahoo("BZ=F", "2024-12-01"), wd.yahoo("TTF=F", "2024-12-01")
    # conferência: o futuro (Yahoo) contra o Brent à vista (EIA) antes da guerra; desde março, com o
    # choque, o à vista chegou a ficar mais de 20% acima do futuro (só impresso)
    spot = fred("DCOILBRENTEU", False)
    antes = lambda s: {k: v for k, v in s.items() if "2025-01-01" <= k <= "2026-02-27"}  # noqa: E731
    wd.conferir("Brent antes da guerra: Yahoo x EIA (FRED)", antes(brent), antes(spot), 5)
    gap = max((k for k in spot if k in brent and k >= "2026-03-01"), key=lambda k: spot[k] / brent[k])
    print("  Brent à vista acima do futuro: máximo de %.0f%% em %s; último à vista %s: %.2f"
          % (100 * (spot[gap] / brent[gap] - 1), gap, max(spot), spot[max(spot)]))
    k0 = "2025-12-31"
    out = []
    for nome, s in (("Brent", brent), ("TTF", ttf)):
        b0 = max(k for k in s if k <= k0)
        i = {k: 100 * v / s[b0] for k, v in s.items() if k >= "2025-06-01"}
        pico = max(i, key=i.get)
        # o Banco da Inglaterra compara o preço de hoje com a média de 15 dias úteis de antes do
        # Relatório de novembro (o corte de dados foi por volta de 21/10)
        jan = [s[k] for k in sorted(s) if k <= "2026-10-21"][-15:]
        k, v = ultimo(s)
        print("  %s %s: %.2f (índice %.1f; pico %.1f em %s); contra a média de 15 dias até 21/10: %+.1f%%"
              % (nome, k, v, i[k], i[pico], pico, 100 * (v / (sum(jan) / 15) - 1)))
        out.append(i)
    return dict(id="energia-brent-ttf", titulo="Petróleo (Brent) e gás natural na Europa (TTF)",
                subtitulo="Índice, 31/12/2025 = 100, fechamento diário, desde junho de 2025",
                unidade="ind", diario=True, buracoMax=6,
                fonte="ICE (futuros de Brent e TTF, via Yahoo Finance); Brent conferido com o EIA (FRED) e FtM",
                series=[mm.linha_fixa("31/12/2025", CINZA, 100.0, out[0]),
                        serie("Gás natural (TTF)", VERMELHO, out[1], 1, largura=2, rotulo=True),
                        serie("Petróleo (Brent)", BRANCO, out[0], 1, largura=3, rotulo=True)])


_HICP = {}


def hicp():
    if not _HICP:
        _HICP["taxa"] = eurostat("prc_hicp_minr", ["coicop18"], geo="EA", unit="RCH_A", sinceTimePeriod="2018-01",
                                 coicop18=["TOTAL"])
    return _HICP


_CPI = {}


def cpi_uk():
    if not _CPI:
        _CPI.update(ons(ONS_MM23))
    return _CPI


# ================================================================ 3. Japão

BOJ = "https://www.boj.or.jp"
BOJ_DEZ = BOJ + "/en/mopo/mpmdeci/mpr_2026/k261218a.pdf"
# CPI do Japão (MIC/Statistics Bureau), série longa mensal, base 2020, no e-Stat. O arquivo é trocado a cada
# divulgação; a conferência abaixo exige o mês esperado.
ESTAT_CPI = "https://www.e-stat.go.jp/stat-search/file-download?statInfId=000032103842&fileKind=1"
BOJ_API = "https://www.stat-search.boj.or.jp/api/v1/getDataCode?format=json&lang=en&db=%s&code=%s&startDate=%s"
# Decisões de juros de dezembro de 2026 (dia do anúncio), para a conta dos quatro bancos centrais
DECISOES_DEZ = {"US": "2026-12-09", "XM": "2026-12-17", "JP": "2026-12-18"}


def a12m(s):
    return {k: v for k, v in a12(s).items() if len(k) == 7}


_CPI_JP = {}


def cpi_jp():
    """{código: {mês: índice}}: 0001 = geral, 0161 = sem alimentos frescos (o "core" do BoJ), 0178 = sem alimentos
    frescos e energia. Conferências: média de 2020 = 100 e a variação em 12 meses do geral bate com a da OCDE
    (FRED JPNCPIALLMINMEI, que vai até 2021)."""
    if not _CPI_JP:
        linhas = list(csv.reader(io.StringIO(cf.baixar(ESTAT_CPI, headers=cf.NAVEGADOR).decode("shift_jis",
                                                                                             "replace"))))
        cods = next(l for l in linhas[:5] if l and "0161" in l)
        col = {c: cods.index(c) for c in ("0001", "0161", "0178")}
        for l in linhas:
            if l and re.fullmatch(r"\d{6}", l[0]):
                for c, i in col.items():
                    if l[i].strip():
                        _CPI_JP.setdefault(c, {})["%s-%s" % (l[0][:4], l[0][4:])] = float(l[i])
        for c, s in _CPI_JP.items():
            media = sum(v for k, v in s.items() if k[:4] == "2020") / 12
            if abs(media - 100) > 0.05:
                raise RuntimeError("CPI do Japão %s: média de 2020 = %.2f" % (c, media))
        oc = a12m(fred("JPNCPIALLMINMEI"))
        nos = a12m(_CPI_JP["0001"])
        comuns = [k for k in oc if k in nos and k >= "2019-01"]
        pior = max(abs(oc[k] - nos[k]) for k in comuns)
        if len(comuns) < 24 or pior > 0.15:
            raise RuntimeError("CPI do Japão x OCDE: %d meses, maior diferença %.2f" % (len(comuns), pior))
        print("  CPI do Japão: até %s; confere com a OCDE em %d meses (maior diferença %.2f)"
              % (max(_CPI_JP["0001"]), len(comuns), pior))
        if max(_CPI_JP["0001"]) < "2026-11":
            raise RuntimeError("CPI do Japão sem novembro de 2026: trocar o arquivo do e-Stat")
    return _CPI_JP


def boj_api(db, codigo, ini="201801"):
    d = json.loads(cf.baixar(BOJ_API % (db, codigo, ini), headers=cf.NAVEGADOR))
    v = d["RESULTSET"][0]["VALUES"]
    out = {}
    for a, b in zip(v["SURVEY_DATES"], v["VALUES"]):
        if b is not None:
            a = str(a)
            out["%s-%s" % (a[:4], a[4:6]) if len(a) == 6 else "%s-%s-%s" % (a[:4], a[4:6], a[6:])] = float(b)
    if not out:
        raise RuntimeError("BoJ %s %s sem dados" % (db, codigo))
    return out


def grafico_japao_inflacao():
    c = cpi_jp()
    cg = boj_api("PR01", "PRCG20_2200000000")           # índice de preços ao produtor, todos os bens
    media = sum(v for k, v in cg.items() if k[:4] == "2020") / 12
    if abs(media - 100) > 0.05:
        raise RuntimeError("PPI do Japão: média de 2020 = %.2f" % media)
    ss = [("Produtor (PPI)", VERMELHO, a12m(cg), 2), ("Consumidor (geral)", AZUL, a12m(c["0001"]), 2),
          ("Consumidor sem alimentos frescos", BRANCO, a12m(c["0161"]), 3),
          ("Consumidor sem alimentos frescos e energia", VERDE, a12m(c["0178"]), 2)]
    ss = [(n, cor, desde(s, INI), l) for n, cor, s, l in ss]
    for n, _, s, _ in ss:
        ks = sorted(s)
        print("  Japão %s %s: %.1f%% (%s: %.1f%%; 12 meses antes: %.1f%%)" % (n, ks[-1], s[ks[-1]], ks[-2],
                                                                            s[ks[-2]], s[ks[-13]]))
    return dict(id="japao-inflacao", titulo="Inflação ao consumidor e ao produtor no Japão",
                subtitulo="% em 12 meses, desde 2019; meta de 2%", unidade="%",
                fonte="Statistics Bureau do Japão (CPI) e Banco do Japão (PPI); FtM",
                series=[mm.linha_fixa("Meta de 2%", CINZA, 2.0, ss[0][2])] +
                       [serie(n, cor, s, 1, rotulo=True, largura=l) for n, cor, s, l in ss])


TIBOR_CSV = os.path.join(INSUMOS, "tibor", "tibor-3m.csv")


def tibor_3m():
    """TIBOR de 3 meses (iene), diário, do CSV que insumos/bce-boe-dezembro/tibor/extrair_tibor.py monta com os PDFs
    da JBA TIBOR Administration. Conferência: desde 2025 a OCDE (FRED IR3TIB01JPM156N) publica a mesma TIBOR no
    último dia útil do mês, e as duas têm de bater; até 2024 a OCDE usava a Euroyen TIBOR (encerrada pela JBA no
    fim de 2024, chegou a ficar negativa), que não entra aqui. O arquivo tem de chegar ao dia da decisão do Banco
    do Japão."""
    with open(TIBOR_CSV, newline="") as f:
        t = {l["data"]: float(l["tibor_3m"]) for l in csv.DictReader(f)}
    oc = fred("IR3TIB01JPM156N")
    fim = {}
    for k in sorted(t):
        fim[k[:7]] = t[k]
    comuns = [m for m in oc if m in fim and m >= "2025-01"]
    pior = max(comuns, key=lambda m: abs(fim[m] - oc[m]))
    dif = abs(fim[pior] - oc[pior])
    if len(comuns) < 22 or dif > 0.005 or max(t) < DECISOES_DEZ["JP"]:
        raise RuntimeError("TIBOR x OCDE: %d meses, pior %s (%.3f pp), último dia %s" % (len(comuns), pior, dif,
                                                                                          max(t)))
    print("  TIBOR 3m: %d dias até %s (%.3f%%); fim de mês x OCDE desde 2025 em %d meses, pior %s (%.4f pp)"
          % (len(t), max(t), t[max(t)], len(comuns), pior, dif))
    tibor_3m.ultimo = t
    return t


def jgb(prazo):
    """Juro do título público japonês (JGB) de `prazo` ('2Y', '10Y'...), diário, do Ministério das Finanças do Japão:
    o histórico (jgbcme_all.csv) mais o mês corrente (jgbcme.csv). Colunas lidas pelo rótulo."""
    base = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
    out = {}
    for arq in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        txt = cf.baixar(base + arq, headers={"User-Agent": "Mozilla/5.0"}).decode("utf-8", "replace")
        cab = None
        for l in csv.reader(io.StringIO(txt)):
            if l and l[0] == "Date":
                cab = l
                continue
            if cab and l and re.match(r"\d{4}/\d+/\d+$", l[0]):
                v = l[cab.index(prazo)]
                if v not in ("", "-"):
                    a, m, d = l[0].split("/")
                    out["%s-%02d-%02d" % (a, int(m), int(d))] = float(v)
    return out


def tesouro_eua(prazo, ano):
    """Curva diária do Tesouro americano (par yield) de um ano, coluna `prazo` ('2 Yr'), lida pelo rótulo."""
    url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
           "%d/all?type=daily_treasury_yield_curve&field_tdr_date_value=%d&page&_format=csv" % (ano, ano))
    ls = list(csv.reader(io.StringIO(cf.baixar(url, headers=cf.NAVEGADOR).decode("utf-8-sig", "replace"))))
    i = ls[0].index(prazo)
    out = {}
    for l in ls[1:]:
        if len(l) > i and l[i]:
            m, d, a = l[0].split("/")
            out["%s-%s-%s" % (a, m, d)] = float(l[i])
    return out


def diferenca(a, b, ini):
    """a - b nos dias em que as duas séries têm dado (os feriados de um país ficam como buraco)."""
    return {k: a[k] - b[k] for k in sorted(a) if k in b and k >= ini}


def grafico_iene_juros():
    """TIBOR de 3 meses e ienes por dólar (Yahoo, fechamento), diários, desde 2025. Conferência: o dólar-iene do Yahoo
    contra o do Fed (H.10) nos dias em comum, desde 2024."""
    j3 = {k: v for k, v in tibor_3m().items() if k >= INI}
    dia = fred("DEXJPUS", False)
    yh = wd.yahoo("JPY=X", "2019-01-01")
    comuns = [k for k in dia if k in yh and k >= "2024-01-01"]
    # O Fed anota o meio-dia de Nova York e o Yahoo, o fechamento no horário da Ásia: em dia agitado a diferença
    # passa de 2%. A conferência olha a mediana dos dias (até 0,3%) e a média do mês (até 0,5%).
    difs = sorted(abs(dia[k] / yh[k] - 1) for k in comuns)
    med = difs[len(difs) // 2]
    mf, my = {}, {}
    for k in comuns:
        mf.setdefault(k[:7], []).append(dia[k])
        my.setdefault(k[:7], []).append(yh[k])
    pior_mes = max(abs(sum(mf[m]) / len(mf[m]) / (sum(my[m]) / len(my[m])) - 1) for m in mf)
    # o Yahoo só fecha o dia seguinte; basta chegar à véspera da decisão do Banco do Japão
    vespera = (datetime.date.fromisoformat(DECISOES_DEZ["JP"]) - datetime.timedelta(days=1)).isoformat()
    if len(comuns) < 300 or med > 0.003 or pior_mes > 0.005 or max(yh) < vespera:
        raise RuntimeError("dólar-iene: Fed x Yahoo, %d dias, mediana %.2f%%, pior mês %.2f%%, último %s"
                           % (len(comuns), 100 * med, 100 * pior_mes, max(yh)))
    print("  dólar-iene Yahoo x Fed: %d dias, mediana %.2f%%, pior dia %.1f%%, pior média mensal %.2f%%"
          % (len(comuns), 100 * med, 100 * difs[-1], 100 * pior_mes))
    # Desde 2025 (pedido dele, 18/12), no formato do gráfico que ele mandou: iene sem inverter, os dois subindo juntos
    ini = "2025-01-01"
    j3 = {k: v for k, v in j3.items() if k >= ini}
    fx = {k: v for k, v in yh.items() if k >= ini}
    # o carry trade do texto: diferença entre o título de 3 meses dos EUA (H.15) e a TIBOR de 3 meses
    tb = fred("DTB3", False)
    if max(tb) < "2026-12-10":
        raise RuntimeError("DTB3 parado em %s" % max(tb))
    for d in ("2024-12-31", "2025-12-31", "2026-07-28", max(fx)):
        kj, kf, kt = (max(x for x in s if x <= d) for s in (tibor_3m.ultimo, yh, tb))
        print("  %s: TIBOR 3m %.2f%% (%s), título de 3 meses dos EUA %.2f%% (%s), diferença %.2f ponto; %.2f ienes "
              "por dólar (%s)" % (d, tibor_3m.ultimo[kj], kj, tb[kt], kt, tb[kt] - tibor_3m.ultimo[kj], yh[kf], kf))
    print("  iene desde 2025: mais forte %.2f em %s, mais fraco %.2f em %s"
          % (min(fx.values()), min(fx, key=fx.get), max(fx.values()), max(fx, key=fx.get)))
    # 2º botão (pedido dele, 18/12, para o leitor ver no cartão a diferença do texto): EUA menos Japão em 3 meses
    # (DTB3 menos TIBOR) e em 2 anos (DGS2 menos JGB de 2 anos do Ministério das Finanças do Japão)
    us2, jp2 = fred("DGS2", False), jgb("2Y")
    tes = tesouro_eua("2 Yr", int(max(us2)[:4]))
    comuns = [k for k in us2 if k in tes]
    pior = max(comuns, key=lambda k: abs(us2[k] - tes[k])) if comuns else None
    if len(comuns) < 150 or abs(us2[pior] - tes[pior]) > 0.005 or max(jp2) < "2026-12-10":
        raise RuntimeError("2 anos EUA: FRED x Tesouro em %d dias, pior %s; JGB 2 anos até %s"
                           % (len(comuns), pior, max(jp2)))
    print("  2 anos EUA: FRED (DGS2) x Tesouro em %d dias de %s, pior diferença %.3f ponto; JGB 2 anos até %s (%.3f%%)"
          % (len(comuns), max(us2)[:4], abs(us2[pior] - tes[pior]), max(jp2), jp2[max(jp2)]))
    # o FRED publica o DGS2 um dia depois do Tesouro: os dias que ainda faltam vêm do próprio Tesouro (já conferido)
    us2.update({k: v for k, v in tes.items() if k > max(us2)})
    d3 = diferenca(tb, tibor_3m.ultimo, "2024-12-01")
    d2 = diferenca(us2, jp2, "2024-12-01")
    # conferência: os números do texto, na precisão em que aparecem (último dia com EUA e Japão juntos até a
    # data; em 18/12 o DTB3 mais recente é o de 16/12). "quase 3,0" = entre 2,85 e 3,0.
    citados = [(d3, "2024-12-31", 3.6, 0.05), (d3, "2025-12-31", 2.5, 0.05), (d3, max(d3), 2.35, 0.01),
               (d2, "2026-02-27", 2.1, 0.05), (d2, max(d2), 2.925, 0.075)]
    for serie_d, dia_, esperado, tol in citados:
        k = max(x for x in serie_d if x <= dia_)
        print("  diferença %s em %s: %.2f ponto (texto: %s)" % ("3 meses" if serie_d is d3 else "2 anos", k,
                                                                 serie_d[k], esperado))
        if abs(serie_d[k] - esperado) > tol + 1e-9:
            raise RuntimeError("diferença em %s: %.3f, o texto diz %s" % (k, serie_d[k], esperado))
    d3 = {k: v for k, v in d3.items() if k >= ini}
    d2 = {k: v for k, v in d2.items() if k >= ini}
    japao = [serie("Juros de 3 meses (TIBOR)", BRANCO, j3, 2, largura=3, rotulo=True),
             dict(serie("Ienes por dólar (dir.)", VERMELHO, fx, 1, largura=2, rotulo=True, dir=True), unidade="ind")]
    return dict(id="iene-juros-3m", titulo="Juros de 3 meses e iene no Japão", unidade="%",
                subtitulo="Diário, desde 2025; ienes por dólar no eixo da direita",
                diario=True, buracoMax=12, periodoPadrao="tudo",
                fonte="JBA TIBOR Administration (TIBOR de 3 meses) e Yahoo Finance; conferidos com a OCDE e o "
                      "Federal Reserve (H.10)",
                unidade2="ind", series=japao, varianteNoSubtitulo=False,
                variantes=[dict(rot="Japão e iene", subtitulo="Diário, desde 2025; ienes por dólar no eixo da direita",
                                series=[dict(s) for s in japao]),   # cópia: engrossar() não pode passar 2 vezes
                           dict(rot="Diferença EUA menos Japão",
                                titulo="Diferença de juros entre os EUA e o Japão", unidade="pp",
                                subtitulo="Diário, desde 2025, em pontos percentuais", unidade2="pp",
                                fonte="Federal Reserve (H.15, via FRED: DTB3 e DGS2; 2 anos conferido com o Tesouro "
                                      "americano), JBA TIBOR Administration e Ministério das Finanças do Japão",
                                series=[serie("3 meses (título dos EUA menos TIBOR)", BRANCO, d3, 2, largura=3,
                                              rotulo=True),
                                        serie("2 anos (título dos EUA menos JGB)", AZUL, d2, 2, largura=2,
                                              rotulo=True)])])


def _juros_quatro():
    bis = msj.bis_cbpol(["US", "XM", "GB", "JP"])
    dfr = {k: v for k, v in bce("FM/D.U2.EUR.4F.KR.DFR.LEV", "2019-01-01").items() if k <= HOJE}
    s = {"US": completar("US", bis["US"]), "XM": completar("XM", dfr), "GB": completar("GB", bis["GB"]),
         "JP": completar("JP", bis["JP"])}
    return s


def conferir_quatro_altas():
    """Desde o euro (1999), qual foi a menor janela em que Fed, BCE, Banco da Inglaterra e Banco do Japão subiram
    juros? Datas de vigência do BIS. Só imprime e confere que dezembro de 2026 teve três dos quatro."""
    url = ("https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.US+XM+GB+JP?startPeriod=1999-01-01"
           "&format=csv")
    s = {}
    for l in csv.DictReader(io.StringIO(cf.baixar(url).decode("utf-8-sig"))):
        v = l["OBS_VALUE"].strip()
        if v and v.lower() != "nan":
            s.setdefault(l["REF_AREA"], {})[l["TIME_PERIOD"]] = float(v)
    for c in s:
        s[c] = completar(c, s[c])
    altas = {}
    for c, d in s.items():
        ks = sorted(d)
        altas[c] = [datetime.date.fromisoformat(b) for a, b in zip(ks, ks[1:]) if d[b] > d[a] + 1e-9]
    janelas = []
    for c0 in altas:
        for d0 in altas[c0]:
            prox = [min((d for d in altas[c] if d >= d0), default=None) for c in altas]
            if None not in prox:
                janelas.append(((max(prox) - d0).days, d0.isoformat(), max(prox).isoformat()))
    janelas.sort()
    print("  quatro altas: menores janelas desde 1999 (vigência) %s" % janelas[:3])
    dez = sorted(c for c in altas if any(d.isoformat()[:7] == "2026-12" for d in altas[c]))
    print("  dezembro de 2026: subiram %s; Banco da Inglaterra, última alta em %s" % (dez, altas["GB"][-1]))
    if dez != ["JP", "US", "XM"] or janelas[0][1][:4] != "2006":
        raise RuntimeError("quatro altas: conta mudou (%s, %s)" % (dez, janelas[0]))
    d = sorted(DECISOES_DEZ.values())
    print("  anúncios de dezembro: de %s a %s (%d dias)" % (d[0], d[-1], (datetime.date.fromisoformat(d[-1]) -
                                                                       datetime.date.fromisoformat(d[0])).days))


def grafico_juros_quatro():
    s = _juros_quatro()
    conferir_quatro_altas()
    nomes = [("US", "Fed (meio da faixa)", AZUL), ("XM", "BCE (depósito)", VERDE),
             ("GB", "Banco da Inglaterra", VERMELHO), ("JP", "Banco do Japão", BRANCO)]
    for c, n, _ in nomes:
        ks = sorted(s[c])
        print("  %s %s: %.3f%%" % (n, ks[-1], s[c][ks[-1]]))
    return dict(id="juros-quatro-bcs", titulo="Taxa de juros do Fed, do BCE, do Banco da Inglaterra e do Banco do "
                                               "Japão",
                subtitulo="% ao ano, diário, desde 2019; altas do BCE e do Banco do Japão a partir da vigência "
                          "(23/12 e 21/12)",
                unidade="%", diario=True, buracoMax=4000, periodoPadrao="tudo",
                fonte="BIS (WS_CBPOL), BCE e Banco do Japão", link=BOJ_DEZ, rotuloLink="Ver o comunicado do Banco do "
                                                                                       "Japão",
                series=[serie(n, cor, cf.degraus(s[c]), 3, largura=3 if c == "JP" else 2, rotulo=True)
                        for c, n, cor in nomes])


def grafico_ipc_paises():
    """IPC em 12 meses (pedido dele, 18/12): EUA (CPI-U), Zona do Euro e Alemanha, França e Itália (HICP, o índice
    harmonizado, para comparar os países), Reino Unido (CPI) e Japão (CPI geral). Conferência: a Zona do Euro
    desta consulta bate com a do HICP usado no resto da análise."""
    p = eurostat("prc_hicp_minr", ["geo"], geo=["EA", "DE", "FR", "IT"], unit="RCH_A", coicop18="TOTAL",
                 sinceTimePeriod="2018-01")
    tot = hicp()["taxa"]["TOTAL"]
    dif = [k for k in tot if k in p["EA"] and abs(tot[k] - p["EA"][k]) > 1e-9]
    if dif:
        raise RuntimeError("HICP da Zona do Euro: duas consultas diferem em %s" % dif[:5])
    ss = {"EUA": (a12m(fred("CPIAUCSL")), AZUL), "Zona do Euro": (p["EA"], BRANCO),
          "Alemanha": (p["DE"], AMARELO), "França": (p["FR"], AZUL_CL), "Itália": (p["IT"], VERDE),
          "Reino Unido": ({k: v for k, v in cpi_uk()["D7G7"].items() if len(k) == 7}, VERMELHO),
          "Japão": (a12m(cpi_jp()["0001"]), VINHO)}
    sr = {}
    for n, (s, cor) in ss.items():
        s = desde(s, INI)
        k = max(s)
        um = cf.mes_mais(k, -12)
        print("  IPC %s %s: %.1f%% (12 meses antes: %.1f%%)" % (n, k, s[k], s.get(um, float("nan"))))
        sr[n] = serie(n, cor, s, 1, largura=3 if n == "Zona do Euro" else 2, rotulo=True)
    meta = mm.linha_fixa("Meta de 2%", CINZA, 2.0, desde(p["EA"], INI))
    todos = [meta] + [sr[n] for n in ss]
    grandes = [meta] + [sr[n] for n in ("EUA", "Zona do Euro", "Reino Unido", "Japão")]
    euro = [meta] + [sr[n] for n in ("Zona do Euro", "Alemanha", "França", "Itália")]
    return dict(id="ipc-paises", titulo="Inflação ao consumidor nos EUA, na Zona do Euro, no Reino Unido e no Japão",
                subtitulo="% em 12 meses, desde 2019; Zona do Euro, Alemanha, França e Itália pelo HICP",
                unidade="%", periodoPadrao="tudo",
                fonte="BLS, Eurostat (HICP), ONS e Statistics Bureau do Japão; FtM", series=todos,
                variantes=[dict(rot="Todos", series=todos),
                           dict(rot="EUA, Zona do Euro, Reino Unido e Japão", series=grandes),
                           dict(rot="Zona do Euro e países", series=euro)])


# ================================================================ 4. comunicados

ECB = "https://www.ecb.europa.eu"
BOE = "https://www.bankofengland.co.uk"
MESES_NOME = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
              "november", "december"]


def _texto(x):
    return re.sub(r"\s+", " ", html_mod.unescape(re.sub(r"<[^>]+>", "", x))).strip()


def _ja_baixados():
    """Comunicado não muda depois de publicado: reaproveita os que já estão no JSON anterior, pelo link."""
    out = {}
    try:
        with open(SAIDA, encoding="utf-8") as f:
            for sec in json.load(f)["secoes"]:
                for g_ in sec["graficos"]:
                    for v in [g_] + g_.get("variantes", []):
                        out.update({c["url"]: c for c in v.get("comunicados", [])})
    except (OSError, ValueError, KeyError):
        pass
    return out


def _referencia(lista, nome):
    """O par padrão: o comunicado novo contra o imediatamente anterior (pedido dele, 17/12; antes era o último na
    mesma direção)."""
    atual, ant = lista[-1], lista[-2]
    print("  %s: %s (%s) contra %s (%s), a reunião anterior" % (nome, atual["data"], atual["direcao"], ant["data"],
                                                               ant["direcao"]))
    return ant["data"]


def _direcao_bce(t):
    m = re.search(r"decided to (raise|lower|reduce|cut|keep)", t)
    return m and {"raise": "alta", "keep": "manutencao"}.get(m.group(1), "corte")


def comunicados_bce():
    """Decisões de política monetária do BCE desde 2025 (o press release de cada reunião). Conferência: a direção
    do 1º parágrafo bate com a do parágrafo das taxas ("will be increased", "decreased", "remain unchanged")."""
    ja = _ja_baixados()
    urls = []
    for ano in (2025, 2026):
        pag = cf.baixar(ECB + "/press/govcdec/mopo/%d/html/index_include.en.html" % ano,
                        headers=cf.NAVEGADOR).decode("utf-8", "replace")
        urls += set(re.findall(r"(ecb\.mp\d{6}~[0-9a-f]+\.en\.html)", pag))
    out = []
    for u in sorted(urls):
        d = re.match(r"ecb\.mp(\d{2})(\d{2})(\d{2})", u)
        iso = "20%s-%s-%s" % d.groups()
        url = ECB + "/press/pr/date/20%s/html/%s" % (d.group(1), u)
        if url in ja:
            out.append(ja[url])
            continue
        pag = cf.baixar(url, headers=cf.NAVEGADOR).decode("utf-8", "replace")
        ps = [_texto(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", pag[pag.find("<main"):], re.S)]
        ini = next(i for i, x in enumerate(ps) if re.fullmatch(r"\d{1,2} [A-Z][a-z]+ 20\d\d", x))
        fim = next(i for i, x in enumerate(ps) if x.startswith(("The President of the ECB will", "Disclaimer")))
        par = [x for x in ps[ini + 1:fim] if x and x != "***"]
        dir1 = _direcao_bce(par[0])
        taxas = next((x for x in par if "deposit facility" in x and "will" in x), "")
        dir2 = ("alta" if "will be increased" in taxas else "corte" if "will be decreased" in taxas
                else "manutencao" if "remain unchanged" in taxas else None)
        if not dir1 or dir1 != dir2:
            raise RuntimeError("BCE %s: direção do 1º parágrafo (%s) difere da das taxas (%s)" % (iso, dir1, dir2))
        out.append(dict(data=iso, url=url, paragrafos=par, direcao=dir1))
    if len(out) < 14 or out[-1]["data"] != "2026-12-17" or out[-1]["direcao"] != "alta":
        raise RuntimeError("BCE: lista de comunicados incompleta (%d, último %s)" % (len(out), out[-1]["data"]))
    print("  BCE: %d comunicados, de %s a %s" % (len(out), out[0]["data"], out[-1]["data"]))
    return dict(rot="BCE", fonte="BCE (decisões de política monetária)", site="BCE", comunicados=out,
                padraoAnterior=_referencia(out, "BCE"))


def comunicados_boe():
    """Monetary Policy Summary do Banco da Inglaterra desde 2025 (a parte de cima da página de cada reunião, antes
    da ata). Conferência: a direção do título da página ("reduced", "maintained", "increased") bate com a do voto
    no 1º parágrafo."""
    ja = _ja_baixados()
    out = []
    for ano in (2025, 2026):
        for mes in MESES_NOME:
            url = BOE + "/monetary-policy-summary-and-minutes/%d/%s-%d" % (ano, mes, ano)
            if url in ja:
                out.append(ja[url])
                continue
            try:
                pag = cf.baixar(url, headers=cf.NAVEGADOR, tentativas=2).decode("utf-8", "replace")
            except RuntimeError:
                continue                                  # mês sem reunião
            tit = _texto(re.search(r"<title>(.*?)</title>", pag, re.S).group(1))
            m = re.search(r"Bank Rate (reduced|maintained|increased)", tit, re.I)
            if not m:
                continue
            dir1 = {"reduced": "corte", "maintained": "manutencao", "increased": "alta"}[m.group(1).lower()]
            pub = re.search(r"Published on\s*(\d{1,2}) (\w+) (20\d\d)", pag)
            iso = "%s-%02d-%02d" % (pub.group(3), MESES_NOME.index(pub.group(2).lower()) + 1, int(pub.group(1)))
            i = pag.find("Monetary Policy Summary, ")
            j = pag.find("<h2", i + 10)
            par = [_texto(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", pag[i:j], re.S)]
            par = [x for x in par if x]
            voto = next(x for x in par if "voted" in x)
            v = re.search(r"voted [^.]*?to (reduce|maintain|increase)", voto)
            dir2 = v and {"reduce": "corte", "maintain": "manutencao", "increase": "alta"}[v.group(1)]
            if dir1 != dir2:
                raise RuntimeError("BoE %s: título (%s) difere do voto (%s)" % (iso, dir1, dir2))
            out.append(dict(data=iso, url=url, paragrafos=par, direcao=dir1))
    out.sort(key=lambda c: c["data"])
    if len(out) < 14 or out[-1]["data"] != "2026-12-17" or out[-1]["direcao"] != "manutencao":
        raise RuntimeError("BoE: lista de comunicados incompleta (%d, último %s)" % (len(out), out[-1]["data"]))
    if not any("5-4" in x or "5–4" in x for x in out[-1]["paragrafos"]):
        raise RuntimeError("BoE: o comunicado de dezembro não traz o placar de 5 a 4")
    print("  BoE: %d comunicados, de %s a %s" % (len(out), out[0]["data"], out[-1]["data"]))
    cinco = [c["data"] for c in out if re.search(r"majority of 5[-–]4", c["paragrafos"][0] + " " +
                                                  next(x for x in c["paragrafos"] if "voted" in x))]
    print("  BoE: placar de 5 a 4 em %d das %d reuniões desde 2025: %s" % (len(cinco), len(out), ", ".join(cinco)))
    return dict(rot="Banco da Inglaterra", fonte="Banco da Inglaterra (Monetary Policy Summary)",
                site="Banco da Inglaterra", comunicados=out, padraoAnterior=_referencia(out, "BoE"))


BOJ_TITULOS = ("Statement on Monetary Policy", "Change in the Guideline for Money Market Operations")


def _paragrafos_boj_html(pag):
    i = pag.find("[START] CONTENT_2")
    j = pag.find("(Reference)", i)
    corpo = re.sub(r"<!--.*?-->", "", pag[i:j], flags=re.S)
    corpo = re.sub(r"</?(li|p|div|ol|ul|h\d|br|table|tr|td)\b[^>]*>", "\n¶\n", corpo)
    return [x for x in (_texto(p) for p in corpo.split("¶")) if x]


def comunicados_boj():
    """Comunicados do Banco do Japão desde 2025. Os de 2025 e o começo de 2026 saem em HTML; os de abril de 2026
    em diante, só em PDF: o texto desses fica em insumos/bce-boe-dezembro/boj/kAAMMDDa.txt (um parágrafo por linha,
    tirado do PDF oficial com extrair_pdf.py, que usa pypdf; o comunicado não muda depois de publicado).
    Direção: pela taxa do call rate no texto contra a do comunicado anterior. Conferências: título "Change in the
    Guideline" se e só se a taxa mudou; a taxa bate com a do BIS uma semana depois do anúncio."""
    bis = completar("JP", msj.bis_cbpol(["JP"])["JP"])
    ja = _ja_baixados()
    itens = {}
    for ano in (2025, 2026):
        pag = cf.baixar(BOJ + "/en/mopo/mpmdeci/state_%d/index.htm" % ano, headers=cf.NAVEGADOR).decode("utf-8",
                                                                                                       "replace")
        for href, tit in re.findall(r'href="(/en/mopo/mpmdeci/(?:state|mpr)_\d{4}/k\d{6}a\.(?:htm|pdf))">([^<]*)',
                                    pag):
            tit = re.sub(r"\s*\[PDF[^\]]*\]\s*$", "", html_mod.unescape(tit).replace("\xa0", " ")).strip()
            if tit in BOJ_TITULOS:
                itens[href] = tit
    out, taxa_ant = [], None
    for href, tit in sorted(itens.items(), key=lambda x: re.search(r"k(\d{6})a", x[0]).group(1)):
        cod = re.search(r"k(\d{6})a", href).group(1)
        iso = "20%s-%s-%s" % (cod[:2], cod[2:4], cod[4:])
        url = BOJ + href
        if url in ja:
            c = ja[url]
        else:
            if href.endswith(".htm"):
                par = _paragrafos_boj_html(cf.baixar(url, headers=cf.NAVEGADOR).decode("utf-8", "replace"))
            else:
                arq = os.path.join(INSUMOS, "boj", "k%sa.txt" % cod)
                if not os.path.exists(arq):
                    raise RuntimeError("BoJ %s: falta %s (rodar insumos/bce-boe-dezembro/boj/extrair_pdf.py)" % (iso, arq))
                with open(arq, encoding="utf-8") as f:
                    par = [x.strip() for x in f if x.strip()]
            c = dict(data=iso, url=url, paragrafos=par)
        m = re.search(r"remain at around ([\d.]+) percent", " ".join(c["paragrafos"]))
        if not m:
            raise RuntimeError("BoJ %s: taxa não achada no texto" % iso)
        taxa = float(m.group(1))
        if taxa_ant is None:
            taxa_ant = bis[max(k for k in bis if k < iso)]
        direcao = "alta" if taxa > taxa_ant + 1e-9 else "corte" if taxa < taxa_ant - 1e-9 else "manutencao"
        if (direcao != "manutencao") != (tit == BOJ_TITULOS[1]):
            raise RuntimeError("BoJ %s: título (%s) não bate com a taxa (%.2f -> %.2f)" % (iso, tit, taxa_ant, taxa))
        depois = (datetime.date.fromisoformat(iso) + datetime.timedelta(days=7)).isoformat()
        if depois in bis and abs(bis[depois] - taxa) > 1e-9:
            raise RuntimeError("BoJ %s: taxa do texto %.2f, BIS em %s %.2f" % (iso, taxa, depois, bis[depois]))
        c["direcao"] = direcao
        out.append(c)
        taxa_ant = taxa
    if len(out) < 14 or out[-1]["data"] != "2026-12-18" or out[-1]["direcao"] != "alta":
        raise RuntimeError("BoJ: lista de comunicados incompleta (%d, último %s)" % (len(out), out[-1]["data"]))
    print("  BoJ: %d comunicados, de %s a %s; altas em %s" % (len(out), out[0]["data"], out[-1]["data"],
                                                             [c["data"] for c in out if c["direcao"] == "alta"]))
    return dict(rot="Banco do Japão", fonte="Banco do Japão (comunicados de política monetária)",
                site="Banco do Japão", comunicados=out, padraoAnterior=_referencia(out, "BoJ"))


def grafico_comunicados():
    """Os três comparadores num cartão só (um slide na apresentação), com um botão por banco central."""
    return dict(id="comunicados-bce-boe", tipo="comunicados",
                titulo="Comparador dos comunicados do BCE, do Banco da Inglaterra e do Banco do Japão",
                subtitulo="Escolha dois comunicados: o que saiu do texto aparece riscado em vermelho, o que entrou, "
                          "em verde", variantes=[comunicados_bce(), comunicados_boe(), comunicados_boj()])


# ================================================================ seções

SECOES = [
    ("Resumo", None),
    ("A inflação nos países", "ipc-paises"),
    ("Os juros", "juros-quatro-bcs"),
    ("O que mudou nos comunicados", "comunicados-bce-boe"),
    ("O motivo é a energia", "energia-brent-ttf"),
    ("O medo dos efeitos de segunda ordem", "japao-inflacao"),
    ("A atividade", None),
    ("O iene", "iene-juros-3m"),
]


def _ids_secao(i):
    return [] if i is None else list(i) if isinstance(i, tuple) else [i]


def _ids_secoes():
    return [x for _, i in SECOES for x in _ids_secao(i)]


def engrossar(grafico):
    """Linhas grossas (pedido dele, 17/12): 7 na série principal (largura 3 no script), 6 nas demais; as linhas
    de referência (tracejadas) ficam como estão."""
    for s in grafico.get("series", []) + [s for v in grafico.get("variantes", []) for s in v.get("series", [])]:
        if s.get("tipo") in ("barra", "faixa", "pontos") or s.get("traco"):
            continue
        s["largura"] = 7 if (s.get("largura") or 2) >= 3 else 6


def ligar_trimestrais(grafico):
    """Série trimestral ou anual num eixo mensal: o app corta a linha em buraco de mais de 1 mês; aqui liga no passo
    da série (3 ou 12 meses)."""
    for s in grafico.get("series", []) + [s for v in grafico.get("variantes", []) for s in v.get("series", [])]:
        ks = [k for k, _ in s["dados"]] if s.get("tipo") not in ("barra",) else []
        if len(ks) < 2 or not all(isinstance(k, str) and len(k) == 7 for k in ks):
            continue
        passos = {(int(b[:4]) - int(a[:4])) * 12 + int(b[5:]) - int(a[5:]) for a, b in zip(ks, ks[1:])}
        if len(passos) == 1 and passos != {1} and "buracoMax" not in s:   # trimestral (3) ou anual (12)
            s["buracoMax"] = passos.pop()


def main():
    g = {}
    passos = [("Inflação", (grafico_ipc_paises,)),
              ("Juros", (grafico_juros_quatro,)),
              ("Comunicados", (grafico_comunicados,)),
              ("Energia", (grafico_energia,)),
              ("Japão", (grafico_japao_inflacao, grafico_iene_juros))]
    for nome, fs in passos:
        print(nome + "…")
        for f in fs:
            x = f()
            g[x["id"]] = x
    faltam = [i for i in _ids_secoes() if i not in g]
    if faltam:
        raise SystemExit("gráficos que ninguém gerou: %s" % ", ".join(faltam))
    for x in g.values():
        ligar_trimestrais(x)
        engrossar(x)
    secoes = [dict(titulo=t, texto="", fontes=[], figuras=[], graficos=[g[x] for x in _ids_secao(i)])
              for t, i in SECOES]
    doc = dict(atualizado=HOJE, referencia=HOJE, formato="artigo", grupo=GRUPO, assunto=ASSUNTO,
               fonte="BCE, Banco da Inglaterra, Banco do Japão, Fed, BIS, Eurostat, ONS, BLS, Statistics Bureau do Japão, "
                     "JBA TIBOR, Ministério das Finanças do Japão, Tesouro americano, OCDE, EIA e Yahoo Finance",
               secoes=secoes)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    print("gravado %s (%.0f KB, %d seções)" % (SAIDA, os.path.getsize(SAIDA) / 1024, len(secoes)))
    import aplicar_texto
    if os.path.exists(os.path.join(RAIZ, "textos", NOME + ".md")):
        if aplicar_texto.aplicar(NOME + ".md", NOME + ".json"):
            raise SystemExit("aplicar_texto avisou de problema (acima)")
        with open(SAIDA, encoding="utf-8") as f:
            ids = [x["id"] for s in json.load(f)["secoes"] for x in s["graficos"]]
        if ids != _ids_secoes():
            raise SystemExit("textos/%s.md fora do lugar: saiu %s" % (NOME, ids))


if __name__ == "__main__":
    main()
