#!/usr/bin/env python3
"""
Monta dados/mundo-sobe-juros.json, a análise "10/12/26 - O mundo sobe juros",
a partir do roteiro do vídeo de mesmo nome (pedido dele em 10/12/2026): o Fed
de Warsh, por que os bancos centrais desenvolvidos sobem juros juntos, juros
longos, crédito e o Relatório Trimestral do BIS, e o Brasil na contramão. Os
gráficos seguem as marcas [TELA] do roteiro. Fica em rascunho (fora do
PUBLICAR do lps-ftm) até ele liberar.

Uso:
    python3 scripts/mundo_sobe_juros.py

Só biblioteca padrão. Rodado à mão: é o retrato de uma data.

AS FONTES E AS CONTAS

  - Juros dos bancos centrais: BIS (WS_CBPOL, diário). O Fed vem da banda
    oficial (FRED + notas de implementação do FOMC, a mesma do gráfico de
    ciclos). Decisão já anunciada que o BIS ainda não trouxe entra pela
    constante BC_ANUNCIADAS (data de vigência, taxa e link do comunicado); se
    o BIS já tiver a data e discordar, o script aborta.
  - Dot plot: tabela do SEP de 09/12/2026 (federalreserve.gov), lida do HTML.
    Conferência: a mediana de cada ano refeita dos pontos bate com a mediana
    publicada na tabela 1.
  - Juros esperados para janeiro e março de 2027: futuros de fed funds (CME,
    via Yahoo), pelo método do CME FedWatch. A taxa de partida é a implícita
    no contrato de dezembro depois da reunião de 09/12 (a média de dezembro
    mistura 9 dias da taxa velha, a fed funds efetiva do FRED, e 22 da nova).
    Conferências: a taxa de partida cai dentro da banda nova, e o contrato de
    janeiro refeito com a taxa de fevereiro bate com o cotado (até 3 pb).
  - Payroll e revisões: FRED (PAYEMS) e ALFRED (a safra anterior à
    divulgação de novembro). Seguro-desemprego: FRED (IC4WSA).
  - Difusão do PCE acima de 3%: planilha de detalhamento do BEA (a mesma da
    difusão do cenário de 09/12), com o PCE da planilha conferido contra o
    FRED.
  - Energia: Yahoo (Brent, TTF e diesel de Nova York), Brent e diesel
    conferidos contra o EIA (via FRED). Bolsas: Yahoo, S&P 500 conferido
    contra o FRED.
  - Juros longos: Tesouro americano (FRED: DGS10, DGS30), OCDE (via FRED:
    IRLTLT01..M156N, média mensal do título de 10 anos), Ministério das
    Finanças do Japão (JGB de 30 anos) e Banco da Inglaterra (par yield de 20
    anos; o BoE não publica a de 30).
  - BIS, Relatório Trimestral de dezembro de 2026: planilha com os dados dos
    gráficos (emissões das hyperscalers, dívida a pagar dos governos, CDS por
    setor). Conferência: a emissão de 2026 sobre a de 2023 fica perto das
    "quase oito vezes" do texto do relatório.
  - Brasil: SGS do Banco Central (Selic 432, PTAX 1, dívida bruta 13762 e
    4537), SIDRA do IBGE (IPCA, tabela 7060, com o acumulado em 12 meses
    refeito da variação mensal) e o chart book do FtM (composição da DPF).
"""
import csv
import datetime
import io
import json
import os
import re
import statistics
import subprocess
import sys
import zipfile
import html as html_mod

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import cenario_fomc as cf                                     # noqa: E402
import cenario_fomc_dezembro as cfd                           # noqa: E402
import cenario_novembro as cn                                 # noqa: E402
import missao_miami as mm                                     # noqa: E402
import wealth_dezembro as wd                                  # noqa: E402

NOME = "mundo-sobe-juros"
SAIDA = os.path.join(RAIZ, "dados", NOME + ".json")
ASSUNTO = "10/12/26 - O mundo sobe juros"
GRUPO = "Análise de Cenário"
HOJE = datetime.date.today().isoformat()

BRANCO, AZUL, VERMELHO, VERDE = "#FFFFFF", "#4F81BD", "#C0504D", "#9BBB59"
AZUL_ESC, AZUL_CL, VINHO, AMARELO, CINZA = "#1F497D", "#8EB4E3", "#632523", "#FFFF00", "#8a8a86"

serie, fred, br, desde = cf.serie, cf.fred, cf.br, cf.desde
rot_dia = wd.rot_dia

# Decisões anunciadas que o BIS (WS_CBPOL) ainda não trouxe: (vigência, taxa, link).
# Trocar a cada decisão nova; quando o BIS alcançar a data, a entrada passa a ser só conferida.
BC_ANUNCIADAS = {"CA": ("2026-12-10", 2.75, "https://www.bankofcanada.ca/2026/12/fad-press-release-2026-12-09/")}
BCS = [("CA", "Banco do Canadá", AZUL_CL), ("GB", "Banco da Inglaterra", VERMELHO), ("XM", "BCE (depósito)", AZUL),
       ("JP", "Banco do Japão", VERDE), ("AU", "Banco da Austrália", VINHO)]
INI_JUROS = "2019-01-01"

LPS = os.path.join(os.path.dirname(RAIZ), "lps-ftm")
SEP_URL = "https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20261209.htm"
BIS_QR_XLSX = "https://www.bis.org/publications/qrdec26-ov-abbasietal-graphunderlyingdata-revised-numbering.xlsx"
BIS_QR_URL = "https://www.bis.org/publications/qr-202612/rising-financing-costs-bite-markets"
# metas do CMN para o IPCA desde 2024 (meta contínua): centro e intervalo de tolerância
META_IPCA, TOLERANCIA_IPCA, INI_META = 3.0, 1.5, "2024-01"


def ultimo(s):
    k = max(s)
    return k, s[k]


# ================================================================ cartões de outras análises

def _cartoes(arq):
    with open(os.path.join(RAIZ, "dados", arq + ".json"), encoding="utf-8") as f:
        doc = json.load(f)
    out = {}

    def anda(secs):
        for s in secs:
            for g in s.get("graficos", []):
                out.setdefault(g["id"], g)
            anda(s.get("subsecoes", []))
    anda(doc["secoes"])
    return out


def copiar(arq, ids):
    gs = _cartoes(arq)
    out = {}
    for i in ids:
        if i not in gs:
            raise RuntimeError("%s não achado em dados/%s.json" % (i, arq))
        g = json.loads(json.dumps(gs[i]))
        g.pop("comentario", None)
        out[i] = g
        print("  %-30s copiado de %s" % (i, arq))
    return out


# ================================================================ juros dos bancos centrais

def bis_cbpol(codigos):
    url = ("https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.%s?startPeriod=%s&format=csv"
           % ("+".join(codigos), INI_JUROS))
    out = {}
    for l in csv.DictReader(io.StringIO(cf.baixar(url).decode("utf-8-sig"))):
        v = l["OBS_VALUE"].strip()
        if v and v.lower() != "nan":
            out.setdefault(l["REF_AREA"], {})[l["TIME_PERIOD"]] = float(v)
    return out


