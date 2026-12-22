#!/usr/bin/env python3
"""12 anos de Lula, parte 5: saúde, saneamento e alimentação (chamado por lula_12_anos.py).

Pedido de 21/12/2026 (roteiro do Fernando Ulrich): só gráficos, com a faixa dos
presidentes e sombra nos governos Lula. Tudo baixado das fontes oficiais a cada
rodada, menos a constante VIGITEL (o Ministério da Saúde só publica a série em PDF).

Fontes:
- IBGE, Projeções da População, revisão 2024 (indicadores implícitos): esperança
  de vida ao nascer e aos 60 anos, mortalidade infantil, de menores de 5 anos e
  população de 1º de julho (denominador de leitos e médicos por mil).
- IBGE, SIDRA 6695 e 6694 (indicadores 3.2.1 e 3.1.1 dos ODS, com dados do SIM e
  do Sinasc) e OMS (estimativas do MMEIG para a mortalidade materna).
- Ministério da Saúde, TabNet: SI-PNI (cobertura vacinal, 1994 a 2022), Sinan
  (dengue) e CNES (leitos e médicos).
- OMS e Unicef (WUENIC, via GHO): cobertura vacinal até o último ano e casos de
  sarampo e coqueluche notificados à OMS; OMS (NHWA): médicos por 10 mil.
- Ministério da Saúde, Vigitel (obesidade nas capitais, por telefone, peso e altura
  informados pela pessoa) e OMS (NCD_BMI_30A, estimativa para o país todo).
- ANS, Caderno de Informação da Saúde Suplementar (dados abertos, ODS).
- Banco Mundial (dados da OMS, Global Health Expenditure Database): gasto em saúde.
- IBGE, PNAD (2001 a 2015) e PNAD Contínua (2016 em diante): água, esgoto, lixo;
  SIDRA 6665: segurança alimentar (PNAD 2004, 2009, 2013; POF 2017-2018; PNAD
  Contínua 2023 e 2024).

Quebras de série (cada uma vira linha própria, sem emenda):
- Projeções: anos até ULTIMO_ANO_ESTIMADO são estimativas; os seguintes, projeção.
- Mortalidade materna: ODS (SIM corrigido pelo MS) só desde 2009; OMS desde 2000.
- Vacinas: o SI-PNI do TabNet para em 2022 (os dados novos estão só em painéis);
  tetravalente até 2011 e pentavalente desde 2013 (2012 foi o ano da troca).
- Dengue: Sinan Windows (2001 a 2006, notificações e óbitos) e Sinan Net (desde
  2007, casos prováveis e óbitos pelo agravo); classificação nova em 2014.
- PNAD (moradores em domicílios particulares permanentes; até 2003 sem a área
  rural de RO, AC, AM, RR, PA e AP) e PNAD Contínua (moradores em domicílios).

Conferências: mortalidade de menores de 5 anos do IBGE contra a dos ODS; razão
materna dos ODS contra óbitos/nascidos (fator de correção entre 1 e 1,15); taxa de cobertura de
planos nossa contra a da ANS; leitos do TabNet contra a tabela da ANS; médicos do
CNES contra a OMS; gasto do governo e privado somando o gasto corrente; esgoto da
PNAD Contínua contra a distribuição publicada pelo IBGE; totais do TabNet.
"""
import datetime
import html
import json
import re
import urllib.parse
import zipfile
import io
from collections import defaultdict

import lula_12_anos_seguranca as seg
import lula_12_anos_trabalho as trab

AZUL, VERMELHO, VERDE, AZUL_ESCURO, AZUL_CLARO, VINHO, AMARELO = (
    seg.AZUL, seg.VERMELHO, seg.VERDE, seg.AZUL_ESCURO, seg.AZUL_CLARO, seg.VINHO, seg.AMARELO)
BRANCO, CINZA = seg.BRANCO, seg.CINZA
baixar, serie, perto, Planilha, num, tabnet = seg.baixar, seg.serie, seg.perto, seg.Planilha, seg.num, seg.tabnet
sidra, arred, SUB = trab.sidra, trab.arred, trab.SUB

PROJ = "https://ftp.ibge.gov.br/Projecao_da_Populacao/Projecao_da_Populacao_2024/projecoes_2024_tab4_indicadores.xlsx"
ULTIMO_ANO_ESTIMADO = 2023  # revisão 2024 das projeções: trocar a cada nova revisão
GHO = "https://ghoapi.azureedge.net/api/%s?$filter=SpatialDim%%20eq%%20%%27BRA%%27"
WB = "https://api.worldbank.org/v2/country/BRA/indicator/%s?format=json&per_page=200&date=2000:2030"
ANS = "https://dadosabertos.ans.gov.br/FTP/PDA/caderno_de_informacao/"
TABNET_DEF = "http://tabnet.datasus.gov.br/cgi/deftohtm.exe?"
PNI = "http://tabnet.datasus.gov.br/cgi/dhdat.exe?bd_pni/cpnibr.def"
PNI_POST = "http://tabnet.datasus.gov.br/cgi/webtabx.exe?bd_pni/cpnibr.def"


