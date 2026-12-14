#!/usr/bin/env python3
"""
China Shock 2.0: Reino Unido. Gera dados/china-shock-uk.json (rascunho: está
nas FONTES do app.js, mas não no PUBLICAR do lps-ftm). Só biblioteca padrão.
Rodado à mão. Pedido dele em 14/12/2026; por enquanto só os gráficos, sem texto.

DE ONDE VEM CADA COISA

  - Balanço de pagamentos do Reino Unido com a China: ONS, Pink Book (capítulo
    9, conta corrente por país), créditos, débitos e saldo de bens, serviços,
    renda primária e secundária, 1999 em diante, £ milhões. A China do Pink
    Book não inclui Hong Kong. A conta financeira bilateral não é publicada
    (só o total com o mundo); dela, só sai o investimento direto: ONS, Foreign
    direct investment involving UK companies (tabelas 2.1 de entrada e saída,
    fluxo direcional, £ milhões, 2015 em diante; "c" = sigiloso, fica buraco).
    PIB nominal: ONS, YBHA.
  - Carros mais vendidos: listas fixas (constante CARROS, ver as fontes lá).
  - Contribuição dos setores para o crescimento do valor adicionado (VA):
      * 1991 em diante: ONS, GDP low level aggregates (VA por seção da CNAE do
        Reino Unido, SIC 2007). Contribuição do setor i no ano t =
        participação nominal de i em t-1 x crescimento real (CVM) de i em t.
        Com o encadeamento anual da ONS, a soma bate com o crescimento do VA
        total (KLA8); o script confere.
      * 1961 a 1990: Sefton e Weale (1995), tabela de produto por setor a
        preços de 1985 (ESCoE), aditiva: contribuição = variação do setor ÷
        total do ano anterior. A soma dos setores bate com o total (custo de
        fatores) com arredondamento; o script confere.
      * Contribuição acumulada desde o ano-base B: soma de c(i,t) x
        Y(t-1)/Y(B), em pontos percentuais do VA de B; a soma dos setores é o
        crescimento real acumulado do VA.
      * Setores agrupados em 12 grupos que existem nas duas fontes (SETORES).
  - Balança comercial da China por parceiro: dados da alfândega (exportação
    FOB, importação CIF, US$). O SAFE não abre por país. Total: OCDE (MEI) via
    FRED, que bate com a alfândega (o "mundo" do IMTS do FMI não serve: erra
    2015-2016 e 2026). UE, Reino Unido e EUA: FMI (IMTS). Os meses que ainda
    faltam nessas duas fontes vêm do boletim mensal da alfândega (GACC,
    tabela 2), conferido contra elas nos meses em comum; no ano corrente vale
    a alfândega (o IMTS da UE de 2026 erra uns 2,5% em três meses). Resto do mundo =
    total - UE - Reino Unido - EUA. A UE é a de 27 países em toda a série.
    PIB da China em US$: FMI, WEO (a edição sai na tela do script).
"""
import datetime
import html
import io
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cenario_fomc as cf  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAIDA = os.path.join(RAIZ, "dados", "china-shock-uk.json")

AZUL, VERMELHO, VERDE = "#4F81BD", "#C0504D", "#9BBB59"
AZUL_ESCURO, AZUL_CLARO, VINHO = "#1F497D", "#8EB4E3", "#632523"
CINZA = "#8a8a86"
BRANCO = cf.BRANCO
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}

ONS = "https://www.ons.gov.uk"
PAG_PINK = ONS + "/economy/nationalaccounts/balanceofpayments/datasets/9geographicalbreakdownofthecurrentaccountthepinkbook2016"
PAG_LLA = ONS + "/economy/grossdomesticproductgdp/datasets/ukgdpolowlevelaggregates"
PAG_IED = ONS + "/businessindustryandtrade/business/businessinnovation/datasets/foreigndirectinvestmentinvolvingukcompanies%s"
YBHA = ONS + "/economy/grossdomesticproductgdp/timeseries/ybha/ukea/data"
SW = "https://escoe-website.s3.amazonaws.com/wp-content/uploads/2018/10/20180355/SeftonWealeTables.xlsx"
IMTS = ("https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/IMTS/+/CHN.XG_FOB_USD+MG_CIF_USD.G998+GBR+USA.M"
        "?dimensionAtObservation=TIME_PERIOD&attributes=dsd&measures=all")
WEO = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.RES/WEO/+/CHN.NGDPD.A?attributes=dsd&measures=all"
GACC = "http://english.customs.gov.cn/statics/report/monthly.html"