def completar(c, s):
    """Leva a série do BIS até hoje, com a decisão anunciada que ele ainda não trouxe."""
    s = dict(s)
    if c in BC_ANUNCIADAS:
        vig, taxa, _ = BC_ANUNCIADAS[c]
        if vig in s:
            if abs(s[vig] - taxa) > 1e-9:
                raise RuntimeError("BIS %s em %s: %.2f, comunicado: %.2f" % (c, vig, s[vig], taxa))
            print("  %s: o BIS já traz a decisão de %s (%.2f%%)" % (c, vig, taxa))
    d = datetime.date.fromisoformat(max(s)) + datetime.timedelta(days=1)
    velho = s[max(s)]
    while d.isoformat() <= HOJE:
        iso = d.isoformat()
        s[iso] = BC_ANUNCIADAS[c][1] if c in BC_ANUNCIADAS and iso >= BC_ANUNCIADAS[c][0] else velho
        d += datetime.timedelta(days=1)
    return s


_JUROS = {}


def juros_bcs():
    if not _JUROS:
        bis = bis_cbpol([c for c, _, _ in BCS] + ["BR"])
        banda = cfd.banda_fed_funds()
        fed = {d: hi for d, (lo, hi) in banda.items() if d >= INI_JUROS}
        _JUROS["US"] = fed
        for c in [c for c, _, _ in BCS] + ["BR"]:
            print("  BIS %s até %s: %.2f%%" % (c, max(bis[c]), bis[c][max(bis[c])]))
            _JUROS[c] = completar(c, bis[c])
        # Selic: SGS 432 (traz a meta vigente até a próxima reunião: corta em hoje) contra o BIS
        selic = {k: v for k, v in cn.sgs(432, "01/01/2019").items() if k <= HOJE}
        comuns = [k for k in bis["BR"] if k in selic]
        pior = max(abs(bis["BR"][k] - selic[k]) for k in comuns)
        if pior > 1e-6:
            raise RuntimeError("Selic do SGS difere da do BIS: %.2f" % pior)
        print("  Selic: SGS = BIS em %d dias; %s: %.2f%%" % (len(comuns), max(selic), selic[max(selic)]))
        _JUROS["BR"] = selic
    return _JUROS


def grafico_juros_mundo():
    j = juros_bcs()
    series = [serie(n, cor, cf.degraus(j[c]), 2, rotulo=True) for c, n, cor in BCS]
    series.append(serie("Fed (teto da banda)", BRANCO, cf.degraus(j["US"]), 2, largura=3, rotulo=True))
    return dict(id="juros-desenvolvidos", titulo="Taxa de juros dos bancos centrais desenvolvidos",
                subtitulo="% ao ano, taxa de política monetária, diário, desde 2019",
                unidade="%", diario=True, buracoMax=4000, fonte="BIS, Federal Reserve e Banco do Canadá; FtM",
                series=series)


def tabela_bcs():
    j = juros_bcs()
    linhas = []
    nomes = [("US", "Fed (teto da banda)")] + [(c, n) for c, n, _ in BCS] + [("BR", "Banco Central do Brasil (Selic)")]
    for c, n in nomes:
        s = j[c]
        ks = sorted(s)
        k, v = ks[-1], s[ks[-1]]
        mud = [(b, s[b] - s[a]) for a, b in zip(ks, ks[1:]) if abs(s[b] - s[a]) > 1e-9]
        quando, tam = mud[-1] if mud else (None, 0)
        no_ano = [x for d, x in mud if d >= "2026-01-01"]
        altas, cortes = sum(1 for x in no_ano if x > 0), sum(1 for x in no_ano if x < 0)
        partes = (["%d alta%s" % (altas, "s" if altas > 1 else "")] if altas else []) + \
                 (["%d corte%s" % (cortes, "s" if cortes > 1 else "")] if cortes else [])
        ano = s[max(x for x in s if x <= "2025-12-31")]
        cel = lambda x: {"t": br(x, 2, True), "cor": VERMELHO if x > 0 else (AZUL if x < 0 else None)}  # noqa: E731
        linhas.append([{"t": n, "forte": c == "US"}, {"t": br(v, 2) + "%"},
                       {"t": rot_dia(quando) if quando else "-"}, cel(tam),
                       {"t": ", ".join(partes) or "nenhuma"}, cel(v - ano)])
        print("  %-34s %.2f%%; última mudança %s (%+.2f); 2026: %s" % (n, v, quando, tam, ", ".join(partes)))
    return dict(id="juros-bcs-tabela", tipo="tabela", titulo="Juros dos bancos centrais em 2026",
                subtitulo="Taxa de política monetária em %s; mudança em pontos percentuais; data de vigência"
                          % rot_dia(HOJE),
                fonte="BIS, Federal Reserve, Banco do Canadá e Banco Central do Brasil; FtM",
                colunas=[{"rot": "Banco central"}, {"rot": "Taxa", "num": True}, {"rot": "Última mudança"},
                         {"rot": "Tamanho, p.p.", "num": True}, {"rot": "Decisões em 2026"},
                         {"rot": "No ano, p.p.", "num": True}],
                linhas=linhas)


def grafico_selic_fed():
    j = juros_bcs()
    selic, fed = j["BR"], j["US"]
    dif = {k: selic[k] - fed[k] for k in selic if k in fed}
    k, v = ultimo(dif)
    pico = max((x for x in dif if x >= "2025-01-01"), key=dif.get)
    print("  diferencial Selic - Fed: %s %.2f p.p. (pico desde 2025: %.2f em %s)" % (k, v, dif[pico], pico))
    return dict(id="selic-fed-diferencial", titulo="Selic, juros do Fed e o diferencial",
                subtitulo="% ao ano; Fed = teto da banda; diferencial = Selic menos o teto do Fed, em pontos percentuais",
                unidade="%", diario=True, buracoMax=4000, fonte="Banco Central do Brasil (SGS 432), Federal Reserve e FtM",
                series=[serie("Fed (teto da banda)", AZUL, cf.degraus(fed), 2, rotulo=True),
                        serie("Diferencial", VERMELHO, cf.degraus(dif), 2, rotulo=True),
                        serie("Selic", BRANCO, cf.degraus(selic), 2, largura=3, rotulo=True)])


# ================================================================ Fed: dot plot e futuros