# Adultos com obesidade (IMC de 30 ou mais), % nas capitais e no DF. Ministério da Saúde, Vigitel Brasil
# 2006-2024, tabela 3, p. 44 (https://www.gov.br/saude/pt-br/centrais-de-conteudo/publicacoes/svsa/vigitel/
# vigitel-brasil-2006-2024.pdf). Não houve pesquisa em 2022. Lido em 22/12/2026; trocar a cada nova edição.
VIGITEL_ANOS = list(range(2006, 2022)) + [2023, 2024]
VIGITEL = dict(
    total=[11.8, 13.3, 13.7, 14.3, 15.2, 16.1, 17.4, 17.5, 18.0, 18.9, 19.0, 18.9, 19.9, 20.2, 21.7, 22.5, 24.1, 25.7],
    homens=[11.4, 13.6, 13.4, 13.9, 14.7, 15.6, 16.5, 17.5, 17.7, 18.3, 18.2, 19.2, 18.9, 19.6, 20.5, 21.6, 23.5, 24.4],
    mulheres=[12.1, 13.1, 13.9, 14.7, 15.7, 16.6, 18.2, 17.6, 18.2, 19.5, 19.6, 18.7, 20.7, 20.7, 22.6, 23.2, 24.6, 26.7])
VIGITEL_VARIACAO = dict(total=0.71, homens=0.66, mulheres=0.73)  # pontos por ano, p. 42


def mostra(nome, d, anos_log=(2003, 2010, 2022)):
    ks = [k for a in anos_log for k in (a, "%d-12" % a) if k in d] + [max(d)]
    print("  %-28s " % nome + "  ".join("%s: %s" % (a, ("%.1f" % d[a]) if isinstance(d[a], float) else d[a]) for a in ks))


def ate(d, ultimo):
    return {a: v for a, v in d.items() if a <= ultimo}


# ---------------------------------------------------------------- projeções do IBGE
def projecoes():
    f = Planilha(baixar(PROJ)).folha("4) INDICADORES")
    lin_cod = [n for n, r in f.items() if r.get("A") == "ANO"]
    if len(lin_cod) != 1:
        raise RuntimeError("projeções: linha de códigos não encontrada")
    col = {v: k for k, v in f[lin_cod[0]].items()}
    cods = dict(pop="POP_T", e0="e0_T", e60="e60_T", tmi="TMI_T", q5="5q0_T")
    out = {k: {} for k in cods}
    for n, r in f.items():
        if r.get(col["SIGLA"]) == "BR" and r.get(col["LOCAL"]) == "Brasil" and n > lin_cod[0]:
            a = int(r[col["ANO"]])
            for k, c in cods.items():
                out[k][a] = num(r[col[c]])
    if min(out["e0"]) != 2000:
        raise RuntimeError("projeções: série não começa em 2000")
    return out


# ---------------------------------------------------------------- OMS, Banco Mundial
def gho(cod):
    d = json.loads(baixar(GHO % cod))["value"]
    out = {r["TimeDim"]: r["NumericValue"] for r in d
           if r["SpatialDim"] == "BRA" and r.get("Dim1") in (None, "BTSX", "SEX_BTSX") and r["NumericValue"] is not None}
    if not out:
        raise RuntimeError("GHO %s: vazio" % cod)
    return {a: v for a, v in out.items() if a >= 2000}


def prais_winsten(anos, y):
    """Inclinação da reta no tempo com erros autocorrelacionados, o método do Vigitel."""
    def reta(X, z):
        a, b, c = (sum(p[i] * p[j] for p in X) for i, j in ((0, 0), (0, 1), (1, 1)))
        u, v = (sum(p[i] * k for p, k in zip(X, z)) for i in (0, 1))
        det = a * c - b * b
        return (c * u - b * v) / det, (a * v - b * u) / det
    t = [a - anos[0] for a in anos]
    b0, b1 = reta([(1, x) for x in t], y)
    for _ in range(200):
        e = [z - b0 - b1 * x for x, z in zip(t, y)]
        r = sum(p * q for p, q in zip(e, e[1:])) / sum(x * x for x in e)
        w = (1 - r * r) ** 0.5
        X = [(w, w * t[0])] + [(1 - r, q - r * p) for p, q in zip(t, t[1:])]
        antes, (b0, b1) = b1, reta(X, [w * y[0]] + [q - r * p for p, q in zip(y, y[1:])])
        if abs(b1 - antes) < 1e-9:
            return b1
    raise RuntimeError("Prais-Winsten não convergiu")


def vigitel():
    """Constante conferida com a variação anual que o ministério publica (Prais-Winsten sobre os dados sem
    arredondar; com os arredondados, a diferença fica em até 0,01)."""
    out = {k: dict(zip(VIGITEL_ANOS, v)) for k, v in VIGITEL.items()}
    for k, d in out.items():
        if len(VIGITEL[k]) != len(VIGITEL_ANOS):
            raise RuntimeError("Vigitel %s: %d valores para %d anos" % (k, len(VIGITEL[k]), len(VIGITEL_ANOS)))
        b = prais_winsten(VIGITEL_ANOS, VIGITEL[k])
        if abs(b - VIGITEL_VARIACAO[k]) > 0.012:
            raise RuntimeError("Vigitel %s: variação de %.3f contra %.2f publicada" % (k, b, VIGITEL_VARIACAO[k]))
    for a in VIGITEL_ANOS:
        t, h, m = (out[k][a] for k in ("total", "homens", "mulheres"))
        if not min(h, m) <= t <= max(h, m):
            raise RuntimeError("Vigitel %d: total fora do intervalo entre homens e mulheres" % a)
    return out


def wb(cod):
    d = json.loads(baixar(WB % cod))
    if len(d) < 2 or not d[1]:
        raise RuntimeError("Banco Mundial %s: vazio" % cod)
    if d[1][0]["countryiso3code"] != "BRA":
        raise RuntimeError("Banco Mundial %s: país errado" % cod)
    return {int(r["date"]): r["value"] for r in d[1] if r["value"] is not None}


