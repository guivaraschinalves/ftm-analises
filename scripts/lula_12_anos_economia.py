#!/usr/bin/env python3
"""12 anos de Lula, parte 8: contas do governo, custo de vida, renda, pobreza, dívida e moradia
(chamado por lula_12_anos.py).

Pedido de 22/12/2026: gráficos que faltavam na página. Só gráficos, com a faixa dos presidentes e
sombra nos governos Lula. Tudo baixado das fontes oficiais a cada rodada, menos a constante POF
(o IBGE só publica as edições de 2002-2003 e 2024-2025 dessa tabela em PDF).

Fontes e quebras de série (cada uma vira linha própria, sem emenda):
- Governo geral (União, estados e municípios): Tesouro, Estatísticas Fiscais do Governo Geral,
  trimestral desde 2010, somas de quatro trimestres sobre o PIB dos mesmos quatro; FMI (Monitor
  Fiscal), anual, de 2001 a 2010. O PIB é o que o Tesouro usou na edição. Os juros até 2019
  incluem resultados do Banco Central com reservas e derivativos; desde 2020, não (Lei 13.820/2019).
  Entre 2010 e 2014 a despesa inclui valores pagos em 2015 a BB, BNDES e FGTS.
- Dívida bruta: Banco Central, metodologia atual (SGS 13762, desde dez/2006) e a anterior, que
  conta todos os títulos na carteira do Banco Central (SGS 4537).
- Investimento: Contas Nacionais Trimestrais (SIDRA 1846), somas de quatro trimestres.
- Cesta básica: Dieese, São Paulo; metodologia nova em 2016 (dez/2015 foi recalculado).
- Comida em casa: IPCA, variações mensais das tabelas 655, 2938, 1419 e 7060, acumuladas aqui.
- PIB por pessoa: Banco Mundial, dólares internacionais constantes (paridade de poder de compra).
- Pobreza: IBGE (Síntese de Indicadores Sociais, PNAD Contínua) e Banco Mundial, linhas de US$ 3,00
  e US$ 8,30 por dia (PPC de 2021). Usam rendimentos e deflatores diferentes: não se emendam.
- Famílias: Banco Central (dívida e renda comprometida, desde 2005; juros do crédito, desde 2011).
- Moradia: PNAD (2001 a 2015) e PNAD Contínua (2016 em diante, sem 2020 e 2021); POF.

Conferências: receita menos despesa contra a necessidade de financiamento do Tesouro; FMI contra o
Tesouro em 2010; dívida em R$ sobre o PIB do Banco Central; investimento contra a taxa do IBGE;
horas da cesta contra custo x 220 / salário mínimo; IPCA em 12 meses contra o do IBGE; PIB por
pessoa contra o do FMI; pobreza IBGE x Banco Mundial; condição do domicílio somando 100%; pesos da
POF contra o SIDRA nas duas edições que estão lá.
"""
import datetime
import io
import json
import re
import time
import urllib.parse
import urllib.request
import zipfile

import lula_12_anos_seguranca as seg
import lula_12_anos_trabalho as trab

AZUL, VERMELHO, VERDE, AZUL_CLARO = seg.AZUL, seg.VERMELHO, seg.VERDE, seg.AZUL_CLARO
BRANCO = seg.BRANCO
baixar, serie, perto, Planilha, num, rm = seg.baixar, seg.serie, seg.perto, seg.Planilha, seg.num, seg.rot_mes
sidra, arred, razao, mensal, trimestral, SUB = (
    trab.sidra, trab.arred, trab.razao, trab.mensal, trab.trimestral, trab.SUB)

EFGG = "https://thot-arquivos.tesouro.gov.br/publicacao-anexo/29354"  # 2º tri de 2026: trocar a cada trimestre
FMI = "https://www.imf.org/external/datamapper/api/v1/%s/BRA/USA"
SGS = ("https://api.bcb.gov.br/dados/serie/bcdata.sgs.%d/dados?formato=json&dataInicial=%s&dataFinal=%s")
DIEESE = "https://www.dieese.org.br/cesta/cidade"
WB = "https://api.worldbank.org/v2/country/%s/indicator/%s?format=json&per_page=500"
SIS = ("https://ftp.ibge.gov.br/Indicadores_Sociais/Sintese_de_Indicadores_Sociais/"
       "Sintese_de_Indicadores_Sociais_2026/Tabelas/xlsx/2_Distribuicao_Renda_xlsx.zip")  # trocar a cada edição