def _celulas(tr):
    return [re.sub(r"\s+", " ", html_mod.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
            for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]


def grafico_dot_plot():
    pag = cf.baixar(SEP_URL, headers=cf.NAVEGADOR).decode("utf-8", "replace")
    tabelas = re.findall(r"<table.*?</table>", pag, re.S)
    dots = next(t for t in tabelas if "Midpoint of target range or target level" in t)
    linhas = [_celulas(r) for r in re.findall(r"<tr.*?</tr>", dots, re.S)]
    cab = linhas[0]
    if not cab[0].startswith("Midpoint") or cab[1:] != ["2026", "2027", "2028", "2029", "Longer run"]:
        raise RuntimeError("cabeçalho inesperado no dot plot: %r" % cab)
    pontos = []                                     # (nível, [contagens])
    for l in linhas[1:]:
        pontos.append((float(l[0]), [int(x) if x else 0 for x in l[1:]]))
    # conferência: a mediana refeita dos pontos contra a da tabela 1 (linha "Federal funds rate")
    t1 = next(t for t in tabelas if "Projected appropriate policy path" in t)
    ff = next(_celulas(r) for r in re.findall(r"<tr.*?</tr>", t1, re.S) if _celulas(r)[:1] == ["Federal funds rate"])
    medianas = []
    for j in range(5):
        vals = sorted(v for v, cs in pontos for _ in range(cs[j]))
        if not 16 <= len(vals) <= 19:
            raise RuntimeError("dot plot: %d participantes na coluna %s" % (len(vals), cab[j + 1]))
        med = statistics.median(vals)
        if abs(round(med, 1) - float(ff[1 + j])) > 0.051:
            raise RuntimeError("dot plot: mediana %.3f contra %s publicada (%s)" % (med, ff[1 + j], cab[j + 1]))
        medianas.append(med)
        print("  dot plot %s: %d participantes" % (cab[j + 1], len(vals)))
    print("  dot plot: medianas %s (tabela 1: %s)" % (["%.3f" % m for m in medianas], ff[1:6]))
    # o gráfico do dot plot do ftm-dados (Chart book), como está no origin/main do lps-ftm;
    # os pontos de dezembro têm de ser os do SEP baixado acima, nível por nível
    txt = subprocess.run(["git", "-C", LPS, "show", "origin/main:scripts/ftm-dados/dados/fomc.json"],
                         check=True, capture_output=True, text=True).stdout
    g = next(x for x in _todos(json.loads(txt)["secoes"]) if x["id"] == "fomc-dot-plot")
    dez = next(v for v in g["variantes"] if v["data"] == "2026-12-09")
    for j, ano in enumerate(dez["anos"]):
        dele = {round(v, 4): n for v, n in dez["pontos"][j]}
        sep = {round(v, 4): cs[j] for v, cs in pontos if cs[j]}
        if dele != sep:
            raise RuntimeError("dot plot do ftm-dados difere do SEP em %s: %r contra %r" % (ano, dele, sep))
        if abs(dez["medianas"][j] - medianas[j]) > 1e-9:
            raise RuntimeError("mediana do ftm-dados %.4f contra %.4f (%s)" % (dez["medianas"][j], medianas[j], ano))
    print("  dot plot do ftm-dados: pontos e medianas de dez/2026 iguais aos do SEP; botões %s"
          % [v["rot"] for v in g["variantes"]])
    return dict(g, link=SEP_URL, rotuloLink="Ver no Fed")


def _todos(secs):
    for sec in secs:
        for g in sec.get("graficos", []):
            yield g
        yield from _todos(sec.get("subsecoes", []))


def tabela_fed_futuros():
    zqz, zqf, zqg, zqh = (wd.yahoo(t, "2026-09-01") for t in ("ZQZ26.CBT", "ZQF27.CBT", "ZQG27.CBT", "ZQH27.CBT"))
    d = max(set(zqz) & set(zqf) & set(zqg) & set(zqh))
    if d < "2026-12-09":
        raise RuntimeError("futuros de fed funds sem fechamento depois da reunião de 09/12 (último %s)" % d)
    dff = {k: v for k, v in fred("DFF", False).items() if "2026-12-01" <= k <= "2026-12-09"}
    if not dff:
        raise RuntimeError("DFF sem dados de dezembro")
    # dias de 1 a 9/12 sem fed funds efetiva publicada (fim de semana ou ainda não saiu): repete o anterior
    antes, ult = [], None
    for i in range(1, 10):
        k = "2026-12-%02d" % i
        ult = dff.get(k, ult if ult is not None else dff[min(dff)])
        antes.append(ult)
    r_antes = sum(antes) / 9
    r_dez = ((100 - zqz[d]) * 31 - r_antes * 9) / 22
    banda = cfd.banda_fed_funds()
    lo, hi = banda[max(banda)]
    if not lo <= r_dez <= hi:
        raise RuntimeError("taxa implícita depois de 09/12 (%.3f) fora da banda %.2f-%.2f" % (r_dez, lo, hi))
    r_jan = 100 - zqg[d]                                   # fevereiro não tem reunião: vale a taxa pós-janeiro
    jan_refeito = (27 * r_dez + 4 * r_jan) / 31            # a decisão de 27/01 vale a partir de 28/01
    if abs(jan_refeito - (100 - zqf[d])) > 0.03:
        raise RuntimeError("contrato de janeiro refeito %.3f contra %.3f cotado" % (jan_refeito, 100 - zqf[d]))
    r_mar = ((100 - zqh[d]) * 31 - 17 * r_jan) / 14        # a decisão de 17/03 vale a partir de 18/03
    p_jan = (r_jan - r_dez) / 0.25
    altas_mar = (r_mar - r_dez) / 0.25
    print("  futuros %s: fed funds efetiva 1-9/12 %.3f; pós-dez %.3f; pós-jan %.3f (alta de 0,25 em janeiro: %.0f%%); "
          "pós-mar %.3f (%.2f altas desde dez); janeiro refeito %.3f x %.3f"
          % (d, r_antes, r_dez, r_jan, 100 * p_jan, r_mar, altas_mar, jan_refeito, 100 - zqf[d]))
    if not 0 <= p_jan <= 1:
        raise RuntimeError("probabilidade de alta em janeiro fora de 0 a 100%%: %.2f" % p_jan)
    linhas = [[{"t": "Hoje (depois de 09/12)", "forte": True}, {"t": br(r_dez, 2) + "%"}, {"t": "-"}, {"t": "-"}],
              [{"t": "27/01/2027", "forte": True}, {"t": br(r_jan, 2) + "%"},
               {"t": br(100 * p_jan, 0) + "%", "forte": True, "cor": AZUL_CL}, {"t": br(r_jan - r_dez, 2, True)}],
              [{"t": "17/03/2027", "forte": True}, {"t": br(r_mar, 2) + "%"}, {"t": "-"},
               {"t": br(r_mar - r_dez, 2, True)}]]
    return dict(id="fed-futuros-janeiro", tipo="tabela",
                titulo="Juros esperados para as reuniões do Fed de janeiro e março de 2027",
                subtitulo="Fed funds efetiva implícita nos futuros, %% ao ano, fechamento de %s; probabilidade de alta "
                          "de 0,25 ponto pelo método do CME FedWatch" % rot_dia(d),
                fonte="CME Group (futuros ZQZ26, ZQF27, ZQG27 e ZQH27, via Yahoo Finance), Federal Reserve (via FRED: "
                      "DFF) e FtM",
                colunas=[{"rot": "Reunião"}, {"rot": "Taxa implícita", "num": True},
                         {"rot": "Probabilidade de alta de 0,25", "num": True},
                         {"rot": "Desde hoje, p.p.", "num": True}],
                linhas=linhas)


# ================================================================ mercado de trabalho e inflação

def _trabalho_eua():
    """O trabalho_eua.py do ftm-dados (lps-ftm), o mesmo que monta o Chart book."""
    import importlib.util
    pasta = os.path.join(LPS, "scripts", "ftm-dados", "scripts")
    antes = list(sys.path)
    spec = importlib.util.spec_from_file_location("ftmd_trabalho_eua", os.path.join(pasta, "trabalho_eua.py"))
    te = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(te)
    finally:
        sys.path[:] = antes                         # o módulo põe a pasta dele no começo do sys.path
    return te


def grafico_payroll():
    """O cartão "Criação de vagas (payroll) não agrícola" do Chart book, com a mesma conta do
    trabalho_eua.py: barras do mês, a revisão desde a primeira divulgação hachurada e a média de 3
    meses, com os botões Total e Setor privado."""
    te = _trabalho_eua()
    total, priv = te.fred("PAYEMS"), te.fred("USPRIV")
    ini = "2022-01"
    prim = te.primeiras_divulgacoes(total)
    atual = te.dif(total)
    revisado = {m: atual[m] - v for m, v in prim.items() if m in atual}
    u = max(total)
    print("  payroll %s: %+.0f mil (primeira divulgação); revisão de %s desde a primeira: %+.0f mil"
          % (u, prim[u], cf.mes_mais(u, -1), revisado[cf.mes_mais(u, -1)]))

    def mensal(rot, s, nome, rev=None):
        series = [te.serie(nome + " no mês", te.AZUL, te.desde(te.dif(s), ini), 0, tipo="barra", rotulo=True)]
        if rev:
            series.append(te.serie("Revisão desde a 1ª divulgação", te.LARANJA,
                                   {m: v for m, v in te.desde(rev, ini).items() if round(v)}, 0, tipo="barra",
                                   recorte=True, sobreTotal=True, hachura=True, tracejado=True))
        series.append(te.serie("Média de 3 meses", te.BRANCO, te.desde(te.media(te.dif(s)), ini), 0, rotulo=True))
        return dict(rot=rot, series=series)
    nota = ("Hachurado: quanto a variação do mês mudou desde a primeira divulgação (revisões mensais e anuais); "
            "o traço pontilhado marca a primeira divulgação. Primeira divulgação pelo Real-Time Data Set do Fed da "
            "Filadélfia e pelo ALFRED (St. Louis Fed). O setor privado não tem esse histórico.")
    return dict(id="eua-payroll-mensal", titulo="Criação de vagas (payroll) não agrícola",
                subtitulo="Mil vagas por mês, com ajuste sazonal", unidade="mil",
                fonte="BLS (via FRED), Fed da Filadélfia, ALFRED e FtM", nota=nota,
                series=mensal("", total, "Total", revisado)["series"],
                variantes=[mensal("Total", total, "Total", revisado), mensal("Setor privado", priv, "Privado")])


def grafico_seguro_desemprego():
    s = {k: v / 1000 for k, v in fred("IC4WSA", False).items()}
    k, v = ultimo(s)
    menor = min((x for x in s if x >= "1970-01-01"), key=s.get)
    abaixo = [x for x in s if x >= "1970-01-01" and s[x] <= v]
    print("  seguro-desemprego (média de 4 semanas) %s: %.1f mil; semanas desde 1970 iguais ou abaixo: %d de %d; "
          "mínima %s %.1f" % (k, v, len(abaixo), len([x for x in s if x >= "1970-01-01"]), menor, s[menor]))
    return dict(id="eua-seguro-desemprego", titulo="Pedidos iniciais de seguro-desemprego nos EUA",
                subtitulo="Mil pedidos por semana, média de 4 semanas, com ajuste sazonal, desde 1967; "
                          "faixas cinza = recessões (NBER)",
                unidade="n", diario=True, buracoMax=10, periodoPadrao="tudo", sombras=cf.recessoes(True),
                limiteEixo=700, fonte="Departamento do Trabalho dos EUA (via FRED: IC4WSA)",
                series=[serie("Média de 4 semanas", BRANCO, s, 1, largura=2, rotulo=True)])


def grafico_difusao_3():
    pce_bea, folhas = cfd.pce_detalhe()
    fr = fred("PCEPI")
    pior = max(abs(pce_bea[k] - fr[k]) for k in sorted(pce_bea)[-24:])
    if pior > 0.002:
        raise RuntimeError("PCE da planilha do BEA não bate com o PCEPI do FRED: %.4f" % pior)
    acima, n = {}, {}
    for k in sorted({k for d in folhas.values() for k in d}):
        ano = cf.mes_mais(k, -12)
        aa = [100 * (d[k] / d[ano] - 1) > 3 for d in folhas.values() if k in d and ano in d]
        if aa:
            acima[k], n[k] = 100 * sum(aa) / len(aa), len(aa)
    acima = desde(acima, "1990-01")
    media = statistics.mean(v for k, v in acima.items() if "2000-01" <= k <= "2019-12")
    k = max(acima)
    print("  PCE: itens acima de 3%% em 12 meses em %s: %.1f%% de %d; média de 2000 a 2019: %.1f%%"
          % (k, acima[k], n[k], media))
    return dict(id="pce-difusao-3", titulo="Itens do PCE com alta acima de 3% em 12 meses",
                subtitulo="%% dos %d itens mais desagregados do PCE; pontilhado = média de 2000 a 2019 (%s%%)"
                          % (n[k], br(media, 1)),
                unidade="pct1", fonte="BEA (tabela 2.4.4U) e FtM",
                series=[mm.linha_fixa("Média de 2000 a 2019", CINZA, round(media, 1), acima),
                        serie("Itens acima de 3% em 12 meses", BRANCO, acima, 1, largura=3, rotulo=True)])


# ================================================================ energia e bolsas

def base100(s, d0):
    b = s[min(k for k in s if k >= d0)]
    return {k: 100 * v / b for k, v in s.items() if k >= d0}


def grafico_energia():
    aba = bis_aba("Graph 1", "Energy and freight costs")
    r_cab = _linha_com(aba, "C", "Oil")
    if aba[r_cab].get("D") != "Natural gas" or aba[r_cab].get("E") != "Diesel":
        raise RuntimeError("BIS gráfico 1.A: cabeçalho inesperado %r" % aba[r_cab])
    nomes = {"C": "Petróleo", "D": "Gás natural", "E": "Diesel"}
    dados = {c: {} for c in nomes}
    for r in sorted(aba):
        b = aba[r].get("B", "")
        if r > r_cab and re.fullmatch(r"\d\d\.\d\d\.\d{4}", b):
            for c in nomes:
                if aba[r].get(c):
                    dados[c][_dia_bis(b)] = float(aba[r][c])
    # conferência: o petróleo do BIS contra o futuro do Brent (Yahoo), na mesma base (31/12/2025 = 100)
    brent = wd.yahoo("BZ=F", "2025-12-01")
    b0 = brent[max(k for k in brent if k <= "2025-12-31")]
    wd.conferir("Petróleo do BIS x Brent (Yahoo)", dados["C"], {k: 100 * v / b0 for k, v in brent.items()}, 5)
    for c, n in nomes.items():
        s = dados[c]
        pico = max(s, key=s.get)
        print("  BIS energia %s: %s %.1f (pico %.1f em %s)" % (n, max(s), s[max(s)], s[pico], pico))
    return dict(id="energia-precos-2026", titulo="Petróleo, gás natural e diesel em 2026",
                subtitulo="Índice, 31/12/2025 = 100, diário",
                unidade="ind", diario=True, buracoMax=6,
                fonte="BIS (Relatório Trimestral de dezembro de 2026, gráfico 1.A; LSEG)",
                link=BIS_QR_URL, rotuloLink="Ver no BIS",
                series=[mm.linha_fixa("31/12/2025", CINZA, 100.0, dados["C"]),
                        serie("Gás natural", VERMELHO, dados["D"], 1, largura=2, rotulo=True),
                        serie("Diesel", AZUL, dados["E"], 1, largura=2, rotulo=True),
                        serie("Petróleo", BRANCO, dados["C"], 1, largura=3, rotulo=True)])


BOLSAS = [("^KS11", "Coreia do Sul (Kospi)", VERMELHO), ("^TWII", "Taiwan (Taiex)", AZUL),
          ("^N225", "Japão (Nikkei)", VERDE), ("^STOXX50E", "Zona do Euro (Euro Stoxx 50)", AZUL_CL),
          ("^GSPC", "EUA (S&P 500)", BRANCO)]


def grafico_bolsas():
    ini = "2023-01-02"
    sp = wd.yahoo("^GSPC", "2022-12-01")
    wd.conferir("S&P 500 (Yahoo x FRED)", sp, desde(fred("SP500", False), "2022-12-01"), 0.5)
    series = []
    for t, nome, cor in BOLSAS:
        b = base100(wd.yahoo(t, "2022-12-01"), ini)
        print("  %s: %s %.1f" % (nome, max(b), b[max(b)]))
        extra = dict(largura=3) if cor == BRANCO else dict(largura=2)
        series.append(serie(nome, cor, b, 1, rotulo=True, **extra))
    return dict(id="bolsas-ia", titulo="Bolsas da Ásia, da Europa e dos EUA desde 2023",
                subtitulo="Índice, início de 2023 = 100, em moeda local; fechamento diário",
                unidade="ind", diario=True, buracoMax=8, fonte="Yahoo Finance (S&P 500 conferido com o FRED) e FtM",
                series=series)


def grafico_divida_paises():
    """Dívida bruta do governo geral em % do PIB nos países das bolsas (FMI, WEO pelo DataMapper)."""
    ano = int(HOJE[:4])
    weo = mm.imf_mapper("GGXWDG_NGDP")
    paises = [("KOR", "Coreia do Sul", VERMELHO), ("TWN", "Taiwan", AZUL), ("JPN", "Japão", VERDE),
              ("EURO", "Zona do Euro", AZUL_CL), ("USA", "EUA", BRANCO)]
    series = []
    for iso, nome, cor in paises:
        d = {"%d-12" % a: v for a, v in weo[iso].items() if 2000 <= a <= ano}
        if "%d-12" % ano not in d:
            raise RuntimeError("FMI sem a dívida de %s em %d" % (nome, ano))
        print("  dívida/PIB %s %d: %.1f%% (desde %s)" % (nome, ano, d["%d-12" % ano], min(d)[:4]))
        series.append(serie(nome, cor, d, 1, rotulo=True, largura=5 if cor == BRANCO else 3))
    return dict(id="divida-paises-bolsas", titulo="Dívida pública da Coreia do Sul, de Taiwan, do Japão, da Zona do "
                                                  "Euro e dos EUA",
                subtitulo="Dívida bruta do governo geral em %% do PIB, anual, desde 2000 (Coreia do Sul desde 2012); %d = estimativa do FMI" % ano,
                unidade="pct1", buracoMax=12, fonte="FMI (World Economic Outlook) e FtM", series=series)


# ================================================================ juros longos

def grafico_treasuries():
    s10, s30 = fred("DGS10", False), fred("DGS30", False)
    m_tudo = statistics.mean(s10.values())
    janela = {k: v for k, v in s10.items() if "2009-01-01" <= k <= "2021-12-31"}
    m_09 = statistics.mean(janela.values())
    k = max(s10)
    set_ = {x: v for x, v in s10.items() if "2026-09-01" <= x <= "2026-09-30"}
    print("  Treasury 10a %s: %.2f (30a %.2f); média desde %s: %.2f; 2009 a 2021: %.2f; máxima de set/26: %.2f"
          % (k, s10[k], s30[max(s30)], min(s10)[:4], m_tudo, m_09, max(set_.values())))
    return dict(id="treasuries-10-30-regime", titulo="Taxas dos títulos do Tesouro americano de 10 e 30 anos",
                subtitulo="%% ao ano, diário, desde 1962 (30 anos desde 1977); pontilhados = média do de 10 anos "
                          "desde 1962 (%s%%) e de 2009 a 2021 (%s%%); faixas cinza = recessões (NBER)"
                          % (br(m_tudo, 1), br(m_09, 1)),
                unidade="%", diario=True, buracoMax=8, periodoPadrao="tudo", sombras=cf.recessoes(True),
                fonte="Federal Reserve (via FRED: DGS10 e DGS30) e FtM",
                series=[mm.linha_fixa("Média do 10 anos desde 1962", CINZA, round(m_tudo, 2), s10),
                        mm.linha_fixa("Média do 10 anos de 2009 a 2021", AZUL_CL, round(m_09, 2), janela),
                        serie("30 anos", VERMELHO, s30, 2, largura=2, rotulo=True),
                        serie("10 anos", BRANCO, s10, 2, largura=3, rotulo=True)])


PAISES_10A = [("US", "EUA", BRANCO), ("FR", "França", VERMELHO), ("IT", "Itália", VERDE),
              ("DE", "Alemanha", AZUL), ("GB", "Reino Unido", AZUL_CL), ("JP", "Japão", VINHO)]


def grafico_10a_paises():
    series = []
    for c, nome, cor in PAISES_10A:
        s = desde(fred("IRLTLT01%sM156N" % c), "2000-01")
        k, v = ultimo(s)
        print("  10 anos %s (OCDE) %s: %.2f" % (nome, k, v))
        extra = dict(largura=3) if cor == BRANCO else dict(largura=2)
        series.append(serie(nome, cor, s, 2, rotulo=True, **extra))
    us_fred = fred("GS10")
    us_ocde = fred("IRLTLT01USM156N")
    pior = max(abs(us_fred[k] - us_ocde[k]) for k in us_ocde if k in us_fred and k >= "2000-01")
    if pior > 0.05:
        raise RuntimeError("10 anos dos EUA: OCDE difere do Fed (GS10) em %.2f" % pior)
    print("  10 anos EUA: OCDE = GS10 (maior diferença %.3f)" % pior)
    return dict(id="juros-10a-paises", titulo="Juros dos títulos de 10 anos dos governos",
                subtitulo="% ao ano, média mensal, desde 2000",
                unidade="%", fonte="OCDE (via FRED: IRLTLT01) e FtM", series=[series[i] for i in (5, 4, 3, 2, 1, 0)])


def jgb_30():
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
                v = l[cab.index("30Y")]
                if v not in ("", "-"):
                    a, m, d = l[0].split("/")
                    out["%s-%02d-%02d" % (a, int(m), int(d))] = float(v)
    return out


def boe(codigo, ini="01/Jan/2000"):
    url = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=%s"
           "&Dateto=now&SeriesCodes=%s&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N" % (ini, codigo))
    out = {}
    for l in csv.reader(io.StringIO(cf.baixar(url, headers=cf.NAVEGADOR).decode("utf-8", "replace"))):
        if len(l) == 2 and re.match(r"\d{2} \w{3} \d{4}$", l[0]):
            out[datetime.datetime.strptime(l[0], "%d %b %Y").date().isoformat()] = float(l[1])
    if len(out) < 100:
        raise RuntimeError("BoE %s: só %d pontos" % (codigo, len(out)))
    return out


