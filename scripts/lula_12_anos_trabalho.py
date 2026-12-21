#!/usr/bin/env python3
"""12 anos de Lula, parte 4: trabalho e empreendedorismo (chamado por lula_12_anos.py).

Pedido de 21/12/2026 (roteiro do Fernando Ulrich): só gráficos, com a faixa dos
presidentes e sombra nos governos Lula. Tudo baixado das fontes oficiais a cada
rodada; nenhum número digitado.

Quebras de série (cada pesquisa é uma linha própria, sem emenda, salvo quando
o gráfico é um índice e diz "encadeada"):
- PNAD anual (2001 a 2015, sem 2010, ano do Censo): pessoas de 10 anos ou mais;
  até 2003 sem a área rural de RO, AC, AM, RR, PA e AP.
- PME (mar/2002 a fev/2016): só seis regiões metropolitanas; média do ano, da
  série do IBGE no Ipeadata (o SIDRA só traz cada região).
- PNAD Contínua (2012 em diante): pessoas de 14 anos ou mais; médias anuais
  (SIDRA, tabelas da PNADC anual) ou média dos quatro trimestres.
- Caged: o antigo (declarações no prazo, sem ajuste) vai até 2019; o Novo Caged
  (eSocial) começa em 2020.

Conferências: PNAD contra PNAD Contínua nos anos em comum (2012 a 2015);
salário mínimo real nosso (INPC) contra o do Ipea; produtividade com dados
anuais do Observatório da Produtividade (FGV Ibre); carga do IRPJ+CSLL do
Brasil igual a 34% desde 2003 na base da Tax Foundation.
"""
import csv
import io
import json
import re
import urllib.request
import zipfile
from collections import defaultdict

import lula_12_anos_seguranca as seg

AZUL, VERMELHO, VERDE, AZUL_ESCURO, AZUL_CLARO, VINHO, AMARELO = (
    seg.AZUL, seg.VERMELHO, seg.VERDE, seg.AZUL_ESCURO, seg.AZUL_CLARO, seg.VINHO, seg.AMARELO)
BRANCO, CINZA = seg.BRANCO, seg.CINZA
baixar, serie, perto, Planilha, num = seg.baixar, seg.serie, seg.perto, seg.Planilha, seg.num

SIDRA = "https://apisidra.ibge.gov.br/values/t/%s/n1/all/v/%s/p/all%s"
IPEA = "https://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='%s')"
FGV = ("https://ibre.fgv.br/sites/default/files/arquivos/u65/"
       "indicador_anual_de_produtividade_do_trabalho_1981-2025.xlsx")
TAXF = ("https://raw.githubusercontent.com/TaxFoundation/worldwide-corporate-tax-rates/master/"
        "final_data/final_data_long.csv")
DB = "https://archive.doingbusiness.org/content/dam/doingBusiness/excel/db-2021/Historical-Data--DB04-DB20-.xlsx"
CVM_OFERTAS = "https://dados.cvm.gov.br/dados/OFERTA/DISTRIB/DADOS/oferta_distribuicao.zip"
CVM_CAD = "https://dados.cvm.gov.br/dados/CIA_ABERTA/CAD/DADOS/cad_cia_aberta.csv"

F_PNAD = "IBGE (PNAD)"
F_PNADC = "IBGE (PNAD Contínua)"
SUB = "; sombra: governos Lula"


# ---------------------------------------------------------------- leitores
def sidra(t, v, cls="", nome_cat=None):
    """{período: valor} do SIDRA (Brasil). Lê as colunas pelo rótulo do cabeçalho."""
    d = json.loads(baixar(SIDRA % (t, v, cls)))
    cab = d[0]
    chave = {nome: k for k, nome in cab.items()}
    kper = next((chave[n + " (Código)"] for n in ("Ano", "Trimestre", "Mês") if n + " (Código)" in chave), None)
    if kper is None:
        raise RuntimeError("SIDRA %s: cabeçalho sem período: %s" % (t, list(cab.values())))
    kvar = chave["Variável (Código)"]
    kcats = [k for k, n in cab.items() if k.endswith("N") and k.startswith("D") and n not in
             ("Brasil", "Variável", "Ano", "Trimestre", "Mês")]
    out = {}
    for r in d[1:]:
        if r[kvar] != str(v):
            raise RuntimeError("SIDRA %s: variável %s no lugar de %s" % (t, r[kvar], v))
        if nome_cat is not None and not any(r[k] == nome_cat for k in kcats):
            raise RuntimeError("SIDRA %s: categoria %r não confere (%s)" % (t, nome_cat, [r[k] for k in kcats]))
        try:
            out[r[kper]] = float(r["V"])
        except ValueError:
            pass  # "-", "...", "X": sem dado
    if not out:
        raise RuntimeError("SIDRA %s v%s%s: vazio" % (t, v, cls))
    return out