# Os 10 carros mais vendidos (emplacamentos de carros novos) em cada ano:
# modelo, país da marca, grupo que controla a marca naquele ano (país da sede).
# 1996: SMMT, via AROnline (Britain's best-selling cars 1965-1999) e Best
# Selling Cars Blog; 2006: SMMT, via Best Selling Cars Blog; 2016: SMMT, via
# best-selling-cars.com; 2026: SMMT, jan-nov/2026 (nota de imprensa de
# 04/12/2026, "Record EV share in November"). Constante de 14/12/2026: trocar
# 2026 pelo ano fechado quando a SMMT publicar dezembro (jan/2027).
CARROS = {
    "1996": [("Ford Fiesta", "EUA", "Ford (EUA)"), ("Ford Escort", "EUA", "Ford (EUA)"),
             ("Ford Mondeo", "EUA", "Ford (EUA)"), ("Vauxhall Vectra", "Reino Unido", "GM (EUA)"),
             ("Vauxhall Astra", "Reino Unido", "GM (EUA)"), ("Vauxhall Corsa", "Reino Unido", "GM (EUA)"),
             ("Rover 400", "Reino Unido", "BMW (Alemanha)"), ("Peugeot 306", "França", "PSA (França)"),
             ("Renault Clio", "França", "Renault (França)"), ("Rover 200", "Reino Unido", "BMW (Alemanha)")],
    "2006": [("Ford Focus", "EUA", "Ford (EUA)"), ("Vauxhall Astra", "Reino Unido", "GM (EUA)"),
             ("Ford Fiesta", "EUA", "Ford (EUA)"), ("Vauxhall Corsa", "Reino Unido", "GM (EUA)"),
             ("Renault Mégane", "França", "Renault (França)"), ("Volkswagen Golf", "Alemanha", "Volkswagen (Alemanha)"),
             ("Renault Clio", "França", "Renault (França)"), ("BMW Série 3", "Alemanha", "BMW (Alemanha)"),
             ("Ford Mondeo", "EUA", "Ford (EUA)"), ("Vauxhall Zafira", "Reino Unido", "GM (EUA)")],
    "2016": [("Ford Fiesta", "EUA", "Ford (EUA)"), ("Vauxhall Corsa", "Reino Unido", "GM (EUA)"),
             ("Ford Focus", "EUA", "Ford (EUA)"), ("Volkswagen Golf", "Alemanha", "Volkswagen (Alemanha)"),
             ("Nissan Qashqai", "Japão", "Nissan (Japão)"), ("Vauxhall Astra", "Reino Unido", "GM (EUA)"),
             ("Volkswagen Polo", "Alemanha", "Volkswagen (Alemanha)"), ("Mini", "Reino Unido", "BMW (Alemanha)"),
             ("Mercedes-Benz Classe C", "Alemanha", "Daimler (Alemanha)"), ("Audi A3", "Alemanha", "Volkswagen (Alemanha)")],
    "2026": [("Ford Puma", "EUA", "Ford (EUA)"), ("Jaecoo 7", "China", "Chery (China)"),
             ("Kia Sportage", "Coreia do Sul", "Hyundai (Coreia do Sul)"), ("Nissan Qashqai", "Japão", "Nissan (Japão)"),
             ("MG HS", "Reino Unido", "SAIC (China)"), ("Vauxhall Corsa", "Reino Unido", "Stellantis (Países Baixos)"),
             ("Volkswagen Golf", "Alemanha", "Volkswagen (Alemanha)"), ("Mini Cooper", "Reino Unido", "BMW (Alemanha)"),
             ("Tesla Model 3", "EUA", "Tesla (EUA)"), ("Volvo XC40", "Suécia", "Geely (China)")],
}
ROT_CARROS = {"1996": "1996", "2006": "2006", "2016": "2016", "2026": "2026 (jan-nov)"}

# grupos de setores: (nome, seções da ONS (SIC 2007), colunas do Sefton e Weale)
SETORES = [
    ("Agropecuária", "A", "B"),
    ("Mineração, petróleo e gás", "B", "CD"),
    ("Indústria de transformação", "C", "E"),
    ("Eletricidade, gás e água", "DE", "G"),
    ("Construção", "F", "F"),
    ("Comércio, hotéis e restaurantes", "GI", "I"),
    ("Transporte e comunicações", "HJ", "H"),
    ("Finanças e serviços às empresas", "KMN", "J"),
    ("Aluguel e imóveis", "L", "K"),
    ("Administração pública e defesa", "O", "L"),
    ("Educação e saúde", "PQ", "M"),
    ("Outros serviços", "RST", "N"),
]
BASES = (1960, 1980, 2000, 2022)