def grafico_30a():
    ini = "2000-01-01"
    us = desde(fred("DGS30", False), ini)
    jp = desde(jgb_30(), ini)
    uk = boe("IUDLNPY")
    uk10, ocde_uk = boe("IUDMNPY"), fred("IRLTLT01GBM156N")
    # conferência: média mensal do 10 anos do BoE contra a da OCDE
    meses = {}
    for k, v in uk10.items():
        meses.setdefault(k[:7], []).append(v)
    comuns = [m for m in ocde_uk if m in meses and m >= "2010-01" and m < HOJE[:7]]
    pior = max(abs(statistics.mean(meses[m]) - ocde_uk[m]) for m in comuns)
    if pior > 0.25:
        raise RuntimeError("10 anos do Reino Unido: BoE difere da OCDE em %.2f" % pior)
    print("  Reino Unido 10a: BoE x OCDE em %d meses, maior diferença %.2f" % (len(comuns), pior))
    for nome, s in (("EUA 30a", us), ("Japão 30a", jp), ("Reino Unido 20a", uk)):
        k = max(s)
        pico = max(s, key=s.get)
        out_ = max((x for x in s if x.startswith("2026-10")), key=s.get, default=None)
        print("  %s: %s %.2f; máxima da série %.2f em %s; máxima de out/26: %s"
              % (nome, k, s[k], s[pico], pico, "%.2f em %s" % (s[out_], out_) if out_ else "-"))
    return dict(id="juros-longos-eua-uk-japao", titulo="Juros dos títulos longos dos EUA, do Reino Unido e do Japão",
                subtitulo="% ao ano, diário, desde 2000; 30 anos nos EUA e no Japão, 20 anos no Reino Unido (par yield "
                          "do Banco da Inglaterra)",
                unidade="%", diario=True, buracoMax=8,
                fonte="Federal Reserve (via FRED: DGS30), Ministério das Finanças do Japão, Banco da Inglaterra e FtM",
                series=[serie("Japão, 30 anos", VERDE, jp, 2, largura=2, rotulo=True),
                        serie("Reino Unido, 20 anos", VERMELHO, uk, 2, largura=2, rotulo=True),
                        serie("EUA, 30 anos", BRANCO, us, 2, largura=3, rotulo=True)])