def anual(d):
    """Períodos AAAA já anuais -> {ano: valor}."""
    return {int(p): x for p, x in d.items()}


def media_trimestres(d):
    """Média dos quatro trimestres (AAAATT); só anos completos."""
    g = defaultdict(list)
    for p, x in d.items():
        g[int(p[:4])].append(x)
    return {a: sum(v) / 4 for a, v in g.items() if len(v) == 4}


def ipea(cod):
    d = json.loads(baixar(IPEA % cod))["value"]
    return {r["VALDATA"][:7]: r["VALVALOR"] for r in d if r["VALVALOR"] is not None}


def por_ano(mensal, func="media"):
    g = defaultdict(list)
    for m, x in mensal.items():
        g[int(m[:4])].append(x)
    f = (lambda v: sum(v) / 12) if func == "media" else sum
    return {a: f(v) for a, v in g.items() if len(v) == 12}


def razao(a, b, por=100):
    return {k: a[k] / b[k] * por for k in a if k in b and b[k]}


def indice(d, base=2003):
    return {a: v / d[base] * 100 for a, v in d.items()}


def arred(d, c=1):
    return {a: round(v, c) for a, v in d.items()}


def sobrepoe(nome, a, b, tol_pp, anos=None):
    """Duas pesquisas nos anos em comum: diferença máxima em pontos (ou fração)."""
    comum = sorted(set(a) & set(b) & set(anos or a))
    if not comum:
        raise RuntimeError("%s: sem anos em comum" % nome)
    dif = max(abs(a[k] - b[k]) for k in comum)
    if dif > tol_pp:
        raise RuntimeError("%s: diferença de %.2f nos anos em comum %s" % (nome, dif, comum))


# ---------------------------------------------------------------- PNAD e PNAD Contínua
def mercado():
    r = {}
    # desocupação
    pea = anual(sidra(1864, 140, "/c90/3287/c2/0/c1/0/c58/0", "Economicamente ativa"))
    desoc = anual(sidra(1868, 777, "/c11284/98626/c2/0/c58/0", "Desocupadas"))
    r["desoc_pnad"] = razao(desoc, pea)
    r["desoc_pme"] = {a: v for a, v in por_ano(ipea("PAN12_TD12")).items()}
    r["desoc_pnadc"] = anual(sidra(4562, 4099))
    sobrepoe("desocupação PNAD x PNAD Contínua", r["desoc_pnad"], r["desoc_pnadc"], 1.5)
    # emprego com carteira entre os empregados (sem domésticos)
    emp = anual(sidra(1916, 786, "/c12046/0/c2/0/c58/0", "Total"))
    cart = anual(sidra(1916, 786, "/c12046/99449/c2/0/c58/0", "Com carteira de trabalho assinada"))
    r["cart_pnad"] = razao(cart, emp)
    p = lambda c, n: anual(sidra(4361, 4090, "/c11913/%d" % c, n))  # noqa: E731
    priv, pub = p(31721, "Empregado no setor privado, exclusive trabalhador doméstico"), p(31727, "Empregado no setor público")
    priv_c = p(31722, "Empregado no setor privado, exclusive trabalhador doméstico - com carteira de trabalho assinada")
    pub_c = p(31728, "Empregado no setor público, exclusive militar e funcionário público estatutário - "
                     "com carteira de trabalho assinada")
    r["cart_pnadc"] = razao({a: priv_c[a] + pub_c[a] for a in priv_c}, {a: priv[a] + pub[a] for a in priv})
    sobrepoe("carteira PNAD x PNAD Contínua", r["cart_pnad"], r["cart_pnadc"], 2.0)
    r["informal"] = anual(sidra(4708, 12466))
    # CNPJ de empregadores e conta própria
    empr, empr_c = p(96170, "Empregador"), p(45934, "Empregador com CNPJ")
    cp, cp_c = p(96171, "Conta própria"), p(45936, "Conta própria com CNPJ")
    r["cnpj_empr"] = razao(empr_c, empr)
    r["cnpj_cp"] = razao(cp_c, cp)
    r["n_empr"] = empr
    # sindicalização
    ocup = anual(sidra(1891, 696, "/c1/0/c2/0/c12032/0", "Total"))
    sind = anual(sidra(1891, 696, "/c1/0/c2/0/c12032/99211", "Associadas"))
    r["sind_pnad"] = razao(sind, ocup)
    r["sind_pnadc"] = anual(sidra(8677, 12535, "/c887/47938", "Total"))
    # a PNAD de 2015 salta (19,3% contra 16,6% em 2014) e descola da PNAD Contínua: conferir até 2014
    sobrepoe("sindicalização PNAD x PNAD Contínua", r["sind_pnad"], r["sind_pnadc"], 1.0, range(2012, 2015))
    # subutilização, desalento, procura de 2 anos ou mais
    # a tabela anual 4677 não tem 2015: média dos trimestres da 4099, conferida contra a anual
    # (a anual usa pesos próprios e fica até 1,3 ponto acima, como em 2021)
    r["subut"] = media_trimestres(sidra(4099, 4118))
    sobrepoe("subutilização trimestral x anual", r["subut"], anual(sidra(4677, 4118)), 1.5)
    r["desal"] = anual(sidra(4679, 9869))
    r["longo"] = media_trimestres(sidra(1616, 4110, "/c1965/101227", "2 anos ou mais"))
    # rendimento médio de todos os trabalhos (nominal)
    r["rend_pnad_nom"] = rend_pnad()
    r["rend_pnadc_nom"] = anual(sidra(4660, 5929))
    r["rend_pnadc_real_ibge"] = anual(sidra(4660, 5933))
    return r


