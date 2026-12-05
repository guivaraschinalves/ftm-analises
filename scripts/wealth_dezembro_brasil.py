#!/usr/bin/env python3
"""
Parte Brasil do Relatório Wealth/FtM de Dezembro (22 gráficos), chamada
por wealth_dezembro.py: graficos() devolve {id: cartão} e SECOES a ordem.

Roteiro (pedido em 05/12/2026): os posts dele no X desde 09/11 e a política
desde então (pacote fiscal, Trabuco na Fazenda, Orçamento de 2027, Copom de
09/12, que fica para depois do fechamento).

DE ONDE VEM CADA GRÁFICO
  - Ibovespa (Ipeadata), dólar (PTAX, SGS 1), curva de LTN (ANBIMA) e Focus
    (Olinda): as funções do Relatório de Novembro (cenario_novembro), com as
    datas de agora.
  - Fiscal, trabalho, confiança, juro real, IPCA e balanço de pagamentos: os
    cartões do chart book (ftm-dados no GitHub).
  - Crédito e PIB: o chart book no GitHub ainda não tem out/26 nem o 3º tri;
    se houver cópia regenerada em /tmp/wealth-br/ftm-dados (os próprios
    scripts do ftm-dados, rodados numa cópia), vale a mais recente das duas.
  - PMI da S&P Global: pmi-historico.csv do lps-ftm (origin/main).
"""
import json
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import cenario_fomc as cf                                     # noqa: E402
import cenario_novembro as cn                                 # noqa: E402
import missao_miami as mm                                     # noqa: E402

PROJETOS = os.path.dirname(RAIZ)
COPIA = "/tmp/wealth-br/ftm-dados/dados"
serie, br, desde = cf.serie, cf.br, cf.desde
BRANCO, AZUL, VERMELHO, VERDE, LARANJA, CINZA = cn.BRANCO, cn.AZUL, cn.VERMELHO, cn.VERDE, cn.LARANJA, cn.CINZA

# marcos políticos desde a eleição (datas conferidas nas fontes do texto)
EVENTOS = [dict(em=cn.TURNO2, rot="2º turno"), dict(em="2026-11-24", rot="Pacote fiscal sancionado"),
           dict(em="2026-11-26", rot="Trabuco na Fazenda")]


def _cartoes(doc):
    out = {}

    def anda(secs):
        for s in secs:
            for g in s.get("graficos", []):
                out.setdefault(g["id"], g)
            anda(s.get("subsecoes", []))
    anda(doc["secoes"])
    return out


def _ultimo(g):
    if g.get("categorias"):                   # eixo por categoria (ex.: trimestres "3T26"): vale a última
        cats = g["categorias"]
        return "%04d %s" % (len(cats), cats[-1])
    datas =[str(p[0]) for v in [g] + g.get("variantes", []) for x in v.get("series") or []
             for p in x.get("dados", []) if str(p[0])[:2] == "20"]
    return max(datas) if datas else ""


def cartoes(arq, ids):
    """Cartões do chart book: o do GitHub, ou o da cópia regenerada se ela for mais nova."""
    gh = _cartoes(cn.json_ftm_dados("dados/%s.json" % arq))
    local = {}
    if os.path.exists(os.path.join(COPIA, arq + ".json")):
        with open(os.path.join(COPIA, arq + ".json"), encoding="utf-8") as f:
            local = _cartoes(json.load(f))
    out = {}
    for i in ids:
        g = gh.get(i)
        if i in local and (g is None or _ultimo(local[i]) > _ultimo(g)):
            print("  %-34s da cópia regenerada (%s; GitHub: %s)" % (i, _ultimo(local[i]), _ultimo(g) if g else "—"))
            g = local[i]
        if g is None:
            raise RuntimeError("chart book: %s não achado em %s" % (i, arq))
        g = mm.adaptar(json.loads(json.dumps(g)))
        g.pop("comentario", None)
        print("  %-34s até %s" % (i, _ultimo(g)))
        out[i] = g
    return out


# ================================================================ mercados