SIS_TAB = "Tabela 2.17 (PobrCarac_BR).xlsx"

# Habitação, % da despesa de consumo das famílias. IBGE, POF 2024-2025: Primeiros resultados
# (https://biblioteca.ibge.gov.br/visualizacao/livros/liv102366.pdf), tabela 7, p. 40.
# Lido em 22/12/2026; trocar a cada nova POF. Chave: ano final da pesquisa.
POF_HABITACAO = {2003: 35.5, 2009: 35.9, 2018: 36.6, 2025: 34.4}
POF_SIDRA = {2009: (1594, "2008"), 2018: (6715, "2018")}  # edições que estão no SIDRA


# ---------------------------------------------------------------- leitores
def insiste(f, valido, nome, vezes=5):
    """O SGS e o Tesouro às vezes respondem 200 com corpo vazio ou HTML."""
    for i in range(vezes):
        b = f()
        if valido(b):
            return b
        time.sleep(2 * (i + 1))
    raise RuntimeError("%s: resposta inválida em %d tentativas" % (nome, vezes))


def sgs(cod, ini="01/01/2000"):
    """Série mensal do Banco Central -> {"AAAA-MM": valor}; diária, fica o último dia do mês."""
    fim = datetime.date.today().strftime("%d/%m/%Y")
    b = insiste(lambda: baixar(SGS % (cod, ini, fim)), lambda x: x.lstrip()[:1] == b"[" and len(x) > 20, "SGS %d" % cod)
    out = {}
    for r in json.loads(b):
        _, m, a = r["data"].split("/")
        out["%s-%s" % (a, m)] = float(r["valor"])
    return out


def fmi(cod, pais="BRA"):
    """O FMI recusa navegador (403): pedido com agente genérico."""
    req = urllib.request.Request(FMI % cod, headers={"User-Agent": "curl/8.0"})
    for i in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return {int(a): v for a, v in json.loads(r.read())["values"][cod][pais].items()}
        except Exception as e:  # noqa: BLE001
            erro = e
            time.sleep(2 * (i + 1))
    raise RuntimeError("FMI %s: %s" % (cod, erro))


def banco_mundial(cod, paises="BRA"):
    d = json.loads(baixar(WB % (paises, cod)))
    if len(d) < 2 or not d[1]:
        raise RuntimeError("Banco Mundial %s: vazio" % cod)
    out = {}
    for r in d[1]:
        if r["value"] is not None:
            out.setdefault(r["countryiso3code"], {})[int(r["date"])] = r["value"]
    return out