# ================================================================ BIS, Relatório Trimestral de dezembro

def _bis_planilha():
    import xml.etree.ElementTree as ET
    z = zipfile.ZipFile(io.BytesIO(cf.baixar(BIS_QR_XLSX, headers=cf.NAVEGADOR)))
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    rns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    textos = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    abas = {}
    for a in ET.fromstring(z.read("xl/workbook.xml")).iter(ns + "sheet"):
        alvo = rels[a.get(rns + "id")].lstrip("/")
        alvo = alvo if alvo.startswith("xl/") else "xl/" + alvo
        cel = {}
        for c in ET.fromstring(z.read(alvo)).iter(ns + "c"):
            v = c.find(ns + "v")
            if v is None or v.text is None:
                continue
            ref = c.get("r")
            col = re.match(r"[A-Z]+", ref).group(0)
            cel.setdefault(int(ref[len(col):]), {})[col] = textos[int(v.text)] if c.get("t") == "s" else v.text
        abas[a.get("name").replace("\xa0", " ")] = cel
    return abas


_BIS = {}


def bis_aba(nome, titulo):
    if not _BIS:
        _BIS.update(_bis_planilha())
    aba = _BIS[nome]
    t = aba[min(aba)].get("A", "").replace("\xa0", " ")
    if titulo not in t:
        raise RuntimeError("BIS: a aba %s não é mais %r (%r)" % (nome, titulo, t))
    return aba