def rend_pnad():
    """Média de todos os trabalhos só de quem tem rendimento (sem os sem rendimento e sem declaração),
    refeita das classes da tabela 1871 para ficar no mesmo conceito da PNAD Contínua."""
    meta = json.loads(baixar("https://servicodados.ibge.gov.br/api/v3/agregados/1871/metadados"))
    cats = {c["nome"]: c["id"] for cl in meta["classificacoes"] if cl["id"] == 12025 for c in cl["categorias"]}
    fora = {"Total", "Sem rendimento", "Sem declaração"}
    if not fora <= set(cats) or len(cats) != 11:
        raise RuntimeError("PNAD 1871: classes de rendimento mudaram: %s" % list(cats))
    soma_v, soma_n = defaultdict(float), defaultdict(float)
    for nome, c in cats.items():
        if nome in fora:
            continue
        n = anual(sidra(1871, 696, "/c2/6794/c12025/%d" % c, nome))
        v = anual(sidra(1871, 778, "/c2/6794/c12025/%d" % c, nome))
        for a in v:
            soma_v[a] += v[a] * n[a]
            soma_n[a] += n[a]
    return {a: soma_v[a] / soma_n[a] for a in soma_v}


def inpc():
    m = sidra(1736, 2289)
    return {"%s-%s" % (p[:4], p[4:]): x for p, x in m.items()}


def ipca_itens():
    """Índices mensais (dez/1999 = 100) do IPCA geral, plano de saúde e cursos, encadeando as tabelas
    do SIDRA (cada uma cobre uma estrutura de pesos). Cursos: item 8101 "Cursos" até 2011 e
    "Cursos regulares" de 2012 em diante (o IBGE tirou cursos livres do item em jul/2006)."""
    tabs = [(655, {"geral": 7169, "plano": 7695, "cursos": 7768}),
            (2938, {"geral": 7169, "plano": 7695, "cursos": 7768}),
            (1419, {"geral": 7169, "plano": 7695, "cursos": 12427}),
            (7060, {"geral": 7169, "plano": 7695, "cursos": 12427})]
    nomes = {7169: "Índice geral", 7695: "6203.Plano de saúde", 7768: "8101.Cursos", 12427: "8101.Cursos regulares"}
    var = {k: {} for k in ("geral", "plano", "cursos")}
    for t, itens in tabs:
        for k, c in itens.items():
            for p, x in sidra(t, 63, "/c315/%d" % c, nomes[c]).items():
                var[k].setdefault(p, x)
    out = {}
    for k, v in var.items():
        meses = sorted(p for p in v if p >= "200001")
        esperado = ["%d%02d" % (a, m) for a in range(2000, int(meses[-1][:4]) + 1) for m in range(1, 13)]
        esperado = [p for p in esperado if p <= meses[-1]]
        if meses != esperado:
            raise RuntimeError("IPCA %s: meses faltando %s" % (k, sorted(set(esperado) - set(meses))[:5]))
        idx, i = {}, 100.0
        for p in meses:
            i *= 1 + v[p] / 100
            idx["%s-%s" % (p[:4], p[4:])] = i
        out[k] = idx
    return out