def soma4(d):
    """Soma de quatro trimestres seguidos, na data do último."""
    ks = sorted(d)
    n = [int(k[:4]) * 4 + int(k[5:]) // 3 for k in ks]
    if any(b - a != 1 for a, b in zip(n, n[1:])):
        raise RuntimeError("trimestres com buraco")
    return {ks[i]: sum(d[k] for k in ks[i - 3:i + 1]) for i in range(3, len(ks))}


# ---------------------------------------------------------------- governo
def governo():
    x = insiste(lambda: baixar(EFGG), lambda b: b[:2] == b"PK", "Tesouro (EFGG)")
    plan = Planilha(x)
    f, fp = plan.folha("1.2"), plan.folha("1.2.a")  # em R$ milhões; o PIB só está na aba em % do PIB
    cab = [r for r in f if any(re.fullmatch(r"\d{4}-I", str(v)) for v in f[r].values())]
    if len(cab) != 1:
        raise RuntimeError("EFGG: cabeçalho de trimestres não encontrado")
    tri = {"I": 3, "II": 6, "III": 9, "IV": 12}
    if f[cab[0]] != {**f[cab[0]], **{c: v for c, v in fp[cab[0]].items() if c not in "AB"}}:
        raise RuntimeError("EFGG: as duas abas não têm os mesmos trimestres")
    cols = {}
    for c, v in f[cab[0]].items():
        m = re.fullmatch(r"(\d{4})-(I{1,3}|IV)", str(v).strip())
        if m:
            cols[c] = "%s-%02d" % (m.group(1), tri[m.group(2)])

    def linha(cod, contem, f=f):
        achou = [r for r in f.values() if str(r.get("A", "")).strip() == cod and contem in str(r.get("B", ""))]
        if len(achou) != 1:
            raise RuntimeError("EFGG: linha %s (%s) achada %d vezes" % (cod, contem, len(achou)))
        return {p: num(achou[0][c]) for c, p in cols.items() if achou[0].get(c) not in (None, "")}
    rec, desp, juros, pib = linha("1", "Receita"), linha("2M", "Despesa"), linha("24", "Juros"), linha("4.", "PIB", fp)
    nfsp = [r for r in f.values() if re.search(r"Capacidade.*líquida de financiamento \(1-2M\)", str(r.get("B", "")))]
    if len(nfsp) != 1:
        raise RuntimeError("EFGG: linha da necessidade de financiamento")
    for c, p in cols.items():
        if abs(rec[p] - desp[p] - num(nfsp[0][c])) > 1:
            raise RuntimeError("EFGG %s: receita menos despesa não bate com a necessidade de financiamento" % p)
    pc = linha("2M", "Despesa", fp)
    for p in cols.values():
        if abs(desp[p] / pib[p] - pc[p]) > 1e-4:
            raise RuntimeError("EFGG %s: despesa sobre o PIB não bate com a do Tesouro" % p)
    pib4 = soma4(pib)
    out = {k: razao(soma4(d), pib4) for k, d in (("receita", rec), ("despesa", desp), ("juros", juros))}
    for k, cod in (("receita", "GGR_G01_GDP_PT"), ("despesa", "G_X_G01_GDP_PT")):
        d = fmi(cod)
        perto("%s 2010: Tesouro x FMI" % k, out[k]["2010-12"], d[2010], 0.02)
        out[k + "_fmi"] = {"%d-12" % a: v for a, v in d.items() if 2001 <= a <= 2010}
    # dívida bruta
    out["div"], out["div_ant"] = sgs(13762), {k: v for k, v in sgs(4537).items() if k >= "2002-01"}
    reais, pib12 = sgs(13761), sgs(4382)
    u = max(set(out["div"]) & set(reais) & set(pib12))
    perto("dívida bruta %s: R$ sobre PIB x %% do Banco Central" % u, reais[u] / pib12[u] * 100, out["div"][u], 0.01)
    return out


def investimento():
    fbcf = trimestral(sidra(1846, 585, "/c11255/93406", "Formação bruta de capital fixo"))
    pib = trimestral(sidra(1846, 585, "/c11255/90707", "PIB a preços de mercado"))
    t = razao(fbcf, pib)
    of = trimestral(sidra(6727, 2517))  # taxa de investimento de cada trimestre
    dif = max(abs(t[k] - of[k]) for k in t if k in of)
    if dif > 0.06:
        raise RuntimeError("investimento: %.3f ponto de diferença para a taxa do IBGE" % dif)
    return razao(soma4(fbcf), soma4(pib))


# ---------------------------------------------------------------- custo de vida
def dieese(tipo):
    """São Paulo: [(mês, valor)] na ordem da página; dez/2015 sai duas vezes (antiga e recalculada)."""
    hoje = datetime.date.today()
    corpo = urllib.parse.urlencode(dict(farinha="true", cidades=8, tipoDado=tipo, produtos=1, dataInicial="012000",
                                        dataFinal=hoje.strftime("%m%Y"))).encode()
    p = baixar(DIEESE, corpo).decode("utf-8", "replace")
    cel = [re.sub(r"<sup>.*?</sup>", "", c, flags=re.S) for c in re.findall(r"<td[^>]*>(.*?)</td>", p, re.S)]
    cel = [re.sub(r"<[^>]+>|\s+", "", c) for c in cel]
    out = [("%s-%s" % (a[3:], a[:2]), b) for a, b in zip(cel, cel[1:]) if re.fullmatch(r"\d\d-\d{4}", a) and b not in ("", "-")]
    if len(out) < 300:
        raise RuntimeError("Dieese: só %d meses" % len(out))
    return out


def cesta():
    def separa(linhas, conv):
        i = [n for n, (k, _) in enumerate(linhas) if k == "2015-12"]
        if len(i) != 2 or i[1] != i[0] + 1:
            raise RuntimeError("Dieese: dez/2015 deveria sair duas vezes, saiu %d" % len(i))
        return {k: conv(v) for k, v in linhas[:i[1]]}, {k: conv(v) for k, v in linhas[i[1]:]}

    def horas(v):
        h, m = re.fullmatch(r"(\d+)h(\d+)m", v).groups()
        return int(h) + int(m) / 60
    velha, nova = separa(dieese(3), horas)
    c_velha, c_nova = separa(dieese(5), lambda v: float(v.replace(".", "").replace(",", ".")))
    sm = trab.ipea("MTE12_SALMIN12")
    for h, c in ((velha, c_velha), (nova, c_nova)):
        for k in h:
            perto("cesta %s: horas x custo sobre o mínimo" % k, c[k] * 220 / sm[k], h[k], 0.01)
    return velha, nova


def comida():
    """Variação mensal do IPCA -> (12 meses, índice dez/2002 = 100) para o geral e a comida em casa."""
    v12, idx = {}, {}
    for k, cod, nome in (("geral", 7169, "Índice geral"), ("comida", 7171, "11.Alimentação no domicílio")):
        var, of = {}, {}
        for t in (655, 2938, 1419, 7060):
            for p, x in sidra(t, 63, "/c315/%d" % cod, nome).items():
                var.setdefault(p, x)
            if t in (1419, 7060):
                of.update(sidra(t, 2265, "/c315/%d" % cod, nome))
        ps = sorted(var)
        i, nivel = 1.0, {}
        for p in ps:
            i *= 1 + var[p] / 100
            nivel["%s-%s" % (p[:4], p[4:])] = i
        ks = sorted(nivel)
        n = [int(x[:4]) * 12 + int(x[5:]) for x in ks]
        if any(b - a != 1 for a, b in zip(n, n[1:])):
            raise RuntimeError("IPCA %s: meses com buraco" % k)
        v12[k] = {ks[j]: (nivel[ks[j]] / nivel[ks[j - 12]] - 1) * 100 for j in range(12, len(ks))}
        for p, x in of.items():
            m = "%s-%s" % (p[:4], p[4:])
            if abs(v12[k][m] - x) > 0.06:
                raise RuntimeError("IPCA %s %s em 12 meses: %.2f contra %.2f do IBGE" % (k, m, v12[k][m], x))
        idx[k] = {m: x / nivel["2002-12"] * 100 for m, x in nivel.items() if m >= "2002-12"}
    return v12, idx


def renda_eua():
    d = banco_mundial("NY.GDP.PCAP.PP.KD", "BRA;USA")
    r = razao(d["BRA"], d["USA"])
    f = razao(fmi("PPPPC"), fmi("PPPPC", "USA"))
    u = max(set(r) & set(f))
    perto("PIB por pessoa %d, Brasil/EUA: Banco Mundial x FMI" % u, r[u], f[u], 0.08)
    return r


def pobreza():
    ibge3, ibge8 = {}, {}
    z = zipfile.ZipFile(io.BytesIO(baixar(SIS)))
    nome = [n for n in z.namelist() if n.endswith(SIS_TAB)]
    if len(nome) != 1:
        raise RuntimeError("SIS: tabela 2.17 achada %d vezes" % len(nome))
    p = Planilha(z.read(nome[0]))
    for aba in p.folhas:
        if not re.fullmatch(r"20\d\d", aba.strip()):
            continue
        f = p.folha(aba)
        col = {}
        for r in f.values():
            for c, v in r.items():
                m = re.match(r"Menos de US\$ (3,00|8,30) PPC 2021", re.sub(r"\s+", " ", str(v)))
                if m:
                    col.setdefault(m.group(1), c)
        tot = [r for r in f.values() if str(r.get("A", "")).strip() == "Total"]
        if set(col) != {"3,00", "8,30"} or not tot:
            raise RuntimeError("SIS %s: colunas %s, linhas Total %d" % (aba, col, len(tot)))
        ibge3[int(aba)], ibge8[int(aba)] = num(tot[0][col["3,00"]]), num(tot[0][col["8,30"]])
    bm3, bm8 = ({a: v for a, v in banco_mundial(c)["BRA"].items() if a >= 2000} for c in ("SI.POV.DDAY", "SI.POV.UMIC"))
    for a in ibge3:
        if not 0 < ibge3[a] < ibge8[a] < 100:
            raise RuntimeError("pobreza %d: faixas fora de ordem" % a)
        for nome, i, b in (("US$ 3,00", ibge3, bm3), ("US$ 8,30", ibge8, bm8)):
            # o Banco Mundial fica sempre abaixo do IBGE (6 a 8 pontos na linha maior); 2020 destoa (13 pontos)
            if a in b and not 0 < i[a] - b[a] < (14 if a == 2020 else 9):
                raise RuntimeError("pobreza %s %d: IBGE %.1f x Banco Mundial %.1f" % (nome, a, i[a], b[a]))
    return ibge3, ibge8, bm3, bm8


# ---------------------------------------------------------------- famílias e moradia
def familias():
    d = {k: sgs(c) for k, c in (("divida", 29037), ("sem_imob", 29038), ("compr", 29034), ("j_livre", 20740),
                                ("j_total", 20716), ("selic", 4189))}
    for k in d["divida"]:
        if not d["divida"][k] >= d["sem_imob"][k] > 0:
            raise RuntimeError("dívida das famílias %s: sem imobiliário maior que o total" % k)
    for k in d["j_total"]:
        if not d["j_livre"][k] > d["j_total"][k] > d["selic"][k]:
            raise RuntimeError("juros %s fora de ordem" % k)
    # Selic do mês contra a meta do Copom no último dia (a meta pode mudar no meio do mês)
    ini = (datetime.date.today() - datetime.timedelta(days=300)).strftime("%d/%m/%Y")
    meta = sgs(432, ini)
    for k in sorted(set(meta) & set(d["selic"]))[-6:]:
        if abs(meta[k] - d["selic"][k]) > 0.8:
            raise RuntimeError("Selic %s: %.2f contra meta de %.2f" % (k, d["selic"][k], meta[k]))
    return d


def moradia():
    pn = {k: trab.anual(sidra(1953, 96, "/c125/0/c127/0/c63/%d" % c, n)) for k, c, n in
          (("proprio", 2518, "Próprio"), ("alugado", 1055, "Alugado"), ("cedido", 2519, "Cedido"),
           ("outra", 1058, "Outra condição"))}
    tot = {a: sum(d[a] for d in pn.values()) for a in pn["proprio"] if a >= 2001}
    pnad = {k: {a: pn[k][a] / tot[a] * 100 for a in tot} for k in ("proprio", "alugado", "cedido")}
    q = lambda c, n: trab.anual(sidra(6821, 9784, "/c63/%d" % c, n))  # noqa: E731
    pago, pagando = q(4342, "Próprio de algum morador - já pago"), q(4343, "Próprio de algum morador - ainda pagando")
    cont = dict(proprio={a: pago[a] + pagando[a] for a in pago}, alugado=q(1055, "Alugado"), cedido=q(2519, "Cedido"))
    outra = q(1058, "Outra condição")
    for a in pago:
        s = sum(cont[k][a] for k in cont) + outra[a]
        if abs(s - 100) > 0.3:
            raise RuntimeError("condição do domicílio %d: soma %.1f%%" % (a, s))
    return pnad, cont


def pof():
    for a, (t, per) in POF_SIDRA.items():
        hab = sidra(t, 1204, "/c339/7999/c12190/103540", "2.1.2 Habitação")[per]
        cons = sidra(t, 1204, "/c339/7999/c12190/103538", "2.1 Despesas de consumo")[per]
        if abs(hab / cons * 100 - POF_HABITACAO[a]) > 0.15:
            raise RuntimeError("POF %d: %.2f no SIDRA contra %.1f na tabela 7" % (a, hab / cons * 100, POF_HABITACAO[a]))
    return dict(POF_HABITACAO)


# ---------------------------------------------------------------- seções
def secoes(PRESIDENTES, SOMBRAS):
    base = dict(buracoMax=12, presidentes=PRESIDENTES, sombras=SOMBRAS)
    dois = dict(varianteNoSubtitulo=False)
    g1, g2, g3 = [], [], []

    g = governo()
    s_g = [serie("Despesa (Tesouro)", BRANCO, arred(g["despesa"]), rotulo=True),
           serie("Receita (Tesouro)", AZUL, arred(g["receita"]), rotulo=True),
           serie("Juros (Tesouro)", VERMELHO, arred(g["juros"]), rotulo=True),
           serie("Despesa (FMI)", BRANCO, arred(g["despesa_fmi"]), traco="pontilhado"),
           serie("Receita (FMI)", AZUL, arred(g["receita_fmi"]), traco="pontilhado")]
    s_d = [serie("Metodologia atual", BRANCO, arred(g["div"]), rotulo=True),
           serie("Metodologia até 2007", AZUL_CLARO, arred(g["div_ant"]), rotulo=True, traco="pontilhado")]
    v_g = dict(titulo="Receita, despesa e juros do governo geral, 2001 a %s" % rm(max(g["despesa"])),
               subtitulo="% do PIB, quatro trimestres; juros com quebra em 2020" + SUB,
               fonte="Tesouro Nacional (Estatísticas Fiscais do Governo Geral), FMI (Monitor Fiscal) e FtM", series=s_g)
    v_d = dict(titulo="Dívida bruta do governo geral, 2002 a %s" % rm(max(g["div"])),
               subtitulo="% do PIB" + SUB, fonte="Banco Central", series=s_d)
    g1.append(dict(base, id="lula12-eco-governo", unidade="%", **v_g, **dois,
                   variantes=[dict(rot="Receita, despesa e juros", **v_g), dict(rot="Dívida bruta", **v_d)]))
    inv = {k: v for k, v in investimento().items() if k >= "2000-03"}
    g1.append(dict(base, id="lula12-eco-investimento", unidade="%",
                   titulo="Taxa de investimento, 2000 a %s" % rm(max(inv)),
                   subtitulo="Formação bruta de capital fixo, % do PIB, quatro trimestres" + SUB,
                   fonte="IBGE (Contas Nacionais Trimestrais) e FtM",
                   series=[serie("Investimento", BRANCO, arred(inv), rotulo=True)]))

    velha, nova = cesta()
    g2.append(dict(base, id="lula12-eco-cesta", unidade="h", eixo=dict(min=0),
                   titulo="Horas de trabalho para comprar a cesta básica em São Paulo, 2000 a %s" % rm(max(nova)),
                   subtitulo="Horas de quem ganha um salário mínimo; metodologia nova em 2016" + SUB,
                   fonte="Dieese (Pesquisa Nacional da Cesta Básica de Alimentos)",
                   series=[serie("Metodologia antiga", AZUL, arred(velha)),
                           serie("Metodologia nova", BRANCO, arred(nova), rotulo=True)]))
    v12, idx = comida()
    f_ip = "IBGE (IPCA) e FtM"

    def s_ip(d):
        return [serie("Comida em casa", BRANCO, arred(d["comida"]), rotulo=True),
                serie("IPCA geral", AZUL, arred(d["geral"]), rotulo=True)]
    v_1 = dict(titulo="Inflação da comida em casa e inflação geral, 2000 a %s" % rm(max(v12["geral"])),
               subtitulo="Variação em 12 meses, %" + SUB, fonte=f_ip, series=s_ip(v12), unidade="%")
    v_2 = dict(titulo="Preço da comida em casa e nível geral de preços, dez/2002 a %s" % rm(max(idx["geral"])),
               subtitulo="Índice, dez/2002 = 100" + SUB, fonte=f_ip, series=s_ip(idx), unidade="ind")
    g2.append(dict(base, id="lula12-eco-comida", **v_1, **dois,
                   variantes=[dict(rot="Em 12 meses", **v_1), dict(rot="Acumulado desde dez/2002", **v_2)]))
    eua = renda_eua()
    g2.append(dict(base, id="lula12-eco-renda-eua", unidade="%",
                   titulo="PIB por pessoa do Brasil em relação ao dos Estados Unidos, %d a %d" % (min(eua), max(eua)),
                   subtitulo="% do americano, em paridade de poder de compra" + SUB,
                   fonte="Banco Mundial (World Development Indicators) e FtM",
                   series=[serie("Brasil", BRANCO, arred(eua), rotulo=True)]))
    i3, i8, b3, b8 = pobreza()
    g2.append(dict(base, id="lula12-eco-pobreza", unidade="%", eixo=dict(min=0), buracoMax=24,
                   titulo="Pobreza e extrema pobreza, %d a %d" % (min(b3), max(i3)),
                   subtitulo="% da população com renda abaixo da linha, em US$ por dia (PPC de 2021)" + SUB,
                   fonte="IBGE (Síntese de Indicadores Sociais) e Banco Mundial",
                   series=[serie("US$ 8,30 (IBGE)", BRANCO, arred(i8), rotulo=True),
                           serie("US$ 8,30 (Banco Mundial)", AZUL, arred(b8)),
                           serie("US$ 3,00 (IBGE)", VERDE, arred(i3), rotulo=True),
                           serie("US$ 3,00 (Banco Mundial)", VERMELHO, arred(b3))]))

    d = familias()
    s_f = [serie("Dívida", BRANCO, arred(d["divida"]), rotulo=True),
           serie("Dívida sem crédito imobiliário", AZUL, arred(d["sem_imob"]), rotulo=True),
           serie("Renda comprometida com parcelas", VERMELHO, arred(d["compr"]), rotulo=True)]
    s_j = [serie("Crédito livre a pessoas", VERMELHO, arred(d["j_livre"]), rotulo=True),
           serie("Todo o crédito a pessoas", BRANCO, arred(d["j_total"]), rotulo=True),
           serie("Selic", AZUL, arred(d["selic"]), rotulo=True)]
    v_f = dict(titulo="Dívida das famílias e renda comprometida com parcelas, %s a %s" % (min(d["divida"])[:4], rm(max(d["divida"]))),
               subtitulo="Dívida em % da renda de 12 meses; parcelas em % da renda mensal" + SUB,
               fonte="Banco Central", series=s_f)
    v_j = dict(titulo="Juros do crédito a pessoas e Selic, 2000 a %s" % rm(max(d["selic"])),
               subtitulo="% ao ano; juros do crédito desde mar/2011" + SUB, fonte="Banco Central", series=s_j)
    g3.append(dict(base, id="lula12-eco-familias", unidade="%", eixo=dict(min=0), **v_f, **dois,
                   variantes=[dict(rot="Dívida e parcelas", **v_f), dict(rot="Juros", **v_j)]))
    pn, pc = moradia()
    s_m = []
    for nome, k, cor in (("Próprio", "proprio", BRANCO), ("Alugado", "alugado", VERMELHO), ("Cedido", "cedido", AZUL)):
        s_m += [serie(nome + " (PNAD)", cor, arred(pn[k]), traco="pontilhado"),
                serie(nome + " (PNAD Contínua)", cor, arred(pc[k]), rotulo=True)]
    hab = pof()
    v_c = dict(titulo="Domicílios próprios, alugados e cedidos, %d a %d" % (min(pn["proprio"]), max(pc["proprio"])),
               subtitulo="% dos domicílios; sem 2010, 2020 e 2021" + SUB, fonte="IBGE (PNAD e PNAD Contínua) e FtM",
               series=s_m)
    v_o = dict(titulo="Peso da habitação no orçamento das famílias, POF de 2002-2003 a 2024-2025",
               subtitulo="% da despesa de consumo; inclui contas, manutenção e aluguel estimado do imóvel próprio" + SUB,
               fonte="IBGE (POF)", series=[serie("Habitação", BRANCO, hab, rotulo=True, buracoMax=120)])
    g3.append(dict(base, id="lula12-eco-moradia", unidade="%", eixo=dict(min=0), **v_c, **dois,
                   variantes=[dict(rot="Condição do domicílio", **v_c), dict(rot="Peso no orçamento", **v_o)]))
    g3[-1]["buracoMax"] = 36  # a PNAD Contínua não tem 2020 e 2021

    print("Economia:")

    def mostra(nome, x):
        ks = [k for a in (2002, 2003, 2010, 2022, 2025) for k in (a, "%d-12" % a) if k in x]
        ks += [max(x)] if max(x) not in ks else []
        print("  %-22s " % nome + "  ".join("%s: %.1f" % (k, x[k]) for k in ks))
    for n, x in list(g.items()) + [("investimento", inv), ("cesta antiga", velha), ("cesta nova", nova),
                                   ("comida 12m", v12["comida"]), ("IPCA 12m", v12["geral"]), ("comida índice", idx["comida"]),
                                   ("IPCA índice", idx["geral"]), ("Brasil/EUA", eua), ("IBGE US$ 3,00", i3),
                                   ("IBGE US$ 8,30", i8), ("BM US$ 3,00", b3), ("BM US$ 8,30", b8)] + list(d.items()) + [
                                  (k + " PNAD", x) for k, x in pn.items()] + [(k + " PNADC", x) for k, x in pc.items()] + [
                                  ("habitação POF", hab)]:
        mostra(n, x)
    return [dict(titulo="Contas do governo e investimento", texto="", graficos=g1),
            dict(titulo="Custo de vida, renda e pobreza", texto="", graficos=g2),
            dict(titulo="Dívida das famílias, juros e moradia", texto="", graficos=g3)]
