#!/usr/bin/env python3
"""
Monta dados/bce-boe-dezembro.json, a análise "17/12/26 - O BCE sobe juros, o
Banco da Inglaterra segura" (pedido dele em 17/12/2026): as decisões de
dezembro do BCE (alta de 0,25, depósito a 2,75%) e do Banco da Inglaterra
(manutenção em 4% por 5 a 4), o choque de energia, metas e atividade, o boom
de IA nos dados realizados, o gasto do governo com defesa e investimento e o
placar do MPC, com comparadores dos comunicados no topo. No fim, o Banco do
Japão (alta para 1,5% em 18/12/2026): juros dos quatro bancos centrais, IPC dos
países, inflação no Japão, iene e juros de 3 meses e juro real. Fica em
rascunho (fora do PUBLICAR do lps-ftm) até ele liberar.

Uso:
    python3 scripts/bce_boe_dezembro.py

Só biblioteca padrão. Rodado à mão: é o retrato de uma data.

OS COMUNICADOS NA ÍNTEGRA ficam em insumos/bce-boe-dezembro/ (comunicado e
declaração de política monetária do BCE de 17/12/2026; Monetary Policy Summary
e ata do Banco da Inglaterra da reunião encerrada em 16/12/2026). A tabela do
placar confere os nomes dos votos contra o parágrafo da ata.

AS FONTES E AS CONTAS

  - Juros: taxa de depósito do BCE (FM) e Bank Rate do BIS (WS_CBPOL),
    conferidas contra o BIS (desde set/2024, quando ele passa a trazer a de
    depósito) e contra o Banco da Inglaterra (IUDBEDR). A alta do BCE vale a
    partir de 23/12 e entra pela constante BC_ANUNCIADAS; se a série já tiver a
    data e discordar, o script aborta.
  - Energia: Yahoo (Brent BZ=F e TTF holandês TTF=F), Brent conferido contra o
    EIA (via FRED: DCOILBRENTEU).
  - Inflação da Zona do Euro: Eurostat (prc_hicp_minr, variação em 12 meses, e
    prc_hicp_ctr, contribuições). Conferência: a soma das contribuições bate
    com o HICP cheio.
  - Inflação do Reino Unido: ONS (MM23). As contribuições saem dos índices e
    dos pesos anuais pela fórmula de encadeamento em janeiro; conferência: a
    soma bate com o CPI publicado (D7G7), e o núcleo publicado (DKO8) com o
    refeito do índice DKC6.
  - PIB: Eurostat (namq_10_gdp) e ONS (PN2, primeira estimativa trimestral).
    A Zona do Euro sem a Irlanda sai das variações da Zona do Euro e da
    Irlanda, pesadas pelo volume do trimestre anterior (aproximação), e é
    conferida contra o 0,2% citado pelo BCE. Conferências: a variação refeita dos
    níveis bate com a publicada, nos dois.
  - Desemprego: Eurostat (une_rt_m, EA21) e ONS (MGSX, média móvel de 3
    meses, no mês final do trimestre móvel).
  - IA nos dados realizados: valor adicionado por setor (Eurostat namq_10_a10;
    ONS MGDP, mensal, com as contribuições publicadas EDNK/EDNN/EDMY) e
    investimento por ativo (Eurostat namq_10_an6; ONS CXNV e PN2).
  - Governo, nos dados mais recentes: despesa total e investimento (P51G) em % do
    PIB, acumulados em 4 trimestres (Eurostat gov_10q_ggnfa e namq_10_gdp, conferidos
    com o anual gov_10a_main; Reino Unido: ONS KX5Q, mensal, NNBF e YBHA, conferidos
    com o FMI e o KH7R); produção mensal de armas e munições (Eurostat sts_inpr_m,
    C254) e de engenharia civil (sts_copr_m, F42),
    conferidas contra a variação publicada.
  - Japão: CPI do Statistics Bureau (e-Stat, conferido com a OCDE), PPI e
    comunicados do Banco do Japão (API e site), juros de 3 meses da OCDE (FRED),
    dólar-iene do Fed (H.10) conferido com o Yahoo; juros de política do BIS.
  - Comunicados: decisões de política monetária do BCE (press release), Monetary
    Policy Summary do Banco da Inglaterra e comunicados do Banco do Japão, desde
    2025. Conferência: a direção lida no texto (alta, corte, manutenção) bate com o título/decisão de cada página.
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
ASSUNTO = "17/12/26 - O BCE sobe juros, o Banco da Inglaterra segura"
GRUPO = "Análise de Cenário"
HOJE = datetime.date.today().isoformat()
INSUMOS = os.path.join(RAIZ, "insumos", NOME)

BRANCO, AZUL, VERMELHO, VERDE = "#FFFFFF", "#4F81BD", "#C0504D", "#9BBB59"
AZUL_ESC, AZUL_CL, VINHO, AMARELO, CINZA = "#1F497D", "#8EB4E3", "#632523", "#FFFF00", "#8a8a86"

serie, fred, br, desde = cf.serie, cf.fred, cf.br, cf.desde
rot_dia = wd.rot_dia

BCE_PR = "https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261217~97b834c192.en.html"
BCE_IS = ("https://www.ecb.europa.eu/press/press_conference/monetary-policy-statement/2026/html/"
          "ecb.is261217~6ec8abb070.en.html")
BOE_MPS = "https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/december-2026"
ONS_PSF_TME = ("https://www.ons.gov.uk/generator?format=csv&uri=/economy/governmentpublicsectorandtaxes/"
               "publicsectorfinance/timeseries/kx5q/pusf")
ONS = "https://www.ons.gov.uk/file?uri="
ONS_MM23 = ONS + "/economy/inflationandpriceindices/datasets/consumerpriceindices/current/mm23.csv"
ONS_PN2 = ONS + "/economy/grossdomesticproductgdp/datasets/secondestimateofgdp/current/pn2.csv"
ONS_MGDP = ONS + "/economy/grossdomesticproductgdp/datasets/gdpmonthlyestimateuktimeseriesdataset/current/mgdp.csv"
ONS_CXNV = ONS + "/economy/grossdomesticproductgdp/datasets/businessinvestment/current/cxnv.csv"
ONS_MGSX = "https://www.ons.gov.uk/employmentandlabourmarket/peoplenotinwork/unemployment/timeseries/mgsx/lms/data"

# Decisão anunciada que o BIS (WS_CBPOL) ainda não trouxe: (vigência, taxa, link).
# Trocar a cada decisão nova; quando o BIS alcançar a data, a entrada passa a ser só conferida.
BC_ANUNCIADAS = {"XM": ("2026-12-23", 2.75, BCE_PR),
                 "JP": ("2026-12-21", 1.5, "https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2026/k261218a.pdf")}
INI = "2019-01"

# O BCE na declaração de 17/12/2026: "Adjusting for the volatility of Irish GDP, growth slowed to
# 0.2 per cent". Serve só de conferência da conta sem a Irlanda. Trocar a cada reunião.
BCE_PIB_SEM_IRLANDA_3T26 = 0.2
# Trimestres em que a Zona do Euro (geo "EA" do Eurostat) ganhou um país: Croácia e Bulgária.
ENTRADAS_EURO = ("2023-03", "2026-03")

MESES_EN = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def ultimo(s):
    k = max(s)
    return k, s[k]


def tri_rot(k):
    """'2026-09' -> '3T26'."""
    return "%dT%s" % ((int(k[5:7]) - 1) // 3 + 1, k[2:4])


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


def base100(s, k0):
    return {k: 100 * v / s[k0] for k, v in s.items() if k >= k0}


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


def boe_mensal(codigo, ini="01/Jan/2018"):
    return {k[:7]: v for k, v in msj.boe(codigo, ini).items()}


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


def conferir_diario(nome, a, b, ini="2019-01-01"):
    comuns = [k for k in a if k in b and k >= ini]
    erros = [k for k in comuns if abs(a[k] - b[k]) > 1e-6]
    if len(comuns) < 300 or len(erros) > 3:
        raise RuntimeError("%s: %d dias em comum, %d diferentes (%s)" % (nome, len(comuns), len(erros), erros[:5]))
    print("  %s: %d dias iguais de %d" % (nome, len(comuns) - len(erros), len(comuns)))


def grafico_juros():
    bis = msj.bis_cbpol(["XM", "GB"])
    # o BIS traz para a Zona do Euro a taxa de refinanciamento até set/2024 e a de depósito depois
    # (quando o BCE passou a sinalizar pela de depósito): a série do gráfico é a de depósito do próprio
    # BCE, conferida contra o BIS desde 18/09/2024
    dfr = {k: v for k, v in bce("FM/D.U2.EUR.4F.KR.DFR.LEV", "2019-01-01").items() if k <= HOJE}
    conferir_diario("BCE depósito: BCE (FM) x BIS", dfr, bis["XM"], "2024-09-18")
    conferir_diario("Bank Rate: BIS x BoE (IUDBEDR)", bis["GB"], msj.boe("IUDBEDR", "01/Jan/2019"))
    xm, gb = completar("XM", dfr), completar("GB", bis["GB"])
    for n, s in (("BCE", xm), ("BoE", gb)):
        ks = sorted(s)
        mud = [(b, s[b] - s[a]) for a, b in zip(ks, ks[1:]) if abs(s[b] - s[a]) > 1e-9]
        print("  %s %s: %.2f%%; últimas mudanças %s" % (n, ks[-1], s[ks[-1]], mud[-3:]))
    return dict(id="juros-bce-boe", titulo="Taxa de juros do BCE e do Banco da Inglaterra",
                subtitulo="% ao ano, diário, desde 2019; BCE = taxa de depósito, com a alta de 17/12 a partir de 23/12",
                unidade="%", diario=True, buracoMax=4000, periodoPadrao="tudo",
                fonte="BCE e Banco da Inglaterra, conferidos com o BIS", link=BCE_PR, rotuloLink="Ver o comunicado do BCE",
                series=[serie("BCE (depósito)", AZUL, cf.degraus(xm), 2, largura=3, rotulo=True),
                        serie("Banco da Inglaterra (Bank Rate)", VERMELHO, cf.degraus(gb), 2, largura=3,
                              rotulo=True)])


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
                                 coicop18=["TOTAL", "TOT_X_NRG_FOOD", "NRG", "ELC_GAS", "FUEL", "SERV", "FOOD",
                                           "IGD_NNRG"])
        _HICP["contrib"] = eurostat("prc_hicp_ctr", ["coicop18"], geo="EA", unit="PC_PNT", sinceTimePeriod="2018-01",
                                    coicop18=["NRG", "FOOD", "IGD_NNRG", "SERV"])
    return _HICP


COMPONENTES = [("SERV", "Serviços", AZUL), ("IGD_NNRG", "Bens industriais sem energia", VERDE),
               ("FOOD", "Alimentos, bebidas e fumo", AZUL_CL), ("NRG", "Energia", VERMELHO)]


def grafico_hicp_contribuicoes():
    h = hicp()
    tot, c = h["taxa"]["TOTAL"], h["contrib"]
    meses = [m for m in sorted(tot) if all(m in c[x] for x, _, _ in COMPONENTES) and m >= INI]
    pior = max(abs(sum(c[x][m] for x, _, _ in COMPONENTES) - tot[m]) for m in meses)
    if pior > 0.12:
        raise RuntimeError("HICP: soma das contribuições difere do cheio em %.2f p.p." % pior)
    m = meses[-1]
    print("  HICP %s: %.1f%%; contribuições %s (soma confere, maior diferença %.2f)"
          % (m, tot[m], {x: c[x][m] for x, _, _ in COMPONENTES}, pior))
    series = [serie(n, cor, {k: c[x][k] for k in meses}, 2, tipo="barra") for x, n, cor in COMPONENTES]
    series.append(serie("HICP cheio", BRANCO, {k: tot[k] for k in meses}, 1, largura=3, rotulo=True))
    return dict(id="hicp-contribuicoes", titulo="Contribuição de cada componente para a inflação da Zona do Euro (HICP)",
                subtitulo="Barras = contribuição em p.p.; linha = HICP cheio, % em 12 meses; desde 2019",
                unidade="%", barra=1, fonte="Eurostat (HICP: prc_hicp_ctr e prc_hicp_minr) e FtM",
                series=series)


_CPI = {}


def cpi_uk():
    if not _CPI:
        _CPI.update(ons(ONS_MM23))
    return _CPI


# (nome, índice, peso); serviços = 1000 - bens industriais (A9F2) - alimentos, bebidas e fumo (A9EW)
UK_COMP = [("Serviços", "D7F5", None, AZUL), ("Bens industriais sem energia", "DK9J", "A9ER", VERDE),
           ("Alimentos, bebidas e fumo", "DK9O", "A9EW", AZUL_CL), ("Energia", "DK9T", "A9F3", VERMELHO)]


def grafico_cpi_uk_contribuicoes():
    d = cpi_uk()
    tot = d["D7BT"]

    def peso(cod, ano):
        if cod is None:
            return 1000 - d["A9F2"][ano] - d["A9EW"][ano]
        return d[cod][ano]
    # conferência dos pesos: serviços pelo complemento = serviços pelo total menos bens (A9FU - A9ER)
    a = HOJE[:4]
    if abs(peso(None, a) - (d["A9FU"][a] - d["A9ER"][a])) > 0.01:
        raise RuntimeError("pesos do CPI: serviços %.2f contra %.2f" % (peso(None, a), d["A9FU"][a] - d["A9ER"][a]))
    contrib = {n: {} for n, _, _, _ in UK_COMP}
    for m in sorted(tot):
        if m < INI or len(m) != 7:
            continue
        ano, mp = m[:4], cf.mes_mais(m, -12)
        y, y1 = int(ano), str(int(ano) - 1)
        jan, jan1 = "%s-01" % ano, "%s-01" % y1
        if mp not in tot or jan not in tot or jan1 not in tot:
            continue
        ws = {n: peso(w, ano) for n, _, w, _ in UK_COMP}
        ws1 = {n: peso(w, y1) for n, _, w, _ in UK_COMP}
        s0, s1 = sum(ws.values()), sum(ws1.values())
        for n, i, _, _ in UK_COMP:
            I = d[i]
            v = (ws[n] / s0) * (tot[jan] / tot[mp]) * (I[m] / I[jan] - 1) + \
                (ws1[n] / s1) * (tot[jan1] / tot[mp]) * (I[jan] - I[mp]) / I[jan1]
            contrib[n][m] = 100 * v
    meses = sorted(contrib["Energia"])
    pub = d["D7G7"]
    pior = max(abs(sum(contrib[n][m] for n in contrib) - pub[m]) for m in meses)
    if pior > 0.15:
        raise RuntimeError("CPI do Reino Unido: soma das contribuições difere do publicado em %.2f p.p." % pior)
    m = meses[-1]
    print("  CPI UK %s: %.1f%%; contribuições %s (soma confere, maior diferença %.2f)"
          % (m, pub[m], {n: round(contrib[n][m], 2) for n in contrib}, pior))
    series = [serie(n, cor, contrib[n], 2, tipo="barra") for n, _, _, cor in UK_COMP]
    series.append(serie("CPI cheio", BRANCO, {k: pub[k] for k in meses}, 1, largura=3, rotulo=True))
    return dict(id="cpi-uk-contribuicoes",
                titulo="Contribuição de cada componente para a inflação do Reino Unido (CPI)",
                subtitulo="Barras = contribuição em p.p.; linha = CPI cheio, % em 12 meses; desde 2019",
                unidade="%", barra=1, fonte="ONS (CPI, MM23) e FtM",
                nota="Contribuições calculadas pela FtM com os índices e os pesos anuais da ONS (encadeamento em "
                     "janeiro); a soma bate com o CPI publicado.",
                series=series)


def grafico_energia_familias():
    h = hicp()["taxa"]
    d = cpi_uk()
    ea = [("ELC_GAS", "Eletricidade e gás", VERMELHO), ("FUEL", "Combustíveis de veículos", AZUL),
          ("NRG", "Energia total", BRANCO)]
    uk = [("DK9U", "Eletricidade e gás", VERMELHO), ("DKC4", "Combustíveis de veículos", AZUL),
          ("DK9T", "Energia total", BRANCO)]
    v_ea, v_uk = [], []
    for c, n, cor in ea:
        s = desde(h[c], "2021-01")
        print("  HICP %s %s: %.1f%%" % (n, max(s), s[max(s)]))
        v_ea.append(serie(n, cor, s, 1, rotulo=True, largura=3 if cor == BRANCO else 2))
    for c, n, cor in uk:
        s = desde(a12(d[c]), "2021-01")
        print("  CPI UK %s %s: %.1f%%" % (n, max(s), s[max(s)]))
        v_uk.append(serie(n, cor, s, 1, rotulo=True, largura=3 if cor == BRANCO else 2))
    return dict(id="energia-familias", titulo="Inflação da energia para as famílias",
                subtitulo="% em 12 meses, desde 2021", unidade="%",
                fonte="Eurostat (HICP) e ONS (CPI); FtM",
                series=v_ea,
                variantes=[dict(rot="Zona do Euro", series=v_ea, fonte="Eurostat (HICP, prc_hicp_minr)"),
                           dict(rot="Reino Unido", series=v_uk, fonte="ONS (CPI, MM23) e FtM")])


# ================================================================ 3. metas e atividade

def grafico_inflacao_meta():
    h = hicp()["taxa"]
    d = cpi_uk()
    nucleo = a12(d["DKC6"])
    comuns = [m for m in d["DKO8"] if m in nucleo and m >= INI]
    pior = max(abs(round(nucleo[m], 1) - d["DKO8"][m]) for m in comuns)
    if pior > 0.11:
        raise RuntimeError("núcleo do CPI: refeito do índice difere do publicado em %.2f" % pior)
    print("  núcleo CPI UK: DKO8 = refeito do DKC6 (maior diferença %.2f)" % pior)
    mensal = lambda s: {k: v for k, v in desde(s, INI).items() if len(k) == 7}  # noqa: E731
    ss = [("Zona do Euro: HICP", AZUL, desde(h["TOTAL"], INI), 3), ("Zona do Euro: núcleo", AZUL_CL,
                                                                     desde(h["TOT_X_NRG_FOOD"], INI), 2),
          ("Reino Unido: CPI", VERMELHO, mensal(d["D7G7"]), 3), ("Reino Unido: núcleo", VINHO,
                                                                     mensal(d["DKO8"]), 2)]
    for n, _, s, _ in ss:
        print("  %s %s: %.1f%%" % (n, max(s), s[max(s)]))
    return dict(id="inflacao-meta", titulo="Inflação e núcleo na Zona do Euro e no Reino Unido",
                subtitulo="% em 12 meses, desde 2019; núcleo = sem energia, alimentos, bebidas e fumo; meta de 2% "
                          "nos dois",
                unidade="%", fonte="Eurostat (HICP) e ONS (CPI)",
                series=[mm.linha_fixa("Meta de 2%", CINZA, 2.0, ss[0][2])] +
                       [serie(n, cor, s, 1, rotulo=True, largura=l) for n, cor, s, l in ss])


_PIB = {}


def pib():
    if not _PIB:
        g = eurostat("namq_10_gdp", ["geo", "na_item", "unit"], geo=["EA", "IE", "DE", "FR", "IT", "ES"],
                     s_adj="SCA", na_item=["B1GQ", "P31_S14"], unit=["CLV20_MEUR", "CLV_PCH_PRE"],
                     sinceTimePeriod="2018-Q1")
        _PIB["es"] = g
        _PIB["uk"] = ons(ONS_PN2)
    return _PIB


def qoq(s):
    out = {}
    for k, v in s.items():
        if len(k) != 7:
            continue
        a = cf.mes_mais(k, -3)
        if a in s:
            out[k] = 100 * (v / s[a] - 1)
    return out


def pib_series():
    p = pib()
    g, uk = p["es"], p["uk"]
    ea_n, ie_n = g[("EA", "B1GQ", "CLV20_MEUR")], g[("IE", "B1GQ", "CLV20_MEUR")]
    ea_pub, ie_pub = g[("EA", "B1GQ", "CLV_PCH_PRE")], g[("IE", "B1GQ", "CLV_PCH_PRE")]
    # "EA" tem composição variável: o nível salta quando um país entra (Croácia, 1T23; Bulgária, 1T26)
    ref = qoq(ea_n)
    pior = max(abs(ref[k] - ea_pub[k]) for k in ref if k in ea_pub and k >= INI and k not in ENTRADAS_EURO)
    if pior > 0.06:
        raise RuntimeError("PIB da Zona do Euro: refeito dos níveis difere do publicado em %.2f" % pior)
    # sem a Irlanda: a variação publicada de cada um, pesada pelo nível do trimestre anterior
    sem_ie = {}
    for k in ea_pub:
        a = cf.mes_mais(k, -3)
        if k in ie_pub and a in ea_n and a in ie_n:
            sem_ie[k] = (ea_pub[k] * ea_n[a] - ie_pub[k] * ie_n[a]) / (ea_n[a] - ie_n[a])
    if abs(round(sem_ie["2026-09"], 1) - BCE_PIB_SEM_IRLANDA_3T26) > 0.11:
        raise RuntimeError("PIB sem a Irlanda no 3T26: %.2f contra %.1f do BCE" % (sem_ie["2026-09"],
                                                                                   BCE_PIB_SEM_IRLANDA_3T26))
    uk_pub, uk_ref = uk["IHYQ"], qoq(uk["ABMI"])
    pior_uk = max(abs(round(uk_ref[k], 1) - uk_pub[k]) for k in uk_ref if k in uk_pub and k >= INI)
    if pior_uk > 0.11:
        raise RuntimeError("PIB do Reino Unido: refeito do ABMI difere do IHYQ em %.2f" % pior_uk)
    print("  PIB: Zona do Euro refeita confere (%.2f), Reino Unido confere (%.2f); 3T26: ZE %.1f, ZE sem Irlanda "
          "%.2f, RU %.1f" % (pior, pior_uk, ea_pub["2026-09"], sem_ie["2026-09"], uk_pub["2026-09"]))
    return ea_pub, sem_ie, uk_pub


def grafico_pib_trimestral():
    ea, sem_ie, uk = pib_series()
    ks = [k for k in sorted(uk) if len(k) == 7 and "2024-03" <= k and k in ea]
    idx = {k: i for i, k in enumerate(ks)}
    ss = [("Zona do Euro", AZUL, ea), ("Zona do Euro sem a Irlanda", AZUL_CL, sem_ie), ("Reino Unido", VERMELHO, uk)]
    return dict(id="pib-ea-uk", titulo="PIB da Zona do Euro e do Reino Unido por trimestre",
                subtitulo="Variação % contra o trimestre anterior, com ajuste sazonal",
                categorias=[tri_rot(k) for k in ks], unidade="pct1", valores=True, agrupadas=True, barra=0.8,
                fonte="Eurostat (namq_10_gdp) e ONS (primeira estimativa do 3T26); FtM",
                nota="Zona do Euro sem a Irlanda: calculada pela FtM com a variação da Zona do Euro e a da Irlanda, "
                     "pesadas pelo volume do trimestre anterior (uma aproximação).",
                series=[serie(n, cor, {idx[k]: s[k] for k in ks}, 2, tipo="barra") for n, cor, s in ss])


def grafico_pib_paises():
    g = pib()["es"]
    _, _, uk = pib_series()
    k = "2026-09"
    nomes = [("ES", "Espanha"), ("EA", "Zona do Euro"), ("DE", "Alemanha"), ("IT", "Itália"), ("FR", "França")]
    itens = [[n, round(g[(c, "B1GQ", "CLV_PCH_PRE")][k], 1), BRANCO if c == "EA" else AZUL] for c, n in nomes]
    itens.append(["Reino Unido", uk[k], VERMELHO])
    itens.sort(key=lambda x: -x[1])
    ie = g[("IE", "B1GQ", "CLV_PCH_PRE")]
    print("  PIB 3T26: %s; Irlanda %.1f (2T %.1f, 1T %.1f)" % (itens, ie[k], ie["2026-06"], ie["2026-03"]))
    return dict(id="pib-paises-3tri", tipo="ranking", unidade="pct1", sinal=True,
                titulo="PIB no 3º trimestre de 2026, por país",
                subtitulo="Variação % contra o 2º trimestre, com ajuste sazonal",
                fonte="Eurostat (namq_10_gdp) e ONS",
                nota="A Irlanda (%s%% no 3º trimestre, %s%% no 2º e %s%% no 1º) fica de fora: o PIB dela oscila com a "
                     "contabilidade das multinacionais." % (br(ie[k], 1, True), br(ie["2026-06"], 1, True),
                                                             br(ie["2026-03"], 1, True)),
                itens=itens)


def grafico_desemprego():
    ea = eurostat("une_rt_m", ["geo"], geo="EA21", s_adj="SA", age="TOTAL", sex="T", unit="PC_ACT",
                  sinceTimePeriod=INI)["EA21"]
    j = json.loads(cf.baixar(ONS_MGSX, headers=cf.NAVEGADOR))
    uk = {}
    for x in j["months"]:
        m = re.fullmatch(r"(\d{4}) ([A-Z]{3})-([A-Z]{3})", x["label"])
        if not m or not x["value"]:
            continue
        a, m1, m3 = int(m.group(1)), MESES_EN[m.group(2)], MESES_EN[m.group(3)]
        uk["%d-%02d" % (a + (1 if m3 < m1 else 0), m3)] = float(x["value"])
    uk = desde(uk, INI)
    pre = ea["2026-02"]
    print("  desemprego ZE %s: %.1f%% (fev/26 %.1f%%); RU %s: %.1f%%" % (max(ea), ea[max(ea)], pre, max(uk),
                                                                       uk[max(uk)]))
    return dict(id="desemprego-ea-uk", titulo="Taxa de desemprego na Zona do Euro e no Reino Unido",
                subtitulo="% da força de trabalho, com ajuste sazonal, desde 2019; Reino Unido = média de 3 meses, "
                          "no mês final",
                unidade="%", fonte="Eurostat (une_rt_m) e ONS (MGSX)",
                series=[serie("Zona do Euro", AZUL, ea, 1, largura=3, rotulo=True),
                        serie("Reino Unido", VERMELHO, uk, 1, largura=3, rotulo=True)])


ONS_TS = "https://www.ons.gov.uk/employmentandlabourmarket/%s/timeseries/%s/lms/data"


def ons_ts(caminho, cdid):
    """Série mensal da ONS pela API de timeseries: 'AAAA MMM' ou 'AAAA MMM-MMM' (média de 3 meses, no mês
    final) -> 'AAAA-MM'."""
    j = json.loads(cf.baixar(ONS_TS % (caminho, cdid), headers=cf.NAVEGADOR))
    out = {}
    for x in j["months"]:
        if not x["value"]:
            continue
        m = re.fullmatch(r"(\d{4}) ([A-Z]{3})(?:-([A-Z]{3}))?", x["label"])
        if not m:
            continue
        a, m1 = int(m.group(1)), MESES_EN[m.group(2)]
        m3 = MESES_EN[m.group(3)] if m.group(3) else m1
        out["%d-%02d" % (a + (1 if m3 < m1 else 0), m3)] = float(x["value"])
    if not out:
        raise RuntimeError("ONS %s sem dados" % cdid)
    return out


def grafico_contratacoes():
    """Pouca contratação, pouca demissão (pedido dele, 17/12: o 'no hire, no fire' dos EUA também na Europa?).
    Zona do Euro: fluxos da pesquisa de força de trabalho (lfsi_long_q, EA21; o EA20 não tem a série).
    Reino Unido: taxa de vagas abertas (N4JE) e de demissões (BEIR). EUA: contratações e demissões do JOLTS."""
    d = eurostat("lfsi_long_q", ["unit", "wstatus"], geo="EA21", s_adj="SA", sex="T", sinceTimePeriod="2021-Q1")
    achou, perdeu = d[("PC_UNE", "UNE_EMP")], d[("PC_EMP", "EMP_UNE")]
    # conferência: as taxas publicadas contra os fluxos em milhares sobre o estoque de origem
    for taxa, fluxo, origem in ((achou, "UNE_EMP", "UNE"), (perdeu, "EMP_UNE", "EMP")):
        for k, v in taxa.items():
            tot = sum(d[("THS_PER", origem + "_" + w)][k] for w in ("EMP", "UNE", "INAC"))
            if abs(100 * d[("THS_PER", fluxo)][k] / tot - v) > 0.1:
                raise RuntimeError("lfsi_long_q %s %s: %.2f publicado, %.2f refeito" % (fluxo, k, v,
                                                                                    100 * d[("THS_PER", fluxo)][k] / tot))
    print("  ZE: acharam emprego %s %.1f%% (mín. %.1f, máx. %.1f); perderam %.1f%%" % (
        max(achou), achou[max(achou)], min(achou.values()), max(achou.values()), perdeu[max(perdeu)]))

    # a taxa de vagas (N4JE) é mensal: entra na média de 3 meses, como as demissões
    vagas = desde(mm3(ons_ts("peoplenotinwork/unemployment", "n4je")), INI)
    vagas_ant = ons_ts("peopleinwork/employmentandemployeetypes", "ap2z")
    # conferência: contra a taxa antiga, por 100 empregos e já em média de 3 meses (AP2Z), onde as duas existem
    # (a maior distância desde 2001 é de 0,23 ponto, na pandemia)
    comum = [k for k in vagas if k in vagas_ant]
    if len(comum) < 24 or max(abs(vagas[k] - vagas_ant[k]) for k in comum) > 0.3:
        raise RuntimeError("N4JE e AP2Z divergem")
    dem = desde(ons_ts("peoplenotinwork/redundancies", "beir"), INI)
    dem_n = ons_ts("peoplenotinwork/redundancies", "beao")
    # conferência: nível / taxa por mil = empregados (milhares), que no Reino Unido ficam entre 25 e 32 milhões
    for k in dem:
        emp = dem_n[k] * 1000 / dem[k]
        if not 25000 < emp < 32000:
            raise RuntimeError("BEAO/BEIR %s: %.0f mil empregados" % (k, emp))
    print("  RU: vagas %s %.1f%% (2019 %.1f%%); demissões %s %.1f por mil (2019 %.1f)" % (
        max(vagas), vagas[max(vagas)], sum(vagas[k] for k in vagas if k[:4] == "2019") / 12, max(dem), dem[max(dem)],
        sum(dem[k] for k in dem if k[:4] == "2019") / 12))

    contr, layoff = desde(fred("JTSHIR"), INI), desde(fred("JTSLDR"), INI)
    # conferência: contratações em milhares sobre o emprego (payroll) do mesmo mês
    nivel, payroll = fred("JTSHIL"), fred("PAYEMS")
    pior = max(abs(100 * nivel[k] / payroll[k] - contr[k]) for k in contr if k in nivel and k in payroll)
    if pior > 0.15:
        raise RuntimeError("JOLTS: taxa de contratação difere da refeita em %.2f" % pior)
    print("  EUA: contratações %s %.1f%%; demissões %.1f%%" % (max(contr), contr[max(contr)], layoff[max(layoff)]))

    v_ea = [serie("Desempregados que acharam emprego no trimestre", BRANCO, achou, 1, largura=3, rotulo=True),
            serie("Empregados que perderam o emprego (dir.)", VERMELHO, perdeu, 1, largura=2, rotulo=True, dir=True,
                  unidade="%")]
    v_uk = [serie("Vagas abertas, % dos empregos", BRANCO, vagas, 1, largura=3, rotulo=True),
            serie("Demissões por mil empregados (dir.)", VERMELHO, dem, 1, largura=2, rotulo=True, dir=True,
                  unidade="pts")]
    v_us = [serie("Contratações no mês", BRANCO, contr, 1, largura=3, rotulo=True),
            serie("Demissões no mês (dir.)", VERMELHO, layoff, 1, largura=2, rotulo=True, dir=True, unidade="%")]
    # o subtítulo muda com o país (cada um mede de um jeito): vai inteiro em cada variante
    return dict(id="contratacoes-demissoes", titulo="Contratações e demissões", unidade="%",
                eixo=dict(zero=False), periodoPadrao="tudo", series=v_ea, varianteNoSubtitulo=False,
                subtitulo="Com ajuste sazonal; demissões no eixo da direita", fonte="Eurostat (lfsi_long_q)",
                variantes=[dict(rot="Zona do Euro", series=v_ea, fonte="Eurostat (lfsi_long_q)",
                                eixo2=dict(min=0, max=4),
                                subtitulo="Zona do Euro · % dos desempregados e dos empregados, trimestral, desde 2021"),
                           dict(rot="Reino Unido", series=v_uk, fonte="ONS (N4JE e BEIR)", unidade2="pts",
                                subtitulo="Reino Unido · média de 3 meses, desde 2019"),
                           dict(rot="EUA", series=v_us, fonte="BLS (JOLTS)",
                                subtitulo="EUA · % do emprego, mensal, desde 2019")])


def grafico_consumo_pib():
    p = pib()
    g, uk = p["es"], p["uk"]
    k0 = "2019-12"

    def var(pib_, cons):
        a, b = base100(pib_, k0), base100(cons, k0)
        print("    PIB %.1f, consumo %.1f (%s, 4T19 = 100)" % (a[max(a)], b[max(b)], max(a)))
        return [serie("Consumo das famílias", VERMELHO, b, 1, largura=2, rotulo=True),
                serie("PIB", BRANCO, a, 1, largura=3, rotulo=True)]
    def encadeia(s):
        """Índice refeito das variações publicadas (o nível da Zona do Euro salta quando um país entra)."""
        ks = sorted(k for k in s if k > k0)
        out, x = {k0: 100.0}, 100.0
        for k in ks:
            x *= 1 + s[k] / 100
            out[k] = x
        return out
    print("  consumo e PIB, Zona do Euro:")
    v_ea = var(encadeia(g[("EA", "B1GQ", "CLV_PCH_PRE")]), encadeia(g[("EA", "P31_S14", "CLV_PCH_PRE")]))
    print("  consumo e PIB, Reino Unido:")
    v_uk = var({k: v for k, v in uk["ABMI"].items() if len(k) == 7}, {k: v for k, v in uk["ABJR"].items()
                                                                     if len(k) == 7})
    return dict(id="consumo-pib", titulo="PIB e consumo das famílias", unidade="ind",
                subtitulo="Índice, 4º trimestre de 2019 = 100, volume, com ajuste sazonal", periodoPadrao="tudo",
                fonte="Eurostat (namq_10_gdp) e ONS; FtM", series=v_ea,
                variantes=[dict(rot="Zona do Euro", series=v_ea, fonte="Eurostat (namq_10_gdp) e FtM"),
                           dict(rot="Reino Unido", series=v_uk, fonte="ONS (PN2) e FtM")])


# ================================================================ 4. IA nos dados realizados

def grafico_ia_setores():
    d = ons(ONS_MGDP)
    # conferência: a variação em 12 meses do índice contra a publicada
    for idx, pub in (("ECYI", "ED35"), ("ECYL", "ED38"), ("ECY2", "ED2R")):
        r = a12(d[idx])
        pior = max(abs(round(r[k], 1) - d[pub][k]) for k in r if k in d[pub] and k >= INI)
        # os índices vêm com 1 casa: o refeito erra até 0,2 ponto
        if pior > 0.25:
            raise RuntimeError("MGDP: %s em 12 meses difere de %s em %.2f" % (idx, pub, pior))

    def tri(s):
        """Média de 3 meses contra a dos mesmos 3 meses um ano antes."""
        m3 = {k: (s[k] + s[cf.mes_mais(k, -1)] + s[cf.mes_mais(k, -2)]) / 3 for k in s
              if cf.mes_mais(k, -2) in s}
        return a12(m3)
    uk = [("ECYI", "Informação e comunicação", AZUL), ("ECYL", "Atividades profissionais e científicas", VERDE),
          ("ECY2", "Economia toda (valor adicionado)", BRANCO)]
    v_uk = []
    for c, n, cor in uk:
        s = desde(tri(d[c]), "2022-01")
        print("  RU %s %s: %.1f%% (3 meses contra 1 ano antes)" % (n, max(s), s[max(s)]))
        v_uk.append(serie(n, cor, s, 1, rotulo=True, largura=3 if cor == BRANCO else 2))
    a = eurostat("namq_10_a10", ["nace_r2"], geo="EA20", s_adj="SCA", na_item="B1G", unit="CLV_PCH_SM",
                 nace_r2=["J", "M_N", "TOTAL"], sinceTimePeriod="2022-Q1")
    ea = [("J", "Informação e comunicação", AZUL), ("M_N", "Atividades profissionais, científicas e "
                                                          "administrativas", VERDE),
          ("TOTAL", "Economia toda (valor adicionado)", BRANCO)]
    v_ea = []
    for c, n, cor in ea:
        s = a[c]
        print("  ZE %s %s: %.1f%%" % (n, max(s), s[max(s)]))
        v_ea.append(serie(n, cor, s, 1, rotulo=True, largura=3 if cor == BRANCO else 2))
    return dict(id="ia-setores", titulo="Valor adicionado dos setores ligados à IA e da economia toda",
                subtitulo="Volume, variação % em 12 meses, desde 2022", unidade="%",
                fonte="ONS (PIB mensal, MGDP) e FtM", series=v_uk,
                variantes=[dict(rot="Reino Unido", series=v_uk, fonte="ONS (PIB mensal, MGDP) e FtM",
                                subtitulo="Volume, média de 3 meses contra os mesmos 3 meses do ano anterior, %, "
                                          "mensal, desde 2022", varianteNoSubtitulo=False),
                           dict(rot="Zona do Euro", series=v_ea, fonte="Eurostat (namq_10_a10)",
                                subtitulo="Volume, variação % contra o mesmo trimestre do ano anterior, com ajuste "
                                          "sazonal, desde 2022", varianteNoSubtitulo=False)])


def grafico_uk_contribuicao_setores():
    d = ons(ONS_MGDP)
    ks = [k for k in sorted(d["EDMY"]) if k >= "2024-01" and k in d["EDNK"] and k in d["EDNN"] and k in d["ED9T"]]
    pior = max(abs(d["EDMY"][k] - d["ED9T"][k]) for k in ks)
    if pior > 0.11:
        raise RuntimeError("MGDP: soma das contribuições (EDMY) difere do total (ED9T) em %.2f" % pior)
    resto = {k: d["EDMY"][k] - d["EDNK"][k] - d["EDNN"][k] for k in ks}
    k = ks[-1]
    print("  RU contribuições %s (3 meses contra 1 ano antes): info %.2f, profissionais %.2f, resto %.2f; total %.1f"
          % (k, d["EDNK"][k], d["EDNN"][k], resto[k], d["ED9T"][k]))
    return dict(id="uk-pib-contribuicao-setores",
                titulo="Contribuição dos setores para o crescimento do valor adicionado do Reino Unido",
                subtitulo="Barras = contribuição em p.p.; linha = valor adicionado total, %; 3 meses contra os mesmos "
                          "3 meses do ano anterior, desde 2024",
                unidade="%", barra=1, fonte="ONS (PIB mensal, MGDP) e FtM",
                series=[serie("Informação e comunicação", AZUL, {x: d["EDNK"][x] for x in ks}, 2, tipo="barra"),
                        serie("Atividades profissionais e científicas", VERDE, {x: d["EDNN"][x] for x in ks}, 2,
                              tipo="barra"),
                        serie("Demais setores", CINZA, resto, 2, tipo="barra"),
                        serie("Valor adicionado total", BRANCO, {x: d["ED9T"][x] for x in ks}, 1, largura=3,
                              rotulo=True)])


def grafico_investimento_ativos():
    a = eurostat("namq_10_an6", ["asset10"], geo="EA20", s_adj="SCA", unit="CLV_PCH_SM",
                 asset10=["N11MG", "N117G", "N111G", "N11G"], sinceTimePeriod="2022-Q1")
    ea = [("N11MG", "Máquinas, equipamentos e armamentos", AZUL), ("N117G", "Propriedade intelectual "
                                                                            "(software e P&D)", VERDE),
          ("N111G", "Imóveis residenciais", VERMELHO), ("N11G", "Investimento total", BRANCO)]
    v_ea = []
    for c, n, cor in ea:
        s = a[c]
        print("  ZE investimento %s %s: %.1f%%" % (n, max(s), s[max(s)]))
        v_ea.append(serie(n, cor, s, 1, rotulo=True, largura=3 if cor == BRANCO else 2))
    cx, pn2 = ons(ONS_CXNV), ons(ONS_PN2)
    uk = [(cx, "EDOP", "TIC e outras máquinas", AZUL), (cx, "EDRA", "Propriedade intelectual (software e P&D)", VERDE),
          (cx, "EDQZ", "Outros prédios e estruturas", AZUL_CL), (pn2, "NPEL", "Investimento empresarial total",
                                                                 BRANCO)]
    v_uk = []
    for fonte_, c, n, cor in uk:
        s = desde(a12({k: v for k, v in fonte_[c].items() if len(k) == 7}, 12), "2022-01")
        print("  RU investimento %s (%s) %s: %.1f%%" % (n, c, max(s), s[max(s)]))
        v_uk.append(serie(n, cor, s, 1, rotulo=True, largura=3 if cor == BRANCO else 2))
    return dict(id="investimento-ativos", titulo="Investimento por tipo de ativo",
                subtitulo="Volume, variação % contra o mesmo trimestre do ano anterior, desde 2022", unidade="%",
                fonte="Eurostat (namq_10_an6)", series=v_ea,
                variantes=[dict(rot="Zona do Euro", series=v_ea, fonte="Eurostat (namq_10_an6)"),
                           dict(rot="Reino Unido", series=v_uk, fonte="ONS (Business investment, CXNV e PN2) e FtM",
                                nota="No Reino Unido, só o investimento das empresas; a abertura por ativo vai até o "
                                     "2º trimestre de 2026.")])


# ================================================================ 5. governo

PAISES_GOV = [("EA20", None, "Zona do Euro", BRANCO), ("DE", "DEU", "Alemanha", AZUL),
              ("FR", "FRA", "França", VERMELHO), ("IT", "ITA", "Itália", VERDE), ("ES", "ESP", "Espanha", AZUL_CL)]


def soma4(s):
    """Soma móvel de 4 trimestres (chaves de fim de trimestre 'AAAA-MM')."""
    out = {}
    for k in s:
        ks = [cf.mes_mais(k, -3 * i) for i in range(4)]
        if all(x in s for x in ks):
            out[k] = sum(s[x] for x in ks)
    return out


def trimestres_de_meses(s):
    """Soma dos 3 meses de cada trimestre completo, na chave do último mês."""
    out = {}
    for k in s:
        if len(k) == 7 and int(k[5:]) % 3 == 0:
            ks = [cf.mes_mais(k, -i) for i in range(3)]
            if all(x in s for x in ks):
                out[k] = sum(s[x] for x in ks)
    return out


def mm3(s):
    """Média móvel de 3 meses."""
    out = {}
    for k in s:
        ks = [cf.mes_mais(k, -i) for i in range(3)]
        if len(k) == 7 and all(x in s for x in ks):
            out[k] = sum(s[x] for x in ks) / 3
    return out


def gov_trimestral(item):
    """{país: {trimestre: % do PIB, acumulado em 4 trimestres}} do Eurostat (gov_10q_ggnfa e namq_10_gdp, sem
    ajuste, em euros), conferido com o anual (gov_10a_main) no 4º trimestre de cada ano desde 2015."""
    geos = [c for c, _, _, _ in PAISES_GOV]
    g = eurostat("gov_10q_ggnfa", ["geo"], geo=geos, unit="MIO_EUR", sector="S13", s_adj="NSA", na_item=item,
                 sinceTimePeriod="2014-Q1")
    y = eurostat("namq_10_gdp", ["geo"], geo=geos, unit="CP_MEUR", s_adj="NSA", na_item="B1GQ",
                 sinceTimePeriod="2014-Q1")
    a = eurostat("gov_10a_main", ["geo"], geo=geos, unit="PC_GDP", sector="S13", na_item=item, sinceTimePeriod="2015")
    out = {}
    for c, _, nome, _ in PAISES_GOV:
        gs, ys = soma4(g[c]), soma4(y[c])
        out[c] = {k: 100 * gs[k] / ys[k] for k in gs if k in ys and k >= "2015-03"}
        comuns = [ano for ano in a[c] if ano + "-12" in out[c]]
        pior = max(abs(out[c][ano + "-12"] - a[c][ano]) for ano in comuns)
        if len(comuns) < 8 or pior > 0.35:
            raise RuntimeError("%s %s: trimestral acumulado difere do anual em %.2f p.p." % (item, nome, pior))
        k = max(out[c])
        print("  %s %s: %s %.1f%% do PIB (4T19 %.1f%%; anual confere em %d anos, maior diferença %.2f)"
              % (item, nome, k, out[c][k], out[c]["2019-12"], len(comuns), pior))
    return out


def grafico_gasto_governo():
    """Despesa total acumulada em 4 trimestres, % do PIB. Zona do Euro e países: Eurostat (conferido com o anual);
    Reino Unido: despesa total do setor público (ONS, mensal, somada por trimestre) sobre o PIB nominal."""
    es = gov_trimestral("TE")
    series = [serie(nome, cor, es[c], 1, rotulo=True, largura=3 if cor == BRANCO else 2)
              for c, _, nome, cor in PAISES_GOV]
    tme = {k: v for k, v in ons(ONS_PSF_TME)["KX5Q"].items() if len(k) == 7}
    pib_uk = {k: v for k, v in ons(ONS_PN2)["YBHA"].items() if len(k) == 7}
    t4, y4 = soma4(trimestres_de_meses(tme)), soma4(pib_uk)
    uk = {k: 100 * t4[k] / y4[k] for k in t4 if k in y4 and k >= "2015-03"}
    fmi = mm.imf_mapper("exp")["GBR"]
    pior = max(abs(uk["%d-12" % a] - fmi[a]) for a in range(2015, 2025) if "%d-12" % a in uk and a in fmi)
    if pior > 3.0:
        raise RuntimeError("Reino Unido: despesa do setor público difere do FMI (governo geral) em %.1f p.p." % pior)
    k = max(uk)
    print("  despesa RU (KX5Q/YBHA): %s %.1f%% do PIB, 4T19 %.1f%%; último mês da despesa %s (FMI, governo geral, "
          "confere até %.1f p.p.)" % (k, uk[k], uk["2019-12"], max(tme), pior))
    series.append(serie("Reino Unido", VINHO, uk, 1, rotulo=True, largura=2))
    return dict(id="gasto-governo-pib", titulo="Despesa total do governo",
                subtitulo="%% do PIB, acumulada em 4 trimestres, desde 2015; até o %s" % tri_rot(max(es["EA20"])),
                unidade="pct1", periodoPadrao="tudo",
                fonte="Eurostat (gov_10q_ggnfa e namq_10_gdp) e ONS (finanças públicas e PIB); FtM",
                nota="Reino Unido: despesa total do setor público, que inclui as estatais, até o %s." % tri_rot(k),
                series=series)


def grafico_defesa():
    """Produção de armas e munições (CNAE 25.4), mensal, Eurostat. Conferência: a variação mensal refeita do índice
    contra a publicada."""
    geos = [("EA20", "Zona do Euro", BRANCO), ("DE", "Alemanha", AZUL), ("FR", "França", VERMELHO),
            ("IT", "Itália", VERDE)]
    filtros = dict(geo=[c for c, _, _ in geos], nace_r2="C254", s_adj="SCA", sinceTimePeriod="2019-01")
    i = eurostat("sts_inpr_m", ["geo"], unit="I21", **filtros)
    v = eurostat("sts_inpr_m", ["geo"], unit="PCH_PRE", **filtros)
    series = []
    for c, nome, cor in geos:
        ref = {k: 100 * (x / i[c][cf.mes_mais(k, -1)] - 1) for k, x in i[c].items() if cf.mes_mais(k, -1) in i[c]}
        comuns = [k for k in ref if k in v[c]]
        pior = max(abs(ref[k] - v[c][k]) for k in comuns)
        if len(comuns) < 60 or pior > 0.6:
            raise RuntimeError("armas e munições %s: variação refeita difere da publicada em %.2f" % (nome, pior))
        s = mm3(i[c])
        k = max(s)
        print("  armas e munições %s %s: %.1f (2021 = 100, média de 3 meses); 2019 %.1f; m/m confere (%.2f)"
              % (nome, k, s[k], sum(i[c]["2019-%02d" % m] for m in range(1, 13)) / 12, pior))
        series.append(serie(nome, cor, s, 1, rotulo=True, largura=3 if cor == BRANCO else 2))
    return dict(id="defesa-producao", titulo="Produção de armas e munições",
                subtitulo="Índice, 2021 = 100, média móvel de 3 meses, com ajuste sazonal, desde 2019",
                unidade="ind", fonte="Eurostat (sts_inpr_m)",
                nota="Reino Unido e Espanha não publicam o índice mensal desse setor.",
                series=[mm.linha_fixa("2021", CINZA, 100.0, [k for k, _ in series[0]["dados"]])] + series)


def grafico_obras():
    """Produção da engenharia civil (CNAE 42: estradas, ferrovias, redes), mensal, 2021 = 100. Só Zona do Euro e
    Alemanha (pedido dele, 17/12)."""
    geos = [("EA20", "Zona do Euro", BRANCO), ("DE", "Alemanha", AZUL)]
    filtros = dict(geo=[c for c, _, _ in geos], nace_r2="F42", s_adj="SCA", sinceTimePeriod="2018-11")
    i = eurostat("sts_copr_m", ["geo"], unit="I21", **filtros)
    v = eurostat("sts_copr_m", ["geo"], unit="PCH_PRE", **filtros)
    series = []
    for c, nome, cor in geos:
        ref = {k: 100 * (x / i[c][cf.mes_mais(k, -1)] - 1) for k, x in i[c].items() if cf.mes_mais(k, -1) in i[c]}
        comuns = [k for k in ref if k in v[c]]
        pior = max(abs(ref[k] - v[c][k]) for k in comuns)
        if len(comuns) < 60 or pior > 0.6:
            raise RuntimeError("engenharia civil %s: variação refeita difere da publicada em %.2f" % (nome, pior))
        s = desde(mm3(i[c]), "2019-01")
        print("  engenharia civil %s %s: %.1f (2021 = 100, média de 3 meses); m/m confere (%.2f)"
              % (nome, max(s), s[max(s)], pior))
        series.append(serie(nome, cor, s, 1, rotulo=True, largura=3 if cor == BRANCO else 2))
    return dict(id="obras-infraestrutura", titulo="Produção de obras de engenharia civil e infraestrutura",
                subtitulo="Índice, 2021 = 100, média móvel de 3 meses, com ajuste sazonal, desde 2019",
                unidade="ind", fonte="Eurostat (sts_copr_m)",
                eixo=dict(zero=False),
                nota="Engenharia civil: estradas, ferrovias, redes de energia e água.",
                series=[mm.linha_fixa("2021", CINZA, 100.0, [k for k, _ in series[0]["dados"]])] + series)


def grafico_investimento_publico():
    """Investimento do governo (formação bruta de capital fixo) acumulado em 4 trimestres, % do PIB."""
    es = gov_trimestral("P51G")
    series = [serie(nome, cor, es[c], 1, rotulo=True, largura=3 if cor == BRANCO else 2)
              for c, _, nome, cor in PAISES_GOV]
    cx, pn2 = ons(ONS_CXNV), ons(ONS_PN2)
    inv = {k: v for k, v in cx["NNBF"].items() if len(k) == 7}
    y = {k: v for k, v in pn2["YBHA"].items() if len(k) == 7}
    i4, y4 = soma4(inv), soma4(y)
    uk = {k: 100 * i4[k] / y4[k] for k in i4 if k in y4 and k >= "2015-03"}
    # conferência: a ONS amarra a série dessazonalizada ao total do ano. O crescimento do ano-calendário
    # do NNBF (sem ajuste) tem de bater com o de um índice encadeado pela variação trimestral publicada (KH7P).
    qq = {k: v for k, v in pn2["KH7P"].items() if len(k) == 7}
    idx, x = {}, 100.0
    for q in sorted(qq):
        x *= 1 + qq[q] / 100
        idx[q] = x
    ra, rs = a12(i4), a12(soma4(idx))
    comuns = [k for k in rs if k in ra and k.endswith("-12") and k >= "2015-12"]
    pior = max(abs(ra[k] - rs[k]) for k in comuns)
    if len(comuns) < 8 or pior > 0.5:
        raise RuntimeError("investimento do governo RU: crescimento anual difere do KH7P em %.2f" % pior)
    k = max(uk)
    print("  investimento do governo RU (NNBF/YBHA) %s: %.1f%% do PIB, 4T19 %.1f%%; KH7P confere em %d anos (%.2f)"
          % (k, uk[k], uk["2019-12"], len(comuns), pior))
    series.append(serie("Reino Unido", VINHO, uk, 1, rotulo=True, largura=2))
    return dict(id="investimento-publico", titulo="Investimento do governo",
                subtitulo="Formação bruta de capital fixo do governo, %% do PIB, acumulada em 4 trimestres, desde "
                          "2015; até o %s" % tri_rot(max(es["EA20"])),
                unidade="pct1", periodoPadrao="tudo",
                fonte="Eurostat (gov_10q_ggnfa e namq_10_gdp) e ONS (contas nacionais); FtM",
                nota="Reino Unido até o %s." % tri_rot(k), series=series)


# ================================================================ 6. o placar

# Votos e argumentos da ata do Banco da Inglaterra (reunião encerrada em 16/12/2026), resumidos pela FtM.
# O voto de cada um é conferido contra o parágrafo do placar no texto da ata (insumos/).
VOTOS = [
    ("Andrew Bailey (presidente)", "Manter", "Os dados até agora não justificam uma segunda alta seguida; o efeito "
     "do investimento em IA depende de quando ele aumenta a oferta e quando aumenta a demanda."),
    ("Sarah Breeden", "Manter", "Ainda há folga na economia; não precisa subir agora, mas uma alta já em fevereiro é "
     "possível."),
    ("Swati Dhingra", "Manter", "As pressões de preços na cadeia estão contidas; a força está concentrada em "
     "tecnologia e energia."),
    ("Dave Ramsden", "Manter", "Provavelmente será preciso pelo menos mais uma alta, possivelmente já em fevereiro."),
    ("Alan Taylor", "Manter", "A alta de novembro foi um seguro pontual, não o início de um ciclo; não vê motivo "
     "para subir com os dados atuais."),
    ("Megan Greene", "Subir para 4,25%", "A desinflação parou antes da guerra com o Irã; os juros já estavam "
     "frouxos demais antes dela."),
    ("Clare Lombardelli", "Subir para 4,25%", "A IA vai aumentar a oferta com produtividade, mas a demanda chega "
     "antes."),
    ("Catherine L Mann", "Subir para 4,25%", "Queria 0,50 em novembro; quando a âncora da inflação se solta, os "
     "juros precisam trabalhar mais."),
    ("Huw Pill", "Subir para 4,25%", "Manter os juros em dezembro foi uma oportunidade perdida."),
]


def tabela_votos():
    with open(os.path.join(INSUMOS, "boe-sumario-e-ata-2026-12-16.txt"), encoding="utf-8") as f:
        ata = f.read()
    m = re.search(r"Five members \(([^)]*)\) voted in favour of the proposition\. Four members \(([^)]*)\) voted "
                  r"against", ata)
    if not m:
        raise RuntimeError("ata do BoE: parágrafo do placar não achado")
    manter = [x.strip() for x in re.split(r",| and ", m.group(1)) if x.strip()]
    subir = [x.strip() for x in re.split(r",| and ", m.group(2)) if x.strip()]
    meus_m = [n.split(" (")[0] for n, v, _ in VOTOS if v == "Manter"]
    meus_s = [n.split(" (")[0] for n, v, _ in VOTOS if v != "Manter"]
    if sorted(manter) != sorted(meus_m) or sorted(subir) != sorted(meus_s):
        raise RuntimeError("placar da ata %r / %r contra a tabela %r / %r" % (manter, subir, meus_m, meus_s))
    print("  placar conferido com a ata: manter %s; subir %s" % (manter, subir))
    linhas = [[{"t": n, "forte": True}, {"t": v, "cor": VERMELHO if v != "Manter" else AZUL_CL}, {"t": a}]
              for n, v, a in VOTOS]
    return dict(id="boe-votos", tipo="tabela", titulo="Votos do Comitê de Política Monetária do Banco da Inglaterra "
                                                     "em dezembro de 2026",
                subtitulo="Reunião encerrada em 16/12/2026; argumento de cada membro, resumido",
                fonte="Banco da Inglaterra (Monetary Policy Summary e ata de dezembro de 2026) e FtM",
                link=BOE_MPS, rotuloLink="Ver a ata",
                colunas=[{"rot": "Membro"}, {"rot": "Voto"}, {"rot": "Argumento"}], linhas=linhas)


# ================================================================ 6. Japão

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


def grafico_iene_juros():
    """Juro de 3 meses (OCDE, interbancário, média do mês) e ienes por dólar (média mensal do Fed, H.10).
    Conferência: o dólar-iene do Fed contra o do Yahoo (fechamento) nos dias em comum."""
    j3 = desde(fred("IR3TIB01JPM156N"), INI)
    dia = fred("DEXJPUS", False)
    yh = wd.yahoo("JPY=X", "2019-01-01")
    comuns = [k for k in dia if k in yh and k >= "2024-01-01"]
    # O Fed anota o meio-dia de Nova York e o Yahoo, o fechamento no horário da Ásia: em dia agitado a diferença
    # passa de 2%. A conferência olha a mediana dos dias (até 0,3%) e a média do mês, que é o que vai ao gráfico
    # (até 0,5%).
    difs = sorted(abs(dia[k] / yh[k] - 1) for k in comuns)
    med = difs[len(difs) // 2]
    mf, my = {}, {}
    for k in comuns:
        mf.setdefault(k[:7], []).append(dia[k])
        my.setdefault(k[:7], []).append(yh[k])
    pior_mes = max(abs(sum(mf[m]) / len(mf[m]) / (sum(my[m]) / len(my[m])) - 1) for m in mf)
    if len(comuns) < 300 or med > 0.003 or pior_mes > 0.005:
        raise RuntimeError("dólar-iene: Fed x Yahoo, %d dias, mediana %.2f%%, pior mês %.2f%%"
                           % (len(comuns), 100 * med, 100 * pior_mes))
    print("  dólar-iene Fed x Yahoo: %d dias, mediana %.2f%%, pior dia %.1f%%, pior média mensal %.2f%%"
          % (len(comuns), 100 * med, 100 * difs[-1], 100 * pior_mes))
    meses = {}
    for k, v in dia.items():
        meses.setdefault(k[:7], []).append(v)
    fx = {m: sum(v) / len(v) for m, v in meses.items() if m >= INI and m <= max(j3)}
    ks = [k for k in j3 if k in fx]
    import statistics
    for ini in (INI, "2022-01"):
        kk = [k for k in ks if k >= ini]
        print("  correlação juro 3m x ienes por dólar desde %s: %.2f (%d meses)"
              % (ini, statistics.correlation([j3[k] for k in kk], [fx[k] for k in kk]), len(kk)))
    for k in (INI, "2021-01", "2024-07", max(ks)):
        print("  %s: juro 3m %.2f%%, %.1f ienes por dólar" % (k, j3[k], fx[k]))
    k = max(yh)
    print("  dólar-iene no Yahoo em %s: %.2f (máximo desde 2019: %.2f em %s)"
          % (k, yh[k], max(v for d, v in yh.items() if d >= INI), max((d for d in yh if d >= INI), key=yh.get)))
    return dict(id="iene-juros-3m", titulo="Juros de 3 meses e iene no Japão", unidade="%",
                subtitulo="Média mensal, desde 2019; ienes por dólar no eixo da direita, invertido (para cima, iene "
                          "mais forte)",
                fonte="OCDE (juros de curto prazo) e Federal Reserve (H.10); conferido com o Yahoo Finance",
                eixo2=dict(inverter=True), unidade2="pts",
                series=[serie("Juros de 3 meses", BRANCO, j3, 2, largura=3, rotulo=True),
                        serie("Ienes por dólar (dir.)", VERMELHO, fx, 1, largura=2, rotulo=True, dir=True)])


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


def grafico_juro_real():
    """Juro real ex post: taxa de política no fim do mês menos a inflação cheia em 12 meses do mesmo mês."""
    s = _juros_quatro()
    infl = {"US": a12m(fred("CPIAUCSL")), "XM": hicp()["taxa"]["TOTAL"],
            "GB": {k: v for k, v in cpi_uk()["D7G7"].items() if len(k) == 7}, "JP": a12m(cpi_jp()["0001"])}
    nomes = [("US", "EUA", AZUL), ("XM", "Zona do Euro", VERDE), ("GB", "Reino Unido", VERMELHO),
             ("JP", "Japão", BRANCO)]
    out = {}
    for c, n, _ in nomes:
        fim = {}
        for k, v in sorted(s[c].items()):
            fim[k[:7]] = v
        out[c] = {m: fim[m] - infl[c][m] for m in infl[c] if m in fim and m >= INI}
        m = max(out[c])
        print("  juro real %s %s: %.2f (juro %.2f, inflação %.1f)" % (n, m, out[c][m], fim[m], infl[c][m]))
    return dict(id="juro-real", titulo="Juro real nos EUA, na Zona do Euro, no Reino Unido e no Japão",
                subtitulo="Taxa de juros do banco central no fim do mês menos a inflação em 12 meses, p.p., desde 2019",
                unidade="%", fonte="BIS, BCE, BLS, Eurostat, ONS e Statistics Bureau do Japão; FtM",
                series=[mm.linha_fixa("Zero", CINZA, 0.0, out["JP"])] +
                       [serie(n, cor, out[c], 2, largura=3 if c == "JP" else 2, rotulo=True) for c, n, cor in nomes])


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


# ================================================================ 0. comunicados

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
    ("O que mudou nos comunicados", "comunicados-bce-boe"),
    ("O BCE sobe, o Banco da Inglaterra segura", "juros-bce-boe"),
    ("Por que os juros sobem: o choque de energia", "energia-brent-ttf"),
    ("", "hicp-contribuicoes"),
    ("", "cpi-uk-contribuicoes"),
    ("", "energia-familias"),
    ("Metas, inflação e atividade", "inflacao-meta"),
    ("", "pib-ea-uk"),
    ("", "pib-paises-3tri"),
    ("", "desemprego-ea-uk"),
    ("", "contratacoes-demissoes"),
    ("", "consumo-pib"),
    ("O boom de IA também está lá?", "ia-setores"),
    ("", "uk-pib-contribuicao-setores"),
    ("", "investimento-ativos"),
    ("O gasto do governo com defesa e investimento", "gasto-governo-pib"),
    ("", "investimento-publico"),
    ("", "defesa-producao"),
    ("", "obras-infraestrutura"),
    ("O placar de 5 a 4", "boe-votos"),
    ("O Banco do Japão também sobe", "juros-quatro-bcs"),
    ("", "ipc-paises"),
    ("", "japao-inflacao"),
    ("", "iene-juros-3m"),
    ("Condições financeiras", "juro-real"),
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
    passos = [("Juros", (grafico_juros,)),
              ("Energia e inflação", (grafico_energia, grafico_hicp_contribuicoes, grafico_cpi_uk_contribuicoes,
                                      grafico_energia_familias)),
              ("Metas e atividade", (grafico_inflacao_meta, grafico_pib_trimestral, grafico_pib_paises,
                                     grafico_desemprego, grafico_contratacoes, grafico_consumo_pib)),
              ("IA", (grafico_ia_setores, grafico_uk_contribuicao_setores, grafico_investimento_ativos)),
              ("Governo", (grafico_gasto_governo, grafico_investimento_publico, grafico_defesa, grafico_obras)),
              ("Placar", (tabela_votos,)),
              ("Japão", (grafico_juros_quatro, grafico_ipc_paises, grafico_japao_inflacao, grafico_iene_juros,
                         grafico_juro_real)),
              ("Comunicados", (grafico_comunicados,))]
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
               fonte="BCE, Banco da Inglaterra, Banco do Japão, BIS, Eurostat, ONS, BLS, OCDE, FMI, EIA e Yahoo Finance",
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
