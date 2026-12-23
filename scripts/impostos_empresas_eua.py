#!/usr/bin/env python3
"""
Lucro das empresas dos EUA no exterior, imposto das Mag7 e arrecadação do
imposto de renda das empresas pelo Tesouro dos EUA. Gera
dados/impostos-empresas-eua.json. Pedido dele em 23/12/2026 (só gráficos, sem
texto). Rodado à mão: python3 scripts/impostos_empresas_eua.py

DE ONDE VEM CADA COISA
  - Lucro recebido do exterior: BEA, contas nacionais (NIPA, tabela 6.16D),
    pelo FRED (sem User-Agent): lucro com IVA e CCAdj total (CPROFIT e
    A051RC1A027NBEA), das indústrias domésticas (A445RC1Q027SBEA), recebido do
    resto do mundo (B933RC1Q027SBEA e B933RC1A027NBEA), pago ao resto do mundo
    (B934RC1Q027SBEA) e líquido (B394RC1Q027SBEA e B394RC1A027NBEA). O site do
    BEA recusa o download direto da planilha neste servidor.
  - Multinacionais dos EUA por país: IRS, Statistics of Income, relatórios país
    a país (Form 8975), tabelas 1A (todas as entidades) e 1B (só as entidades
    com lucro), anos fiscais 2016 a 2023. O cabeçalho diz "milhares de dólares",
    mas os valores estão em dólares (receita total de US$ 28 tri em 2023): o
    script confere a ordem de grandeza e aborta se mudar.
  - Mag7: SEC, XBRL (companyfacts) dos 10-K. Lucro antes do IR, provisão de IR,
    IR pago em caixa, lucro antes do IR doméstico e estrangeiro, alíquota
    efetiva publicada e alíquota federal da conciliação. Vale o valor do 10-K
    mais recente para cada período (reapresentações).
  - Big Tech no exterior: a mesma fonte da SEC para as oito empresas da figura 5
    do Aspen Economic Strategy Group (Big Tech: reported foreign income, 2016 a
    2023), até o último ano com as oito publicadas. Pedido dele em 23/12/2026.
  - Alíquotas nominais: OCDE, Corporate Tax Statistics (DSD_TAX_CIT@DF_CIT):
    federal (CIT, governo central) e combinada com a estadual média (CIT_C).
  - Arrecadação: OMB, Historical Tables (orçamento do ano fiscal 2027), tabela
    2.1 (receita por fonte) e 10.1 (PIB por ano fiscal), até o ano fiscal 2025;
    ano fiscal 2026 (out/25 a set/26) e a soma em 12 meses pelo Monthly Treasury
    Statement (tabela 4, Fiscal Data); PIB do ano fiscal 2026 pela média dos
    quatro trimestres do BEA (FRED: GDP).

CONFERÊNCIAS (abortam)
  - NIPA: doméstico + resto do mundo líquido = total; recebido - pago = líquido.
  - IRS: regiões + EUA + sem jurisdição = todas as jurisdições (lucro).
  - SEC: alíquota calculada contra a publicada; doméstico + estrangeiro = total;
    alíquota federal da conciliação = 21% desde 2019. Big Tech: nenhum ano
    faltando nas oito empresas.
  - Tesouro: soma dos 12 meses do MTS contra a OMB (anos fiscais 2016 a 2025);
    % do PIB calculado contra a tabela 2.3 da OMB (arredondada); PIB do ano
    fiscal pelo FRED contra a OMB.
  - Linhas: nenhum salto entre pontos maior que o buracoMax do gráfico (o motor
    cortaria a linha).
"""
import csv
import datetime
import functools
import io
import json
import os
import re
import sys
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SAIDA = os.path.join(RAIZ, "dados", "impostos-empresas-eua.json")

AZUL, VERMELHO, VERDE, AZUL_ESCURO = "#4F81BD", "#C0504D", "#9BBB59", "#1F497D"
AZUL_CLARO, VINHO, BRANCO, CINZA = "#8EB4E3", "#632523", "#FFFFFF", "#8a8a86"
AMARELO = "#FFFF00"

NAVEGADOR = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
                           "Chrome/131.0 Safari/537.36"}
SEC_UA = {"User-Agent": "research-script research@example.com"}
JSON_H = {"User-Agent": "ftm-analises", "Accept": "application/json"}

ANOS_CBC = range(2016, 2024)
EMPRESAS = [("Apple", "0000320193"), ("Microsoft", "0000789019"), ("Alphabet", "0001652044"),
            ("Amazon", "0001018724"), ("Meta", "0001326801"), ("Nvidia", "0001045810"), ("Tesla", "0001318605")]
# as oito da figura 5 do Aspen Economic Strategy Group, de baixo para cima na pilha
BIG_TECH = [("Microsoft", "0000789019", AZUL), ("Meta", "0001326801", VERMELHO), ("Alphabet", "0001652044", VERDE),
            ("AMD", "0000002488", CINZA), ("Apple", "0000320193", AZUL_ESCURO), ("Nvidia", "0001045810", AZUL_CLARO),
            ("KLA", "0000319201", VINHO), ("Applied Materials", "0000006951", AMARELO)]
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

# nomes dos países do IRS em português (país que entrar no ranking sem nome aqui aborta)
PAISES = {
    "Ireland": "Irlanda", "Singapore": "Cingapura", "United Kingdom": "Reino Unido", "Switzerland": "Suíça",
    "Canada": "Canadá", "Netherlands": "Países Baixos", "China": "China", "Germany": "Alemanha",
    "Mexico": "México", "India": "Índia", "Cyprus": "Chipre", "Puerto Rico": "Porto Rico",
    "Australia": "Austrália", "Hong Kong": "Hong Kong", "Brazil": "Brasil", "Japan": "Japão",
    "Bermuda": "Bermudas", "Cayman Islands": "Ilhas Cayman", "Luxembourg": "Luxemburgo", "France": "França",
    "Barbados": "Barbados", "Israel": "Israel", "Belgium": "Bélgica", "Korea": "Coreia do Sul",
    "South Korea": "Coreia do Sul", "Taiwan": "Taiwan", "Italy": "Itália", "Spain": "Espanha",
}


def baixar(url, headers=None, tentativas=3):
    erro = None
    for _ in range(tentativas):
        try:
            req = urllib.request.Request(url, headers=headers or {})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            erro = e
    raise RuntimeError("falhou %s: %s" % (url, erro))