def produtividade():
    p = Planilha(baixar(FGV))
    nome = next(n for n in p.folhas if n.startswith("Produtividade"))
    f = p.folha(nome)
    col = None
    for r in sorted(f):
        for c, v in f[r].items():
            if str(v).startswith("Produtividade por Horas Trabalhadas"):
                col, lin0 = c, r
        if col:
            break
    if not col:
        raise RuntimeError("FGV: coluna de produtividade por hora não encontrada")
    out = {}
    for r in sorted(f):
        a = seg.ano_de(f[r].get("A"))
        if r > lin0 and a and f[r].get(col) not in (None, ""):
            out[a] = num(f[r][col])
    if min(out) > 1981 or max(out) < 2025:
        raise RuntimeError("FGV: série de %d a %d" % (min(out), max(out)))
    return out


# ---------------------------------------------------------------- empresas
def caged():
    velho = por_ano(ipea("CAGED12_SALDO12"), "soma")
    novo = por_ano(ipea("CAGED12_SALDON12"), "soma")
    return {a: v for a, v in velho.items() if a >= 2000}, novo


def empresas():
    t = lambda c, n: anual(sidra(2718, 630, "/c12762/117897/c370/9504/c369/%d" % c, n))  # noqa: E731
    return t(9499, "Nascimento"), t(9498, "Saída de atividade"), t(9500, "Total de empresas ativas")


def cvm():
    cad = list(csv.DictReader(io.StringIO(baixar(CVM_CAD).decode("latin-1")), delimiter=";"))
    for k in ("CNPJ_CIA", "DT_REG", "DT_CANCEL"):
        if k not in cad[0]:
            raise RuntimeError("CVM cadastro: coluna %s sumiu" % k)
    cias = {}
    for a in range(2000, 2027):
        d = "%d-12-31" % a
        cias[a] = sum(1 for x in cad if x["DT_REG"] and x["DT_REG"] <= d and (not x["DT_CANCEL"] or x["DT_CANCEL"] > d))
    z = zipfile.ZipFile(io.BytesIO(baixar(CVM_OFERTAS, prazo=300)))
    of = list(csv.DictReader(io.StringIO(z.read("oferta_distribuicao.csv").decode("latin-1")), delimiter=";"))
    r160 = list(csv.DictReader(io.StringIO(z.read("oferta_resolucao_160.csv").decode("latin-1")), delimiter=";"))
    ipos = defaultdict(set)
    # uma oferta inicial por emissor e ano (a CVM lança a parte primária e a secundária em linhas separadas;
    # parte das ofertas antigas vem sem CNPJ, então a chave é o CNPJ ou, na falta, o nome)
    for x in of:
        data = x["Data_Registro_Oferta"]
        if x["Oferta_Inicial"] == "S" and x["Tipo_Ativo"].upper().startswith("AÇ") and data:
            ipos[int(data[:4])].add(re.sub(r"\D", "", x["CNPJ_Emissor"]) or x["Nome_Emissor"].strip().upper())
    for x in r160:
        data = x["Data_Registro"]
        if x["Oferta_inicial"] == "S" and x["Valor_Mobiliario"] == "Ações" and data and "Cancel" not in x["Status_Requerimento"]:
            ipos[int(data[:4])].add(re.sub(r"\D", "", x["CNPJ_Emissor"]) or x["Nome_Emissor"].strip().upper())
    n_ipos = {a: len(ipos.get(a, ())) for a in range(2000, 2027)}
    return n_ipos, cias