def graficos_mercado():
    ibov = desde(cn.ibovespa(), "2026-01-01")
    dolar = cn.sgs(1, "02/01/2026")
    g_ibov = dict(id="br-ibovespa-dez", titulo="Ibovespa em 2026", subtitulo="Pontos, fechamento diário",
                  unidade="pts", diario=True, buracoMax=6, fonte="B3 (via Ipeadata)", eventos=EVENTOS,
                  series=[serie("Ibovespa", AZUL, ibov, 0, rotulo=True)])
    g_dolar = dict(id="br-dolar-dez", titulo="Dólar em 2026", subtitulo="R$ por US$, PTAX de venda",
                   unidade="brl", diario=True, buracoMax=6, fonte="Banco Central do Brasil", eventos=EVENTOS,
                   series=[serie("Dólar (PTAX)", VERDE, dolar, 4, rotulo=True)])
    print("  Ibovespa até %s (%s); dólar até %s (%s)"
          % (max(ibov), br(ibov[max(ibov)], 0), max(dolar), br(dolar[max(dolar)], 4)))

    acervo = cn.json_ftm_dados("dados/anbima-indicativas.json")
    hoje = max(acervo)
    dias = [("2026-10-23", "%s (antes do 2º turno)", CINZA), ("2026-11-06", "%s (relatório de novembro)", BRANCO),
            (hoje, "%s", LARANJA)]
    curvas = [(cn.curva(acervo, "LTN", d), rot, cor) for d, rot, cor in dias]
    vencs = sorted(v for v in set.intersection(*[set(c[1]) for (c, _, _) in curvas]) if v > "2027-12-31")
    cats = ["%s/%s" % (cn.MESES[int(v[5:7]) - 1], v[2:4]) for v in vencs]
    series = [cn.serie_cat(rot % cn.rotulo_dia(d), cor, [c[v] for v in vencs], 2, rotulo=True)
              for (d, c), rot, cor in curvas]
    (d0, c0), _, _ = curvas[0]
    (d1, c1), _, _ = curvas[1]
    (d2, c2), _, _ = curvas[2]
    dif = [cn.serie_cat("%s menos %s" % (cn.rotulo_dia(d2), cn.rotulo_dia(d1)), LARANJA,
                        [100 * (c2[v] - c1[v]) for v in vencs], 0, tipo="barra"),
           cn.serie_cat("%s menos %s" % (cn.rotulo_dia(d2), cn.rotulo_dia(d0)), CINZA,
                        [100 * (c2[v] - c0[v]) for v in vencs], 0, tipo="barra")]
    for i, v in enumerate(vencs):
        print("  LTN %s: %.2f%% (%s) | %.2f%% (%s) | %.2f%% (%s)" % (cats[i], c0[v], d0, c1[v], d1, c2[v], d2))
    g_pre = dict(id="br-curva-pre-dez", titulo="Curva de juros prefixados (LTN)",
                 subtitulo="Taxa indicativa de cada vencimento, % ao ano", categorias=cats,
                 fonte="ANBIMA (taxas indicativas) e FtM", variantes=[
                     dict(rot="as curvas", unidade="%", eixo={"zero": False}, series=series),
                     dict(rot="diferença em pontos-base", unidade="pb", agrupadas=True, series=dif)])
    return {g["id"]: g for g in (g_ibov, g_dolar, g_pre)}


# ================================================================ PMI da S&P Global

# Serviços de novembro, que ainda não está no pmi-historico.csv do lps-ftm (em 05/12/2026 o mês só tem a
# indústria). Comunicado oficial da S&P Global de 03/12/2026 (Brazil Services PMI, 13h UTC): 46,8, contra
# 44,5 em outubro; composto 45,5, contra 44,4. Trocar a cada mês: sai daqui quando o CSV tiver o dado.
PMI_SERVICOS_COMPLEMENTO = {"2026-11": 46.8}
PMI_SERVICOS_FONTE = "https://www.pmi.spglobal.com/Public/Home/PressRelease/f5589a5e59b84681b352591c5ac9ad8c"


def grafico_pmi():
    txt = subprocess.run(["git", "-C", os.path.join(PROJETOS, "lps-ftm"), "show",
                          "origin/main:scripts/ftm-dados/dados/pmi-historico.csv"],
                         check=True, capture_output=True, text=True).stdout
    ind, serv = {}, {}
    for l in txt.strip().splitlines()[1:]:
        m, i, s, _ = (l.split(",") + ["", "", ""])[:4]
        if i:
            ind[m] = float(i)
        if s:
            serv[m] = float(s)
    for m, v in PMI_SERVICOS_COMPLEMENTO.items():
        if m in serv:
            if abs(serv[m] - v) > 0.05:
                raise RuntimeError("PMI de serviços %s: CSV %.1f, complemento %.1f" % (m, serv[m], v))
            print("  PMI de serviços %s já está no CSV: o complemento pode sair" % m)
        else:
            serv[m] = v
            print("  PMI de serviços %s = %.1f pelo complemento (S&P Global, %s)" % (m, v, PMI_SERVICOS_FONTE))
    if serv.get("2026-10") is None or abs(serv["2026-10"] - 44.5) > 0.05:
        raise RuntimeError("PMI de serviços de outubro no CSV não bate com o comunicado (44,5)")
    ini = "2019-01"
    print("  PMI: indústria %s em %s; serviços %s em %s" % (ind[max(ind)], max(ind), serv[max(serv)], max(serv)))
    return dict(id="br-pmi-sp", titulo="PMI da indústria e dos serviços (S&P Global)",
                subtitulo="Índice de difusão, com ajuste sazonal; abaixo de 50 predomina queda",
                unidade="ind", eixo={"zero": False}, fonte="S&P Global", linhas=[dict(y=50, rot="50")],
                series=[serie("Indústria", AZUL, desde(ind, ini), 1, rotulo=True),
                        serie("Serviços", LARANJA, desde(serv, ini), 1, rotulo=True)])