def conferir(condicao, msg):
    if not condicao:
        raise RuntimeError("CONFERÊNCIA: " + msg)


def br(v, casas=1):
    return ("%.*f" % (casas, v)).replace(".", ",")


def serie(nome, cor, dados, casas=1, **extra):
    return dict(nome=nome, cor=cor, dados=[[k, round(v, casas)] for k, v in sorted(dados.items()) if v is not None],
                **extra)


def cat(nome, cor, valores, casas=1, **extra):
    """Série de um gráfico de categorias: valores na ordem das categorias (None fica de fora)."""
    return dict(nome=nome, cor=cor, dados=[[str(i), round(v, casas)] for i, v in enumerate(valores) if v is not None],
                **extra)


# ---------- leitor de .xlsx (biblioteca padrão) ----------

def grade_xlsx(conteudo):
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    z = zipfile.ZipFile(io.BytesIO(conteudo))
    textos = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(ns + "si"):
            textos.append("".join(t.text or "" for t in si.iter(ns + "t")))
    planilha = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))[0]

    def coluna(ref):
        n = 0
        for ch in re.match(r"[A-Z]+", ref).group():
            n = n * 26 + ord(ch) - 64
        return n - 1
    out = []
    for row in ET.fromstring(z.read(planilha)).iter(ns + "row"):
        r = {}
        for c in row.iter(ns + "c"):
            v, t = c.find(ns + "v"), c.get("t")
            if t == "inlineStr":
                r[coluna(c.get("r"))] = "".join(x.text or "" for x in c.iter(ns + "t"))
            elif v is not None:
                r[coluna(c.get("r"))] = textos[int(v.text)] if t == "s" else v.text
        out.append([r.get(i) for i in range(max(r) + 1)] if r else [])
    return out