def irpj():
    rows = list(csv.DictReader(io.StringIO(baixar(TAXF).decode("utf-8"))))
    taxa = defaultdict(dict)
    ocde = defaultdict(list)
    for x in rows:
        if x["rate"] in ("NA", ""):
            continue
        a = int(x["year"])
        if a < 2000:
            continue
        taxa[x["iso_3"]][a] = float(x["rate"])
        if x["oecd"] == "1":
            ocde[a].append(float(x["rate"]))
    media = {a: sum(v) / len(v) for a, v in ocde.items()}
    n_ocde = {a: len(v) for a, v in ocde.items()}
    if min(n_ocde.values()) < 37:
        raise RuntimeError("Tax Foundation: só %d países da OCDE em algum ano" % min(n_ocde.values()))
    if any(taxa["BRA"][a] != 34 for a in range(2003, max(taxa["BRA"]) + 1)):
        raise RuntimeError("Tax Foundation: alíquota do Brasil diferente de 34% depois de 2003")
    return taxa, media


def doing_business():
    p = Planilha(baixar(DB, prazo=300))
    f = p.folha("DB21 Data")
    cab = None
    for r in sorted(f):
        if f[r].get("A") == "Country code":
            cab = r
            break
    cols = f[cab]
    c_ano = next(c for c, v in cols.items() if v == "DB year")
    c_t = next(c for c, v in cols.items() if v == "Time - Men (days)")
    out = defaultdict(dict)
    for r in sorted(f):
        if r <= cab:
            continue
        cod, ano, v = f[r].get("A"), f[r].get(c_ano), f[r].get(c_t)
        if cod in ("BRA", "BRA_1Sao", "CHL", "COL") and v not in (None, ""):
            out[cod][int(float(ano))] = num(v)
    if min(out["BRA_1Sao"]) != 2004 or max(out["BRA_1Sao"]) != 2020:
        raise RuntimeError("Doing Business: São Paulo de %d a %d" % (min(out["BRA_1Sao"]), max(out["BRA_1Sao"])))
    return out