# ---------------------------------------------------------------- SI-PNI (TabNet novo)
def pni(vacinas):
    form = baixar(PNI).decode("latin-1")

    def opcoes(nome):
        m = re.search(r'<SELECT[^>]*NAME="%s"[^>]*>(.*?)</SELECT>' % re.escape(nome), form, re.S | re.I)
        if not m:
            raise RuntimeError("SI-PNI: seletor %s não encontrado" % nome)
        return [(html.unescape(v), html.unescape(t).strip()) for v, t in
                re.findall(r'<option value="([^"]*)"[^>]*>([^<]*)', m.group(1), re.I)]
    lin = [v for v, t in opcoes("Linha") if t == "Ano"]
    inc = {t: v for v, t in opcoes("Incremento")}
    falta = [x for x in vacinas if x not in inc]
    if len(lin) != 1 or falta:
        raise RuntimeError("SI-PNI: linha Ano ou vacinas %s não encontradas" % falta)
    campos = [("Linha", lin[0]), ("Coluna", "--Não-Ativa--")] + [("Incremento", inc[x]) for x in vacinas]
    campos += [("PAno", v) for v, _ in opcoes("PAno")]
    for s in re.findall(r'<SELECT[^>]*NAME="(S[^"]*)"', form, re.I):
        campos.append((html.unescape(s), "TODAS_AS_CATEGORIAS__"))
    campos += [("formato", "prn"), ("mostre", "Mostra")]
    pag = baixar(PNI_POST, urllib.parse.urlencode(campos, encoding="latin-1").encode()).decode("latin-1")
    nomes = [html.unescape(x) for x in re.findall(r"data\.addColumn\('number','([^']*)'\)", pag)]
    if sorted(nomes) != sorted(vacinas):  # a ordem das colunas é a do formulário
        raise RuntimeError("SI-PNI: colunas %s" % nomes)
    out = {x: {} for x in vacinas}
    for ano, resto in re.findall(r'\["(\d{4})"\s*,(.*?)\]', pag):
        vals = [float(x) for x in re.findall(r"\{v: ([0-9.eE+-]+) ,f:", resto)]
        if len(vals) != len(nomes):
            raise RuntimeError("SI-PNI: %s com %d valores" % (ano, len(vals)))
        for x, v in zip(nomes, vals):
            if v > 0 and int(ano) >= 2000:
                out[x][int(ano)] = v
    nota = re.search(r"vacinações a partir de 1994 até (\d{4})", pag)
    if not nota or max(out[vacinas[0]]) != int(nota.group(1)):
        raise RuntimeError("SI-PNI: último ano não confere com a nota")
    return out


# ---------------------------------------------------------------- Sinan: dengue
def arquivos_tabnet(defn, padrao):
    pag = baixar(TABNET_DEF + defn).decode("latin-1")
    arq = sorted(set(re.findall(r'VALUE="(%s)"' % padrao, pag, re.I)))
    if not arq:
        raise RuntimeError("TabNet %s: sem arquivos %s" % (defn, padrao))
    return arq


def dengue():
    casos, obitos = defaultdict(int), defaultdict(int)
    for defn, ini in (("sinannet/cnv/denguebr.def", 2007), ("sinannet/cnv/denguebbr.def", 2014)):
        arq = arquivos_tabnet(defn, r"dengbr\d\d\.dbf")
        cab, corpo, _ = tabnet(defn, "Ano_1º_Sintoma(s)", "Evolução", arq, None, "Casos_Prováveis")
        seg.confere_total_coluna(defn, cab, corpo)
        k_ob = cab.index("Óbito pelo agravo notificado") - 1
        for rot, v in corpo:
            if rot.isdigit() and int(rot) >= 2007:  # casos de início anterior ficam com o Sinan antigo
                casos[int(rot)] += v[-1]
                obitos[int(rot)] += v[k_ob]
    defn = "sinanwin/cnv/denguebr.def"
    arq = arquivos_tabnet(defn, r"dengbr0[1-6]\.dbf")
    _, corpo, _ = tabnet(defn, "Ano_1º_Sintoma(s)", "--Não-Ativa--", arq, None, "Notificações")
    not_ant = {int(r): v[0] for r, v in corpo if r.isdigit()}
    _, corpo, _ = tabnet(defn, "Ano_1º_Sintoma(s)", "--Não-Ativa--", arq, {"SEvolução_caso": "3"}, "Notificações")
    ob_ant = {int(r): v[0] for r, v in corpo if r.isdigit()}
    if sorted(not_ant) != list(range(2001, 2007)) or sorted(casos)[0] != 2007:
        raise RuntimeError("dengue: anos %s e %s" % (sorted(not_ant), sorted(casos)))
    return dict(casos), dict(obitos), not_ant, ob_ant


# ---------------------------------------------------------------- CNES: leitos e médicos
def cnes_dezembros(defn, prefixo, linha, incrementos):
    """{"AAAA-MM": {coluna: total}} dos dezembros e do último mês."""
    todos = arquivos_tabnet(defn, prefixo + r"\d{4}\.dbf")
    arq = [a for a in todos if a.lower().endswith("12.dbf") or a == max(todos)]
    out = {}
    for a in arq:
        mes = "20%s-%s" % (a[len(prefixo):len(prefixo) + 2], a[len(prefixo) + 2:len(prefixo) + 4])
        cab, corpo, _ = tabnet(defn, linha, "--Não-Ativa--", [a], {"Incremento": incrementos[1:]}, incrementos[0])
        tot = [v for r, v in corpo if r == "Total"]
        if len(tot) != 1:
            raise RuntimeError("CNES %s %s: sem total" % (defn, a))
        out[mes] = dict(zip(cab[1:], tot[0]))
    return out