def _linha_com(aba, col, texto):
    return next(r for r in sorted(aba) if aba[r].get(col, "").replace("\xa0", " ").strip() == texto)


def grafico_bis_emissao():
    aba = bis_aba("Graph 5", "Hyperscalers’ bond issuance")
    r_cab = _linha_com(aba, "G", "USD")
    if aba[r_cab].get("H") != "Foreign currency":
        raise RuntimeError("BIS gráfico 5B: cabeçalho inesperado")
    anos, usd, fx = [], [], []
    for r in sorted(aba):
        if r > r_cab and re.fullmatch(r"\d{4}", aba[r].get("F", "")):
            anos.append(aba[r]["F"])
            usd.append(float(aba[r]["G"]))
            fx.append(float(aba[r]["H"]))
    tot = [a + b for a, b in zip(usd, fx)]
    x = tot[anos.index("2026")] / tot[anos.index("2023")]
    print("  BIS emissão das hyperscalers: %s; 2026/2023 = %.1f vezes" % (dict(zip(anos, [round(t, 1) for t in tot])), x))
    if not 6 <= x <= 9:
        raise RuntimeError("BIS: 2026 sobre 2023 = %.1f, longe das 'quase oito vezes' do relatório" % x)
    return dict(id="bis-emissao-hyperscalers", painel="colunas", unidade="usd-bi0",
                titulo="Emissão de títulos das hyperscalers, por moeda",
                subtitulo="US$ bilhões por ano; 2026 até outubro",
                fonte="BIS (Relatório Trimestral de dezembro de 2026, gráfico 5.B; ICE Data Indices e LSEG)",
                link=BIS_QR_URL, rotuloLink="Ver no BIS", periodos=anos,
                series=[dict(nome="Em dólar", cor=AZUL, v=[round(v, 1) for v in usd]),
                        dict(nome="Em outras moedas", cor=VERMELHO, v=[round(v, 1) for v in fx])])


PAISES_BIS = {"US": "EUA", "JP": "Japão", "DE": "Alemanha", "ES": "Espanha", "NL": "Holanda", "IT": "Itália",
              "FR": "França", "GB": "Reino Unido"}


def grafico_bis_rolagem():
    aba = bis_aba("Graph 5", "Hyperscalers’ bond issuance")
    r_cab = _linha_com(aba, "C", "Total outstanding")
    if aba[r_cab].get("D") != "GDP":
        raise RuntimeError("BIS gráfico 5A: cabeçalho inesperado")
    itens = []
    for r in sorted(aba):
        c = aba[r].get("B", "")
        if r > r_cab and c in PAISES_BIS:
            itens.append([PAISES_BIS[c], round(float(aba[r]["D"]), 1), BRANCO if c == "US" else AZUL])
    if len(itens) != len(PAISES_BIS):
        raise RuntimeError("BIS gráfico 5A: %d países" % len(itens))
    itens.sort(key=lambda x: -x[1])
    print("  BIS dívida a pagar até dez/2027, %% do PIB: %s" % itens)
    return dict(id="bis-rolagem-governos", tipo="ranking", unidade="pct1",
                titulo="Dívida do governo a pagar de outubro de 2026 a dezembro de 2027",
                subtitulo="Em % do PIB",
                fonte="BIS (Relatório Trimestral de dezembro de 2026, gráfico 5.A; FMI e LSEG)",
                link=BIS_QR_URL, rotuloLink="Ver no BIS", itens=itens)


def _dia_bis(t):
    d, m, a = t.split(".")
    return "%s-%s-%s" % (a, m, d)


def grafico_bis_cds():
    aba = bis_aba("Graph B1", "CDS spreads widened unevenly across AI firms")
    r_cab = _linha_com(aba, "C", "AI hyperscalers")
    nomes = {"C": ("Hyperscalers de IA", BRANCO), "D": ("Outras empresas de IA", VERMELHO),
             "E": ("Tecnologia fora da IA", AZUL), "F": ("Demais empresas", CINZA)}
    esperado = {"C": "AI hyperscalers", "D": "Other AI", "E": "Non-AI tech", "F": "Others"}
    if any(aba[r_cab].get(c) != t for c, t in esperado.items()):
        raise RuntimeError("BIS gráfico B1.A: cabeçalho inesperado %r" % aba[r_cab])
    dados = {c: {} for c in nomes}
    for r in sorted(aba):
        b = aba[r].get("B", "")
        if r > r_cab and re.fullmatch(r"\d\d\.\d\d\.\d{4}", b):
            for c in nomes:
                if aba[r].get(c):
                    dados[c][_dia_bis(b)] = float(aba[r][c])
    for c, (n, _) in nomes.items():
        s = dados[c]
        a, b = min(s), max(s)
        print("  BIS CDS %s: %s %.0f -> %s %.0f (%+.0f pb)" % (n, a, s[a], b, s[b], s[b] - s[a]))
    return dict(id="bis-cds-ia", titulo="CDS de 5 anos das empresas de IA e das demais",
                subtitulo="Mediana do spread de CDS de 5 anos, em pontos-base, diário, de junho a outubro de 2026",
                unidade="pb", diario=True, buracoMax=6,
                fonte="BIS (Relatório Trimestral de dezembro de 2026, gráfico B1.A; S&P Global Market Intelligence)",
                link=BIS_QR_URL, rotuloLink="Ver no BIS",
                series=[serie(nomes[c][0], nomes[c][1], dados[c], 1, rotulo=True,
                              **(dict(largura=3) if c == "C" else dict(largura=2))) for c in ("F", "E", "D", "C")])