def num(x):
    try:
        return float(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return None


# ---------- 1. BEA (NIPA 6.16D) pelo FRED ----------

def fred(sid):
    txt = baixar("https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + sid).decode()
    out = {}
    for r in csv.DictReader(io.StringIO(txt)):
        v = num(r[sid])
        if v is not None:
            out[r["observation_date"]] = v
    conferir(out, "FRED %s vazio" % sid)
    return out


def trimestral(d):
    """'2026-07-01' -> '2026-09' (mês do fim do trimestre)."""
    return {"%s-%02d" % (k[:4], int(k[5:7]) + 2): v for k, v in d.items()}


def anual(d):
    return {k[:4] + "-01": v for k, v in d.items()}


def lucro_exterior():
    tot, dom = fred("CPROFIT"), fred("A445RC1Q027SBEA")
    rec, pag, liq = fred("B933RC1Q027SBEA"), fred("B934RC1Q027SBEA"), fred("B394RC1Q027SBEA")
    for k in liq:
        conferir(abs(dom[k] + liq[k] - tot[k]) <= 1.0, "NIPA: doméstico + resto do mundo != total em %s" % k)
        conferir(abs(rec[k] - pag[k] - liq[k]) <= 1.0, "NIPA: recebido - pago != líquido em %s" % k)
    tot_a, rec_a, liq_a = fred("A051RC1A027NBEA"), fred("B933RC1A027NBEA"), fred("B394RC1A027NBEA")
    # o anual é a média dos trimestres (taxa anualizada): confere o último ano cheio
    ano = max(k for k in rec_a)
    media = sum(rec[k] for k in rec if k[:4] == ano[:4]) / 4
    conferir(abs(media - rec_a[ano]) <= 1.0, "NIPA: anual recebido %.1f != média dos trimestres %.1f"
             % (rec_a[ano], media))
    q_rec = trimestral({k: 100 * rec[k] / tot[k] for k in rec})
    q_liq = trimestral({k: 100 * liq[k] / tot[k] for k in liq})
    a_rec = anual({k: 100 * rec_a[k] / tot_a[k] for k in rec_a})
    a_liq = anual({k: 100 * liq_a[k] / tot_a[k] for k in liq_a})
    u = max(rec)
    print("  NIPA %s: recebido do exterior US$ %.0f bi (%.1f%% do lucro), líquido US$ %.0f bi (%.1f%%); total US$ %.0f bi"
          % (u, rec[u], 100 * rec[u] / tot[u], liq[u], 100 * liq[u] / tot[u], tot[u]))
    print("  NIPA anual: líquido %s %.1f%%, %s %.1f%%" % (min(a_liq), a_liq[min(a_liq)], max(a_liq), a_liq[max(a_liq)]))
    fonte = "BEA (NIPA, tabela 6.16D), via FRED, e FtM"
    g = dict(id="lucro-exterior-nipa", titulo="Lucro das empresas dos EUA vindo do exterior",
             subtitulo="Em % do lucro total das empresas dos EUA (com IVA e CCAdj)",
             unidade="pct1", fonte=fonte,
             nota="Recebido do exterior: lucro de filiais no exterior e dividendos recebidos de empresas fora dos EUA "
                  "(receipts from the rest of the world). Líquido: recebido menos o lucro que empresas estrangeiras "
                  "levam dos EUA (payments to the rest of the world). Denominador: lucro das empresas com ajuste de "
                  "estoques e de depreciação (IVA e CCAdj), que soma o doméstico e o líquido do exterior.",
             variantes=[
                 dict(rot="Trimestral, desde 2001", buracoMax=3, series=[
                     serie("Recebido do exterior", BRANCO, q_rec, 1, rotulo=True, largura=4),
                     serie("Líquido (recebido menos pago)", AZUL, q_liq, 1, rotulo=True)]),
                 dict(rot="Anual, desde 1948", buracoMax=12, series=[
                     serie("Recebido do exterior", BRANCO, a_rec, 1, rotulo=True, largura=4),
                     serie("Líquido (recebido menos pago)", AZUL, a_liq, 1, rotulo=True)])])
    return g, u


# ---------- 2. IRS: relatórios país a país ----------

def cbc_ano(ano, tabela):
    url = "https://www.irs.gov/pub/irs-soi/%02dit01%scbc.xlsx" % (ano % 100, tabela)
    g = grade_xlsx(baixar(url, NAVEGADOR))
    ih = next(i for i, l in enumerate(g) if l and any(isinstance(x, str) and x.startswith("Profit") for x in l))
    cab, sub = g[ih], g[ih + 1]

    def col(prefixo):
        return next(i for i, x in enumerate(cab) if isinstance(x, str) and x.strip().startswith(prefixo))
    i_rec0 = col("Revenues")
    i_rec = next(i for i in range(i_rec0, len(sub)) if isinstance(sub[i], str) and sub[i].strip() == "Total")
    cols = dict(lucro=col("Profit"), pago=col("Income tax paid"), apurado=col("Income tax accrued"),
                empregados=col("Number of employees"), ativos=col("Tangible assets"), receita=i_rec,
                receita3=i_rec0)
    linhas = {}
    for l in g[ih + 2:]:
        if not l or not isinstance(l[0], str) or len(l) <= cols["lucro"]:
            continue
        nome = re.sub(r"\s+", " ", l[0]).strip()
        if nome.startswith("Stateless entities"):
            nome = "Stateless entities and other countries"   # 2016 a 2022: "other country"
        if num(l[cols["lucro"]]) is None:
            continue
        linhas[nome] = {k: num(l[i]) if i < len(l) else None for k, i in cols.items()}
    todos = linhas["All jurisdictions"]
    # unidade: o cabeçalho diz milhares, os números estão em dólares
    conferir(1e12 <= abs(todos["lucro"]) <= 8e12, "IRS %d%s: lucro total fora da ordem de grandeza (%.3g)"
             % (ano, tabela, todos["lucro"]))
    regioes = [n for n in linhas if n.endswith(", total")]
    soma = sum(linhas[n]["lucro"] for n in regioes) + linhas["United States"]["lucro"] + \
        linhas["Stateless entities and other countries"]["lucro"]
    conferir(abs(soma / todos["lucro"] - 1) <= 0.005, "IRS %d%s: regiões não somam o total (%.4f)"
             % (ano, tabela, soma / todos["lucro"]))
    return linhas


def nome_pt(nome):
    for en, pt in PAISES.items():
        if nome == en or nome.startswith(en + " ("):
            return pt
    raise RuntimeError("IRS: país sem nome em português: %r" % nome)


def cbc(oecd):
    A = {a: cbc_ano(a, "a") for a in ANOS_CBC}
    B = {a: cbc_ano(a, "b") for a in ANOS_CBC}
    fonte = "IRS (Statistics of Income, Country-by-Country Report, Form 8975) e FtM"

    def fatias(T):
        fora, ie, sg = {}, {}, {}
        for a, L in T.items():
            t = L["All jurisdictions"]["lucro"]
            fora["%d-01" % a] = 100 * (t - L["United States"]["lucro"]) / t
            ie["%d-01" % a] = 100 * L["Ireland"]["lucro"] / t
            sg["%d-01" % a] = 100 * L["Singapore"]["lucro"] / t
        return fora, ie, sg
    fb, ieb, sgb = fatias(B)
    fa, iea, sga = fatias(A)
    u = max(ANOS_CBC)
    k = "%d-01" % u
    print("  IRS %d (só com lucro): fora dos EUA %.1f%%, Irlanda %.1f%%, Cingapura %.1f%%; lucro total US$ %.0f bi"
          % (u, fb[k], ieb[k], sgb[k], B[u]["All jurisdictions"]["lucro"] / 1e9))
    print("  IRS %d (todas): fora dos EUA %.1f%%, Irlanda %.1f%%, Cingapura %.1f%%" % (u, fa[k], iea[k], sga[k]))
    g_fatia = dict(
        id="cbc-lucro-exterior", titulo="Lucro das multinacionais dos EUA fora do país, na Irlanda e em Cingapura",
        subtitulo="Em %% do lucro antes do IR de todas as jurisdições; anos fiscais de %d a %d" % (min(ANOS_CBC), u),
        unidade="pct1", fonte=fonte, buracoMax=12,
        nota="Grupos multinacionais com controladora nos EUA e receita anual a partir de US$ 850 milhões, que "
             "entregam o relatório país a país (Form 8975) ao IRS. Lucro antes do imposto de renda declarado por "
             "jurisdição fiscal; inclui o que fica em entidades sem jurisdição fiscal (como sociedades "
             "transparentes).",
        variantes=[
            dict(rot="Só entidades com lucro", series=[
                serie("Fora dos EUA", BRANCO, fb, 1, rotulo=True, largura=4),
                serie("Irlanda", AZUL, ieb, 1, rotulo=True), serie("Cingapura", VERMELHO, sgb, 1, rotulo=True)]),
            dict(rot="Lucro menos prejuízo", series=[
                serie("Fora dos EUA", BRANCO, fa, 1, rotulo=True, largura=4),
                serie("Irlanda", AZUL, iea, 1, rotulo=True), serie("Cingapura", VERMELHO, sga, 1, rotulo=True)])])

    # ranking dos países fora dos EUA (entidades com lucro)
    L = B[u]
    fora = [(v["lucro"], n) for n, v in L.items()
            if n not in ("All jurisdictions", "United States", "Stateless entities and other countries")
            and not n.endswith(", total") and "other countries" not in n.lower() and v["lucro"] is not None]
    fora.sort(reverse=True)
    top = fora[:15]
    cores = {"Irlanda": AZUL, "Cingapura": VERMELHO}
    itens = [[nome_pt(n), round(v / 1e9, 1), cores.get(nome_pt(n), CINZA)] + ([True] if nome_pt(n) in cores else [])
             for v, n in top]
    sem = L["Stateless entities and other countries"]["lucro"] / 1e9
    print("  IRS %d ranking: %s; sem jurisdição e outros US$ %.0f bi" % (u, ", ".join("%s %.0f" % (i[0], i[1])
                                                                                       for i in itens[:5]), sem))
    g_rank = dict(
        id="cbc-ranking-paises", tipo="ranking", unidade="usd-bi",
        titulo="Lucro das multinacionais dos EUA por país, fora dos EUA, %d" % u,
        subtitulo="Lucro antes do IR das entidades com lucro, US$ bilhões; os 15 maiores países",
        fonte=fonte, itens=itens,
        nota="Fora do ranking: entidades sem jurisdição fiscal e países que o IRS não abre, com US$ %s bi."
             % br(sem, 0))

    # Irlanda e Cingapura: fatia no lucro, na receita, no emprego e nos ativos de fora dos EUA
    def fatia_fora(T, pais, campo):
        t = T["All jurisdictions"][campo] - T["United States"][campo]
        return 100 * T[pais][campo] / t
    A_u = A[u]
    campos = [("lucro", "Lucro antes do IR"), ("receita", "Receita total"), ("empregados", "Empregados"),
              ("ativos", "Ativos tangíveis")]
    vie = [fatia_fora(A_u, "Ireland", c) for c, _ in campos]
    vsg = [fatia_fora(A_u, "Singapore", c) for c, _ in campos]
    print("  IRS %d Irlanda (lucro, receita, empregados, ativos, %% de fora): %s" % (u, ", ".join("%.1f" % v for v in vie)))
    print("  IRS %d Cingapura: %s" % (u, ", ".join("%.1f" % v for v in vsg)))
    lpe = {p: A_u[p]["lucro"] / A_u[p]["empregados"] / 1e3 for p in ("Ireland", "Singapore", "United States")}
    lpe_fora = (A_u["All jurisdictions"]["lucro"] - A_u["United States"]["lucro"]) / \
        (A_u["All jurisdictions"]["empregados"] - A_u["United States"]["empregados"]) / 1e3
    print("  IRS %d lucro por empregado (US$ mil): Irlanda %.0f, Cingapura %.0f, EUA %.0f, fora dos EUA %.0f"
          % (u, lpe["Ireland"], lpe["Singapore"], lpe["United States"], lpe_fora))
    g_peso = dict(
        id="cbc-irlanda-cingapura", titulo="Irlanda e Cingapura nas multinacionais dos EUA, %d" % u,
        subtitulo="Em % do total fora dos EUA: lucro, receita, empregados e ativos tangíveis",
        unidade="pct1", fonte=fonte, categorias=[r for _, r in campos], agrupadas=True, valores=True,
        nota="Todas as entidades, com lucro ou prejuízo (tabela 1A). Receita com terceiros e entre empresas do "
             "grupo; ativos tangíveis exceto caixa. Lucro por empregado: Irlanda US$ %s mil, Cingapura US$ %s mil, "
             "EUA US$ %s mil e média fora dos EUA US$ %s mil."
             % tuple(br(v, 0) for v in (lpe["Ireland"], lpe["Singapore"], lpe["United States"], lpe_fora)),
        series=[cat("Irlanda", AZUL, vie, 1, tipo="barra"), cat("Cingapura", VERMELHO, vsg, 1, tipo="barra")])

    # alíquota: imposto sobre o lucro, entidades com lucro
    def taxa(T, campo, pais=None):
        if pais is None:   # fora dos EUA
            return 100 * (T["All jurisdictions"][campo] - T["United States"][campo]) / \
                (T["All jurisdictions"]["lucro"] - T["United States"]["lucro"])
        return 100 * T[pais][campo] / T[pais]["lucro"]
    B_u = B[u]
    cats = ["EUA", "Fora dos EUA", "Irlanda", "Cingapura"]
    paises = ["United States", None, "Ireland", "Singapore"]
    nominal = [oecd[("USA", "CIT_C")][u], None, oecd[("IRL", "CIT_C")][u], oecd[("SGP", "CIT_C")][u]]
    apurado = [taxa(B_u, "apurado", p) for p in paises]
    pago = [taxa(B_u, "pago", p) for p in paises]
    print("  IRS %d imposto apurado/lucro: %s; pago: %s" % (u, ", ".join("%s %.1f" % (c, v) for c, v in zip(cats, apurado)),
                                                         ", ".join("%.1f" % v for v in pago)))
    ie_t = {"%d-01" % a: taxa(B[a], "apurado", "Ireland") for a in ANOS_CBC}
    sg_t = {"%d-01" % a: taxa(B[a], "apurado", "Singapore") for a in ANOS_CBC}
    us_t = {"%d-01" % a: taxa(B[a], "apurado", "United States") for a in ANOS_CBC}
    fo_t = {"%d-01" % a: taxa(B[a], "apurado") for a in ANOS_CBC}
    g_taxa = dict(
        id="cbc-aliquota", titulo="Alíquota nominal e imposto pago pelas multinacionais dos EUA, %d" % u,
        subtitulo="Imposto de renda em % do lucro antes do IR das entidades com lucro",
        unidade="pct1", fonte="IRS (Country-by-Country Report, Form 8975), OCDE (Corporate Tax Statistics) e FtM",
        nota="Alíquota nominal: federal mais a estadual média nos EUA (OCDE, alíquota combinada); Irlanda e "
             "Cingapura, alíquota geral. Imposto apurado: imposto de renda do ano corrente (income tax accrued). "
             "Imposto pago: o que saiu em caixa no ano, que pode incluir impostos de anos anteriores.",
        variantes=[
            dict(rot="%d" % u, categorias=cats, agrupadas=True, valores=True, series=[
                cat("Alíquota nominal", CINZA, nominal, 1, tipo="barra"),
                cat("Imposto apurado no ano", AZUL, apurado, 1, tipo="barra"),
                cat("Imposto pago em caixa", AZUL_ESCURO, pago, 1, tipo="barra")]),
            dict(rot="Imposto apurado, %d a %d" % (min(ANOS_CBC), u), buracoMax=12, series=[
                serie("EUA", BRANCO, us_t, 1, rotulo=True, largura=4), serie("Fora dos EUA", VERDE, fo_t, 1, rotulo=True),
                serie("Irlanda", AZUL, ie_t, 1, rotulo=True), serie("Cingapura", VERMELHO, sg_t, 1, rotulo=True)])])
    return [g_fatia, g_rank, g_peso, g_taxa], u


# ---------- 3. OCDE: alíquotas nominais ----------

def oecd_cit():
    url = ("https://sdmx.oecd.org/public/rest/data/OECD.CTP.TPS,DSD_TAX_CIT@DF_CIT,/USA+IRL+SGP........"
           "?startPeriod=2000&format=csvfile")
    out = {}
    for r in csv.DictReader(io.StringIO(baixar(url, {"User-Agent": "ftm-analises"}).decode("utf-8-sig"))):
        if r["TARGETING"] != "ST" or r["MEASURE"] not in ("CIT", "CIT_C"):
            continue
        out.setdefault((r["REF_AREA"], r["MEASURE"]), {})[int(r["TIME_PERIOD"])] = float(r["OBS_VALUE"])
    conferir(out[("USA", "CIT")][2018] == 21 and out[("USA", "CIT")][2017] == 35, "OCDE: alíquota federal dos EUA")
    return out


# ---------- 4. SEC: Mag7 ----------

PRETAX = ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
          "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"]
PAGO = ["IncomeTaxesPaidNet", "IncomeTaxesPaid"]


@functools.lru_cache(maxsize=None)
def fatos_sec(cik):
    return json.loads(baixar("https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % cik, SEC_UA))


def anuais(fatos, conceitos):
    """{fim: valor} dos períodos de ~1 ano nos 10-K; o 10-K mais recente vale; o 1º conceito tem prioridade."""
    gaap = fatos["facts"]["us-gaap"]
    out = {}
    for conceito in reversed(conceitos):
        if conceito not in gaap:
            continue
        melhor = {}
        for unid in gaap[conceito]["units"].values():
            for x in unid:
                if not x.get("form", "").startswith("10-K") or "start" not in x:
                    continue
                d = (datetime.date.fromisoformat(x["end"]) - datetime.date.fromisoformat(x["start"])).days
                if not 350 <= d <= 380:
                    continue
                if x["end"] not in melhor or x["filed"] > melhor[x["end"]][1]:
                    melhor[x["end"]] = (x["val"], x["filed"])
        out.update({k: v for k, (v, _) in melhor.items()})
    return out


def ano_cal(fim):
    """Ano-calendário com mais meses do ano fiscal (Nvidia: fim em jan conta no ano anterior)."""
    a, m = int(fim[:4]), int(fim[5:7])
    return a - 1 if m <= 2 else a


def rot_fim(fim):
    return "%s/%s" % (MESES[int(fim[5:7]) - 1], fim[2:4])


def mag7(oecd):
    dados = {}
    for nome, cik in EMPRESAS:
        f = fatos_sec(cik)
        P, T = anuais(f, PRETAX), anuais(f, ["IncomeTaxExpenseBenefit"])
        C = anuais(f, PAGO)
        D = anuais(f, ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesDomestic"])
        F = anuais(f, ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesForeign"])
        R = anuais(f, ["EffectiveIncomeTaxRateContinuingOperations"])
        S = anuais(f, ["EffectiveIncomeTaxRateReconciliationAtFederalStatutoryIncomeTaxRate"])
        anos = {}
        for fim in sorted(P):
            if fim not in T or ano_cal(fim) < 2012:   # antes de 2012 não há as sete (Meta abriu capital em 2012)
                continue
            p, t = P[fim], T[fim]
            if fim in R and p > 0:
                conferir(abs(100 * t / p - 100 * R[fim]) <= 0.6, "%s %s: alíquota calculada %.2f%% x publicada %.2f%%"
                         % (nome, fim, 100 * t / p, 100 * R[fim]))
            if fim in D and fim in F and ano_cal(fim) >= 2019:   # o gráfico do exterior usa 2019 em diante
                # Tesla: a divisão exclui a participação de minoritários (até US$ 0,15 bi)
                conferir(abs(D[fim] + F[fim] - p) <= max(0.01 * abs(p), 2e8), "%s %s: doméstico + estrangeiro != total"
                         % (nome, fim))
            if fim in S and ano_cal(fim) >= 2019:
                conferir(abs(S[fim] - 0.21) < 1e-6, "%s %s: alíquota federal da conciliação %.4f" % (nome, fim, S[fim]))
            d, fo = D.get(fim), F.get(fim)
            if d is None and fo is not None:   # Apple só publica o doméstico desde o ano fiscal 2024
                d = p - fo
            anos[ano_cal(fim)] = dict(fim=fim, p=p, t=t, c=C.get(fim), d=d, f=fo)
        dados[nome] = anos
    # último ano fiscal de cada empresa
    cats, book, caixa, ext = [], [], [], []
    soma = dict(p=0, t=0, c=0, f=0, df=0)
    for nome, _ in EMPRESAS:
        x = dados[nome][max(dados[nome])]
        cats.append("%s (%s)" % (nome, rot_fim(x["fim"])))
        book.append(100 * x["t"] / x["p"])
        caixa.append(100 * x["c"] / x["p"])
        ext.append(100 * x["f"] / (x["d"] + x["f"]))
        soma["p"] += x["p"]; soma["t"] += x["t"]; soma["c"] += x["c"]
        soma["f"] += x["f"]; soma["df"] += x["d"] + x["f"]
        print("  %s %s: lucro antes do IR US$ %.1f bi, provisão %.1f%%, pago %.1f%%, exterior %.1f%%"
              % (nome, x["fim"], x["p"] / 1e9, book[-1], caixa[-1], ext[-1]))
    cats.append("Mag7 (soma)")
    book.append(100 * soma["t"] / soma["p"]); caixa.append(100 * soma["c"] / soma["p"])
    ext.append(100 * soma["f"] / soma["df"])
    print("  Mag7 último ano: provisão %.1f%%, pago %.1f%%, exterior %.1f%%; lucro antes do IR US$ %.0f bi"
          % (book[-1], caixa[-1], ext[-1], soma["p"] / 1e9))
    # acumulado desde 2019 (primeiro ano cheio com 21%)
    INI = 2019
    cats2, book2, caixa2, ext2 = [], [], [], []
    s2 = dict(p=0, t=0, c=0, f=0, df=0)
    for nome, _ in EMPRESAS:
        xs = [v for a, v in dados[nome].items() if a >= INI]
        p = sum(x["p"] for x in xs); t = sum(x["t"] for x in xs); c = sum(x["c"] for x in xs)
        fo = sum(x["f"] for x in xs); df = sum(x["d"] + x["f"] for x in xs)
        conferir(all(x["c"] is not None and x["f"] is not None for x in xs), "%s: IR pago ou exterior faltando" % nome)
        cats2.append(nome)
        book2.append(100 * t / p); caixa2.append(100 * c / p); ext2.append(100 * fo / df)
        for k, v in (("p", p), ("t", t), ("c", c), ("f", fo), ("df", df)):
            s2[k] += v
    cats2.append("Mag7 (soma)")
    book2.append(100 * s2["t"] / s2["p"]); caixa2.append(100 * s2["c"] / s2["p"]); ext2.append(100 * s2["f"] / s2["df"])
    print("  Mag7 acumulado desde %d: provisão %.1f%%, pago %.1f%%, exterior %.1f%%" % (INI, book2[-1], caixa2[-1], ext2[-1]))
    fed = oecd[("USA", "CIT")][max(oecd[("USA", "CIT")])]
    comb = oecd[("USA", "CIT_C")][max(oecd[("USA", "CIT_C")])]

    def refs(n):
        return [cat("Alíquota federal (%s%%)" % br(fed, 0), VERDE, [fed] * n, 1, largura=3),
                cat("Federal e estadual (%s%%)" % br(comb, 1), AZUL_CLARO, [comb] * n, 1, largura=3)]
    fonte = "SEC (10-K, XBRL), OCDE (Corporate Tax Statistics) e FtM"
    g_aliq = dict(
        id="mag7-aliquota", titulo="Mag7: alíquota nominal e alíquota efetiva",
        subtitulo="Imposto de renda em % do lucro antes do IR; provisão contábil e imposto pago em caixa",
        unidade="pct1", fonte=fonte,
        nota="Provisão contábil: despesa de imposto de renda da demonstração de resultados (corrente e diferido). "
             "Pago em caixa: imposto de renda pago no ano, líquido de restituições (fluxo de caixa). Ano fiscal "
             "entre parênteses (mês do fim); Apple termina em setembro, Microsoft em junho e Nvidia em janeiro. "
             "Alíquota federal e alíquota combinada com a estadual média: OCDE.",
        variantes=[
            dict(rot="Último ano fiscal", categorias=cats, agrupadas=True, valores=True, series=[
                cat("Provisão contábil", AZUL, book, 1, tipo="barra"),
                cat("Pago em caixa", AZUL_ESCURO, caixa, 1, tipo="barra")] + refs(len(cats))),
            dict(rot="Acumulado desde %d" % INI, categorias=cats2, agrupadas=True, valores=True, series=[
                cat("Provisão contábil", AZUL, book2, 1, tipo="barra"),
                cat("Pago em caixa", AZUL_ESCURO, caixa2, 1, tipo="barra")] + refs(len(cats2)))])
    # histórico da soma das sete
    anos_ok = [a for a in range(2000, 2100) if all(a in dados[n] for n, _ in EMPRESAS)]
    hb, hc = {}, {}
    for a in anos_ok:
        xs = [dados[n][a] for n, _ in EMPRESAS]
        p = sum(x["p"] for x in xs)
        hb["%d-01" % a] = 100 * sum(x["t"] for x in xs) / p
        if all(x["c"] is not None for x in xs):
            hc["%d-01" % a] = 100 * sum(x["c"] for x in xs) / p
    f_h = {"%d-01" % a: v for a, v in oecd[("USA", "CIT")].items() if a >= anos_ok[0] and a <= anos_ok[-1]}
    c_h = {"%d-01" % a: v for a, v in oecd[("USA", "CIT_C")].items() if a >= anos_ok[0] and a <= anos_ok[-1]}
    print("  Mag7 histórico %d a %d: provisão %s; pago %s" % (anos_ok[0], anos_ok[-1],
          ", ".join("%s %.1f" % (k[:4], v) for k, v in sorted(hb.items())[-4:]),
          ", ".join("%s %.1f" % (k[:4], v) for k, v in sorted(hc.items())[-4:])))
    g_hist = dict(
        id="mag7-aliquota-historico", titulo="Mag7: alíquota efetiva da soma das sete empresas, %d a %d"
                                             % (anos_ok[0], anos_ok[-1]),
        subtitulo="Imposto de renda em % do lucro antes do IR somado; alíquota nominal dos EUA para comparar",
        unidade="pct1", fonte=fonte, buracoMax=12,
        eventos=[dict(em="2018-01", rot="Corte para 21%")],
        nota="Soma de Apple, Microsoft, Alphabet, Amazon, Meta, Nvidia e Tesla, cada uma pelo ano fiscal que tem "
             "mais meses no ano-calendário (o ano fiscal da Nvidia que termina em janeiro conta no ano anterior). "
             "Em 2017 e 2018, conforme o ano fiscal, a provisão inclui o imposto único sobre o lucro acumulado no "
             "exterior (transition tax), pago em parcelas por oito anos.",
        series=[serie("Provisão contábil", BRANCO, hb, 1, rotulo=True, largura=4),
                serie("Pago em caixa", AZUL, hc, 1, rotulo=True),
                serie("Alíquota federal", VERDE, f_h, 1, rotulo=True, largura=2),
                serie("Federal e estadual", AZUL_CLARO, c_h, 1, rotulo=True, largura=2)])
    g_ext = dict(
        id="mag7-lucro-exterior", titulo="Mag7: lucro antes do IR declarado no exterior",
        subtitulo="Em % do lucro antes do IR (doméstico mais estrangeiro)",
        unidade="pct1", fonte="SEC (10-K, XBRL) e FtM",
        nota="Divisão do lucro antes do imposto de renda entre operações nos EUA (domestic) e fora (foreign), como "
             "a empresa declara na nota de imposto de renda do 10-K.",
        variantes=[
            dict(rot="Último ano fiscal", categorias=cats, agrupadas=True, valores=True,
                 series=[cat("Lucro no exterior", AZUL, ext, 1, tipo="barra")]),
            dict(rot="Acumulado desde %d" % INI, categorias=cats2, agrupadas=True, valores=True,
                 series=[cat("Lucro no exterior", AZUL, ext2, 1, tipo="barra")])])
    return [g_aliq, g_hist, g_ext]


def exterior_big_tech():
    """Atualiza a figura 5 do Aspen Economic Strategy Group (lucro no exterior de oito empresas, 2016 a 2023)."""
    INI, valores = 2016, {}
    for nome, cik, _ in BIG_TECH:
        f = fatos_sec(cik)
        P = anuais(f, PRETAX)
        D = anuais(f, ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesDomestic"])
        F = {k: v for k, v in anuais(f, ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesForeign"]).items()
             if ano_cal(k) >= INI}
        for fim, v in F.items():
            conferir(fim in P, "%s %s: sem lucro antes do IR total" % (nome, fim))
            if fim in D:
                conferir(abs(D[fim] + v - P[fim]) <= max(0.01 * abs(P[fim]), 2e7),
                         "%s %s: doméstico + estrangeiro != total" % (nome, fim))
        valores[nome] = {ano_cal(k): v / 1e9 for k, v in F.items()}
        conferir(len(valores[nome]) == len(F), "%s: dois anos fiscais no mesmo ano" % nome)
    ult = min(max(v) for v in valores.values())        # último ano com as oito
    anos = list(range(INI, ult + 1))
    for nome, v in valores.items():
        conferir(all(a in v for a in anos), "%s: ano faltando entre %d e %d" % (nome, INI, ult))
    conferir(ult >= 2025, "Big Tech: último ano completo %d" % ult)
    tot = [sum(v[a] for v in valores.values()) for a in anos]
    print("  Big Tech no exterior %d: US$ %.1f bi (%s)" % (ult, tot[-1], ", ".join(
        "%s %.1f" % (n, v[ult]) for n, v in valores.items())))
    print("  Big Tech no exterior, total por ano: " + ", ".join("%d %.1f" % x for x in zip(anos, tot)))
    print("  já publicaram %d: %s" % (ult + 1, ", ".join(n for n, v in valores.items() if ult + 1 in v) or "nenhuma"))
    return dict(
        id="big-tech-lucro-exterior", painel="colunas",
        titulo="Big Tech: lucro declarado no exterior, %d a %d" % (INI, ult),
        subtitulo="Lucro antes do IR fora dos EUA (foreign), em US$ bilhões, por ano fiscal; total em cima da coluna",
        unidade="usd-bi", casas=1, fonte="SEC (10-K, XBRL) e FtM",
        nota="Refaz e atualiza a figura 5 do Aspen Economic Strategy Group (Big Tech: reported foreign income, 2016 a "
             "2023), com as mesmas oito empresas. O ano é o do fim do ano fiscal: junho para Microsoft e KLA, setembro "
             "para Apple, outubro para Applied Materials e dezembro para Meta, Alphabet e AMD; o da Nvidia, que "
             "termina em janeiro, conta no ano anterior. Prejuízo no exterior fica abaixo do zero e entra no total. "
             "O último ano é o mais recente com as oito empresas publicadas.",
        periodos=[str(a) for a in anos], totais=[round(t, 1) for t in tot],
        series=[dict(nome=n, cor=cor, v=[round(valores[n][a], 2) for a in anos]) for n, _, cor in BIG_TECH])


# ---------- 5. Tesouro: imposto de renda das empresas ----------

MTS4 = ("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/mts/mts_table_4"
        "?filter=classification_desc:eq:Corporation%20Income%20Taxes&sort=record_date&page[size]=1000"
        "&fields=record_date,current_month_net_rcpt_amt,current_fytd_net_rcpt_amt")
OMB = "https://www.whitehouse.gov/wp-content/uploads/2026/04/hist%s_fy2027.xlsx"   # trocar no próximo orçamento


def omb_tabela(nome, rotulo):
    g = grade_xlsx(baixar(OMB % nome, NAVEGADOR))
    ih = next(i for i, l in enumerate(g) if l and l[0] == "Fiscal Year")
    ic = next(i for i, x in enumerate(g[ih]) if isinstance(x, str) and x.startswith(rotulo))
    out = {}
    for l in g[ih + 1:]:
        if l and isinstance(l[0], str) and re.fullmatch(r"\d{4}", l[0].strip()):
            v = num(l[ic])
            if v is not None:
                out[int(l[0])] = v
    return out


def tesouro():
    rec_omb = omb_tabela("02z1", "Corporation Income Taxes")          # US$ milhões
    pct_omb = omb_tabela("02z3", "Corporation Income Taxes")          # % do PIB, uma casa
    pib_omb = omb_tabela("10z1", "GDP")                               # US$ bilhões
    mts = json.loads(baixar(MTS4, JSON_H))["data"]
    mes = {r["record_date"][:7]: float(r["current_month_net_rcpt_amt"]) / 1e9 for r in mts}
    fytd = {r["record_date"][:7]: float(r["current_fytd_net_rcpt_amt"]) / 1e9 for r in mts}
    meses = sorted(mes)
    # ano fiscal pelo MTS: out a set
    fy_mts = {}
    for a in range(int(meses[0][:4]) + 1, int(meses[-1][:4]) + 1):
        ms = ["%d-%02d" % (a - 1, m) for m in (10, 11, 12)] + ["%d-%02d" % (a, m) for m in range(1, 10)]
        if all(m in mes for m in ms):
            fy_mts[a] = sum(mes[m] for m in ms)
            conferir(abs(fy_mts[a] - fytd["%d-09" % a]) <= 0.01, "MTS %d: soma dos meses != acumulado no ano" % a)
    for a, v in fy_mts.items():
        if a in rec_omb:
            conferir(abs(v * 1e3 / rec_omb[a] - 1) <= 0.01, "MTS x OMB %d: %.1f x %.1f" % (a, v, rec_omb[a] / 1e3))
    # % do PIB da OMB refeito
    for a, r in rec_omb.items():
        if a in pib_omb and a >= 1940 and a in pct_omb:
            conferir(abs(100 * r / 1e3 / pib_omb[a] - pct_omb[a]) <= 0.051, "OMB %d: %% do PIB não bate" % a)
    gdp = fred("GDP")

    def pib_fy(a):
        ks = ["%d-10-01" % (a - 1), "%d-01-01" % a, "%d-04-01" % a, "%d-07-01" % a]
        return sum(gdp[k] for k in ks) / 4 if all(k in gdp for k in ks) else None
    a_omb = max(a for a in rec_omb if a in pib_omb and a <= max(fy_mts))   # último ano realizado na OMB
    conferir(abs(pib_fy(a_omb) / pib_omb[a_omb] - 1) <= 0.015, "PIB do ano fiscal %d: FRED %.0f x OMB %.0f"
             % (a_omb, pib_fy(a_omb), pib_omb[a_omb]))
    bi = {"%d-01" % a: v / 1e3 for a, v in rec_omb.items() if a <= a_omb}
    pct = {"%d-01" % a: 100 * rec_omb[a] / 1e3 / pib_omb[a] for a in rec_omb if a <= a_omb and a in pib_omb}
    for a in fy_mts:
        if a > a_omb and pib_fy(a):
            bi["%d-01" % a] = fy_mts[a]
            pct["%d-01" % a] = 100 * fy_mts[a] / pib_fy(a)
    u = max(bi)
    print("  Tesouro ano fiscal %s: US$ %.1f bi, %.2f%% do PIB; %d: US$ %.1f bi, %.2f%%"
          % (u[:4], bi[u], pct[u], a_omb, bi["%d-01" % a_omb], pct["%d-01" % a_omb]))
    # média 1950-2017 para o subtítulo
    med = sum(pct["%d-01" % a] for a in range(1950, 2018)) / 68
    fonte = "OMB (Historical Tables, tabelas 2.1 e 10.1), Tesouro dos EUA (Monthly Treasury Statement, tabela 4), BEA (via FRED) e FtM"
    g_ano = dict(
        id="tesouro-irpj-anual", titulo="Imposto de renda das empresas: arrecadação federal dos EUA",
        subtitulo="Corporation income taxes, por ano fiscal (out a set); %s: US$ %s bi e %s%% do PIB"
                  % (u[:4], br(bi[u], 0), br(pct[u], 2)),
        unidade="usd-bi", fonte=fonte, buracoMax=12,
        eventos=[dict(em="1987-01", rot="Reforma de 1986"), dict(em="2018-01", rot="Corte para 21%")],
        nota="Receita líquida de restituições. Até o ano fiscal %d, OMB; %s pela soma dos 12 meses do Monthly "
             "Treasury Statement, sobre o PIB nominal médio de out/%s a set/%s (BEA). Média de 1950 a 2017: %s%% "
             "do PIB." % (a_omb, u[:4], str(int(u[:4]) - 1)[2:], u[2:4], br(med, 1)),
        variantes=[
            dict(rot="% do PIB", unidade="%", series=[serie("% do PIB", BRANCO, pct, 2, rotulo=True, largura=4,
                                                            legenda=False)]),
            dict(rot="US$ bilhões", unidade="usd-bi", series=[serie("US$ bilhões", BRANCO, bi, 1, rotulo=True,
                                                                    largura=4, legenda=False)])])
    # soma em 12 meses
    s12, p12 = {}, {}
    for i in range(11, len(meses)):
        ms = meses[i - 11:i + 1]
        a, m = int(ms[-1][:4]), int(ms[-1][5:])
        if (datetime.date(a, m, 1) - datetime.date(int(ms[0][:4]), int(ms[0][5:]), 1)).days > 340:
            continue
        s12[ms[-1]] = sum(mes[x] for x in ms)
        # PIB dos quatro trimestres terminados no trimestre do mês (só se o trimestre fechou)
        q = (m - 1) // 3
        ks = []
        for j in range(4):
            qq = q - j
            aa = a + (qq // 4)
            ks.append("%d-%02d-01" % (aa, 3 * (qq % 4) + 1))
        if m % 3 == 0 and all(k in gdp for k in ks):
            p12[ms[-1]] = 100 * s12[ms[-1]] / (sum(gdp[k] for k in ks) / 4)
    u12 = max(s12)
    print("  MTS 12 meses até %s: US$ %.1f bi; %% do PIB até %s: %.2f%%" % (u12, s12[u12], max(p12), p12[max(p12)]))
    g_12 = dict(
        id="tesouro-irpj-12m", titulo="Imposto de renda das empresas: arrecadação federal em 12 meses",
        subtitulo="Corporation income taxes, soma em 12 meses; %s/%s: US$ %s bi"
                  % (MESES[int(u12[5:]) - 1], u12[2:4], br(s12[u12], 0)),
        unidade="usd-bi", fonte="Tesouro dos EUA (Monthly Treasury Statement, tabela 4), BEA (via FRED) e FtM",
        eventos=[dict(em="2025-07", rot="One Big Beautiful Bill")],
        nota="Receita líquida de restituições. Em % do PIB: soma em 12 meses sobre o PIB nominal médio dos quatro "
             "trimestres, só no fim de cada trimestre.",
        variantes=[
            dict(rot="US$ bilhões", series=[serie("Em 12 meses", BRANCO, s12, 1, rotulo=True, largura=4, legenda=False)]),
            dict(rot="% do PIB", unidade="%", buracoMax=3, series=[serie("% do PIB", BRANCO, p12, 2, rotulo=True, largura=4,
                                                            legenda=False)])])
    return [g_ano, g_12], u12


def conferir_linhas(doc):
    """O motor só liga pontos a até buracoMax meses (padrão 1): sem isso a linha trimestral ou anual some."""
    for sec in doc["secoes"]:
        for g in sec["graficos"]:
            for v in g.get("variantes") or [g]:
                if g.get("tipo") == "ranking" or g.get("painel") or v.get("categorias") or g.get("categorias"):
                    continue
                for s in v["series"]:
                    ms = [int(k[:4]) * 12 + int(k[5:7]) for k, _ in s["dados"]]
                    salto = max((b - a for a, b in zip(ms, ms[1:])), default=0)
                    limite = s.get("buracoMax") or v.get("buracoMax") or g.get("buracoMax") or 1
                    conferir(salto <= limite, "%s / %s / %s: salto de %d meses com buracoMax %d (linha cortada)"
                             % (g["id"], v.get("rot"), s["nome"], salto, limite))


def main():
    oecd = oecd_cit()
    g_nipa, u_nipa = lucro_exterior()
    g_cbc, u_cbc = cbc(oecd)
    with ThreadPoolExecutor(4) as ex:   # baixa os 10-K de uma vez; mag7 e exterior_big_tech reaproveitam
        list(ex.map(fatos_sec, sorted({e[1] for e in EMPRESAS + BIG_TECH})))
    g_mag = mag7(oecd)
    g_tech = exterior_big_tech()
    g_tes, u_tes = tesouro()
    fonte = "BEA, IRS, SEC, OCDE, OMB, Tesouro dos EUA e FtM"
    doc = dict(
        assunto="Lucro no exterior e imposto das empresas dos EUA", grupo="Análises Variadas", formato="artigo",
        fonte=fonte, referencia=u_tes, atualizado=datetime.date.today().isoformat(),
        secoes=[
            dict(titulo="Lucro no exterior", graficos=[g_nipa] + g_cbc[:3] + [g_tech]),
            dict(titulo="Alíquota nominal e imposto pago", graficos=[g_cbc[3]] + g_mag),
            dict(titulo="Arrecadação do Tesouro", graficos=g_tes)])
    conferir_linhas(doc)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, allow_nan=False, indent=1)
    print("gravado %s" % os.path.relpath(SAIDA, RAIZ))


if __name__ == "__main__":
    sys.exit(main())