def leito_mes(arquivo):
    cab, corpo, _ = tabnet("cnes/cnv/leiintbr.def", "Região", "--Não-Ativa--", [arquivo], None, "Quantidade_existente")
    return [v for r, v in corpo if r == "Total"][0][0]


# ---------------------------------------------------------------- ANS (ODS)
def ods_tabela(conteudo, nome):
    x = zipfile.ZipFile(io.BytesIO(conteudo)).read("content.xml").decode("utf-8")
    m = re.search(r'<table:table table:name="%s"[^>]*>(.*?)</table:table>' % re.escape(nome), x, re.S)
    if not m:
        raise RuntimeError("ANS: aba %s não encontrada" % nome)
    linhas = []
    for r in re.findall(r"<table:table-row[^>]*>(.*?)</table:table-row>", m.group(1), re.S):
        cel = []
        for c in re.finditer(r"<table:table-cell([^>]*?)(?:/>|>(.*?)</table:table-cell>)", r, re.S):
            v = re.search(r'office:value="([^"]*)"', c.group(1))
            t = html.unescape(re.sub(r"<[^>]+>", "", c.group(2) or "")).strip()
            if v or t:
                cel.append(v.group(1) if v else t)
        if cel:
            linhas.append(cel)
    return linhas


def ans():
    anos = sorted(re.findall(r'href="(20\d\d)/"', baixar(ANS).decode("latin-1")))
    pag = baixar(ANS + anos[-1] + "/").decode("latin-1")
    meses = dict(mar=3, jun=6, set=9, dez=12)
    arqs = sorted(re.findall(r'href="(caderno_([a-z]{3})(\d\d)\.ods)"', pag), key=lambda t: (int(t[2]), meses[t[1]]))
    if not arqs:
        raise RuntimeError("ANS: caderno em ODS não encontrado")
    conteudo = baixar(ANS + anos[-1] + "/" + arqs[-1][0])
    t1, g5 = ods_tabela(conteudo, "tab_1"), ods_tabela(conteudo, "graf_5")

    def dezembros(linhas, rotulo, col):
        """Dezembros e o último mês do caderno."""
        cab = [i for i, l in enumerate(linhas) if rotulo in l]
        if len(cab) != 1:
            raise RuntimeError("ANS: cabeçalho %r" % rotulo)
        k = linhas[cab[0]].index(rotulo) + col
        out, ultimo = {}, None
        for l in linhas[cab[0] + 1:]:
            m = re.fullmatch(r"([a-z]{3})/(\d\d)", l[0])
            if m:
                ultimo = ("20%s-%02d" % (m.group(2), meses[m.group(1)]), round(float(l[k]), 1))
                if m.group(1) == "dez":
                    out[ultimo[0]] = ultimo[1]
        out[ultimo[0]] = ultimo[1]
        return out, ultimo
    benef, ult_b = dezembros(t1, "Assistência médica com ou sem odontologia", 0)
    taxa, ult_t = dezembros(g5, "Total", 0)
    return benef, taxa, ult_b, ult_t, arqs[-1][0], conteudo


# ---------------------------------------------------------------- PNAD e PNAD Contínua
def soma_cats(t, v, cls_fixas, cls, cats):
    tot = None
    for c in cats:
        d = sidra(t, v, cls_fixas + "/%s/%s" % (cls, c))
        tot = d if tot is None else {k: tot[k] + d[k] for k in tot if k in d}
    return {int(k): x for k, x in tot.items()}


def saneamento():
    pnad = "/c12058/0/c1/0"
    agua_p = soma_cats(1955, 1000137, pnad, "c61", [1033, 1035])  # rede geral, com e sem canalização interna
    # a PNAD só separa a fossa ligada à rede desde 2009: rede coletora sozinha vai de 2001 a 2015
    esgoto_p = dict(rede=soma_cats(1956, 1000137, pnad, "c7173", [99663]),
                    rede_fossa=soma_cats(1956, 1000137, pnad, "c7173", [99663, 9490]))
    lixo_p = soma_cats(1958, 1000137, pnad, "c67", [1085, 1086])  # coletado direta e indiretamente
    agua_c = soma_cats(6731, 10117, "/c1/6795", "c825", [46285])
    lixo_c = soma_cats(6736, 10117, "/c1/6795", "c67", [4661, 92864])
    mor = soma_cats(6731, 10114, "/c1/6795", "c825", [47937])  # todos os moradores, mil pessoas
    rede_a = soma_cats(6735, 10131, "/c1/6795", "c11558", [46290])  # até 2018
    rede_b = soma_cats(7192, 10131, "/c1/6795", "c11558", [47930, 47931])  # desde 2019
    rede = {**rede_a, **rede_b}
    esgoto_c = {a: rede[a] / mor[a] * 100 for a in rede if a in mor}
    # conferência: a distribuição do IBGE é sobre quem tem banheiro; a nossa, sobre todos (um pouco menor)
    dist = {int(k): x for k, x in sidra(6735, 10133, "/c1/6795/c11558/46290").items()}
    for a, x in dist.items():
        if not (x - 3 <= esgoto_c[a] <= x):
            raise RuntimeError("esgoto PNADC %d: %.1f contra %.1f do IBGE" % (a, esgoto_c[a], x))
    return agua_p, esgoto_p, lixo_p, agua_c, esgoto_c, lixo_c