def grafico_bis_cds_setores():
    aba = bis_aba("Graph 8", "Credit deterioration")
    r_cab = _linha_com(aba, "C", "Hyperscalers")
    nomes = {"C": ("Hyperscalers", BRANCO), "D": ("Fabricantes de semicondutores", VERMELHO),
             "E": ("Resto do S&P 500", AZUL)}
    if aba[r_cab].get("D") != "Semiconductor manufacturers" or aba[r_cab].get("E") != "Rest of S&P 500":
        raise RuntimeError("BIS gráfico 8.A: cabeçalho inesperado")
    dados = {c: {} for c in nomes}
    for r in sorted(aba):
        b = aba[r].get("B", "")
        if r > r_cab and re.fullmatch(r"\d\d\.\d\d\.\d{4}", b):
            for c in nomes:
                if aba[r].get(c):
                    dados[c][_dia_bis(b)] = float(aba[r][c])
    for c, (n, _) in nomes.items():
        s = dados[c]
        print("  BIS CDS setor %s: %s %.0f -> %s %.0f" % (n, min(s), s[min(s)], max(s), s[max(s)]))
    return dict(id="bis-cds-setores", titulo="CDS de 5 anos por setor nos EUA em 2026",
                subtitulo="Spread de CDS de 5 anos, em pontos-base, diário",
                unidade="pb", diario=True, buracoMax=6,
                fonte="BIS (Relatório Trimestral de dezembro de 2026, gráfico 8.A; Moody's e S&P Global Market "
                      "Intelligence)", link=BIS_QR_URL, rotuloLink="Ver no BIS",
                series=[serie(nomes[c][0], nomes[c][1], dados[c], 1, rotulo=True,
                              **(dict(largura=3) if c == "C" else dict(largura=2))) for c in ("E", "D", "C")])


# ================================================================ dólar

def grafico_dolar_amplo():
    s = desde(fred("DTWEXBGS", False), "2025-01-01")
    k, v = ultimo(s)
    base = s[max(x for x in s if x <= "2026-09-01")]
    minimo = min((x for x in s if x >= "2026-01-01"), key=s.get)
    print("  dólar amplo %s: %.2f; desde 1/9/26: %+.1f%%; desde a mínima de 2026 (%s): %+.1f%%"
          % (k, v, 100 * (v / base - 1), minimo, 100 * (v / s[minimo] - 1)))
    return dict(id="dolar-amplo", titulo="Dólar contra as moedas dos parceiros comerciais dos EUA",
                subtitulo="Índice amplo do dólar ponderado pelo comércio, jan/2006 = 100, diário, desde 2025",
                unidade="ind", diario=True, buracoMax=6, fonte="Federal Reserve (H.10, via FRED: DTWEXBGS)",
                series=[serie("Dólar amplo", BRANCO, s, 2, largura=3, rotulo=True)])


def grafico_ptax():
    s = cn.sgs(1, "02/01/2026")
    y = wd.yahoo("BRL=X", "2026-01-01")
    # o Yahoo marca o fechamento às vezes no dia seguinte: cada PTAX vale contra o mesmo dia ou o próximo
    ky = sorted(y)
    pior, onde = 0, None
    for k in s:
        prox = [x for x in ky if x >= k][:2]
        if not prox:
            continue
        d = min(abs(y[x] / s[k] - 1) for x in prox)
        if d > pior:
            pior, onde = d, k
    if pior > 0.03:
        raise RuntimeError("PTAX x Yahoo BRL=X: diferença de %.1f%% em %s" % (100 * pior, onde))
    print("  PTAX x Yahoo BRL=X: maior diferença %.2f%% (%s)" % (100 * pior, onde))
    k, v = ultimo(s)
    minimo = min(s, key=s.get)
    print("  PTAX %s: %.4f; mínima de 2026 %.4f em %s" % (k, v, s[minimo], minimo))
    return dict(id="br-dolar-2026", titulo="Dólar em 2026", subtitulo="R$ por US$, PTAX de venda, diário",
                unidade="brl", diario=True, buracoMax=6, fonte="Banco Central do Brasil (SGS 1)",
                series=[serie("Dólar (PTAX)", BRANCO, s, 4, largura=3, rotulo=True)])


# ================================================================ Brasil

def sidra(url):
    return json.loads(cf.baixar(url))[1:]


def grafico_ipca():
    base = "https://apisidra.ibge.gov.br/values/t/7060/n1/all/v/%s/p/all/c315/7169"
    m12 = {l["D3C"][:4] + "-" + l["D3C"][4:]: float(l["V"]) for l in sidra(base % "2265") if l["V"] not in ("...", "-")}
    mes = {l["D3C"][:4] + "-" + l["D3C"][4:]: float(l["V"]) for l in sidra(base % "63") if l["V"] not in ("...", "-")}
    refeito = {}
    for k in mes:
        ks = [cf.mes_mais(k, -i) for i in range(12)]
        if all(x in mes for x in ks):
            p = 1.0
            for x in ks:
                p *= 1 + mes[x] / 100
            refeito[k] = 100 * (p - 1)
    comuns = [k for k in refeito if k in m12]
    pior = max(abs(refeito[k] - m12[k]) for k in comuns)
    if pior > 0.02:
        raise RuntimeError("IPCA em 12 meses refeito difere do publicado em %.3f p.p." % pior)
    s = desde(m12, INI_META)
    k, v = ultimo(s)
    print("  IPCA %s: %.2f%% em 12 meses (refeito confere, maior diferença %.3f)" % (k, v, pior))
    return dict(id="br-ipca-12m", titulo="IPCA em 12 meses e a meta de inflação",
                subtitulo="Variação %% acumulada em 12 meses; meta de %s%%, com intervalo de %s ponto (teto de %s%%)"
                          % (br(META_IPCA, 0), br(TOLERANCIA_IPCA, 1), br(META_IPCA + TOLERANCIA_IPCA, 1)),
                unidade="%", fonte="IBGE (IPCA, tabela 7060) e FtM",
                series=[mm.linha_fixa("Teto da meta", VERMELHO, META_IPCA + TOLERANCIA_IPCA, s),
                        mm.linha_fixa("Meta", CINZA, META_IPCA, s),
                        serie("IPCA", BRANCO, s, 2, largura=3, rotulo=True)])


def grafico_divida():
    nova = cn.mensal(cn.sgs(13762, "01/01/2007"))
    velha = cn.mensal(cn.sgs(4537, "01/01/2007"))
    for nome, s in (("a partir de 2008", nova), ("até 2007 (FMI)", velha)):
        k, v = ultimo(s)
        print("  dívida bruta, metodologia %s: %s %.2f%% do PIB" % (nome, k, v))
    if max(nova) != max(velha):
        raise RuntimeError("as duas metodologias da dívida terminam em meses diferentes")
    if any(velha[k] < nova[k] for k in nova if k in velha):
        raise RuntimeError("a metodologia antiga ficou abaixo da nova em algum mês")
    return dict(id="br-divida-duas-metodologias", titulo="Dívida bruta do governo geral pelas duas metodologias",
                subtitulo="Em % do PIB, mensal, desde 2007; metodologia até 2007 = com toda a carteira de títulos "
                          "do Tesouro no Banco Central (próxima da do FMI)",
                unidade="%", fonte="Banco Central do Brasil (SGS 13762 e 4537)",
                series=[serie("Metodologia até 2007", VERMELHO, velha, 2, largura=2, rotulo=True),
                        serie("Metodologia a partir de 2008", BRANCO, nova, 2, largura=3, rotulo=True)])


