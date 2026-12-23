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
- PNAD Contínua (2012 em diante): pessoas de 14 anos ou mais; trimestre móvel,
  mês a mês, na data do último mês do trimestre; informalidade e procura há dois
  anos ou mais só saem por trimestre. As tabelas anuais do IBGE servem de
  conferência. A PNAD anual é de setembro e entra em setembro.
- Caged: o antigo (declarações no prazo, sem ajuste) vai até 2019; o Novo Caged
  (eSocial) começa em 2020; soma de 12 meses, cada um só com os próprios meses.
- Rendimento e salário mínimo reais: INPC, a preços do último trimestre móvel
  (o rendimento de cada trimestre móvel usa a média do INPC dos três meses).
- Produtividade por hora efetivamente trabalhada (FGV): anual até 2012 e, daí em
  diante, média de quatro trimestres da série trimestral, encadeada em 2012.
- IPOs: lista "Ofertas Públicas" da B3 (ações, units e BDRs; ICVM 400, ICVM 476 e
  RCVM 160), pelo ano do início de negociação. A lista começa em 2004; os anos
  anteriores ficam de fora, sem emenda com as ofertas da CVM, que marcam como
  inicial oferta de empresa já listada e não trazem as de esforços restritos.

Conferências: PNAD contra PNAD Contínua nos anos em comum (2012 a 2015); média
dos quatro trimestres do ano contra a tabela anual do IBGE; rendimento real nosso
contra o do IBGE; produtividade trimestral contra a anual da FGV;
salário mínimo real nosso (INPC) contra o do Ipea; produtividade com dados
anuais do Observatório da Produtividade (FGV Ibre); carga do IRPJ+CSLL do
Brasil igual a 34% desde 2003 na base da Tax Foundation.
"""
import csv
import datetime
import io
import json
import re
import urllib.request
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
B3 = "https://www.b3.com.br/"
B3_OFERTAS = B3 + "pt_br/produtos-e-servicos/solucoes-para-emissores/ofertas-publicas/estatisticas/"
CVM_CAD = "https://dados.cvm.gov.br/dados/CIA_ABERTA/CAD/DADOS/cad_cia_aberta.csv"

MESES_EXTENSO = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
F_PNAD = "IBGE (PNAD)"
F_PNADC = "IBGE (PNAD Contínua)"
SUB = "; sombra: governos Lula"


PERIODOS = ("Ano", "Trimestre", "Trimestre Móvel", "Mês")
FGV_TRI = ("https://ibre.fgv.br/sites/default/files/arquivos/u65/"
           "indicadores_trimestrais_de_produtividade_do_trabalho_2t2026.xlsx")  # trocar a cada trimestre
ANO_ENCADEIA = 2012  # primeiro ano da PNAD Contínua


# ---------------------------------------------------------------- leitores
def sidra(t, v, cls="", nome_cat=None):
    """{período: valor} do SIDRA (Brasil). Lê as colunas pelo rótulo do cabeçalho."""
    d = json.loads(baixar(SIDRA % (t, v, cls)))
    cab = d[0]
    chave = {nome: k for k, nome in cab.items()}
    kper = next((chave[n + " (Código)"] for n in PERIODOS if n + " (Código)" in chave), None)
    if kper is None:
        raise RuntimeError("SIDRA %s: cabeçalho sem período: %s" % (t, list(cab.values())))
    kvar = chave["Variável (Código)"]
    kcats = [k for k, n in cab.items() if k.endswith("N") and k.startswith("D") and n not in
             ("Brasil", "Variável") + PERIODOS]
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


def mensal(d):
    """Períodos AAAAMM (mês ou trimestre móvel, na data do último mês) -> {"AAAA-MM": valor}."""
    return {"%s-%s" % (p[:4], p[4:]): x for p, x in d.items()}


def trimestral(d):
    """Períodos AAAATT -> {"AAAA-MM" do último mês do trimestre: valor}."""
    return {"%s-%02d" % (p[:4], 3 * int(p[4:])): x for p, x in d.items()}


def em_setembro(d):
    """PNAD anual: a semana de referência é de setembro."""
    return {"%d-09" % a: x for a, x in d.items()}


def anos_de_trimestres(d):
    """Média dos quatro trimestres civis de uma série de trimestre móvel."""
    g = defaultdict(list)
    for k, x in d.items():
        if k[5:] in ("03", "06", "09", "12"):
            g[int(k[:4])].append(x)
    return {a: sum(v) / 4 for a, v in g.items() if len(v) == 4}


def media12(d, passo=1):
    """Média de 12 meses, na data do último; passo 3 para trimestre móvel (quatro trimestres sem sobreposição)
    ou para série trimestral."""
    def volta(k, n):
        t = int(k[:4]) * 12 + int(k[5:]) - 1 - n
        return "%d-%02d" % (t // 12, t % 12 + 1)
    out = {}
    for k in d:
        ks = [volta(k, n) for n in range(0, 12, passo)]
        if all(x in d for x in ks):
            out[k] = sum(d[x] for x in ks) / len(ks)
    return out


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
POSICOES = {
    31721: "Empregado no setor privado, exclusive trabalhador doméstico",
    31722: "Empregado no setor privado, exclusive trabalhador doméstico - com carteira de trabalho assinada",
    31727: "Empregado no setor público",
    31728: "Empregado no setor público, exclusive militar e funcionário público estatutário - "
           "com carteira de trabalho assinada",
    96170: "Empregador", 45934: "Empregador com CNPJ", 96171: "Conta própria", 45936: "Conta própria com CNPJ"}


def mercado():
    r = {}
    # desocupação
    pea = anual(sidra(1864, 140, "/c90/3287/c2/0/c1/0/c58/0", "Economicamente ativa"))
    desoc = anual(sidra(1868, 777, "/c11284/98626/c2/0/c58/0", "Desocupadas"))
    r["desoc_pnad"] = razao(desoc, pea)
    r["desoc_pme"] = ipea("PAN12_TD12")
    desoc_a = anual(sidra(4562, 4099))
    sobrepoe("desocupação PNAD x PNAD Contínua", r["desoc_pnad"], desoc_a, 1.5)
    r["desoc_pnadc"] = mensal(sidra(6381, 4099))
    # contra a tabela trimestral do IBGE tem de bater na casa publicada; a anual usa outra visita do painel
    # (0,8 ponto de diferença em 2021, na pandemia)
    sobrepoe("desocupação móvel x trimestral", r["desoc_pnadc"], trimestral(sidra(4099, 4099)), 0.05)
    sobrepoe("desocupação trimestral x anual", anos_de_trimestres(r["desoc_pnadc"]), desoc_a, 1.0)
    # participação na força de trabalho; na PNAD, com 15 anos ou mais (total menos 10 a 14 anos),
    # que fica mais perto dos 14 anos ou mais da PNAD Contínua do que o corte de 10 anos do IBGE
    pia = anual(sidra(1864, 140, "/c90/95355/c2/0/c1/0/c58/0", "Total"))
    pia_10_14 = anual(sidra(1864, 140, "/c90/95355/c2/0/c1/0/c58/1142", "10 a 14 anos"))
    pea_10_14 = anual(sidra(1864, 140, "/c90/3287/c2/0/c1/0/c58/1142", "10 a 14 anos"))
    r["part_pnad"] = {a: (pea[a] - pea_10_14[a]) / (pia[a] - pia_10_14[a]) * 100 for a in pea}
    r["part_pnadc"] = mensal(sidra(5944, 4096))
    sobrepoe("participação PNAD (15+) x PNAD Contínua (14+)", r["part_pnad"], anos_de_trimestres(r["part_pnadc"]), 5.0)
    # emprego com carteira entre os empregados (sem domésticos)
    emp = anual(sidra(1916, 786, "/c12046/0/c2/0/c58/0", "Total"))
    cart = anual(sidra(1916, 786, "/c12046/99449/c2/0/c58/0", "Com carteira de trabalho assinada"))
    r["cart_pnad"] = razao(cart, emp)
    p = lambda c, n: anual(sidra(4361, 4090, "/c11913/%d" % c, n))  # noqa: E731
    priv, pub = p(31721, "Empregado no setor privado, exclusive trabalhador doméstico"), p(31727, "Empregado no setor público")
    priv_c = p(31722, "Empregado no setor privado, exclusive trabalhador doméstico - com carteira de trabalho assinada")
    pub_c = p(31728, POSICOES[31728])
    cart_a = razao({a: priv_c[a] + pub_c[a] for a in priv_c}, {a: priv[a] + pub[a] for a in priv})
    sobrepoe("carteira PNAD x PNAD Contínua", r["cart_pnad"], cart_a, 2.0)
    q = lambda c, n: mensal(sidra(6320, 4090, "/c11913/%d" % c, n))  # noqa: E731
    mm = {c: q(c, n) for c, n in POSICOES.items()}
    r["cart_pnadc"] = razao({k: mm[31722][k] + mm[31728][k] for k in mm[31722]},
                            {k: mm[31721][k] + mm[31727][k] for k in mm[31721]})
    qt = {c: trimestral(sidra(4097, 4090, "/c11913/%d" % c, POSICOES[c])) for c in (31721, 31722, 31727, 31728)}
    sobrepoe("carteira móvel x trimestral", r["cart_pnadc"],
             razao({k: qt[31722][k] + qt[31728][k] for k in qt[31722]}, {k: qt[31721][k] + qt[31727][k] for k in qt[31721]}),
             0.05)
    sobrepoe("carteira trimestral x anual", anos_de_trimestres(r["cart_pnadc"]), cart_a, 1.5)
    r["informal"] = trimestral(sidra(8529, 12466))
    sobrepoe("informalidade trimestral x anual", anos_de_trimestres(r["informal"]), anual(sidra(4708, 12466)), 0.8)
    # CNPJ de empregadores e conta própria
    r["cnpj_empr"], r["cnpj_cp"] = razao(mm[45934], mm[96170]), razao(mm[45936], mm[96171])
    empr, empr_c = p(96170, "Empregador"), p(45934, "Empregador com CNPJ")
    cp, cp_c = p(96171, "Conta própria"), p(45936, "Conta própria com CNPJ")
    sobrepoe("empregador com CNPJ trimestral x anual", anos_de_trimestres(r["cnpj_empr"]), razao(empr_c, empr), 1.5)
    sobrepoe("conta própria com CNPJ trimestral x anual", anos_de_trimestres(r["cnpj_cp"]), razao(cp_c, cp), 1.5)
    # sindicalização
    ocup = anual(sidra(1891, 696, "/c1/0/c2/0/c12032/0", "Total"))
    sind = anual(sidra(1891, 696, "/c1/0/c2/0/c12032/99211", "Associadas"))
    r["sind_pnad"] = razao(sind, ocup)
    r["sind_pnadc"] = anual(sidra(8677, 12535, "/c887/47938", "Total"))
    # a PNAD de 2015 salta (19,3% contra 16,6% em 2014) e descola da PNAD Contínua: conferir até 2014
    sobrepoe("sindicalização PNAD x PNAD Contínua", r["sind_pnad"], r["sind_pnadc"], 1.0, range(2012, 2015))
    # subutilização, desalento, procura de 2 anos ou mais
    # a tabela anual 4677 não tem 2015 e usa pesos próprios (fica até 1,3 ponto acima, como em 2021)
    c604 = lambda c, n: mensal(sidra(6438, 1641, "/c604/%d" % c, n))  # noqa: E731
    r["subut"] = razao(c604(40286, "Desocupado ou na força de trabalho potencial ou subocupado por insuficiência de "
                                   "horas trabalhadas"), c604(40287, "Força de trabalho ampliada"))
    subut_t = trimestral(sidra(4099, 4118))
    sobrepoe("subutilização mensal x trimestral", r["subut"], subut_t, 0.15)
    sobrepoe("subutilização trimestral x anual", anos_de_trimestres(r["subut"]), anual(sidra(4677, 4118)), 1.5)
    r["desal"] = mensal(sidra(6807, 9869))
    sobrepoe("desalento trimestral x anual", anos_de_trimestres(r["desal"]), anual(sidra(4679, 9869)), 0.6)
    r["longo"] = trimestral(sidra(1616, 4110, "/c1965/101227", "2 anos ou mais"))
    # rendimento médio de todos os trabalhos (nominal)
    r["rend_pnad_nom"] = rend_pnad()
    r["rend_pnadc_nom"] = mensal(sidra(6390, 5929))
    r["rend_pnadc_real_ibge"] = mensal(sidra(6390, 5933))
    nom_a = anual(sidra(4660, 5929))
    med = anos_de_trimestres(r["rend_pnadc_nom"])
    sobrepoe("rendimento nominal trimestral x anual (fração)", {a: 1 for a in nom_a},
             {a: med[a] / nom_a[a] for a in nom_a if a in med}, 0.03)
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


def produtividade_tri(anual_fgv):
    """Média de quatro trimestres da produtividade por hora efetiva, no nível da série anual de 2012."""
    f = Planilha(baixar(FGV_TRI)).folha("prod. por hora efetiva")
    cab = [r for r in f if f[r].get("A") == "Data"]
    if len(cab) != 1:
        raise RuntimeError("FGV trimestral: cabeçalho não encontrado")
    col = next(c for c, v in f[cab[0]].items() if v == "Total")
    tri = {}
    for r in sorted(f):
        m = re.fullmatch(r"(\d{4})q([1-4])", str(f[r].get("A", "")))
        if m and f[r].get(col) not in (None, ""):
            tri["%s-%02d" % (m.group(1), 3 * int(m.group(2)))] = num(f[r][col])
    med = media12(tri, 3)
    fator = anual_fgv[ANO_ENCADEIA] / med["%d-12" % ANO_ENCADEIA]
    out = {k: v * fator for k, v in med.items()}
    for a in range(ANO_ENCADEIA, max(anual_fgv) + 1):
        perto("produtividade %d: trimestral x anual" % a, out["%d-12" % a], anual_fgv[a], 0.01)
    return out


# ---------------------------------------------------------------- empresas
def caged():
    velho = {k: v for k, v in ipea("CAGED12_SALDO12").items() if k >= "1999-05"}
    return seg.soma12(velho), seg.soma12(ipea("CAGED12_SALDON12"))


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
    return cias


def ipos_b3():
    """({ano: número de IPOs}, "AAAA-MM" da edição). O endereço da planilha muda a cada edição: sai da página."""
    planilhas = {}
    for link in re.findall(r'data/files/[^"]*Ofertas%20Publicas[^"]*\.xlsx', baixar(B3_OFERTAS).decode("utf-8")):
        m = re.search(r"%20([A-Za-z]{3})[A-Za-z]*\.(\d\d)%20", link)  # "... - Outubro.26 _SITE_.xlsx"
        if not m:
            raise RuntimeError("B3: edição da planilha não reconhecida em %s" % link)
        planilhas["20%s-%02d" % (m.group(2), seg.MESES.index(m.group(1).lower()) + 1)] = link
    if not planilhas:
        raise RuntimeError("B3: planilha de ofertas públicas não encontrada na página")
    edicao = max(planilhas)
    pl = Planilha(baixar(B3 + planilhas[edicao]))
    f = pl.folha(next(n for n in pl.folhas if n.strip().endswith("_PT")))
    if (f[3].get("F"), f[3].get("J")) != ("CLASSIFICAÇÃO", "INÍCIO DE NEGOCIAÇÃO"):
        raise RuntimeError("B3: colunas da planilha mudaram: %s" % f[3])
    ofertas = [(r["F"].strip(), (datetime.date(1899, 12, 30) + datetime.timedelta(int(num(r["J"])))).year)
               for n, r in f.items() if n > 3 and r.get("F")]
    if {c for c, _ in ofertas} != {"IPO", "FOLLOW-ON"} or min(a for _, a in ofertas) != 2004:
        raise RuntimeError("B3: classificação ou primeiro ano da planilha mudou")
    return {a: ofertas.count(("IPO", a)) for a in range(2004, int(edicao[:4]) + 1)}, edicao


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
    ref = max(m["rend_pnadc_nom"])  # último trimestre móvel; preços do seu último mês
    if ref not in ip:
        raise RuntimeError("INPC sem %s" % ref)
    # rendimento real, R$ do último mês da PNAD Contínua (INPC)
    ip3 = {k: sum(ip[x] for x in ks) / 3 for k, ks in
           ((k, [y for y in sorted(ip) if y <= k][-3:]) for k in m["rend_pnadc_nom"])}
    rend_pnad = {a: v * ip[ref] / ip["%d-09" % a] for a, v in m["rend_pnad_nom"].items()}  # PNAD: setembro
    rend_pnadc = {k: v * ip[ref] / ip3[k] for k, v in m["rend_pnadc_nom"].items()}
    q3 = {a: rend_pnadc["%d-09" % a] for a in rend_pnad if "%d-09" % a in rend_pnadc}
    sobrepoe("rendimento real PNAD x PNAD Contínua (fração)", {a: 1 for a in rend_pnad},
             {a: q3[a] / rend_pnad[a] for a in q3}, 0.25)
    # o IBGE deflaciona por UF; a variação desde 2012 tem de ser quase a mesma
    dif = max(abs(rend_pnadc[k] / rend_pnadc[ref] / (m["rend_pnadc_real_ibge"][k] / m["rend_pnadc_real_ibge"][ref]) - 1)
              for k in rend_pnadc)
    print("rendimento real nosso x IBGE: diferença máxima de %.1f%%" % (dif * 100))
    if dif > 0.04:
        raise RuntimeError("rendimento real: %.1f%% de diferença para o IBGE" % (dif * 100))
    sm = {k: v for k, v in ipea("MTE12_SALMIN12").items() if k >= "2000-01"}
    sm_real = {k: v * ip[ref] / ip[k] for k, v in sm.items() if k <= ref}
    sm_ipea = por_ano(ipea("GAC12_SALMINRE12"))
    sm_a = por_ano(sm_real)
    u = max(set(sm_a) & set(sm_ipea))
    perto("salário mínimo real 2003-%d nosso x Ipea" % u, sm_a[u] / sm_a[2003], sm_ipea[u] / sm_ipea[2003], 0.03)
    prod = produtividade()
    prod_t = produtividade_tri(prod)
    # índices 2003 = 100, médias de 12 meses; PNAD (setembro) e PNAD Contínua encadeadas no 3º tri de 2012
    elo = "%d-09" % ANO_ENCADEIA
    i_pnad = indice(rend_pnad)
    i_pnadc = {k: i_pnad[ANO_ENCADEIA] * v / rend_pnadc[elo] for k, v in media12(rend_pnadc, 3).items()}
    sm12 = media12(sm_real)
    i_sm = {k: v / sm12["2003-12"] * 100 for k, v in sm12.items()}
    i_prod = {**{"%d-12" % a: v / prod[2003] * 100 for a, v in prod.items() if 2000 <= a < ANO_ENCADEIA},
              **{k: v / prod[2003] * 100 for k, v in prod_t.items()}}
    # preços e rendimentos nominais, mês a mês; 2003 = 100 (média do ano; na PNAD, setembro)
    it = ipca_itens()
    ult_ip = max(it["geral"])
    ipca_m = {k: {a: x / por_ano(v)[2003] * 100 for a, x in v.items()} for k, v in it.items()}
    sm_i = {k: v / por_ano(sm)[2003] * 100 for k, v in sm.items() if k <= ult_ip}
    rn_pnad = indice(m["rend_pnad_nom"])
    rn_pnadc = {k: rn_pnad[ANO_ENCADEIA] * v / m["rend_pnadc_nom"][elo] for k, v in m["rend_pnadc_nom"].items()}
    cag_v, cag_n = caged()
    nasc, saida, ativas = empresas()
    cias = cvm()
    ipos, ed_b3 = ipos_b3()
    cit, cit_ocde = irpj()
    db = doing_business()

    base = dict(buracoMax=12, presidentes=PRESIDENTES, sombras=SOMBRAS)
    g1, g2 = [], []
    rm = seg.rot_mes
    set_ = em_setembro
    g1.append(dict(base, id="lula12-trab-desocupacao", unidade="%", eixo=dict(min=0),
                   titulo="Taxa de desocupação, 2001 a %s" % rm(max(m["desoc_pnadc"])),
                   subtitulo="% da força de trabalho; três pesquisas sem emenda" + SUB,
                   fonte="IBGE (PNAD, PME e PNAD Contínua) e FtM",
                   series=[serie("PME (seis regiões metropolitanas)", VERMELHO, arred(m["desoc_pme"])),
                           serie("PNAD", AZUL, set_(arred(m["desoc_pnad"]))),
                           serie("PNAD Contínua", BRANCO, arred(m["desoc_pnadc"]), rotulo=True)]))
    g1.append(dict(base, id="lula12-trab-participacao", unidade="%",
                   titulo="Taxa de participação na força de trabalho, 2001 a %s" % rm(max(m["part_pnadc"])),
                   subtitulo="% das pessoas em idade de trabalhar que trabalham ou procuram trabalho; sem emenda" + SUB,
                   fonte="IBGE (PNAD e PNAD Contínua) e FtM",
                   series=[serie("PNAD (15 anos ou mais)", AZUL, set_(arred(m["part_pnad"]))),
                           serie("PNAD Contínua (14 anos ou mais)", BRANCO, arred(m["part_pnadc"]), rotulo=True)]))
    g1.append(dict(base, id="lula12-trab-longo", unidade="%", eixo=dict(min=0),
                   titulo="Subutilização, desalento e procura por trabalho há dois anos ou mais, 2012 a %s" % rm(max(m["subut"])),
                   subtitulo="%; trimestres móveis" + SUB, fonte=F_PNADC + " e FtM",
                   series=[serie("Subutilização (% da força ampliada)", AZUL, arred(m["subut"]), rotulo=True),
                           serie("Desocupados há 2 anos ou mais (% dos desocupados)", VERMELHO, arred(m["longo"]), rotulo=True),
                           serie("Desalentados (% da força e desalentados)", VERDE, arred(m["desal"]), rotulo=True)]))
    s_cart = [serie("Com carteira, % dos empregados (PNAD)", AZUL, set_(arred(m["cart_pnad"]))),
              serie("Com carteira, % dos empregados (PNAD Contínua)", BRANCO, arred(m["cart_pnadc"]), rotulo=True)]
    s_inf = [serie("Taxa de informalidade (PNAD Contínua)", BRANCO, arred(m["informal"]), rotulo=True)]
    g1.append(dict(base, id="lula12-trab-carteira", unidade="%", varianteNoSubtitulo=False,
                   titulo="Empregados com carteira assinada e taxa de informalidade, 2001 a %s" % rm(max(m["cart_pnadc"])),
                   subtitulo="%; empregados sem domésticos" + SUB, fonte="IBGE (PNAD e PNAD Contínua) e FtM",
                   series=s_cart,
                   variantes=[dict(rot="Carteira assinada", series=s_cart, fonte="IBGE (PNAD e PNAD Contínua) e FtM",
                                   titulo="Empregados com carteira assinada, 2001 a %s" % rm(max(m["cart_pnadc"])),
                                   subtitulo="% dos empregados, sem domésticos" + SUB),
                              dict(rot="Informalidade, desde %s" % rm(min(m["informal"])), series=s_inf, fonte=F_PNADC,
                                   titulo="Taxa de informalidade, %s a %s" % (rm(min(m["informal"])), rm(max(m["informal"]))),
                                   subtitulo="% dos ocupados" + SUB)]))
    g1.append(dict(base, id="lula12-trab-renda", unidade="n", eixo=dict(min=0),
                   titulo="Rendimento médio real de todos os trabalhos e salário mínimo real, 2000 a %s" % rm(ref),
                   subtitulo="R$ de %s, deflacionados pelo INPC; PNAD e PNAD Contínua sem emenda" % rm(ref) + SUB,
                   fonte="IBGE (PNAD, PNAD Contínua e INPC), MTE (via Ipeadata) e FtM",
                   series=[serie("Salário mínimo", VERMELHO, arred(sm_real, 0), rotulo=True),
                           serie("Rendimento médio (PNAD)", AZUL, set_(arred(rend_pnad, 0))),
                           serie("Rendimento médio (PNAD Contínua)", BRANCO, arred(rend_pnadc, 0), rotulo=True)]))
    g1.append(dict(base, id="lula12-trab-produtividade", unidade="ind",
                   titulo="Produtividade por hora trabalhada, rendimento real e salário mínimo real, 2000 a %s" % rm(max(i_pnadc)),
                   subtitulo="Índice, 2003 = 100; médias de 12 meses; PNAD Contínua encadeada na PNAD em 2012" + SUB,
                   fonte="FGV Ibre (Observatório da Produtividade), IBGE (PNAD, PNAD Contínua e INPC), MTE e FtM",
                   series=[serie("Salário mínimo real", VERMELHO, arred(i_sm), rotulo=True),
                           serie("Rendimento real (PNAD)", AZUL, set_(arred(i_pnad))),
                           serie("Rendimento real (PNAD Contínua, encadeada)", AZUL, arred(i_pnadc), rotulo=True,
                                 traco="pontilhado"),
                           serie("Produtividade por hora", BRANCO, arred(i_prod), rotulo=True)]))
    g1.append(dict(base, id="lula12-trab-precos", unidade="ind",
                   titulo="Preços de plano de saúde e de cursos, salário mínimo e rendimento, 2000 a %s" % rm(ult_ip),
                   subtitulo="Índice, média de 2003 = 100; valores nominais" + SUB,
                   fonte="IBGE (IPCA, PNAD e PNAD Contínua), MTE e FtM",
                   series=[serie("Plano de saúde (IPCA)", VERMELHO, arred(ipca_m["plano"]), rotulo=True),
                           serie("Cursos regulares (IPCA)", VERDE, arred(ipca_m["cursos"]), rotulo=True),
                           serie("IPCA geral", CINZA, arred(ipca_m["geral"]), rotulo=True, traco="pontilhado"),
                           serie("Salário mínimo", AZUL_CLARO, arred(sm_i), rotulo=True),
                           serie("Rendimento médio (PNAD)", AZUL, set_(arred(rn_pnad))),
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
                   titulo="Saldo de empregos formais em 12 meses, 2000 a %s" % rm(max(cag_n)),
                   subtitulo="Admissões menos desligamentos, soma de 12 meses; quebra em 2020" + SUB,
                   fonte="MTE (Caged e Novo Caged, via Ipeadata) e FtM",
                   series=[serie("Caged (declarações no prazo)", AZUL, {a: int(v) for a, v in cag_v.items()}),
                           serie("Novo Caged", BRANCO, {a: int(v) for a, v in cag_n.items()}, rotulo=True)]))

    g2.append(dict(base, id="lula12-emp-cnpj", unidade="%", eixo=dict(min=0),
                   titulo="Empregadores e trabalhadores por conta própria com CNPJ, %s a %s"
                   % (rm(min(m["cnpj_cp"])), rm(max(m["cnpj_cp"]))),
                   subtitulo="% de cada grupo; trimestres móveis" + SUB, fonte=F_PNADC + " e FtM",
                   series=[serie("Empregadores", AZUL, arred(m["cnpj_empr"]), rotulo=True),
                           serie("Conta própria", BRANCO, arred(m["cnpj_cp"]), rotulo=True)]))
    g2.append(dict(base, id="lula12-emp-demografia", unidade="n", eixo=dict(min=0),
                   titulo="Nascimentos e saídas de empresas, %d a %d" % (min(nasc), max(nasc)),
                   subtitulo="Número de empresas; não inclui MEI" + SUB,
                   fonte="IBGE (Demografia das Empresas e Estatísticas de Empreendedorismo)",
                   series=[serie("Nascimentos", AZUL, {a: int(v) for a, v in nasc.items()}, rotulo=True),
                           serie("Saídas", VERMELHO, {a: int(v) for a, v in saida.items()}, rotulo=True)]))
    v_ipo = dict(titulo="Ofertas públicas iniciais (IPOs) na B3, 2004 a %s" % ed_b3[:4],
                 subtitulo="Número por ano; ações, units e BDRs; %s até %s" % (ed_b3[:4], MESES_EXTENSO[int(ed_b3[5:]) - 1]) + SUB,
                 fonte="B3 (Ofertas Públicas, %s) e FtM" % rm(ed_b3), series=[serie("IPOs", BRANCO, ipos, rotulo=True)])
    v_cia = dict(titulo="Companhias abertas com registro na CVM, 2000 a 2026",
                 subtitulo="Número; registros na CVM; 2026 até a data de atualização" + SUB,
                 fonte="CVM (Dados Abertos) e FtM", series=[serie("Companhias abertas", BRANCO, cias, rotulo=True)])
    # o cabeçalho do cartão não muda com a aba, então ele cobre as duas
    g2.append(dict(base, id="lula12-emp-ipos", unidade="n", eixo=dict(min=0), varianteNoSubtitulo=False,
                   **dict(v_ipo, titulo="IPOs na B3 e companhias abertas na CVM, até %s" % ed_b3[:4],
                          subtitulo="Número por ano; IPOs desde 2004, companhias abertas desde 2000" + SUB),
                   variantes=[dict(rot="IPOs", **v_ipo), dict(rot="Companhias abertas", **v_cia)]))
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

    def mostra(nome, d, anos_log=(2002, 2003, 2010, 2022, 2025)):
        """Ano, ou dezembro (na PNAD Contínua, o 4º trimestre), e o último ponto."""
        ks = [k for a in anos_log for k in (a, "%d-12" % a) if k in d]
        ks += [max(d)] if max(d) not in ks else []
        print("  %-26s " % nome + "  ".join("%s: %s" % (a, ("%.1f" % d[a]) if isinstance(d[a], float) else d[a]) for a in ks))
    print("Trabalho e empreendedorismo:")
    for k in ("desoc_pnad", "desoc_pme", "desoc_pnadc", "part_pnad", "part_pnadc", "cart_pnad", "cart_pnadc", "informal", "subut", "desal",
              "longo", "sind_pnad", "sind_pnadc", "cnpj_empr", "cnpj_cp"):
        mostra(k, m[k])
    for k, d in (("rend_pnad R$", rend_pnad), ("rend_pnadc R$", rend_pnadc), ("rend_pnadc IBGE", m["rend_pnadc_real_ibge"]),
                 ("sm_real R$", sm_real), ("idx rend PNAD", i_pnad), ("idx rend PNADC", i_pnadc), ("idx SM", i_sm),
                 ("idx produtividade", i_prod), ("prod R$/h", prod),
                 ("ipca plano", ipca_m["plano"]), ("ipca cursos", ipca_m["cursos"]), ("ipca geral", ipca_m["geral"]),
                 ("SM nominal idx", sm_i), ("rend nom PNAD", rn_pnad), ("rend nom PNADC", rn_pnadc),
                 ("caged", cag_v), ("novo caged", cag_n), ("nascimentos", nasc), ("saídas", saida), ("ativas", ativas),
                 ("IPOs", ipos), ("cias abertas", cias), ("IRPJ BRA", cit["BRA"]), ("IRPJ OCDE", cit_ocde),
                 ("DB SP", db["BRA_1Sao"]), ("DB BRA", db["BRA"])):
        mostra(k, d)
    print("  produtividade por hora: " + ", ".join("%d %+.1f%%" % (a, (prod[a] / prod[a - 1] - 1) * 100)
                                                    for a in range(max(prod) - 2, max(prod) + 1)))
    return [dict(titulo="Trabalho: emprego, renda e produtividade", texto="", graficos=g1),
            dict(titulo="Empreendedorismo e ambiente de negócios", texto="", graficos=g2)]