def conferir(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def baixar(url, json_=False):
    for i in range(6):
        try:
            req = urllib.request.Request(url, headers=dict(UA, Accept="application/json") if json_ else UA)
            with urllib.request.urlopen(req, timeout=180) as r:
                b = r.read()
            if b[:200].lower().find(b"error code: 1015") >= 0:          # limite de acessos da ONS (Cloudflare)
                raise IOError("ONS: limite de acessos")
            return json.loads(b) if json_ else b
        except Exception as e:                                        # noqa: BLE001
            ultimo = e
            time.sleep(10 * (i + 1))
    raise RuntimeError("não deu para baixar %s: %s" % (url, ultimo))


def ons_xlsx(pagina):
    """O .xlsx "current" da página do conjunto de dados da ONS."""
    t = baixar(pagina).decode("utf-8", "replace")
    # o Pink Book lista um "current" que dá 404: vale a edição mais nova (thepinkbookAAAA)
    edicoes = sorted(set(re.findall(r'/file\?uri=[^"]*/thepinkbook(\d{4})/[^"]*\.xlsx', t)))
    links = ([x for x in re.findall(r'/file\?uri=[^"]*\.xlsx', t) if "/thepinkbook%s/" % edicoes[-1] in x] if edicoes
             else re.findall(r'/file\?uri=[^"]*/current/[^"]*\.xlsx', t))
    conferir(links, "ONS: sem .xlsx em %s" % pagina)
    print("  ONS: %s" % links[0].rsplit("/", 2)[-2:])
    time.sleep(3)
    b = baixar(ONS + html.unescape(links[0]))
    time.sleep(3)
    return b


def xlsx(conteudo, aba):
    """{linha: {coluna: valor}} de uma aba de .xlsx (aceita célula de texto em linha)."""
    z = zipfile.ZipFile(io.BytesIO(conteudo))
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    rns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    try:
        textos = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
    except KeyError:
        textos = []
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    alvo = next(rels[a.get(rns + "id")] for a in ET.fromstring(z.read("xl/workbook.xml")).iter(ns + "sheet")
                if a.get("name") == aba).lstrip("/")
    alvo = alvo if alvo.startswith("xl/") else "xl/" + alvo
    out = {}
    for c in ET.fromstring(z.read(alvo)).iter(ns + "c"):
        v, t = c.find(ns + "v"), c.get("t")
        if t == "inlineStr":
            val = "".join(x.text or "" for x in c.iter(ns + "t"))
        elif v is None or v.text is None:
            continue
        else:
            val = textos[int(v.text)] if t == "s" else v.text
        ref = c.get("r")
        col = re.match(r"[A-Z]+", ref).group(0)
        out.setdefault(int(ref[len(col):]), {})[col] = val
    return out


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def barras(nome, cor, dados, casas=1, **extra):
    return cf.serie(nome, cor, dados, casas, tipo="barra", **extra)


def linha(nome, cor, dados, casas=1, **extra):
    extra.setdefault("largura", 5)
    extra.setdefault("rotulo", True)
    return cf.serie(nome, cor, dados, casas, **extra)


def achatar(g):
    if len(g.get("variantes", [])) == 1:
        v = g.pop("variantes")[0]
        v.pop("rot", None)
        g.update(v)
    return g


def pct(v):
    return cf.br(v, 1) + "%"


# ---------------------------------------------------------------- BP com a China

def pib_uk():
    d = baixar(YBHA, json_=True)
    out = {int(x["year"]): float(x["value"]) for x in d["years"]}
    print("PIB do Reino Unido (YBHA): %d a %d" % (min(out), max(out)))
    return out


def pink_china():
    """{aba: {"cred"|"deb"|"saldo": {ano: £ milhões}}} da China no capítulo 9 do Pink Book."""
    b = ons_xlsx(PAG_PINK)
    out = {}
    for aba in ("9.2", "9.4", "9.5", "9.6", "9.7"):
        d = xlsx(b, aba)
        cab = next(r for r in sorted(d) if d[r].get("A") == "Country")
        anos = {c: int(v) for c, v in d[cab].items() if re.fullmatch(r"\d{4}", str(v))}
        linhas = [r for r in sorted(d) if r > cab and str(d[r].get("A", "")).strip() == "Asia, China"]
        conferir(len(linhas) == 3, "Pink Book %s: esperava 3 linhas da China, achei %d" % (aba, len(linhas)))
        out[aba] = {k: {a: num(d[r].get(c)) for c, a in anos.items()} for k, r in zip(("cred", "deb", "saldo"), linhas)}
        for a in anos.values():
            x = out[aba]
            conferir(abs(x["cred"][a] - x["deb"][a] - x["saldo"][a]) <= 2,
                     "Pink Book %s %d: crédito - débito != saldo" % (aba, a))
    anos = sorted(out["9.2"]["saldo"])
    for a in anos:
        soma = sum(out[s]["saldo"][a] for s in ("9.4", "9.5", "9.6", "9.7"))
        conferir(abs(soma - out["9.2"]["saldo"][a]) <= 3, "Pink Book %d: componentes != conta corrente" % a)
    print("Pink Book (China): %d a %d; conta corrente %d: £ %.0f mi" % (anos[0], anos[-1], anos[-1], out["9.2"]["saldo"][anos[-1]]))
    return out


def ied_china():
    out = {}
    for lado, pag in (("entrada", "2013inwardtables"), ("saida", "outwardtables")):
        d = xlsx(ons_xlsx(PAG_IED % pag), "2.1")
        cab = next(r for r in sorted(d) if str(d[r].get("A", "")).startswith("Continent"))
        anos = {c: int(v[:4]) for c, v in d[cab].items() if re.match(r"\d{4}\n", str(v))}
        r = [r for r in sorted(d) if r > cab and str(d[r].get("C", "")).strip() == "China"]
        conferir(len(r) == 1, "IED %s: linha da China" % lado)
        out[lado] = {a: num(d[r[0]].get(c)) for c, a in anos.items()}
    sig = [a for a, v in out["entrada"].items() if v is None]
    print("IED China (ONS): %d a %d, sigiloso em %s" % (min(out["entrada"]), max(out["entrada"]), sig))
    return out


def graficos_bp(pink, pib, ied):
    anos = sorted(a for a in pink["9.2"]["saldo"] if a in pib)
    conferir(anos[-1] == max(pink["9.2"]["saldo"]), "falta PIB do último ano do Pink Book")
    k = lambda a: "%d-12" % a                                         # noqa: E731

    def em(d, pib_=False):
        return {k(a): (100 * d[a] / pib[a] if pib_ else d[a] / 1000) for a in anos}
    u = anos[-1]
    cc = pink["9.2"]["saldo"]
    comp = [("Balança comercial (bens)", AZUL, "9.4"), ("Serviços", VERMELHO, "9.5"),
            ("Renda primária", VERDE, "9.6"), ("Renda secundária", AZUL_ESCURO, "9.7")]
    variantes = []
    for rot, un, p, casas in (("em £ bilhões", "gbp-bi", False, 1), ("em % do PIB", "%", True, 2)):
        variantes.append(dict(rot=rot, unidade=un, series=[barras(n, c, em(pink[s]["saldo"], p), casas) for n, c, s in comp]
                              + [linha("Saldo em conta corrente", BRANCO, em(cc, p), casas)]))
    print("  conta corrente com a China %d: £ %.1f bi, %.2f%% do PIB" % (u, cc[u] / 1000, 100 * cc[u] / pib[u]))
    g_cc = dict(id="uk-china-cc", titulo="Conta corrente do Reino Unido com a China por componente",
                subtitulo="Anual, desde %d; %d: £ %s bi (%s do PIB)" % (anos[0], u, cf.br(cc[u] / 1000, 1), pct(100 * cc[u] / pib[u])),
                barra=10, buracoMax=12, fonte="ONS (Pink Book, cap. 9; PIB, YBHA) e FtM", variantes=variantes)
    # fluxos: créditos para cima, débitos para baixo
    renda = lambda lado: {a: pink["9.6"][lado][a] + pink["9.7"][lado][a] for a in anos}     # noqa: E731
    neg = lambda d: {a: -v for a, v in d.items()}                                               # noqa: E731
    fl = [("Exportação de bens", AZUL, pink["9.4"]["cred"]), ("Exportação de serviços", VERMELHO, pink["9.5"]["cred"]),
          ("Renda recebida", VERDE, renda("cred")),
          ("Importação de bens", AZUL_ESCURO, neg(pink["9.4"]["deb"])), ("Importação de serviços", AZUL_CLARO, neg(pink["9.5"]["deb"])),
          ("Renda paga", VINHO, neg(renda("deb")))]
    for a in anos:
        conferir(abs(sum(d[a] for _, _, d in fl) - cc[a]) <= 4, "fluxos com a China %d não fecham o saldo" % a)
    variantes = []
    for rot, un, p, casas in (("em £ bilhões", "gbp-bi", False, 1), ("em % do PIB", "%", True, 2)):
        variantes.append(dict(rot=rot, unidade=un, series=[barras(n, c, em(d, p), casas) for n, c, d in fl]
                              + [linha("Saldo em conta corrente", BRANCO, em(cc, p), casas)]))
    x, m = pink["9.2"]["cred"][u], pink["9.2"]["deb"][u]
    print("  créditos %d: £ %.1f bi; débitos £ %.1f bi" % (u, x / 1000, m / 1000))
    g_fl = dict(id="uk-china-fluxos", titulo="Conta corrente do Reino Unido com a China: créditos e débitos",
                subtitulo="Anual, desde %d; %d: £ %s bi a receber e £ %s bi a pagar"
                          % (anos[0], u, cf.br(x / 1000, 1), cf.br(m / 1000, 1)),
                barra=10, buracoMax=12, fonte="ONS (Pink Book, cap. 9; PIB, YBHA) e FtM", variantes=variantes)
    # investimento direto: entrada positiva, saída negativa
    ent, sai = ied["entrada"], ied["saida"]
    a_ied = sorted(ent)
    liq = {a: ent[a] - sai[a] for a in a_ied if ent[a] is not None and sai[a] is not None}
    ui = max(liq)
    print("  IED %d: China no RU £ %.0f mi, RU na China £ %.0f mi" % (ui, ent[ui], sai[ui]))
    g_ied = dict(id="uk-china-ied", titulo="Investimento direto entre o Reino Unido e a China",
                 subtitulo="Fluxo anual, £ milhões; positivo = entrada de capital; %s sigiloso"
                           % ", ".join(str(a) for a in a_ied if ent[a] is None or sai[a] is None),
                 unidade="gbp-mi", barra=10, buracoMax=12,
                 fonte="ONS (Foreign direct investment involving UK companies) e FtM",
                 series=[barras("IED da China no Reino Unido", AZUL, {k(a): v for a, v in ent.items() if v is not None}, 0),
                         barras("IED do Reino Unido na China", VERMELHO, {k(a): -v for a, v in sai.items() if v is not None}, 0),
                         linha("Saldo", BRANCO, {k(a): v for a, v in liq.items()}, 0)])
    return [achatar(g_cc), achatar(g_fl), g_ied]


# ---------------------------------------------------------------- carros

def grafico_carros():
    variantes = []
    for ano, lista in CARROS.items():
        conferir(len(lista) == 10, "CARROS %s: precisa de 10" % ano)
        linhas = []
        for i, (modelo, pais, grupo) in enumerate(lista, 1):
            ch = lambda t: dict(t=t, cor=VERMELHO, forte=True) if "China" in t else t        # noqa: E731
            linhas.append([str(i), ch(modelo) if "China" in grupo else modelo, ch(pais), ch(grupo)])
        variantes.append(dict(rot=ROT_CARROS[ano], linhas=linhas))
    n = sum("China" in gr for _, _, gr in CARROS["2026"])
    print("  carros: %d de 10 em 2026 com controlador chinês" % n)
    return dict(id="uk-carros", tipo="tabela", titulo="Os 10 carros mais vendidos no Reino Unido",
                subtitulo="Carros novos emplacados; em vermelho, marcas de grupos chineses",
                fonte="SMMT (via AROnline, Best Selling Cars Blog e best-selling-cars.com) e FtM",
                colunas=[{"rot": "Posição"}, {"rot": "Modelo"}, {"rot": "País da marca"},
                         {"rot": "Grupo controlador (sede)"}],
                variantes=variantes)


# ---------------------------------------------------------------- VA por setor

def va_ons():
    """{ano: {seção: (nominal, CVM)}} e o total, do GDP low level aggregates."""
    b = ons_xlsx(PAG_LLA)
    tabs = {}
    for aba in ("1", "2a"):
        d = xlsx(b, aba)
        cab = next(r for r in sorted(d) if any(str(v).startswith("Total GVA") for v in d[r].values()))
        col = {}
        for c, v in d[cab].items():
            s = str(v).split("\n")[0].strip()
            if re.fullmatch(r"[A-T]", s):
                col[s] = c
            elif str(v).startswith("Total GVA"):
                col["TOT"] = c
        conferir(len(col) == 21, "LLA aba %s: achei %d colunas de seção" % (aba, len(col)))
        t = {}
        for r in d:
            a = str(d[r].get("A", "")).strip()
            if re.fullmatch(r"\d{4}", a):
                t[int(a)] = {s: num(d[r].get(c)) for s, c in col.items()}
        tabs[aba] = t
    return tabs["1"], tabs["2a"]


def va_sw():
    """{ano: {coluna: £ milhões de 1985}} do Sefton e Weale (bloco a preços de 1985)."""
    d = xlsx(baixar(SW), "Ind output KP")
    ini = next(r for r in sorted(d) if "1985" in str(d[r].get("P", "")))
    t = {}
    for r in sorted(d):
        a = str(d[r].get("A", "")).strip()
        if r >= ini and re.fullmatch(r"\d{4}", a):
            t[int(a)] = {c: num(d[r].get(c)) or 0.0 for c in "BCDEFGHIJKLMNO"}
    conferir(min(t) <= 1960 and max(t) == 1990, "Sefton e Weale: anos %s a %s" % (min(t), max(t)))
    return t


def contribuicoes():
    """{ano t: {grupo: contribuição (p.p.) para o crescimento do VA em t}} e {ano: crescimento do VA (%)}."""
    nom, cvm = va_ons()
    sw = va_sw()
    c, cresc = {}, {}
    for t in range(1961, 1991):
        tot0 = sw[t - 1]["O"]
        c[t] = {n: 100 * sum(sw[t][x] - sw[t - 1][x] for x in cols) / tot0 for n, _, cols in SETORES}
        cresc[t] = 100 * (sw[t]["O"] / tot0 - 1)
        conferir(abs(sum(c[t].values()) - cresc[t]) <= 0.1, "Sefton e Weale %d: setores != total" % t)
    pior = 0
    for t in range(1991, max(cvm) + 1):
        tot = nom[t - 1]["TOT"]
        c[t] = {n: 100 * sum(nom[t - 1][s] / tot * (cvm[t][s] / cvm[t - 1][s] - 1) for s in secs) for n, secs, _ in SETORES}
        cresc[t] = 100 * (cvm[t]["TOT"] / cvm[t - 1]["TOT"] - 1)
        pior = max(pior, abs(sum(c[t].values()) - cresc[t]))
    conferir(pior <= 0.05, "ONS: soma das contribuições != crescimento do VA (%.3f p.p.)" % pior)
    print("VA: Sefton e Weale 1961-1990, ONS 1991-%d (maior diferença da soma: %.3f p.p.)" % (max(c), pior))
    return c, cresc


def graficos_va():
    c, cresc = contribuicoes()
    fim = max(c)
    ranking, linhas = [], []
    for b in BASES:
        nivel, acum, tot = 1.0, {n: 0.0 for n, _, _ in SETORES}, {}
        serie = {n: {"%d-12" % b: 0.0} for n in acum}
        tot["%d-12" % b] = 0.0
        for t in range(b + 1, fim + 1):
            for n in acum:
                acum[n] += c[t][n] * nivel
                serie[n]["%d-12" % t] = acum[n]
            nivel *= 1 + cresc[t] / 100
            tot["%d-12" % t] = 100 * (nivel - 1)
        conferir(abs(sum(acum.values()) - tot["%d-12" % fim]) <= 0.2, "contribuições acumuladas desde %d != total" % b)
        un = "pp" if b >= 2010 else "pp1"
        casas = 2 if un == "pp" else 1
        ordem = sorted(acum, key=lambda n: -acum[n])
        print("  desde %d: VA %+.1f%%; maior %s %+.1f p.p." % (b, tot["%d-12" % fim], ordem[0], acum[ordem[0]]))
        ranking.append(dict(rot="desde %d" % b, unidade=un,
                            itens=[["Valor adicionado total", round(tot["%d-12" % fim], casas), BRANCO, True]]
                            + [[n, round(acum[n], casas) + 0.0, AZUL if acum[n] >= 0 else VERMELHO] for n in ordem]))
        top = sorted(acum, key=lambda n: -abs(acum[n]))[:6]
        demais = {k: sum(serie[n][k] for n in acum if n not in top) for k in tot}
        cores = [AZUL, VERMELHO, VERDE, AZUL_ESCURO, AZUL_CLARO, VINHO]
        linhas.append(dict(rot="desde %d" % b, unidade=un,
                           series=[barras(n, cor, serie[n], casas) for n, cor in zip(sorted(top, key=lambda n: -acum[n]), cores)]
                           + [barras("Demais setores", CINZA, demais, casas, contorno=True),
                              linha("Valor adicionado total", BRANCO, tot, casas)]))
    g_rank = dict(id="uk-va-setores", tipo="ranking", sinal=True,
                  titulo="Contribuição de cada setor para o crescimento real do valor adicionado do Reino Unido",
                  subtitulo="Acumulado até %d, em pontos percentuais do valor adicionado do ano-base" % fim,
                  fonte="ONS (GDP low level aggregates), Sefton e Weale (1995, via ESCoE) e FtM", variantes=ranking)
    g_lin = dict(id="uk-va-setores-tempo", titulo="Crescimento real acumulado do valor adicionado do Reino Unido por setor",
                 subtitulo="Contribuição acumulada de cada setor, em pontos percentuais do valor adicionado do ano-base",
                 barra=10, buracoMax=12,
                 fonte="ONS (GDP low level aggregates), Sefton e Weale (1995, via ESCoE) e FtM", variantes=linhas)
    return [g_rank, g_lin]


# ---------------------------------------------------------------- balança da China

def imts():
    """{(fluxo, parceiro): {"aaaa-mm": US$ bi}} do IMTS (dados da alfândega da China)."""
    d = baixar(IMTS, json_=True)
    st = d["data"]["structures"][0]
    dims = [[v["id"] for v in x["values"]] for x in st["dimensions"]["series"]]
    nomes = [x["id"] for x in st["dimensions"]["series"]]
    pi, pc = nomes.index("INDICATOR"), nomes.index("COUNTERPART_COUNTRY")
    tempo = [v["value"] for v in st["dimensions"]["observation"][0]["values"]]
    out = {}
    for k, s in d["data"]["dataSets"][0]["series"].items():
        i = [int(x) for x in k.split(":")]
        fl = "x" if dims[pi][i[pi]] == "XG_FOB_USD" else "m"
        par = {"G998": "ue", "GBR": "uk", "USA": "eua"}[dims[pc][i[pc]]]
        out[(fl, par)] = {tempo[int(j)].replace("-M", "-"): float(v[0]) / 1e9 for j, v in s["observations"].items()
                          if v[0] not in (None, "", "NaN")}
    return out


def gacc_mes(url):
    """((ano, mês), {linha: (exportação, importação) do mês em US$ bi}) da tabela 2 do boletim da alfândega."""
    t = baixar(url).decode("utf-8", "replace")
    tit = re.search(r"Origin/Destination,\s*(\d+)\.(\d{4})", t)
    conferir(tit, "GACC: título da tabela 2 em %s" % url)
    out = {}
    for tr in re.findall(r"<tr.*?</tr>", t, re.S | re.I):
        cel = [html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
               for c in re.findall(r"<td.*?</td>", tr, re.S | re.I)]
        if len(cel) < 7:
            continue
        nome = cel[0].rstrip(":：").strip().upper()
        if nome not in ("TOTAL", "EU", "UNITED KINGDOM", "UNITED STATES"):
            continue
        v = [num(x.replace(",", "")) if x not in ("-", "") else 0.0 for x in cel[1:]]
        ix, im = (2, 4) if len(v) >= 9 else (1, 2)              # janeiro só tem uma coluna por fluxo
        conferir(v[ix] is not None and v[im] is not None, "GACC %s: número ilegível" % nome)
        out[{"TOTAL": "tot", "EU": "ue", "UNITED KINGDOM": "uk", "UNITED STATES": "eua"}[nome]] = (v[ix] / 1e6, v[im] / 1e6)
    conferir(len(out) == 4, "GACC: faltam linhas em %s" % url)
    return (int(tit.group(2)), int(tit.group(1))), out


def gacc():
    t = baixar(GACC).decode("utf-8", "replace")
    lin = re.search(r"Imports and Exports by Country.*?</tr>", t, re.S)
    conferir(lin, "GACC: linha da tabela 2 no índice")
    out = {}
    for u, _ in re.findall(r'href="?(http[^" >]+)"?\s*>\s*(\w+)\.', lin.group(0)):
        (a, m), d = gacc_mes(u)
        out["%d-%02d" % (a, m)] = d
        time.sleep(1)
    return out


def weo():
    d = baixar(WEO, json_=True)
    st = d["data"]["structures"][0]
    tempo = [v["value"] for v in st["dimensions"]["observation"][0]["values"]]
    s = next(iter(d["data"]["dataSets"][0]["series"].values()))
    out = {int(tempo[int(j)]): float(v[0]) / 1e9 for j, v in s["observations"].items() if v[0] not in (None, "")}
    ed = s.get("attributes", [None] * 4)[-1]
    print("PIB da China (FMI, WEO): até %d; atualização do país %s" % (max(out), ed))
    return out, ed


def grafico_china():
    fx, fm = cf.fred("XTEXVA01CNM667N"), cf.fred("XTIMVA01CNM667N")
    s = {("x", "tot"): {k: v / 1e9 for k, v in fx.items()}, ("m", "tot"): {k: v / 1e9 for k, v in fm.items()}}
    s.update(imts())
    g = gacc()
    # meses em comum: a alfândega bate com FRED (total) e IMTS (parceiros)? O IMTS
    # da UE em 2026 saiu de 2% a 3% abaixo da alfândega em abr, mai e jul (os outros
    # meses batem); por isso os meses do boletim do ano valem a alfândega, a fonte original.
    pior = {"tot": (0, ""), "par": (0, "")}
    for mes, d in g.items():
        for par, (x, m) in d.items():
            for fl, v in (("x", x), ("m", m)):
                if mes in s[(fl, par)]:
                    q = "tot" if par == "tot" else "par"
                    pior[q] = max(pior[q], (abs(s[(fl, par)][mes] / v - 1), "%s %s %s" % (mes, fl, par)))
    print("GACC x FRED (total): maior diferença %.2f%% (%s); x IMTS (parceiros): %.2f%% (%s)"
          % (100 * pior["tot"][0], pior["tot"][1], 100 * pior["par"][0], pior["par"][1]))
    conferir(pior["tot"][1] and pior["tot"][0] < 0.005, "boletim da alfândega não bate com o total do FRED")
    conferir(pior["par"][1] and pior["par"][0] < 0.05, "boletim da alfândega não bate com o IMTS")
    for mes, d in g.items():
        for par, (x, m) in d.items():
            s[("x", par)][mes] = x
            s[("m", par)][mes] = m
    fim = min(max(v) for v in s.values())
    meses = lambda a: ["%d-%02d" % (a, m) for m in range(1, 13)]       # noqa: E731
    ini = 1992
    for d in s.values():
        conferir(all(k in d for a in range(ini, int(fim[:4])) for k in meses(a)), "balança da China: falta mês")
    saldo = {p: {k: s[("x", p)][k] - s[("m", p)][k] for k in s[("x", p)] if k in s[("m", p)]} for p in ("tot", "ue", "uk", "eua")}
    anos = list(range(ini, int(fim[:4]) + (1 if fim[5:] == "12" else 0)))

    def ano(d, a):
        return sum(d[k] for k in meses(a))
    ult12 = ["%d-%02d" % (int(fim[:4]) - (1 if m > int(fim[5:]) else 0), m) for m in range(1, 13)]
    por = {p: [ano(d, a) for a in anos] + ([sum(d[k] for k in ult12)] if fim[5:] != "12" else []) for p, d in saldo.items()}
    por["resto"] = [t - e - u - a for t, e, u, a in zip(por["tot"], por["ue"], por["uk"], por["eua"])]
    pib, ed = weo()
    mf = int(fim[5:])
    pibs = [pib[a] for a in anos] + ([pib[int(fim[:4]) - 1] * (12 - mf) / 12 + pib[int(fim[:4])] * mf / 12] if mf != 12 else [])
    cats = [str(a) for a in anos] + ([fim[:4]] if mf != 12 else [])
    longas = [str(a) for a in anos] + (["12 meses até %s" % cf.rot_mes(fim)] if mf != 12 else [])
    nomes = [("eua", "EUA", AZUL), ("ue", "União Europeia", VERMELHO), ("uk", "Reino Unido", VERDE),
             ("resto", "Resto do mundo", AZUL_ESCURO)]
    variantes = []
    for rot, un, f, casas in (("em US$ bilhões", "usd-bi", lambda v, i: v, 1),
                              ("em % do PIB da China", "%", lambda v, i: 100 * v / pibs[i], 2)):
        ser = lambda nome, cor, vals, **ex: dict(nome=nome, cor=cor, dados=[[str(i), round(f(v, i), casas)] for i, v in enumerate(vals)], **ex)  # noqa: E731
        variantes.append(dict(rot=rot, unidade=un,
                              series=[ser(n, c, por[p], tipo="barra") for p, n, c in nomes]
                              + [ser("Saldo total", BRANCO, por["tot"], largura=5, rotulo=True)]))
    t, u = por["tot"][-1], por["uk"][-1]
    print("  balança da China, %s: total US$ %.0f bi (%.1f%% do PIB); RU US$ %.1f bi; UE US$ %.0f bi; EUA US$ %.0f bi"
          % (longas[-1], t, 100 * t / pibs[-1], u, por["ue"][-1], por["eua"][-1]))
    sub = "Saldo por ano, desde %d" % ini
    if mf != 12:
        sub += "; %s = 12 meses até %s" % (fim[:4], cf.rot_mes(fim))
    return dict(id="china-balanca-parceiros", titulo="Balança comercial da China por parceiro",
                subtitulo=sub, categorias=cats, categoriasLongas=longas, barra=0.8,
                fonte="Alfândega da China (GACC), via OCDE (MEI), FRED e FMI (IMTS); PIB: FMI (WEO); FtM",
                variantes=variantes)


# ---------------------------------------------------------------- montagem

def main():
    pib = pib_uk()
    time.sleep(3)
    pink = pink_china()
    ied = ied_china()
    g_bp = graficos_bp(pink, pib, ied)
    g_car = grafico_carros()
    g_va = graficos_va()
    g_cn = grafico_china()
    secoes = [dict(titulo="Balanço de pagamentos do Reino Unido com a China", texto="", fontes=[], figuras=[], graficos=g_bp),
              dict(titulo="Balança comercial da China por parceiro", texto="", fontes=[], figuras=[], graficos=[g_cn]),
              dict(titulo="Os carros mais vendidos no Reino Unido", texto="", fontes=[], figuras=[], graficos=[g_car]),
              dict(titulo="Contribuição dos setores para o crescimento do valor adicionado", texto="", fontes=[], figuras=[],
                   graficos=g_va)]
    for sec in secoes:
        for g in sec["graficos"]:
            g["apresentarDaqui"] = True
    doc = dict(assunto="China Shock 2.0: Reino Unido", grupo="Análises Variadas",
               fonte="ONS, SMMT, Sefton e Weale (ESCoE), Alfândega da China (GACC), OCDE, FMI e FtM",
               referencia="%d-12" % max(pink["9.2"]["saldo"]), atualizado=datetime.date.today().isoformat(),
               formato="artigo", secoes=secoes)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    print("gravado %s" % SAIDA)


if __name__ == "__main__":
    main()