def grafico_dpf():
    g = mm.adaptar(json.loads(json.dumps(mm.graficos_ftm_dados("dados/divida.json")["divida-composicao"])))
    g.pop("comentario", None)
    for v in g.get("variantes", [g]):
        for s in v.get("series", []):
            if s["nome"] == "Taxa Flutuante" and s.get("dados"):
                print("  DPF, %s, Taxa Flutuante (LFT): %s %.2f" % (v.get("rot", ""), s["dados"][-1][0],
                                                                    s["dados"][-1][1]))
    return g


# ================================================================ montagem

BIS_BULLETIN_142 = "https://www.bis.org/publications/bulletin-142-ai-firms-fx-borrowing"

SECOES = [
    ("O mundo volta a subir juros", "fed-funds-banda-ciclos"),
    ("", "juros-desenvolvidos"),
    ("", None),                     # o resto da abertura, depois do gráfico
    ("O Fed de Warsh, expectativas para 2027 e o alerta quântico", "fomc-dot-plot"),
    ("", "fed-futuros-janeiro"),
    ("", ("pib-eua-contribuicoes", "investimento-tres-booms")),
    ("", "coreia-taiwan-cc"),
    ("", "eua-payroll-mensal"),
    ("", "eua-seguro-desemprego"),
    ("", "pce-meses-acima-meta"),
    ("", "pce-difusao-3"),
    ("", None),                     # a filosofia do Fed e o alerta quântico, depois da difusão
    ("Por que o mundo está subindo juros ao mesmo tempo?", "juros-bcs-tabela"),
    ("", "energia-precos-2026"),
    ("", None),                     # a segunda força (IA), sem gráfico
    ("", "divida-paises-bolsas"),
    ("Crédito mais restrito, juros longos, mudança de regime e o alerta do BIS", "treasuries-10-30-regime"),
    ("", "juros-longos-g7"),
    ("", "juros-10a-paises"),
    ("", "juros-longos-eua-uk-japao"),
    ("", "bis-emissao-hyperscalers"),
    ("", "bis-cds-ia"),
    ("", "bis-cds-setores"),
    ("", "bis-ia-fx"),
    ("", "bis-rolagem-governos"),
    ("", "fomc-comunicados"),
    ("", None),                      # dolar-amplo saiu (pedido do autor, 12/12)
    ("O Brasil na contramão e o verdadeiro problema do Real", "selic-fed-diferencial"),
    ("", "br-ipca-12m"),
    ("", "pib-familias-trimestral"),
    ("", "br-dolar-2026"),
    ("", "br-divida-duas-metodologias"),
    ("", None),                      # divida-composicao saiu (pedido do autor, 10/12)
]


# Coreia do Sul e Taiwan num cartão só, com um botão por país. Cada variante
# traz o título, o subtítulo e a fonte do país; a base fica com o que é comum.
def conta_corrente_asia(coreia, taiwan):
    comuns = ("unidade", "barra", "buracoMax")
    for k in comuns:
        if coreia.get(k) != taiwan.get(k):
            raise RuntimeError("Coreia e Taiwan diferem em %s" % k)
    def variante(rot, c):
        return dict(rot=rot, titulo=c["titulo"], subtitulo=c["subtitulo"], fonte=c["fonte"], series=c["series"])
    base = {k: coreia[k] for k in comuns if k in coreia}
    # o cabeçalho do cartão não muda com o botão: título e subtítulo dos dois países
    base.update(id="coreia-taiwan-cc", titulo="Balanço de pagamentos da Coreia do Sul e de Taiwan: conta corrente",
                subtitulo="US$ bilhões, acumulado em 4 trimestres", fonte=coreia["fonte"], varianteNoSubtitulo=False,
                variantes=[variante("Coreia do Sul", coreia), variante("Taiwan", taiwan)])
    return base


# Cada seção tem um gráfico, vários (tupla) ou nenhum (None, só texto).
def _ids_secao(i):
    return [] if i is None else list(i) if isinstance(i, tuple) else [i]


def _ids_secoes():
    return [x for _, i in SECOES for x in _ids_secao(i)]


def main():
    g = {}
    print("Cartões de outras análises…")
    g.update(copiar("cenario-2026-12-09-fomc", ["fed-funds-banda-ciclos", "pce-meses-acima-meta"]))
    g.update(copiar("relatorio-wealth-2026-12", ["investimento-tres-booms", "coreia-cc", "taiwan-cc", "bis-ia-fx",
                                                 "pib-familias-trimestral", "pib-eua-contribuicoes"]))
    # o cartão do relatório de dezembro aponta para o post no X; aqui, a página oficial do boletim
    g["bis-ia-fx"].update(link=BIS_BULLETIN_142, rotuloLink="Ver no BIS")
    g["coreia-taiwan-cc"] = conta_corrente_asia(g.pop("coreia-cc"), g.pop("taiwan-cc"))
    g.update(copiar("missao-global-miami", ["juros-longos-g7"]))
    print("Juros dos bancos centrais…")
    for f in (grafico_juros_mundo, tabela_bcs, grafico_selic_fed):
        x = f()
        g[x["id"]] = x
    print("Fed…")
    for f in (grafico_dot_plot, tabela_fed_futuros, grafico_payroll, grafico_seguro_desemprego, grafico_difusao_3):
        x = f()
        g[x["id"]] = x
    print("Energia e bolsas…")
    for f in (grafico_energia, grafico_divida_paises):
        x = f()
        g[x["id"]] = x
    print("Juros longos…")
    for f in (grafico_treasuries, grafico_10a_paises, grafico_30a):
        x = f()
        g[x["id"]] = x
    print("BIS…")
    for f in (grafico_bis_emissao, grafico_bis_cds, grafico_bis_cds_setores, grafico_bis_rolagem):
        x = f()
        g[x["id"]] = x
    print("Comunicados do FOMC…")
    com = cf.comunicados_fomc()[0]
    datas = [c["data"] for c in com["comunicados"]]
    if datas[-2:] != ["2026-10-28", "2026-12-09"]:
        raise RuntimeError("comparador do FOMC termina em %s, esperado 28/10 e 09/12" % datas[-2:])
    # abre comparando com 16/09, a outra alta de Warsh (pedido do autor), e não com 28/10
    if "2026-09-16" not in datas:
        raise RuntimeError("comparador do FOMC sem o comunicado de 16/09/2026")
    com["padraoAnterior"] = "2026-09-16"
    g["fomc-comunicados"] = com
    print("Dólar e Brasil…")
    for f in (grafico_ptax, grafico_ipca, grafico_divida):
        x = f()
        g[x["id"]] = x
    faltam = [i for i in _ids_secoes() if i not in g]
    if faltam:
        raise SystemExit("gráficos que ninguém gerou: %s" % ", ".join(faltam))
    secoes = [dict(titulo=t, texto="", fontes=[], figuras=[], graficos=[g[x] for x in _ids_secao(i)]) for t, i in SECOES]
    doc = dict(atualizado=HOJE, referencia=HOJE, formato="artigo", grupo=GRUPO, assunto=ASSUNTO,
               fonte="Federal Reserve, BIS, BEA, BLS, CME, OCDE, Tesouro dos EUA, Banco da Inglaterra, Ministério das "
                     "Finanças do Japão, Banco do Canadá, Yahoo Finance, Banco Central do Brasil, IBGE e Tesouro "
                     "Nacional",
               secoes=secoes)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    print("gravado %s (%.0f KB, %d gráficos)" % (SAIDA, os.path.getsize(SAIDA) / 1024, len(secoes)))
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