def alimentar():
    out = {}
    for k, c in (("ia", 109099), ("leve", 109100), ("moderada", 109101), ("grave", 109102)):
        out[k] = {int(p): x for p, x in sidra(6665, 800, "/c12404/%d" % c).items()}
    for a in out["ia"]:
        perto("insegurança alimentar %d: soma dos graus" % a, out["leve"][a] + out["moderada"][a] + out["grave"][a],
              out["ia"][a], 0.01)
    return out


# ---------------------------------------------------------------- seções
def secoes(PRESIDENTES, SOMBRAS):
    pj = projecoes()
    ult_completo = datetime.date.today().year  # projeção mostrada até o ano corrente
    lim = lambda d: {a: v for a, v in d.items() if a <= ult_completo}  # noqa: E731
    est = lambda d: {a: v for a, v in lim(d).items() if a <= ULTIMO_ANO_ESTIMADO}  # noqa: E731
    proj = lambda d: {a: v for a, v in lim(d).items() if a >= ULTIMO_ANO_ESTIMADO}  # noqa: E731

    q5_ods = {int(k): x for k, x in sidra(6695, 9731).items()}
    for a in q5_ods:
        perto("menores de 5 anos %d: IBGE x ODS" % a, pj["q5"][a], q5_ods[a], 0.12)
    rmm = {int(k): x for k, x in sidra(6694, 9730).items()}
    ob_m = sidra(6694, 9435)
    nv = sidra(6694, 9436)
    for k in ob_m:  # a razão publicada aplica fator de correção do sub-registro sobre óbitos/nascidos
        f = rmm[int(k)] / (ob_m[k] / nv[k] * 1e5)
        if not 1.0 <= f <= 1.15:
            raise RuntimeError("razão materna %s: fator de correção implícito %.3f" % (k, f))
    rmm_oms = gho("MDG_0000000026")

    vac = ["Poliomielite", "Tríplice Viral  D1", "BCG", "Tetravalente(DTP/Hib)(TETRA)", "Penta"]
    p = pni(vac)
    penta = {**{a: v for a, v in p["Tetravalente(DTP/Hib)(TETRA)"].items() if 2003 <= a <= 2011},
             **{a: v for a, v in p["Penta"].items() if a >= 2013}}
    w = {k: gho(c) for k, c in (("mcv1", "WHS8_110"), ("dtp3", "WHS4_100"), ("bcg", "WHS4_543"))}
    ult_pni = max(p["Poliomielite"])
    perto("tríplice viral D1 %d: PNI x OMS" % ult_pni, p["Tríplice Viral  D1"][ult_pni], w["mcv1"][ult_pni], 0.15)
    sarampo, coqueluche = gho("WHS3_62"), gho("WHS3_43")

    casos, obitos, not_ant, ob_ant = dengue()

    benef, taxa_ans, ult_b, ult_t, arq_ans, ods_ans = ans()
    pop = lambda k: pj["pop"][int(k[:4])]  # noqa: E731  população de 1º de julho do ano
    taxa_nossa = {a: benef[a] / pop(a) * 100 for a in benef}
    for a in taxa_ans:  # a taxa da ANS só conta vínculos com município informado (falta grande até ~2010)
        if not -0.5 <= taxa_nossa[a] - taxa_ans[a] <= (1.0 if a >= "2015" else 4.0):
            raise RuntimeError("cobertura de planos %s: %.1f nossa x %.1f ANS" % (a, taxa_nossa[a], taxa_ans[a]))

    leitos = cnes_dezembros("cnes/cnv/leiintbr.def", "ltbr", "Região",
                            ["Quantidade_existente", "Quantidade_SUS", "Quantidade_Não_SUS"])
    for a, d in leitos.items():
        if d["Quantidade SUS"] + d["Quantidade Não SUS"] != d["Quantidade existente"]:
            raise RuntimeError("leitos %s: SUS + não SUS diferente do total" % a)
    t13 = ods_tabela(ods_ans, "tab_13")
    mes_ans = re.search(r"CNES/MS - (\d\d)/(\d{4})", " ".join(sum(t13, [])))
    br = [l for l in t13 if l[0] == "Brasil"]
    if not mes_ans or len(br) != 1:
        raise RuntimeError("ANS tab_13: mês ou linha Brasil não encontrados")
    arq_mes = "ltbr%s%s.dbf" % (mes_ans.group(2)[2:], mes_ans.group(1))
    perto("leitos %s: TabNet x ANS" % arq_mes, leito_mes(arq_mes), float(br[0][1]), 0.01)
    sus_mil = {a: d["Quantidade SUS"] / pop(a) * 1000 for a, d in leitos.items()}
    nsus_mil = {a: d["Quantidade Não SUS"] / pop(a) * 1000 for a, d in leitos.items()}

    med = cnes_dezembros("cnes/cnv/prid02br.def", "pfbr", "Médicos", ["Quantidade"])
    med_mil = {a: d["Quantidade"] / pop(a) * 1000 for a, d in med.items()}
    med_oms = {"%d-12" % a: v / 10 for a, v in gho("HWF_0001").items()}
    for a in sorted(set(med_mil) & set(med_oms)):
        print("  médicos %s: CNES %.2f x OMS %.2f" % (a, med_mil[a], med_oms[a]))
    a = max(set(med_mil) & set(med_oms))
    perto("médicos por mil %s: CNES x OMS" % a, med_mil[a], med_oms[a], 0.15)

    che, gov, oop, pvt = (wb(c) for c in ("SH.XPD.CHEX.GD.ZS", "SH.XPD.GHED.GD.ZS", "SH.XPD.OOPC.CH.ZS",
                                          "SH.XPD.PVTD.CH.ZS"))
    gov_ch = wb("SH.XPD.GHED.CH.ZS")
    ext = wb("SH.XPD.EHEX.CH.ZS")
    for a in che:
        s = gov_ch[a] + pvt[a] + ext.get(a, 0)
        if abs(s - 100) > 1:
            raise RuntimeError("gasto em saúde %d: governo + privado + externo = %.1f%%" % (a, s))
    familias = {a: oop[a] * che[a] / 100 for a in che}
    planos = {a: (pvt[a] - oop[a]) * che[a] / 100 for a in che}

    agua_p, esgoto_p, lixo_p, agua_c, esgoto_c, lixo_c = saneamento()
    ia = alimentar()

    base = dict(buracoMax=12, presidentes=PRESIDENTES, sombras=SOMBRAS)
    F_PROJ = "IBGE (Projeções da População, revisão 2024)"
    nota_proj = "; %d em diante: projeção" % (ULTIMO_ANO_ESTIMADO + 1)
    g1, g2, g3 = [], [], []
    g1.append(dict(base, id="lula12-sau-vida", unidade="anos1",
                   titulo="Esperança de vida ao nascer e aos 60 anos, 2000 a %d" % ult_completo,
                   subtitulo="Anos" + nota_proj + SUB, fonte=F_PROJ,
                   series=[serie("Ao nascer", BRANCO, arred(est(pj["e0"])), rotulo=True),
                           serie("Ao nascer, projeção", BRANCO, arred(proj(pj["e0"])), traco="pontilhado"),
                           serie("Aos 60 anos (anos a mais)", AZUL, arred(est(pj["e60"])), rotulo=True),
                           serie("Aos 60 anos, projeção", AZUL, arred(proj(pj["e60"])), traco="pontilhado")]))
    g1.append(dict(base, id="lula12-sau-infantil", unidade="n2", eixo=dict(min=0),
                   titulo="Mortalidade infantil e de menores de 5 anos, 2000 a %d" % ult_completo,
                   subtitulo="Óbitos por mil nascidos vivos" + nota_proj + SUB,
                   fonte=F_PROJ + " e IBGE (ODS 3.2.1, com dados do SIM e do Sinasc)",
                   series=[serie("Infantil (IBGE)", BRANCO, arred(est(pj["tmi"])), rotulo=True),
                           serie("Infantil, projeção", BRANCO, arred(proj(pj["tmi"])), traco="pontilhado"),
                           serie("Menores de 5 anos (IBGE)", AZUL, arred(est(pj["q5"])), rotulo=True),
                           serie("Menores de 5 anos, projeção", AZUL, arred(proj(pj["q5"])), traco="pontilhado"),
                           serie("Menores de 5 anos (ODS, SIM e Sinasc)", VERMELHO, q5_ods, rotulo=True)]))
    g1.append(dict(base, id="lula12-sau-materna", unidade="n", eixo=dict(min=0),
                   titulo="Razão de mortalidade materna, 2000 a %d" % max(max(rmm), max(rmm_oms)),
                   subtitulo="Óbitos maternos por 100 mil nascidos vivos; 2020 a 2022 com covid" + SUB,
                   fonte="IBGE (ODS 3.1.1, com dados do SIM e do Sinasc) e OMS (estimativas do MMEIG)",
                   series=[serie("OMS (estimativa)", AZUL, arred(rmm_oms), rotulo=True),
                           serie("ODS (Ministério da Saúde)", BRANCO, rmm, rotulo=True)]))
    vig, obes = vigitel(), {a: v for a, v in gho("NCD_BMI_30A").items() if a <= ult_completo}
    a = max(set(vig["total"]) & set(obes))
    if not 0 < obes[a] - vig["total"][a] < 8:  # peso informado por telefone fica abaixo do medido
        raise RuntimeError("obesidade %d: Vigitel %.1f x OMS %.1f" % (a, vig["total"][a], obes[a]))
    g1.append(dict(base, id="lula12-sau-obesidade", unidade="pct1", eixo=dict(min=0), buracoMax=24,
                   titulo="Adultos com obesidade, %d a %d" % (min(obes), max(max(obes), VIGITEL_ANOS[-1])),
                   subtitulo="% dos adultos; Vigitel: só capitais, sem 2022; OMS: estimativa para o país" + SUB,
                   fonte="Ministério da Saúde (Vigitel) e OMS (Global Health Observatory)",
                   series=[serie("Vigitel, total", BRANCO, vig["total"], rotulo=True),
                           serie("Vigitel, homens", AZUL, vig["homens"]),
                           serie("Vigitel, mulheres", VERMELHO, vig["mulheres"]),
                           serie("OMS", VERDE, arred(obes), rotulo=True, traco="pontilhado")]))
    s_vac = [serie("Poliomielite", BRANCO, arred(p["Poliomielite"]), rotulo=True),
             serie("Tríplice viral, 1ª dose", AZUL, arred(p["Tríplice Viral  D1"]), rotulo=True),
             serie("Tetravalente (até 2011) e pentavalente (desde 2013)", VERMELHO, arred(penta), rotulo=True),
             serie("BCG", VERDE, arred(p["BCG"]), rotulo=True)]
    s_wue = [serie("Sarampo, 1ª dose", AZUL, w["mcv1"], rotulo=True),
             serie("DTP, 3ª dose", VERMELHO, w["dtp3"], rotulo=True),
             serie("BCG", VERDE, w["bcg"], rotulo=True)]
    f_pni, f_wue = "Ministério da Saúde (SI-PNI)", "OMS e Unicef (WUENIC)"
    tit_pni = "Cobertura vacinal de crianças, 2000 a %d" % ult_pni
    tit_wue = "Cobertura vacinal de crianças, 2000 a %d" % max(w["mcv1"])
    sub_pni = "% do público-alvo; pode passar de 100%; o TabNet do SI-PNI vai só até " + str(ult_pni) + SUB
    sub_wue = "% do público-alvo; estimativa da OMS e do Unicef, limitada a 99%" + SUB
    g1.append(dict(base, id="lula12-sau-vacinas", unidade="pct1", buracoMax=24, varianteNoSubtitulo=False,
                   titulo=tit_pni, subtitulo=sub_pni, fonte=f_pni, series=s_vac,
                   variantes=[dict(rot="Ministério da Saúde, até %d" % ult_pni, series=s_vac, fonte=f_pni,
                                   titulo=tit_pni, subtitulo=sub_pni),
                              dict(rot="OMS e Unicef, até %d" % max(w["mcv1"]), series=s_wue, fonte=f_wue,
                                   titulo=tit_wue, subtitulo=sub_wue)]))
    g1.append(dict(base, id="lula12-sau-sarampo", unidade="n", eixo=dict(min=0),
                   titulo="Casos de sarampo e de coqueluche, 2000 a %d" % max(sarampo),
                   subtitulo="Casos notificados à OMS no ano; sarampo sem dado em 2017" + SUB,
                   fonte="OMS (casos notificados, Global Health Observatory)",
                   series=[serie("Coqueluche", AZUL, {a: int(v) for a, v in coqueluche.items()}, rotulo=True),
                           serie("Sarampo", BRANCO, {a: int(v) for a, v in sarampo.items()}, rotulo=True)]))
    s_dc = [serie("Notificações (Sinan antigo)", AZUL, not_ant),
            serie("Casos prováveis (Sinan Net)", BRANCO, casos, rotulo=True)]
    s_do = [serie("Óbitos (Sinan antigo)", AZUL, ob_ant),
            serie("Óbitos pelo agravo (Sinan Net)", BRANCO, obitos, rotulo=True)]
    f_den = "Ministério da Saúde (Sinan, via TabNet)"
    g1.append(dict(base, id="lula12-sau-dengue", unidade="n", eixo=dict(min=0),
                   titulo="Casos e óbitos de dengue, 2001 a %d" % max(casos),
                   subtitulo="Por ano de início dos sintomas; quebra em 2007; %d parcial e preliminar" % max(casos) + SUB,
                   fonte=f_den, series=s_dc,
                   variantes=[dict(rot="Casos", series=s_dc, fonte=f_den), dict(rot="Óbitos", series=s_do, fonte=f_den)]))

    s_ben = [serie("Beneficiários", BRANCO, {a: round(v / 1e6, 2) for a, v in benef.items()}, rotulo=True)]
    s_tax = [serie("% da população", BRANCO, taxa_ans, rotulo=True)]
    f_ans = "ANS (Caderno de Informação da Saúde Suplementar)"
    rm = seg.rot_mes
    dez = lambda d: "dezembro; último, %s" % rm(max(d)) if not max(d).endswith("-12") else "dezembro"  # noqa: E731
    sub_ben = "Milhões de vínculos em " + dez(benef) + "; uma pessoa pode ter mais de um" + SUB
    sub_tax = "% da população em " + dez(taxa_ans) + "; cálculo da ANS" + SUB
    tit_ben = "Beneficiários de planos de assistência médica, %s a %s" % (min(benef)[:4], rm(max(benef)))
    tit_tax = "Beneficiários de planos de assistência médica, %s a %s" % (min(taxa_ans)[:4], rm(max(taxa_ans)))
    g2.append(dict(base, id="lula12-sau-planos", unidade="n2", eixo=dict(min=0), varianteNoSubtitulo=False,
                   titulo=tit_ben, subtitulo=sub_ben, fonte=f_ans, series=s_ben,
                   variantes=[dict(rot="Milhões", series=s_ben, fonte=f_ans, titulo=tit_ben, subtitulo=sub_ben),
                              dict(rot="% da população", series=s_tax, fonte=f_ans, titulo=tit_tax, subtitulo=sub_tax,
                                   unidade="pct1")]))
    g2.append(dict(base, id="lula12-sau-medicos", unidade="n2", eixo=dict(min=0), buracoMax=48,
                   titulo="Médicos por mil habitantes, %s a %s" % (min(min(med_mil), min(med_oms))[:4], rm(max(med_mil))),
                   subtitulo="CNES: cadastrados em " + dez(med_mil) + "; OMS: anos com dado" + SUB,
                   fonte="Ministério da Saúde (CNES, via TabNet), OMS (NHWA), IBGE e FtM",
                   series=[serie("OMS", AZUL, arred(med_oms, 2), rotulo=True),
                           serie("CNES", BRANCO, arred(med_mil, 2), rotulo=True)]))
    g2.append(dict(base, id="lula12-sau-leitos", unidade="n2", eixo=dict(min=0),
                   titulo="Leitos de internação por mil habitantes, SUS e não SUS, %s a %s" % (min(leitos)[:4], rm(max(leitos))),
                   subtitulo="Em " + dez(leitos) + "; sem leitos complementares" + SUB,
                   fonte="Ministério da Saúde (CNES, via TabNet), IBGE e FtM",
                   series=[serie("SUS", BRANCO, arred(sus_mil, 2), rotulo=True),
                           serie("Não SUS", AZUL, arred(nsus_mil, 2), rotulo=True)]))
    g2.append(dict(base, id="lula12-sau-gasto", unidade="pct1", eixo=dict(min=0),
                   titulo="Gasto corrente em saúde por fonte, 2000 a %d" % max(che),
                   subtitulo="% do PIB" + SUB,
                   fonte="OMS (Global Health Expenditure Database, via Banco Mundial) e FtM",
                   series=[serie("Total", BRANCO, arred(che), rotulo=True),
                           serie("Governo", AZUL, arred(gov), rotulo=True),
                           serie("Famílias, pagamento direto", VERMELHO, arred(familias), rotulo=True),
                           serie("Planos e outros privados", VERDE, arred(planos), rotulo=True)]))

    def par(nome, pn, pc):
        return [serie(nome + " (PNAD)", AZUL, arred(pn)), serie(nome + " (PNAD Contínua)", BRANCO, arred(pc), rotulo=True)]
    s_ag, s_lx = par("Água", agua_p, agua_c), par("Lixo", lixo_p, lixo_c)
    s_es = [serie("Rede coletora (PNAD)", AZUL, arred(esgoto_p["rede"])),
            serie("Rede ou fossa ligada à rede (PNAD)", AZUL_CLARO, arred(esgoto_p["rede_fossa"])),
            serie("Rede ou fossa ligada à rede (PNAD Contínua)", BRANCO, arred(esgoto_c), rotulo=True)]
    f_san = "IBGE (PNAD e PNAD Contínua) e FtM"
    g3.append(dict(base, id="lula12-sau-saneamento", unidade="pct1", buracoMax=36,
                   titulo="Moradores com água da rede geral, esgoto em rede e lixo coletado, 2001 a %d" % max(agua_c),
                   subtitulo="% dos moradores; PNAD até 2015 e PNAD Contínua desde 2016; sem 2010, 2020 e 2021" + SUB,
                   fonte=f_san, series=s_ag,
                   variantes=[dict(rot="Água", series=s_ag, fonte=f_san), dict(rot="Esgoto", series=s_es, fonte=f_san),
                              dict(rot="Lixo", series=s_lx, fonte=f_san)]))
    g3.append(dict(base, id="lula12-sau-fome", unidade="pct1", eixo=dict(min=0), buracoMax=72,
                   titulo="Domicílios com insegurança alimentar, edições de 2004 a %d" % max(ia["ia"]),
                   subtitulo="% dos domicílios; 2018 é a POF 2017-2018; demais, PNAD e PNAD Contínua" + SUB,
                   fonte="IBGE (PNAD, POF e PNAD Contínua)",
                   series=[serie("Total", BRANCO, ia["ia"], rotulo=True),
                           serie("Leve", AZUL, ia["leve"], rotulo=True),
                           serie("Moderada", VERDE, ia["moderada"], rotulo=True),
                           serie("Grave", VERMELHO, ia["grave"], rotulo=True)]))

    print("Saúde:")
    for k, d in (("e0", lim(pj["e0"])), ("e60", lim(pj["e60"])), ("TMI IBGE", lim(pj["tmi"])), ("5q0 IBGE", lim(pj["q5"])),
                 ("5q0 ODS", q5_ods), ("RMM ODS", rmm), ("RMM OMS", rmm_oms), ("pólio PNI", p["Poliomielite"]),
                 ("tríplice D1 PNI", p["Tríplice Viral  D1"]), ("tetra/penta PNI", penta), ("BCG PNI", p["BCG"]),
                 ("MCV1 OMS", w["mcv1"]), ("DTP3 OMS", w["dtp3"]), ("BCG OMS", w["bcg"]), ("sarampo", sarampo),
                 ("coqueluche", coqueluche), ("dengue casos", casos), ("dengue óbitos", obitos),
                 ("dengue notif. antigo", not_ant), ("dengue óbitos antigo", ob_ant), ("planos benef.", benef),
                 ("planos % ANS", taxa_ans), ("planos % nossa", taxa_nossa), ("médicos CNES /mil", med_mil),
                 ("médicos OMS /mil", med_oms), ("leitos SUS /mil", sus_mil), ("leitos não SUS /mil", nsus_mil),
                 ("leitos total", {a: d["Quantidade existente"] for a, d in leitos.items()}),
                 ("obesidade Vigitel", vig["total"]), ("obesidade OMS", obes),
                 ("gasto total %PIB", che), ("gasto governo", gov), ("gasto famílias", familias), ("gasto planos", planos),
                 ("água PNAD", agua_p), ("água PNADC", agua_c), ("esgoto rede PNAD", esgoto_p["rede"]), ("esgoto rede+fossa PNAD", esgoto_p["rede_fossa"]), ("esgoto PNADC", esgoto_c),
                 ("lixo PNAD", lixo_p), ("lixo PNADC", lixo_c), ("IA total", ia["ia"]), ("IA grave", ia["grave"])):
        mostra(k, d)
    print("  ANS último ponto: %s %s; taxa %s %s (%s)" % (ult_b + ult_t + (arq_ans,)))
    return [dict(titulo="Saúde: longevidade, mortalidade, vacinas e doenças", texto="", graficos=g1),
            dict(titulo="Saúde: planos, médicos, leitos e gasto", texto="", graficos=g2),
            dict(titulo="Saneamento e segurança alimentar", texto="", graficos=g3)]