# ================================================================ PTC agregada (oferta e demanda de crédito)

PTC_XLSX = "https://www.bcb.gov.br/content/publicacoes/ptc/xls/Series_PTC.xlsx"
# coluna de cada segmento na planilha do BC: (oferta nos últimos 3 meses, demanda, oferta esperada para os próximos 3)
PTC_COLUNAS = {"GE": ("GE_oferta_u3m", "GE_demanda_u3m", "GE_oferta_p3m"),
               "MPME": ("MPM_oferta_u3m", "MPM_demanda_u3m", "MPM_oferta_p3m"),
               "Consumo": ("PFC_oferta_geral_u3m", "PFC_demanda_u3m", "PFC_oferta_geral_p3m"),
               "Habitacional": ("PFH_oferta_u3m", "PFH_demanda_u3m", "PFH_oferta_p3m")}


def _ptc_planilha():
    """{segmento: {coluna: {"AAAA-Qn": valor}}} das séries da PTC (xlsx do BC, lido só com zipfile)."""
    import datetime
    import io
    import re
    import zipfile
    conteudo = subprocess.run(["curl", "-s", "--max-time", "60", "-f", PTC_XLSX], check=True,
                              capture_output=True).stdout
    z = zipfile.ZipFile(io.BytesIO(conteudo))
    ss = z.read("xl/sharedStrings.xml").decode("utf-8")
    strs = [re.sub("<[^>]+>", "", m) for m in re.findall(r"<si>(.*?)</si>", ss, re.S)]
    abas = re.findall(r'<sheet [^>]*?name="([^"]+)"[^>]*?r:id="([^"]+)"', z.read("xl/workbook.xml").decode("utf-8"))
    rels = {re.search(r'Id="([^"]+)"', e).group(1): re.search(r'Target="([^"]+)"', e).group(1)
            for e in re.findall(r"<Relationship [^>]*/>", z.read("xl/_rels/workbook.xml.rels").decode("utf-8"))}
    out = {}
    for seg, cols in PTC_COLUNAS.items():
        alvo = rels[dict(abas)[seg]]
        alvo = alvo.lstrip("/") if alvo.lstrip("/").startswith("xl/") else "xl/" + alvo
        linhas = []
        for r in re.findall(r"<row[^>]*>(.*?)</row>", z.read(alvo).decode("utf-8"), re.S):
            lin = {}
            for at, corpo in re.findall(r"<c ([^>]*?)(?:/>|>(.*?)</c>)", r, re.S):
                v = re.search(r"<v>(.*?)</v>", corpo or "")
                if v:
                    lin[re.search(r'r="([A-Z]+)', at).group(1)] = strs[int(v.group(1))] if 't="s"' in at else v.group(1)
            linhas.append(lin)
        cab = next(l for l in linhas if l.get("A") == "database")
        letra = {v: k for k, v in cab.items()}
        out[seg] = {}
        for c in cols:
            s = {}
            for l in linhas[linhas.index(cab) + 1:]:
                if l.get("A") and letra[c] in l:
                    d = datetime.date(1899, 12, 30) + datetime.timedelta(days=float(l["A"]))
                    s["%d-Q%d" % (d.year, (d.month - 1) // 3 + 1)] = float(l[letra[c]])
            out[seg][c] = s
    return out


_BRUTOS = {}


def _bruto(arq, i):
    """Cartão do chart book sem adaptar (o mais recente entre GitHub e cópia regenerada)."""
    if arq not in _BRUTOS:
        loc = {}
        if os.path.exists(os.path.join(COPIA, arq + ".json")):
            with open(os.path.join(COPIA, arq + ".json"), encoding="utf-8") as f:
                loc = _cartoes(json.load(f))
        _BRUTOS[arq] = (_cartoes(cn.json_ftm_dados("dados/%s.json" % arq)), loc)
    gh, local = _BRUTOS[arq]
    g = gh.get(i)
    if True:
        loc = local.get(i)
        if loc is not None and (g is None or _ultimo(loc) > _ultimo(g)):
            g = loc
    return g


def _serie_bruta(g, nome, rot=None):
    vs = [v for v in [g] + g.get("variantes", []) if rot is None or v.get("rot") == rot]
    s = next(s for v in vs for s in v.get("series") or [] if s["nome"] == nome)
    return {str(p[0])[:7]: p[1] for p in s["dados"]}


def grafico_ptc_agregada():
    """Oferta e demanda da PTC nos quatro segmentos, pesadas pelo saldo de crédito de cada um no fim do
    trimestre: grandes empresas e MPMe = saldo PJ (livre + direcionado) repartido pela razão grandes/MPMe do
    SCR; consumo = saldo PF livre; habitacional = saldo PF direcionado imobiliário. A PTC não tem agregado."""
    ptc = _ptc_planilha()
    pj = {k: v + _serie_bruta(_bruto("credito", "credito-saldo-tab8"), "Total", "Nominal").get(k, float("nan"))
          for k, v in _serie_bruta(_bruto("credito", "credito-saldo-tab6"), "Total", "Nominal").items()}
    razao = _serie_bruta(_bruto("credito", "credito-grande-mpme"), "Grandes / MPMe")
    pf_livre = _serie_bruta(_bruto("credito", "credito-saldo-tab7"), "Total", "Nominal")
    imob = _serie_bruta(_bruto("credito", "credito-saldo-tab9"), "Imobiliário", "Nominal")
    r0 = razao[min(razao)]

    def pesos(tri):
        ano, q = tri.split("-Q")
        m = "%s-%02d" % (ano, 3 * int(q))
        m = m if m in pj and m in pf_livre and m in imob else max(k for k in pj if k <= m)
        r = razao.get(m, r0 if m < min(razao) else razao[max(k for k in razao if k <= m)])
        return {"GE": pj[m] * r / (1 + r), "MPME": pj[m] / (1 + r), "Consumo": pf_livre[m], "Habitacional": imob[m]}

    def agrega(j):
        tris = sorted(set().union(*[ptc[s][PTC_COLUNAS[s][j]] for s in ptc]))
        out = {}
        for t in tris:
            w = pesos(t)
            tem = [s for s in ptc if t in ptc[s][PTC_COLUNAS[s][j]]]
            if len(tem) == 4:
                out[t] = sum(w[s] * ptc[s][PTC_COLUNAS[s][j]][t] for s in tem) / sum(w[s] for s in tem)
        return out

    oferta, demanda, esperada = agrega(0), agrega(1), agrega(2)
    # a expectativa de um trimestre vai para o trimestre a que ela se refere
    prox = lambda t: "%d-Q%d" % (int(t[:4]) + (t[-1] == "4"), int(t[-1]) % 4 + 1)  # noqa: E731
    esperada = {prox(t): v for t, v in esperada.items()}
    u = max(oferta)
    w = pesos(u)
    tot = sum(w.values())
    print("  PTC agregada %s: oferta %.2f, demanda %.2f; oferta esperada para %s %.2f; pesos %s"
          % (u, oferta[u], demanda[u], max(esperada), esperada[max(esperada)],
             ", ".join("%s %.0f%%" % (s, 100 * v / tot) for s, v in w.items())))
    lista = lambda d: [[k, round(v, 2)] for k, v in sorted(d.items())]  # noqa: E731
    return dict(id="br-ptc-agregada", titulo="Oferta e demanda de crédito na visão dos bancos: os quatro segmentos juntos",
                subtitulo="Média das respostas de −2 a 2, pesada pelo saldo de crédito de cada segmento; oferta "
                          "positiva = aprovação mais flexível; pontilhado: a oferta que os bancos esperavam para o trimestre",
                trimestral=True, unidade="n2", linhas=[dict(y=0, rot="0")],
                fonte="BCB (Pesquisa Trimestral de Condições de Crédito e estatísticas de crédito) e FtM",
                series=[dict(nome="Oferta", cor=AZUL, largura=4, rotulo=True, dados=lista(oferta)),
                        dict(nome="Demanda", cor=VERMELHO, largura=4, rotulo=True, dados=lista(demanda)),
                        dict(nome="Oferta esperada", cor=AZUL, largura=2.5, traco="pontilhado", rotulo=True,
                             dados=lista(esperada))])


# ================================================================ tudo

SECOES = [   # títulos diferentes dos da parte EUA: o texto casa com a seção pelo título
    ("Política e mercados", "br-ibovespa-dez", "Brasil"),   # só a 1ª leva a divisória
    ("", "br-dolar-dez", None),
    ("", "br-curva-pre-dez", None),
    ("Fiscal", "fiscal-primario-pib", None),
    ("", "fiscal-divida-bruta", None),
    ("Atividade no Brasil", "pib-familias-trimestral", None),
    ("", "br-pmi-sp", None),
    ("", "confianca-fgv", None),
    ("Emprego no Brasil", "br-caged-mes", None),
    ("", "br-desemprego", None),
    ("Crédito no Brasil", "credito-inadimplencia", None),
    ("", "credito-servico-divida", None),
    ("", "credito-concessoes-tab10", None),
    ("", "credito-capital-giro-prazo", None),
    ("", "br-ptc-agregada", None),
    ("Inflação no Brasil", "ipca-projecoes-focus", None),
    ("", "contribuicao-12m", None),
    ("", "ipca-difusao-grupos", None),
    ("Copom", "br-focus-dez", None),
    ("", "juros-expost", None),
    ("Setor externo", "bp-cc-12m", None),
    ("", "bp-necessidade-curto-prazo", None),
]


def graficos():
    g = {}
    g.update(graficos_mercado())
    g.update(cartoes("fiscal", ["fiscal-primario-pib", "fiscal-divida-bruta"]))
    g.update(cartoes("pib", ["pib-familias-trimestral"]))
    g["br-pmi-sp"] = grafico_pmi()
    g.update(cartoes("confianca", ["confianca-fgv"]))
    g.update(cartoes("trabalho", ["br-caged-mes", "br-desemprego"]))
    g.update(cartoes("credito", ["credito-inadimplencia", "credito-servico-divida", "credito-concessoes-tab10",
                                 "credito-capital-giro-prazo"]))
    # do capital de giro, só concessões ÷ saldo (pedido dele em 05/12/2026)
    cg = g["credito-capital-giro-prazo"]
    v = next(x for x in cg["variantes"] if x["rot"] == "Concessões ÷ saldo")
    g["credito-capital-giro-prazo"] = dict({k: x for k, x in cg.items() if k != "variantes"},
                                           **{k: x for k, x in v.items() if k != "rot"},
                                           titulo="Capital de giro a empresas: concessões em relação ao saldo, por prazo")
    g["br-ptc-agregada"] = grafico_ptc_agregada()
    g.update(cartoes("ipca", ["ipca-projecoes-focus", "contribuicao-12m", "ipca-difusao-grupos"]))
    # difusão só com as duas linhas, com e sem alimentação e bebidas, sem as barras por grupo (pedido dele em 05/12/2026)
    dg = g["ipca-difusao-grupos"]
    variantes = []
    for rot, de in (("No mês", "Sem alimentação, no mês"), ("Média de 3 meses", "Sem alimentação, média de 3 meses")):
        v = next(x for x in dg["variantes"] if x["rot"] == de)
        cheio = next(s for s in v["series"] if s["nome"] == "Índice de difusão")
        sem = next(s for s in v["series"] if s["nome"] == "Índice sem alimentação e bebidas")
        variantes.append(dict(rot=rot, series=[
            dict(nome="Com alimentação e bebidas", cor=BRANCO, largura=3, rotulo=True, dados=cheio["dados"]),
            dict(nome="Sem alimentação e bebidas", cor=LARANJA, largura=3, rotulo=True, dados=sem["dados"])]))
    g["ipca-difusao-grupos"] = dict({k: x for k, x in dg.items() if k not in ("variantes", "series", "selecao")},
                                    titulo="Índice de difusão do IPCA com e sem alimentação e bebidas",
                                    subtitulo="Percentual dos subitens com alta de preço, em %", series=[],
                                    variantes=variantes)
    foc = cn.graficos_focus()[0]
    foc.update(id="br-focus-dez", eventos=EVENTOS)
    g["br-focus-dez"] = foc
    g.update(cartoes("juros", ["juros-expost"]))
    g.update(cartoes("bp", ["bp-cc-12m", "bp-necessidade-curto-prazo"]))
    faltam = [i for _, i, _ in SECOES if i not in g]
    if faltam:
        raise RuntimeError("parte Brasil sem: %s" % ", ".join(faltam))
    if len(SECOES) > 22:                    # eram 20; pedidos de 05/12: +concessões PJ, PTC agregada, contribuições e difusão, −serviços e administrados
        raise RuntimeError("parte Brasil passou de 22 gráficos")
    return g


if __name__ == "__main__":
    for i, x in graficos().items():
        print(i, "|", x.get("titulo"))