# ---------------------------------------------------------------- gráficos
def secoes(PRESIDENTES, SOMBRAS):
    m = mercado()
    ip = inpc()
    inpc_a = por_ano(ip)
    ult = max(inpc_a)
    ref_ano = max(m["rend_pnadc_nom"])
    if ref_ano > ult:
        raise RuntimeError("INPC sem o ano %d completo" % ref_ano)
    # rendimento real, R$ do último ano da PNAD Contínua (INPC)
    rend_pnad = {a: v * inpc_a[ref_ano] / ip["%d-09" % a] for a, v in m["rend_pnad_nom"].items()}  # PNAD: setembro
    rend_pnadc = {a: v * inpc_a[ref_ano] / inpc_a[a] for a, v in m["rend_pnadc_nom"].items()}
    sobrepoe("rendimento real PNAD x PNAD Contínua (fração)", {a: 1 for a in rend_pnad},
             {a: rend_pnadc[a] / rend_pnad[a] for a in rend_pnadc if a in rend_pnad}, 0.25)
    perto("rendimento real PNADC %d nosso x IBGE" % ref_ano, rend_pnadc[ref_ano], m["rend_pnadc_real_ibge"][ref_ano], 0.03)
    sm_nom = por_ano(ipea("MTE12_SALMIN12"))
    sm_real = {a: sm_nom[a] * inpc_a[ref_ano] / inpc_a[a] for a in sm_nom if a in inpc_a and a >= 2000}
    sm_ipea = por_ano(ipea("GAC12_SALMINRE12"))
    perto("salário mínimo real 2003-%d nosso x Ipea" % ref_ano, sm_real[ref_ano] / sm_real[2003],
          sm_ipea[ref_ano] / sm_ipea[2003], 0.03)
    prod = produtividade()
    # índices 2003 = 100; PNAD Contínua encadeada na PNAD em 2012
    i_pnad = indice(rend_pnad)
    i_pnadc = {a: i_pnad[2012] * rend_pnadc[a] / rend_pnadc[2012] for a in rend_pnadc}
    i_sm = indice(sm_real)
    i_prod = indice({a: v for a, v in prod.items() if a >= 2000})
    # preços e rendimentos nominais
    it = ipca_itens()
    ipca_a = {k: indice(por_ano(v)) for k, v in it.items()}
    sm_i = indice({a: v for a, v in sm_nom.items() if a >= 2000})
    rn_pnad = indice(m["rend_pnad_nom"])
    rn_pnadc = {a: rn_pnad[2012] * m["rend_pnadc_nom"][a] / m["rend_pnadc_nom"][2012] for a in m["rend_pnadc_nom"]}
    cag_v, cag_n = caged()
    nasc, saida, ativas = empresas()
    ipos, cias = cvm()
    cit, cit_ocde = irpj()
    db = doing_business()

    base = dict(buracoMax=12, presidentes=PRESIDENTES, sombras=SOMBRAS)
    g1, g2 = [], []
    g1.append(dict(base, id="lula12-trab-desocupacao", unidade="%", eixo=dict(min=0),
                   titulo="Taxa de desocupação, 2001 a %d" % max(m["desoc_pnadc"]),
                   subtitulo="% da força de trabalho; três pesquisas sem emenda" + SUB,
                   fonte="IBGE (PNAD, PME e PNAD Contínua) e FtM",
                   series=[serie("PME (seis regiões metropolitanas)", VERMELHO, arred(m["desoc_pme"])),
                           serie("PNAD", AZUL, arred(m["desoc_pnad"])),
                           serie("PNAD Contínua", BRANCO, arred(m["desoc_pnadc"]), rotulo=True)]))
    g1.append(dict(base, id="lula12-trab-longo", unidade="%", eixo=dict(min=0),
                   titulo="Subutilização, desalento e procura por trabalho há dois anos ou mais, 2012 a %d" % max(m["subut"]),
                   subtitulo="%; médias anuais" + SUB, fonte=F_PNADC + " e FtM",
                   series=[serie("Subutilização (% da força ampliada)", AZUL, arred(m["subut"]), rotulo=True),
                           serie("Desocupados há 2 anos ou mais (% dos desocupados)", VERMELHO, arred(m["longo"]), rotulo=True),
                           serie("Desalentados (% da força e desalentados)", VERDE, arred(m["desal"]), rotulo=True)]))
    s_cart = [serie("Com carteira, % dos empregados (PNAD)", AZUL, arred(m["cart_pnad"])),
              serie("Com carteira, % dos empregados (PNAD Contínua)", BRANCO, arred(m["cart_pnadc"]), rotulo=True)]
    s_inf = [serie("Taxa de informalidade (PNAD Contínua)", BRANCO, arred(m["informal"]), rotulo=True)]
    g1.append(dict(base, id="lula12-trab-carteira", unidade="%",
                   titulo="Empregados com carteira assinada e taxa de informalidade, 2001 a %d" % max(m["cart_pnadc"]),
                   subtitulo="%; empregados sem domésticos" + SUB, fonte="IBGE (PNAD e PNAD Contínua) e FtM",
                   series=s_cart,
                   variantes=[dict(rot="Carteira assinada", series=s_cart, fonte="IBGE (PNAD e PNAD Contínua) e FtM"),
                              dict(rot="Informalidade, desde 2016", series=s_inf, fonte=F_PNADC)]))
    g1.append(dict(base, id="lula12-trab-renda", unidade="n", eixo=dict(min=0),
                   titulo="Rendimento médio real de todos os trabalhos e salário mínimo real, 2000 a %d" % ref_ano,
                   subtitulo="R$ de %d, deflacionados pelo INPC; PNAD e PNAD Contínua sem emenda" % ref_ano + SUB,
                   fonte="IBGE (PNAD, PNAD Contínua e INPC), MTE (via Ipeadata) e FtM",
                   series=[serie("Salário mínimo", VERMELHO, arred(sm_real, 0), rotulo=True),
                           serie("Rendimento médio (PNAD)", AZUL, arred(rend_pnad, 0)),
                           serie("Rendimento médio (PNAD Contínua)", BRANCO, arred(rend_pnadc, 0), rotulo=True)]))
    g1.append(dict(base, id="lula12-trab-produtividade", unidade="ind",
                   titulo="Produtividade por hora trabalhada, rendimento real e salário mínimo real, 2000 a %d" % max(i_prod),
                   subtitulo="Índice, 2003 = 100; PNAD Contínua encadeada na PNAD em 2012" + SUB,
                   fonte="FGV Ibre (Observatório da Produtividade), IBGE (PNAD, PNAD Contínua e INPC), MTE e FtM",
                   series=[serie("Salário mínimo real", VERMELHO, arred(i_sm), rotulo=True),
                           serie("Rendimento real (PNAD)", AZUL, arred(i_pnad)),
                           serie("Rendimento real (PNAD Contínua, encadeada)", AZUL, arred(i_pnadc), rotulo=True,
                                 traco="pontilhado"),
                           serie("Produtividade por hora", BRANCO, arred(i_prod), rotulo=True)]))
    g1.append(dict(base, id="lula12-trab-precos", unidade="ind",
                   titulo="Preços de plano de saúde e de cursos, salário mínimo e rendimento, 2000 a %d" % ref_ano,
                   subtitulo="Índice das médias anuais, 2003 = 100; valores nominais" + SUB,
                   fonte="IBGE (IPCA, PNAD e PNAD Contínua), MTE e FtM",
                   series=[serie("Plano de saúde (IPCA)", VERMELHO, arred({a: v for a, v in ipca_a["plano"].items() if a <= ref_ano}), rotulo=True),
                           serie("Cursos regulares (IPCA)", VERDE, arred({a: v for a, v in ipca_a["cursos"].items() if a <= ref_ano}), rotulo=True),
                           serie("IPCA geral", CINZA, arred({a: v for a, v in ipca_a["geral"].items() if a <= ref_ano}),
                                 rotulo=True, traco="pontilhado"),
                           serie("Salário mínimo", AZUL_CLARO, arred({a: v for a, v in sm_i.items() if a <= ref_ano}), rotulo=True),
                           serie("Rendimento médio (PNAD)", AZUL, arred(rn_pnad)),
                           serie("Rendimento médio (PNAD Contínua, encadeada)", AZUL, arred(rn_pnadc), rotulo=True,
                                 traco="pontilhado")]))
    sp = m["sind_pnadc"]
    falta = [a for a in range(min(sp), max(sp) + 1) if a not in sp]
    falta_sind = ("; PNAD Contínua sem " + " e ".join(str(a) for a in falta)) if falta else ""
    g1.append(dict(base, id="lula12-trab-sindicato", unidade="%", eixo=dict(min=0),
                   titulo="Taxa de sindicalização, 2001 a %d" % max(m["sind_pnadc"]),
                   subtitulo="% dos ocupados associados a sindicato" + falta_sind + SUB,
                   fonte="IBGE (PNAD e PNAD Contínua) e FtM",
                   series=[serie("PNAD", AZUL, arred(m["sind_pnad"])),
                           serie("PNAD Contínua", BRANCO, arred(m["sind_pnadc"]), rotulo=True)]))
    g1.append(dict(base, id="lula12-trab-caged", unidade="n",
                   titulo="Saldo de empregos formais, 2000 a %d" % max(cag_n),
                   subtitulo="Admissões menos desligamentos no ano; quebra em 2020" + SUB,
                   fonte="MTE (Caged e Novo Caged, via Ipeadata) e FtM",
                   series=[serie("Caged (declarações no prazo)", AZUL, {a: int(v) for a, v in cag_v.items()}),
                           serie("Novo Caged", BRANCO, {a: int(v) for a, v in cag_n.items()}, rotulo=True)]))

    g2.append(dict(base, id="lula12-emp-cnpj", unidade="%", eixo=dict(min=0),
                   titulo="Empregadores e trabalhadores por conta própria com CNPJ, %d a %d"
                   % (min(m["cnpj_cp"]), max(m["cnpj_cp"])),
                   subtitulo="% de cada grupo" + SUB, fonte=F_PNADC + " e FtM",
                   series=[serie("Empregadores", AZUL, arred(m["cnpj_empr"]), rotulo=True),
                           serie("Conta própria", BRANCO, arred(m["cnpj_cp"]), rotulo=True)]))
    g2.append(dict(base, id="lula12-emp-demografia", unidade="n", eixo=dict(min=0),
                   titulo="Nascimentos e saídas de empresas, %d a %d" % (min(nasc), max(nasc)),
                   subtitulo="Número de empresas; não inclui MEI" + SUB,
                   fonte="IBGE (Demografia das Empresas e Estatísticas de Empreendedorismo)",
                   series=[serie("Nascimentos", AZUL, {a: int(v) for a, v in nasc.items()}, rotulo=True),
                           serie("Saídas", VERMELHO, {a: int(v) for a, v in saida.items()}, rotulo=True)]))
    s_ipo = [serie("IPOs", BRANCO, ipos, rotulo=True)]
    s_cia = [serie("Companhias abertas", BRANCO, cias, rotulo=True)]
    g2.append(dict(base, id="lula12-emp-ipos", unidade="n", eixo=dict(min=0),
                   titulo="Ofertas públicas iniciais de ações e companhias abertas, 2000 a 2026",
                   subtitulo="Número; registros na CVM; 2026 até a data de atualização" + SUB,
                   fonte="CVM (Dados Abertos) e FtM", series=s_ipo,
                   variantes=[dict(rot="IPOs", series=s_ipo, fonte="CVM (Dados Abertos) e FtM"),
                              dict(rot="Companhias abertas", series=s_cia, fonte="CVM (Dados Abertos) e FtM")]))
    pares = [("BRA", "Brasil", BRANCO), ("CHL", "Chile", AZUL), ("MEX", "México", VERDE),
             ("COL", "Colômbia", VERMELHO), ("ARG", "Argentina", AZUL_CLARO)]
    s_cit = [serie(n, c, arred(cit[k]), rotulo=(k == "BRA"), **({"largura": 6} if k != "BRA" else {}))
             for k, n, c in pares]
    s_cit.append(serie("Média da OCDE", CINZA, arred(cit_ocde), rotulo=True, traco="pontilhado"))
    g2.append(dict(base, id="lula12-emp-irpj", unidade="%", eixo=dict(min=0),
                   titulo="Alíquota nominal máxima do imposto sobre o lucro das empresas, 2000 a %d" % max(cit["BRA"]),
                   subtitulo="% do lucro; inclui tributos regionais; OCDE: média simples dos membros atuais" + SUB,
                   fonte="Tax Foundation (Corporate Tax Rates around the World), com dados da OCDE, e FtM",
                   series=s_cit))
    g2.append(dict(base, id="lula12-emp-doingbusiness", unidade="n", eixo=dict(min=0),
                   titulo="Tempo para abrir uma empresa, edições de 2004 a 2020 do Doing Business",
                   subtitulo="Dias; ano da edição; relatório descontinuado em 2021" + SUB,
                   fonte="Banco Mundial (Doing Business, dados históricos corrigidos)",
                   series=[serie("Chile", AZUL, db["CHL"]),
                           serie("Colômbia", VERMELHO, db["COL"]),
                           serie("Brasil (média de São Paulo e Rio)", AZUL_CLARO, db["BRA"], traco="pontilhado"),
                           serie("Brasil (São Paulo)", BRANCO, db["BRA_1Sao"], rotulo=True)]))

    def mostra(nome, d, anos_log=(2002, 2003, 2010, 2022)):
        ks = [a for a in anos_log if a in d] + [max(d)]
        print("  %-26s " % nome + "  ".join("%d: %s" % (a, ("%.1f" % d[a]) if isinstance(d[a], float) else d[a]) for a in ks))
    print("Trabalho e empreendedorismo:")
    for k in ("desoc_pnad", "desoc_pme", "desoc_pnadc", "cart_pnad", "cart_pnadc", "informal", "subut", "desal",
              "longo", "sind_pnad", "sind_pnadc", "cnpj_empr", "cnpj_cp", "n_empr"):
        mostra(k, m[k])
    for k, d in (("rend_pnad R$", rend_pnad), ("rend_pnadc R$", rend_pnadc), ("rend_pnadc IBGE", m["rend_pnadc_real_ibge"]),
                 ("sm_real R$", sm_real), ("idx rend PNAD", i_pnad), ("idx rend PNADC", i_pnadc), ("idx SM", i_sm),
                 ("idx produtividade", i_prod), ("prod R$/h", prod),
                 ("ipca plano", ipca_a["plano"]), ("ipca cursos", ipca_a["cursos"]), ("ipca geral", ipca_a["geral"]),
                 ("SM nominal idx", sm_i), ("rend nom PNAD", rn_pnad), ("rend nom PNADC", rn_pnadc),
                 ("caged", cag_v), ("novo caged", cag_n), ("nascimentos", nasc), ("saídas", saida), ("ativas", ativas),
                 ("IPOs", ipos), ("cias abertas", cias), ("IRPJ BRA", cit["BRA"]), ("IRPJ OCDE", cit_ocde),
                 ("DB SP", db["BRA_1Sao"]), ("DB BRA", db["BRA"])):
        mostra(k, d)
    print("  produtividade por hora: " + ", ".join("%d %+.1f%%" % (a, (prod[a] / prod[a - 1] - 1) * 100)
                                                    for a in range(max(prod) - 2, max(prod) + 1)))
    return [dict(titulo="Trabalho: emprego, renda e produtividade", texto="", graficos=g1),
            dict(titulo="Empreendedorismo e ambiente de negócios", texto="", graficos=g2)]
