#!/usr/bin/env python3
"""12 anos de Lula, parte 3: segurança pública (chamado por lula_12_anos.py).

Pedido de 21/12/2026 (roteiro do Fernando Ulrich): só gráficos, com a faixa dos
presidentes e sombra nos governos Lula. Tudo baixado das fontes oficiais a cada
rodada; nenhum número digitado.

Séries longas (Ministério da Saúde, SIM, via TabNet do DataSUS):
- Homicídio é a soma de agressões (CID-10 X85-Y09) e intervenções legais
  (Y35-Y36), a mesma definição do Atlas da Violência (Ipea e FBSP). MVCI
  (mortes violentas por causa indeterminada) é Y10-Y34. Conferência: o SIM tem
  de reproduzir os homicídios do Atlas 2026 (45.747 em 2023 e 42.590 em 2024,
  taxa de 20,1 em 2024).
- Só os anos que o próprio TabNet chama de dados finais (o ano corrente é
  prévia e fica fora).
- População: estimativas por idade e sexo de 2000 a 2026 (RIPSA/SVSA/MS, com
  dados do IBGE), a mesma série para todos os anos.
- Comparação internacional: UNODC (indicador 16.1.1 dos ODS), da API da ONU
  (países e agregados) conferida contra o portal de dados do UNODC.

Registros policiais (só existem a partir de 2009 a 2018, conforme o crime):
- FBSP, Anuário Brasileiro de Segurança Pública 2026 (planilha oficial):
  MVI, mortes por intervenção policial, celulares, estelionato, estupro,
  homicídios de mulheres e feminicídios, adolescentes em meio fechado (Sinase).
- Sinesp/MJSP (bases VDE mensais de 2015 em diante): latrocínio, roubo e furto
  de veículos e estupro por tipo, que o Anuário só traz para 2024 e 2025, e a
  continuação de 2026 das séries que o Anuário fecha em 2025 (MVI, mortes por
  intervenção policial, estupro e feminicídio), em linha própria, pontilhada.
  Sempre a soma de 12 meses; os números anuais do Anuário entram em dezembro.
  Conferidos contra o Anuário nos anos em comum. O mês final é cortado quando um
  estado com 10 ou mais casos por mês aparece zerado (dado que ainda não chegou).
"""
import codecs
import concurrent.futures
import csv
import datetime
import html
import io
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

AZUL, VERMELHO, VERDE, AZUL_ESCURO, AZUL_CLARO, VINHO, AMARELO = (
    "#4F81BD", "#C0504D", "#9BBB59", "#1F497D", "#8EB4E3", "#632523", "#FFFF00")
BRANCO, CINZA = "#FFFFFF", "#8A8A86"

TABNET = "http://tabnet.datasus.gov.br/cgi/tabcgi.exe?"
DEF_SIM = "sim/cnv/ext10uf.def"
DEF_POP = "ibge/cnv/popsvs2024br.def"
SDG = ("https://unstats.un.org/sdgapi/v1/sdg/Series/Data?seriesCode=VC_IHR_PSRC&areaCode=1&areaCode=419"
       "&areaCode=76&areaCode=152&areaCode=32&areaCode=484&areaCode=170&areaCode=156&pageSize=5000")
UNODC = ("https://data.unodc.org/datareport/hom-victim?submitted=1&indicator%5B0%5D=Victims%20of%20intentional"
         "%20homicide&dimension%5B0%5D=Total&age%5B0%5D=Total&unitofmeasurement%5B0%5D=Rate%20per%20100%2C000"
         "%20population&year_start=1990&year_end=2025&download=csv")
FBSP = "https://forumseguranca.org.br/wp-content/uploads/2026/07/anuario-2026.xlsx"
VDE = ("https://www.gov.br/mj/pt-br/assuntos/sua-seguranca/seguranca-publica/estatistica/download/"
       "dnsp-base-de-dados/bancovde-%d.xlsx/@@download/file")
ANOS_VDE = range(2015, datetime.date.today().year + 1)

F_SIM = "Ministério da Saúde (SIM) e FtM"
F_UNODC = "UNODC (Estatísticas de homicídio, indicador 16.1.1 dos ODS)"
F_FBSP = "FBSP (Anuário Brasileiro de Segurança Pública 2026)"
F_POP = "IBGE e FtM"

# UNODC: (código M49 na API da ONU, nome no portal do UNODC, nome no gráfico, cor, traço)
PARES_UNODC = [
    ("76", "Brazil", "Brasil", BRANCO, None),
    ("152", "Chile", "Chile", AZUL, None),
    ("32", "Argentina", "Argentina", VERMELHO, None),
    ("484", "Mexico", "México", VERDE, None),
    ("170", "Colombia", "Colômbia", AZUL_ESCURO, None),
    ("156", "China", "China", AZUL_CLARO, None),
    ("419", None, "América Latina e Caribe", CINZA, "pontilhado"),
    ("1", None, "Mundo", AMARELO, "pontilhado"),
]

# Atlas da Violência 2026 (Ipea e FBSP), texto de divulgação de 26/05/2026
ATLAS_HOMICIDIOS = {2023: 45747, 2024: 42590}
ATLAS_TAXA_2024 = 20.1


# ---------------------------------------------------------------- baixar
def baixar(url, dados=None, tentativas=3, prazo=180):
    cab = {"User-Agent": "Mozilla/5.0"}
    if dados is not None:
        cab["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=dados, headers=cab)
    erro = None
    for _ in range(tentativas):
        try:
            with urllib.request.urlopen(req, timeout=prazo) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            erro = e
    raise RuntimeError("falha ao baixar %s: %s" % (url.split("?")[0], erro))


# ---------------------------------------------------------------- TabNet
def tabnet(defn, linha, coluna, arquivos, filtros=None, incremento="Óbitos_p/Residênc"):
    """Tabela do TabNet: (cabeçalho, [(rótulo, [valores])], notas)."""
    campos = [("Linha", linha), ("Coluna", coluna), ("Incremento", incremento)]
    campos += [("Arquivos", a) for a in arquivos]
    for k, v in (filtros or {}).items():
        for x in (v if isinstance(v, list) else [v]):
            campos.append((k, x))
    campos += [("formato", "prn"), ("mostre", "Mostra")]
    pagina = baixar(TABNET + defn, urllib.parse.urlencode(campos, encoding="latin-1").encode()).decode("latin-1")
    m = re.search(r"<PRE>(.*?)</PRE>", pagina, re.S | re.I)
    if not m:
        raise RuntimeError("TabNet %s (%s x %s): resposta sem tabela" % (defn, linha, coluna))
    # rótulos trazem entidades HTML com ";" dentro: desfazer antes de separar
    linhas = [l for l in csv.reader(io.StringIO(html.unescape(m.group(1)).strip()), delimiter=";") if l and l != ["&"]]
    cab, corpo = linhas[0], []
    for l in linhas[1:]:
        if len(l) != len(cab):
            raise RuntimeError("TabNet %s: linha com %d colunas para %d: %r" % (defn, len(l), len(cab), l[:3]))
        corpo.append((l[0], [0 if x.strip() == "-" else int(x) for x in l[1:]]))
    notas = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", pagina)))
    return cab, corpo, notas


def confere_total_coluna(nome, cab, corpo):
    """A última coluna "Total" tem de ser a soma dos anos."""
    if cab[-1] != "Total":
        return
    for rot, v in corpo:
        if sum(v[:-1]) != v[-1]:
            raise RuntimeError("TabNet %s: %s soma %d nos anos e %d no total" % (nome, rot, sum(v[:-1]), v[-1]))


def anos_finais():
    """Último ano com dados finais no SIM, lido da nota do próprio TabNet."""
    _, _, notas = tabnet(DEF_SIM, "Ano_do_Óbito", "--Não-Ativa--", ["extuf20.dbf"])
    m = re.search(r"Dados finais disponíveis até (\d{4})", notas)
    if not m:
        raise RuntimeError("TabNet SIM: nota de dados finais não encontrada")
    return list(range(2000, int(m.group(1)) + 1))


def sim(anos):
    ext = ["extuf%02d.dbf" % (a % 100) for a in anos]
    pop = ["pop%02d.dbf" % (a % 100) for a in anos]
    esperado = [str(a) for a in anos]
    hom = {"SGrande_Grupo_CID10": ["4", "6"]}  # agressões e intervenções legais
    consultas = dict(
        grupo=(DEF_SIM, "Grupo_CID10", "Ano_do_Óbito", ext, {}),
        idade=(DEF_SIM, "Faixa_Etária", "Ano_do_Óbito", ext, hom),
        sexo=(DEF_SIM, "Sexo", "Ano_do_Óbito", ext, hom),
        local_fem=(DEF_SIM, "Local_ocorrência", "Ano_do_Óbito", ext, dict(hom, SSexo="2")),
        pop=(DEF_POP, "Ano", "Sexo", pop, {}),
        pop_idade=(DEF_POP, "Faixa_Etária_1", "Ano", pop, {}),
    )
    t = {}

    def consulta(c):
        d, lin, col, arq, filt = c
        return tabnet(d, lin, col, arq, filt, "População_residente" if d == DEF_POP else "Óbitos_p/Residênc")
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        respostas = dict(zip(consultas, ex.map(consulta, consultas.values())))
    for k, (d, lin, col, arq, filt) in consultas.items():
        cab, corpo, _ = respostas[k]
        confere_total_coluna(k, cab, corpo)
        if col in ("Ano_do_Óbito", "Ano"):
            if [c for c in cab[1:] if c != "Total"] != esperado:
                raise RuntimeError("TabNet %s: anos %s" % (k, cab[1:]))
            t[k] = {rot: dict(zip(anos, v)) for rot, v in corpo}
        else:  # população: uma linha por ano, colunas por sexo
            linhas_ano = {int(rot): dict(zip(cab[1:], v)) for rot, v in corpo if rot != "Total"}
            if sorted(linhas_ano) != list(anos):
                raise RuntimeError("TabNet %s: anos %s" % (k, sorted(linhas_ano)))
            t[k] = linhas_ano
    return t


def populacao(anos):
    """(total, mulheres) por ano; para os anos que o SIM ainda não tem fechados."""
    cab, corpo, _ = tabnet(DEF_POP, "Ano", "Sexo", ["pop%02d.dbf" % (a % 100) for a in anos], {}, "População_residente")
    d = {int(rot): dict(zip(cab[1:], v)) for rot, v in corpo if rot != "Total"}
    if sorted(d) != sorted(anos) or any(x["Masculino"] + x["Feminino"] != x["Total"] for x in d.values()):
        raise RuntimeError("TabNet população: anos %s" % sorted(d))
    return {a: x["Total"] for a, x in d.items()}, {a: x["Feminino"] for a, x in d.items()}


def rotulo(tab, prefixo, exato=False):
    """Linha cujo rótulo (sem os pontos de nível) começa com o prefixo; exatamente uma."""
    achou = [r for r in tab if (r.lstrip(". ") == prefixo if exato else r.lstrip(". ").startswith(prefixo))]
    if len(achou) != 1:
        raise RuntimeError("TabNet: rótulo %r achou %s" % (prefixo, achou))
    return tab[achou[0]]


def soma(*dicts):
    return {a: sum(d[a] for d in dicts) for a in dicts[0]}


def taxa(num, pop, por=1e5, casas=2):
    return {a: round(num[a] / pop[a] * por, casas) for a in num if a in pop}


def serie(nome, cor, d, **extra):
    """Chaves: ano (vira janeiro) ou mês "AAAA-MM"."""
    s = dict(nome=nome, cor=cor, dados=[[a if isinstance(a, str) else "%d-01" % a, v] for a, v in sorted(d.items())])
    s.update(extra)
    return s


def confere_hierarquia(grupo_bruto):
    """No Grupo_CID10, os filhos (mais pontos) somam o pai e os de nível zero somam o total."""
    linhas = [(r, v) for r, v in grupo_bruto.items() if r != "Total"]

    def nivel(r):
        return len(r) - len(r.lstrip("."))
    if soma(*[v for r, v in linhas if nivel(r) == 0]) != grupo_bruto["Total"]:
        raise RuntimeError("SIM: grupos de nível zero não somam o total")
    conferidos = 0
    for i, (r, v) in enumerate(linhas):
        abaixo = []
        for r2, v2 in linhas[i + 1:]:
            if nivel(r2) <= nivel(r):
                break
            abaixo.append((r2, v2))
        if abaixo:
            n_filho = min(nivel(r2) for r2, _ in abaixo)
            if soma(*[v2 for r2, v2 in abaixo if nivel(r2) == n_filho]) != v:
                raise RuntimeError("SIM: subgrupos de %r não somam o grupo" % r)
            conferidos += 1
    if conferidos < 4:
        raise RuntimeError("SIM: hierarquia de grupos mudou (%d grupos com subgrupos)" % conferidos)


def bloco_sim(anos, PRESIDENTES, SOMBRAS):
    t = sim(anos)
    g = t["grupo"]
    confere_hierarquia(g)
    agressoes = rotulo(g, "Agressões")
    legais = rotulo(g, "Intervenções legais")
    homic = soma(agressoes, legais)
    mvci = rotulo(g, "Eventos (fatos) cuja intenção é indeterminada")
    suic = rotulo(g, "Lesões autoprovocadas")
    quedas = rotulo(g, "Quedas")
    afog = rotulo(g, "Afogamento")
    pedestre = rotulo(g, "Pedestre")
    ciclista = rotulo(g, "Ciclista")
    moto = rotulo(g, "Motociclista")
    auto = rotulo(g, "Ocupante automóvel")
    outros_veic = soma(rotulo(g, "Ocupante triciclo"), rotulo(g, "Ocupante caminhonete"),
                       rotulo(g, "Ocupante veíc transp pesado"), rotulo(g, "Ocupante ônibus"))
    outros_terr = rotulo(g, "Outros acidentes de transporte terrestre")
    terrestre = soma(pedestre, ciclista, moto, auto, outros_veic, outros_terr)
    transp = rotulo(g, "Acidentes de transporte", exato=True)
    nao_terr = soma(rotulo(g, "Acidentes de transporte por água"), rotulo(g, "Acidentes de transporte aéreo"),
                    rotulo(g, "Outros acidentes de transporte e os não especi"))
    if soma(terrestre, nao_terr) != transp:
        raise RuntimeError("SIM: transporte terrestre + outros não somam acidentes de transporte")

    # homicídios por idade, sexo e local: a soma de cada consulta tem de bater com o grupo
    for k in ("idade", "sexo"):
        if {a: t[k]["Total"][a] for a in anos} != homic:
            raise RuntimeError("SIM: total de homicídios da consulta %s difere do grupo" % k)
    fem = t["sexo"]["Fem"]
    if {a: t["local_fem"]["Total"][a] for a in anos} != fem:
        raise RuntimeError("SIM: homicídios de mulheres por local não somam o total por sexo")
    fem_dom = t["local_fem"]["Domicílio"]

    # Atlas da Violência 2026
    for a, n in ATLAS_HOMICIDIOS.items():
        if a in homic and homic[a] != n:
            raise RuntimeError("SIM: homicídios de %d = %d, Atlas 2026 diz %d" % (a, homic[a], n))

    pop = {a: t["pop"][a]["Total"] for a in anos}
    pop_f = {a: t["pop"][a]["Feminino"] for a in anos}
    for a in anos:
        if t["pop"][a]["Masculino"] + pop_f[a] != pop[a]:
            raise RuntimeError("população %d: homens + mulheres difere do total" % a)
    tx_hom = taxa(homic, pop)
    if 2024 in tx_hom and abs(tx_hom[2024] - ATLAS_TAXA_2024) > 0.15:
        raise RuntimeError("SIM: taxa de homicídios de 2024 %.2f longe da do Atlas (%.1f)" % (tx_hom[2024], ATLAS_TAXA_2024))

    pid = t["pop_idade"]
    for a in anos:
        if sum(d[a] for r, d in pid.items() if r != "Total") != pop[a]:
            raise RuntimeError("população %d: faixas etárias não somam o total" % a)
    idade = t["idade"]
    faixas = [("0 a 4 anos", soma(idade["Menor 1 ano"], idade["1 a 4 anos"]), pid["0 a 4 anos"], AZUL),
              ("5 a 9 anos", idade["5 a 9 anos"], pid["5 a 9 anos"], VERMELHO),
              ("10 a 14 anos", idade["10 a 14 anos"], pid["10 a 14 anos"], VERDE),
              ("15 a 19 anos", idade["15 a 19 anos"], pid["15 a 19 anos"], AZUL_ESCURO)]

    ult = anos[-1]
    per = "2000 a %d" % ult
    base = dict(unidade="ind", buracoMax=12, presidentes=PRESIDENTES, sombras=SOMBRAS, fonte=F_SIM)
    graficos = []
    graficos.append(dict(base, id="lula12-seg-homicidios",
                         titulo="Homicídios e mortes violentas por causa indeterminada, " + per,
                         subtitulo="Por 100 mil habitantes; homicídios incluem intervenções legais; sombra: governos Lula",
                         eixo=dict(min=0),
                         series=[serie("Mortes violentas por causa indeterminada", VERMELHO, taxa(mvci, pop)),
                                 serie("Homicídios", AZUL, tx_hom, rotulo=True)]))
    graficos.append(dict(base, id="lula12-seg-causas-externas",
                         titulo="Mortes por causas externas por tipo, " + per,
                         subtitulo="Por 100 mil habitantes; sombra: governos Lula", eixo=dict(min=0),
                         series=[serie("Homicídios", AZUL, tx_hom),
                                 serie("Transporte terrestre", VERMELHO, taxa(terrestre, pop)),
                                 serie("Quedas", VERDE, taxa(quedas, pop)),
                                 serie("Suicídios", AZUL_ESCURO, taxa(suic, pop)),
                                 serie("Intenção indeterminada", AZUL_CLARO, taxa(mvci, pop)),
                                 serie("Afogamentos", VINHO, taxa(afog, pop))]))
    graficos.append(dict(base, id="lula12-seg-transporte",
                         titulo="Mortes no transporte terrestre por tipo de vítima, " + per,
                         subtitulo="Por 100 mil habitantes; sombra: governos Lula", eixo=dict(min=0),
                         series=[serie("Motociclistas", AZUL, taxa(moto, pop)),
                                 serie("Pedestres", VERMELHO, taxa(pedestre, pop)),
                                 serie("Ocupantes de automóvel", VERDE, taxa(auto, pop)),
                                 serie("Ciclistas", AZUL_ESCURO, taxa(ciclista, pop)),
                                 serie("Ocupantes de outros veículos", AZUL_CLARO, taxa(outros_veic, pop)),
                                 serie("Outros e não especificados", CINZA, taxa(outros_terr, pop), traco="pontilhado")]))
    graficos.append(dict(base, id="lula12-seg-mulheres",
                         titulo="Homicídios de mulheres, " + per,
                         subtitulo="Por 100 mil mulheres; inclui intervenções legais; sombra: governos Lula",
                         eixo=dict(min=0),
                         series=[serie("Total", AZUL, taxa(fem, pop_f), rotulo=True),
                                 serie("No domicílio", VERMELHO, taxa(fem_dom, pop_f))]))
    s_idade = [serie(n, c, taxa(h, p)) for n, h, p, c in faixas]
    graficos.append(dict(base, id="lula12-seg-idade",
                         titulo="Homicídios de crianças e adolescentes por faixa etária, " + per,
                         subtitulo="Por 100 mil habitantes da faixa; sombra: governos Lula", eixo=dict(min=0),
                         series=s_idade,
                         variantes=[dict(rot="Até 19 anos", series=s_idade),
                                    dict(rot="Até 14 anos", series=s_idade[:3])]))

    resumo = dict(homic=homic, tx_hom=tx_hom, mvci=taxa(mvci, pop), terrestre=taxa(terrestre, pop),
                  moto=taxa(moto, pop), pedestre=taxa(pedestre, pop), quedas=taxa(quedas, pop),
                  suic=taxa(suic, pop), afog=taxa(afog, pop), fem=taxa(fem, pop_f), fem_dom=taxa(fem_dom, pop_f),
                  agressoes_tx=taxa(agressoes, pop),
                  **{"idade " + n: taxa(h, p) for n, h, p, _ in faixas})
    return graficos, resumo, pop, pop_f


# ---------------------------------------------------------------- UNODC
def bloco_unodc(tx_agressoes, PRESIDENTES, SOMBRAS):
    sdg = json.loads(baixar(SDG))
    if sdg.get("totalElements") != len(sdg.get("data", [])):
        raise RuntimeError("API da ONU: resposta paginada (%s de %s)" % (len(sdg.get("data", [])), sdg.get("totalElements")))
    por = {}
    for d in sdg["data"]:
        if d["dimensions"].get("Sex") != "BOTHSEX":
            continue
        chave = (d["geoAreaCode"], int(d["timePeriodStart"]))
        if chave in por:
            raise RuntimeError("API da ONU: valor repetido em %s" % (chave,))
        por[chave] = float(d["value"])
    texto = baixar(UNODC).decode("utf-8-sig")
    lin = list(csv.reader(io.StringIO(texto)))
    cab = lin[0]
    anos_csv = {i: int(c) for i, c in enumerate(cab) if re.fullmatch(r"\d{4}", c)}
    portal = {}
    for l in lin[1:]:
        if len(l) == len(cab) and l[5] == "Total" and l[1] == "Victims of intentional homicide":
            portal[l[0]] = {anos_csv[i]: float(l[i]) for i in anos_csv if l[i].strip()}
    series, ult = [], {}
    for cod, nome_portal, nome, cor, traco in PARES_UNODC:
        d = {a: round(v, 2) for (c, a), v in por.items() if c == cod and a >= 2000}
        if len(d) < 15:
            raise RuntimeError("UNODC %s: só %d anos" % (nome, len(d)))
        if nome_portal:
            p = portal.get(nome_portal)
            if not p:
                raise RuntimeError("portal do UNODC sem %s" % nome_portal)
            comuns = [a for a in d if a in p]
            if len(comuns) < 10:
                raise RuntimeError("UNODC %s: poucos anos em comum entre a API da ONU e o portal" % nome)
            for a in comuns:
                if abs(d[a] - p[a]) > 0.011:
                    raise RuntimeError("UNODC %s %d: API da ONU %.2f contra portal %.2f" % (nome, a, d[a], p[a]))
        s = dict(nome=nome, cor=cor, dados=[["%d-01" % a, v] for a, v in sorted(d.items())])
        if cod == "76":
            s.update(largura=6, rotulo=True)
            # o UNODC conta no Brasil só as agressões do SIM (sem intervenções legais), com outra população
            for a in d:
                if a in tx_agressoes and abs(d[a] - tx_agressoes[a]) > 1.0:
                    raise RuntimeError("UNODC Brasil %d: %.2f longe das agressões do SIM (%.2f)" % (a, d[a], tx_agressoes[a]))
        if traco:
            s["traco"] = traco
        series.append(s)
        ult[nome] = d
    series = series[1:] + series[:1]
    fim = max(a for d in ult.values() for a in d)
    g = dict(id="lula12-seg-unodc", titulo="Taxa de homicídios: Brasil e pares, 2000 a %d" % fim,
             subtitulo="Por 100 mil habitantes; no Brasil, sem intervenções legais; sombra: governos Lula",
             unidade="ind", buracoMax=12, eixo=dict(min=0), presidentes=PRESIDENTES, sombras=SOMBRAS,
             fonte=F_UNODC, series=series)
    return g, ult


# ---------------------------------------------------------------- planilhas
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


class Planilha:
    """Leitor de xlsx só com a biblioteca padrão: folha -> {linha: {coluna: valor}}."""

    def __init__(self, conteudo):
        self.z = zipfile.ZipFile(io.BytesIO(conteudo))
        try:
            self.ss = ["".join(t.text or "" for t in si.iter(NS + "t"))
                       for si in ET.fromstring(self.z.read("xl/sharedStrings.xml")).iter(NS + "si")]
        except KeyError:
            self.ss = []
        wb = ET.fromstring(self.z.read("xl/workbook.xml"))
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(self.z.read("xl/_rels/workbook.xml.rels"))}
        self.folhas = {}
        for s in wb.iter(NS + "sheet"):
            alvo = rels[s.get(RNS + "id")]
            self.folhas[s.get("name")] = alvo.lstrip("/") if alvo.startswith("/xl") else "xl/" + alvo

    def folha(self, nome):
        out = {}
        for row in ET.fromstring(self.z.read(self.folhas[nome])).iter(NS + "row"):
            r = {}
            for c in row.iter(NS + "c"):
                v = c.find(NS + "v")
                col = re.match(r"[A-Z]+", c.get("r")).group()
                if c.get("t") == "s" and v is not None:
                    r[col] = self.ss[int(v.text)]
                elif c.get("t") == "inlineStr":
                    r[col] = "".join(t.text or "" for t in c.iter(NS + "t"))
                elif v is not None:
                    r[col] = v.text
            out[int(row.get("r"))] = r
        return out


def num(x):
    return float(str(x).replace(",", "."))


def ano_de(x):
    s = str(x or "").strip()
    return int(float(s)) if re.fullmatch(r"(19|20)\d\d(\.0)?", s) else None


def serie_vertical(folha, col_ano, col_val, linhas=None):
    """Anos numa coluna e valores na coluna ao lado (painéis do Anuário)."""
    d = {}
    for n, r in folha.items():
        if linhas and not (linhas[0] <= n <= linhas[1]):
            continue
        a = ano_de(r.get(col_ano))
        if a and r.get(col_val) not in (None, ""):
            if a in d:
                raise RuntimeError("Anuário: ano %d repetido" % a)
            d[a] = num(r[col_val])
    return d


def serie_horizontal(folha, n_anos, n_val):
    anos, vals = folha[n_anos], folha[n_val]
    return {ano_de(v): num(vals[c]) for c, v in anos.items() if ano_de(v) and vals.get(c) not in (None, "")}


def linha_brasil(folha):
    achou = [r for r in folha.values() if str(r.get("A", "")).strip() == "Brasil"]
    if len(achou) != 1:
        raise RuntimeError("Anuário: linha Brasil achada %d vezes" % len(achou))
    return achou[0]


def contem(folha, n, col, texto):
    if texto not in str(folha.get(n, {}).get(col, "")):
        raise RuntimeError("Anuário: esperava %r em %s%d, achei %r" % (texto, col, n, folha.get(n, {}).get(col)))


def perto(nome, a, b, tol_rel):
    if abs(a - b) > tol_rel * abs(b):
        raise RuntimeError("%s: %.2f contra %.2f (tolerância %.0f%%)" % (nome, a, b, tol_rel * 100))


def fbsp():
    p = Planilha(baixar(FBSP))
    f = {n: p.folha(n) for n in ("T02", "P01", "P03", "T08", "P04", "T12", "P05", "T17", "P06", "T21",
                                  "P07", "T29", "G81", "T88", "T89", "T04", "T11")}
    # MVI: painel 01 (anos em J, vítimas em K; taxas do Brasil em U) e tabela 02
    contem(f["P01"], 12, "U", "Brasil")
    mvi_n = serie_vertical(f["P01"], "J", "K")
    mvi_tx = serie_vertical(f["P01"], "T", "U")
    t02 = linha_brasil(f["T02"])
    t02_anos = {c: ano_de(v) for c, v in next(r for r in f["T02"].values() if ano_de(r.get("B"))).items() if ano_de(v)}
    if sorted(mvi_n) != list(range(2012, max(mvi_n) + 1)):
        raise RuntimeError("Anuário: MVI sem a série 2012 em diante")
    for c, a in t02_anos.items():
        if a in mvi_n and num(t02[c]) != mvi_n[a]:
            # as colunas de taxa repetem os anos: aceitar se bater com a taxa
            if abs(num(t02[c]) - mvi_tx[a]) > 0.01:
                raise RuntimeError("Anuário: MVI %d difere entre o painel 01 e a tabela 02" % a)
    # mortes por intervenção policial: painel 03 (anos em B, vítimas em C) e tabela 08
    contem(f["P03"], 2, "A", "Letalidade policial")
    mdip = serie_vertical(f["P03"], "B", "C", (5, 20))
    t08 = linha_brasil(f["T08"])
    contem(f["T08"], 7, "K", "2025")
    if mdip[2025] != num(t08["K"]) or mdip[2024] != num(t08["J"]):
        raise RuntimeError("Anuário: MDIP do painel 03 difere da tabela 08")
    # celulares: painel 04 (B ano, C roubo, D furto) e tabela 12
    contem(f["P04"], 9, "C", "Roubo")
    contem(f["P04"], 9, "D", "Furto")
    cel_r = serie_vertical(f["P04"], "B", "C", (10, 20))
    cel_f = serie_vertical(f["P04"], "B", "D", (10, 20))
    t12 = linha_brasil(f["T12"])
    contem(f["T12"], 7, "C", "2025")
    contem(f["T12"], 7, "H", "2025")
    if (cel_r[2025], cel_f[2025]) != (num(t12["C"]), num(t12["H"])):
        raise RuntimeError("Anuário: celulares do painel 04 diferem da tabela 12")
    # estelionato: painel 05 (anos na linha 9, valores na 10) e tabela 17
    contem(f["P05"], 2, "A", "Estelionato")
    estel = serie_horizontal(f["P05"], 9, 10)
    t17 = linha_brasil(f["T17"])
    contem(f["T17"], 7, "C", "2025")
    contem(f["T17"], 7, "E", "2025")
    if estel[2025] != num(t17["C"]) or estel[2024] != num(t17["B"]):
        raise RuntimeError("Anuário: estelionato do painel 05 difere da tabela 17")
    # mulheres: painel 06 (anos na linha 8) e tabela 21
    contem(f["P06"], 9, "B", "Homicídios (incluindo feminicídios)")
    contem(f["P06"], 10, "B", "Feminicídios")
    hom_m = serie_horizontal(f["P06"], 8, 9)
    femin = serie_horizontal(f["P06"], 8, 10)
    t21 = linha_brasil(f["T21"])
    contem(f["T21"], 8, "H", "2025")
    contem(f["T21"], 8, "J", "2025")
    if (hom_m[2025], femin[2025]) != (num(t21["C"]), num(t21["H"])):
        raise RuntimeError("Anuário: mulheres do painel 06 diferem da tabela 21")
    # estupro: painel 07 (B ano, C vítimas) e tabela 29
    contem(f["P07"], 2, "A", "Estupro")
    estupro = serie_vertical(f["P07"], "B", "C", (4, 25))
    t29 = linha_brasil(f["T29"])
    contem(f["T29"], 8, "M", "2025")
    contem(f["T29"], 8, "O", "2025")
    if estupro[2025] != num(t29["M"]) or estupro[2024] != num(t29["L"]):
        raise RuntimeError("Anuário: estupro do painel 07 difere da tabela 29")
    # socioeducativo: gráfico 81 (anos na linha 5, total na 6) e tabelas 88 e 89
    contem(f["G81"], 6, "A", "Total")
    socio = serie_horizontal(f["G81"], 5, 6)
    t88, t89 = linha_brasil(f["T88"]), linha_brasil(f["T89"])
    t88_anos = {c: ano_de(v) for c, v in f["T88"][7].items() if ano_de(v)}
    t89_anos = {c: ano_de(v) for c, v in f["T89"][7].items() if ano_de(v)}
    for c, a in t88_anos.items():
        if c <= "I" and socio.get(a) != num(t88[c]):
            raise RuntimeError("Anuário: meio fechado %d difere entre o gráfico 81 e a tabela 88" % a)
    intern = {a: num(t89[c]) for c, a in t89_anos.items()}
    t04, t11 = linha_brasil(f["T04"]), linha_brasil(f["T11"])
    contem(f["T04"], 8, "C", "2025")
    contem(f["T11"], 7, "C", "2025")
    return dict(mvi_n=mvi_n, mvi_tx=mvi_tx, mdip=mdip, mdip_tx_2025=num(t08["M"]), cel_r=cel_r, cel_f=cel_f,
                estel=estel, estel_tx_2025=num(t17["E"]), hom_m=hom_m, femin=femin,
                hom_m_tx_2025=num(t21["E"]), femin_tx_2025=num(t21["J"]), estupro=estupro,
                estupro_tx_2025=num(t29["O"]), estupro_s_2025=num(t29["C"]), vulneravel_2025=num(t29["H"]),
                socio=socio, intern=intern, latro_2025=num(t04["C"]), latro_2024=num(t04["B"]),
                roubo_veic_2025=num(t11["C"]), furto_veic_2025=num(t11["H"]))


# ---------------------------------------------------------------- Sinesp (VDE)
HOM, LES, INT = "Homicídio doloso", "Lesão corporal seguida de morte", "Morte por intervenção de Agente do Estado"
LAT, ROUBO_V, FURTO_V = "Roubo seguido de morte (latrocínio)", "Roubo de veículo", "Furto de veículo"
EST, VUL, FEM = "Estupro", "Estupro de vulnerável", "Feminicídio"
EVENTOS_VDE = {LAT: "K", ROUBO_V: "L", FURTO_V: "L", EST: "K", VUL: "K", HOM: "K", LES: "K", INT: "K",
               FEM: "K"}  # K = vítimas, L = ocorrências
CEL = re.compile(r'<c r="([A-Z]+)\d+"[^>]*?(?:/>|>(?:<is><t[^>]*>(.*?)</t></is>|<v>(.*?)</v>)?</c>)')
CAB_VDE = dict(C="evento", D="data_referencia", K="total_vitima", L="total", N="abrangencia")
UF_GRANDE = 10  # casos por mês a partir dos quais um mês zerado no estado é dado que falta


def vde_ano(ano):
    """{evento: {"AAAA-MM": total nacional}} de um ano da base VDE (só registros estaduais)."""
    z = zipfile.ZipFile(io.BytesIO(baixar(VDE % ano, prazo=300)))
    tot = {e: {} for e in EVENTOS_VDE}  # evento -> (mês, UF) -> soma
    linhas = {e: 0 for e in EVENTOS_VDE}
    dec = codecs.getincrementaldecoder("utf-8")()
    cab = None
    with z.open("xl/worksheets/sheet1.xml") as fh:
        resto = ""
        while True:
            bloco = fh.read(1 << 22)
            txt = resto + dec.decode(bloco, final=not bloco)
            partes = txt.split("</row>")
            resto = partes.pop()
            for p in partes:
                if cab is None:
                    cab = {m.group(1): m.group(2) for m in CEL.finditer(p)}
                    for c, nome in CAB_VDE.items():
                        if cab.get(c) != nome:
                            raise RuntimeError("Sinesp VDE %d: coluna %s é %r, esperava %r" % (ano, c, cab.get(c), nome))
                    continue
                if not any(e in p for e in EVENTOS_VDE):
                    continue
                c = {m.group(1): (m.group(2) if m.group(2) is not None else m.group(3)) for m in CEL.finditer(p)}
                ev = c.get("C")
                if ev in EVENTOS_VDE and c.get("N") == "Estadual":
                    v = c.get(EVENTOS_VDE[ev])
                    dia = datetime.date(1899, 12, 30) + datetime.timedelta(days=int(float(c["D"])))
                    if dia.year != ano:
                        raise RuntimeError("Sinesp VDE %d: data de outro ano (%s)" % (ano, dia))
                    k = (dia.strftime("%Y-%m"), c.get("A"))
                    tot[ev][k] = tot[ev].get(k, 0.0) + (float(v) if v else 0.0)
                    linhas[ev] += 1
            if not bloco:
                break
    out = {}
    for e, d in tot.items():
        meses, ufs = sorted({m for m, _ in d}), {u for _, u in d}
        # eventos de veículo vêm por UF e mês (até 27 linhas por mês); os demais, por município
        if linhas[e] < 20 * len(meses) or len(ufs) < 26:
            raise RuntimeError("Sinesp VDE %d: %s com %d linhas e %d UFs" % (ano, e, linhas[e], len(ufs)))
        if meses != ["%d-%02d" % (ano, m) for m in range(1, len(meses) + 1)]:
            raise RuntimeError("Sinesp VDE %d: %s com meses %s" % (ano, e, meses))
        grandes = [u for u in ufs if sum(d.get((m, u), 0) for m in meses) >= UF_GRANDE * len(meses)]
        while ano == max(ANOS_VDE) and meses and any(not d.get((meses[-1], u)) for u in grandes):
            meses.pop()
        out[e] = {m: int(round(sum(v for (mm, _), v in d.items() if mm == m))) for m in meses}
    return out


def sinesp():
    """{evento: {mês: total}} de 2015 até o último mês publicado."""
    with concurrent.futures.ProcessPoolExecutor(4) as ex:
        partes = list(ex.map(vde_ano, ANOS_VDE))
    out = {e: {m: v for p in partes for m, v in p[e].items()} for e in EVENTOS_VDE}
    for e, d in out.items():
        a, m = map(int, max(d).split("-"))
        if len(d) != (a - 2015) * 12 + m:
            raise RuntimeError("Sinesp: %s com meses faltando" % e)
    return out


def soma12(mensal):
    """Soma móvel de 12 meses, na data do último mês."""
    ks = sorted(mensal)
    return {ks[i]: sum(mensal[k] for k in ks[i - 11:i + 1]) for i in range(11, len(ks))}


def taxa12(mensal, pop, casas=2):
    """Soma de 12 meses por 100 mil; população ponderada pelos meses de cada ano (em dezembro, a do ano)."""
    out = {}
    for k, v in soma12(mensal).items():
        a, m = map(int, k.split("-"))
        out[k] = round(v / ((pop[a] * m + pop[a - 1] * (12 - m)) / 12) * 1e5, casas)
    return out


def em_dezembro(d):
    """Total do ano na mesma data da soma de 12 meses que ele representa."""
    return {"%d-12" % a: v for a, v in d.items()}


MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()


def rot_mes(k):
    return "%s/%s" % (MESES[int(k[5:]) - 1], k[:4])


# ---------------------------------------------------------------- registros policiais
def bloco_policial(pop, pop_f, PRESIDENTES, SOMBRAS):
    fb = fbsp()
    sm = sinesp()
    mvi_m = {k: sm[HOM][k] + sm[LES][k] + sm[INT][k] + sm[LAT][k] for k in sm[INT] if all(k in sm[e] for e in (HOM, LES, LAT))}
    estupro_m = {k: sm[EST][k] + sm[VUL][k] for k in sm[EST] if k in sm[VUL]}
    ano = lambda d: {int(k[:4]): v for k, v in soma12(d).items() if k.endswith("-12")}  # noqa: E731
    sn = {e: ano(d) for e, d in sm.items()}
    latro, rv, fv, est_s, vul_s = sn[LAT], sn[ROUBO_V], sn[FURTO_V], sn[EST], sn[VUL]
    # Sinesp contra o Anuário nos anos em comum (fontes diferentes: tolerância pequena)
    perto("latrocínio 2025 Sinesp x Anuário", latro[2025], fb["latro_2025"], 0.02)
    perto("latrocínio 2024 Sinesp x Anuário", latro[2024], fb["latro_2024"], 0.02)
    perto("roubo de veículo 2025 Sinesp x Anuário", rv[2025], fb["roubo_veic_2025"], 0.02)
    perto("furto de veículo 2025 Sinesp x Anuário", fv[2025], fb["furto_veic_2025"], 0.03)
    perto("estupro 2025 Sinesp x Anuário", est_s[2025], fb["estupro_s_2025"], 0.05)
    perto("estupro de vulnerável 2025 Sinesp x Anuário", vul_s[2025], fb["vulneravel_2025"], 0.05)
    for a in (2024, 2025):  # as séries que o Sinesp continua em 2026
        perto("MVI %d Sinesp x Anuário" % a, ano(mvi_m)[a], fb["mvi_n"][a], 0.05)
        perto("intervenção policial %d Sinesp x Anuário" % a, sn[INT][a], fb["mdip"][a], 0.05)
        perto("feminicídio %d Sinesp x Anuário" % a, sn[FEM][a], fb["femin"][a], 0.05)
        perto("estupro total %d Sinesp x Anuário" % a, ano(estupro_m)[a], fb["estupro"][a], 0.05)
        print("  Sinesp / Anuário %d: MVI %.3f, intervenção %.3f, feminicídio %.3f, estupro %.3f" % (
            a, ano(mvi_m)[a] / fb["mvi_n"][a], sn[INT][a] / fb["mdip"][a], sn[FEM][a] / fb["femin"][a],
            ano(estupro_m)[a] / fb["estupro"][a]))
    # taxas nossas (população RIPSA/IBGE) contra as do Anuário
    tx = lambda d, p=pop, c=2: taxa({a: v for a, v in d.items() if a in p}, p, casas=c)  # noqa: E731
    mdip_tx, estel_tx, estupro_tx = tx(fb["mdip"]), tx(fb["estel"]), tx(fb["estupro"])
    hom_m_tx, femin_tx = tx(fb["hom_m"], pop_f), tx(fb["femin"], pop_f)
    perto("MDIP 2025 por 100 mil", mdip_tx[2025], fb["mdip_tx_2025"], 0.01)
    perto("estelionato 2025 por 100 mil", estel_tx[2025], fb["estel_tx_2025"], 0.01)
    perto("estupro 2025 por 100 mil", estupro_tx[2025], fb["estupro_tx_2025"], 0.01)
    perto("homicídios de mulheres 2025 por 100 mil", hom_m_tx[2025], fb["hom_m_tx_2025"], 0.02)
    perto("feminicídios 2025 por 100 mil", femin_tx[2025], fb["femin_tx_2025"], 0.02)
    # o Anuário 2026 diz: MVI de 40.775 em 2025 (19,1 por 100 mil); estelionato +429,8% desde 2018
    if (fb["mvi_n"][2025], round(fb["mvi_tx"][2025], 1)) != (40775, 19.1):
        raise RuntimeError("Anuário: MVI 2025 difere do divulgado (40.775; 19,1)")
    var_estel = (fb["estel"][2025] / fb["estel"][2018] - 1) * 100
    if round(var_estel, 1) != 429.8:
        raise RuntimeError("Anuário: estelionato 2018-2025 %.1f%%, divulgado +429,8%%" % var_estel)

    # população até o ano do último mês do Sinesp
    novos = [a for a in ANOS_VDE if a > max(pop)]
    if novos:
        p_t, p_f = populacao(novos)
        perto("população %d contra %d" % (novos[0], novos[0] - 1), p_t[novos[0]], pop[novos[0] - 1], 0.01)
        pop, pop_f = {**pop, **p_t}, {**pop_f, **p_f}
    # soma de 12 meses, mês a mês; "cont": só o que passa do último ano do Anuário (dez/2025 em diante)
    ult_fb = "%d-12" % max(fb["mvi_n"])
    cont = lambda d: {k: v for k, v in d.items() if k >= ult_fb}  # noqa: E731
    t_mvi, t_int, t_lat = taxa12(mvi_m, pop), taxa12(sm[INT], pop), taxa12(sm[LAT], pop, 3)
    t_rv, t_fv, t_est, t_vul = (taxa12(sm[e], pop) for e in (ROUBO_V, FURTO_V, EST, VUL))
    t_estt, t_fem = taxa12(estupro_m, pop), taxa12(sm[FEM], pop_f)
    dez = em_dezembro

    base = dict(unidade="ind", buracoMax=12, presidentes=PRESIDENTES, sombras=SOMBRAS, eixo=dict(min=0))
    F_FP = F_FBSP + ", " + F_POP
    N_SN = "Sinesp/MJSP (Dados Nacionais de Segurança Pública)"
    F_SN = N_SN + ", " + F_POP
    F_FS = F_FBSP + ", " + N_SN + ", " + F_POP
    S_12 = "Por 100 mil habitantes; soma de 12 meses; sombra: governos Lula"
    S_FS = "Por 100 mil habitantes; soma de 12 meses; pontilhado: Sinesp; sombra: governos Lula"
    g = []
    g.append(dict(base, id="lula12-seg-mvi",
                  titulo="Mortes violentas intencionais e mortes por intervenção policial, 2012 a %s" % rot_mes(max(t_mvi)),
                  subtitulo=S_FS, fonte=F_FS,
                  series=[serie("Mortes por intervenção policial", VERMELHO, dez(mdip_tx)),
                          serie("Mortes por intervenção policial (Sinesp)", VERMELHO, cont(t_int), traco="pontilhado", rotulo=True),
                          serie("Mortes violentas intencionais", AZUL, dez({a: round(v, 2) for a, v in fb["mvi_tx"].items()})),
                          serie("Mortes violentas intencionais (Sinesp)", AZUL, cont(t_mvi), traco="pontilhado", rotulo=True)]))
    g.append(dict(base, id="lula12-seg-latrocinio", titulo="Vítimas de latrocínio, 2015 a %s" % rot_mes(max(t_lat)),
                  subtitulo=S_12, unidade="n2",
                  fonte=F_SN, series=[serie("Latrocínio", AZUL, t_lat, rotulo=True)]))
    g.append(dict(base, id="lula12-seg-estelionato", titulo="Estelionatos registrados, 2018 a 2025",
                  subtitulo="Por 100 mil habitantes; registros policiais; sombra: governos Lula", fonte=F_FP,
                  series=[serie("Estelionato", AZUL, estel_tx, rotulo=True)]))
    g.append(dict(base, id="lula12-seg-patrimonio",
                  titulo="Roubos e furtos de celulares e de veículos, 2015 a %s" % rot_mes(min(max(t_rv), max(t_fv))),
                  subtitulo="Por 100 mil habitantes; soma de 12 meses; celulares até %d; sombra: governos Lula"
                  % max(fb["cel_r"]), fonte=F_FS,
                  series=[serie("Furto de celular", AZUL, dez(tx(fb["cel_f"]))),
                          serie("Roubo de celular", VERMELHO, dez(tx(fb["cel_r"]))),
                          serie("Furto de veículo", VERDE, t_fv),
                          serie("Roubo de veículo", AZUL_ESCURO, t_rv)]))
    s_tot = [serie("Estupro e estupro de vulnerável", AZUL, dez(estupro_tx)),
             serie("Estupro e estupro de vulnerável (Sinesp)", AZUL, cont(t_estt), traco="pontilhado", rotulo=True)]
    s_tipo = [serie("Estupro de vulnerável", AZUL, t_vul), serie("Estupro", VERMELHO, t_est)]
    g.append(dict(base, id="lula12-seg-estupro", titulo="Estupros registrados, 2009 a %s" % rot_mes(max(t_estt)),
                  subtitulo=S_FS, fonte=F_FS, series=s_tot, varianteNoSubtitulo=False,
                  variantes=[dict(rot="Total", series=s_tot, fonte=F_FS, subtitulo=S_FS),
                             dict(rot="Por tipo, desde 2015", series=s_tipo, fonte=F_SN, subtitulo=S_12)]))
    g.append(dict(base, id="lula12-seg-feminicidio",
                  titulo="Homicídios de mulheres e feminicídios, 2016 a %s" % rot_mes(max(t_fem)),
                  subtitulo="Por 100 mil mulheres; soma de 12 meses; pontilhado: Sinesp; sombra: governos Lula",
                  fonte=F_FS, unidade="n2",
                  series=[serie("Homicídios de mulheres (inclui feminicídios)", AZUL, dez(hom_m_tx), rotulo=True),
                          serie("Feminicídios", VERMELHO, dez(femin_tx)),
                          serie("Feminicídios (Sinesp)", VERMELHO, cont(t_fem), traco="pontilhado", rotulo=True)]))
    g.append(dict(base, id="lula12-seg-socioeducativo",
                  titulo="Adolescentes em medida socioeducativa de meio fechado, 1996 a 2025",
                  subtitulo="Número de adolescentes; levantamento sem edição em alguns anos; sombra: governos Lula",
                  unidade="n", fonte="Sinase (Levantamento Anual), via " + F_FBSP,
                  series=[serie("Internação", VERMELHO, {a: int(v) for a, v in fb["intern"].items()}),
                          serie("Meio fechado (total)", AZUL, {a: int(v) for a, v in fb["socio"].items()},
                                rotulo=True, buracoMax=36)]))
    print("  Sinesp, 12 meses: " + "; ".join("%s %s %.2f (dez/2025 %.2f)" % (n, rot_mes(max(d)), d[max(d)], d["2025-12"])
          for n, d in (("MVI", t_mvi), ("intervenção", t_int), ("latrocínio", t_lat), ("roubo veíc.", t_rv),
                       ("furto veíc.", t_fv), ("estupro", t_est), ("vulnerável", t_vul), ("estupro total", t_estt),
                       ("feminicídio", t_fem))))
    resumo = dict(mvi_tx=fb["mvi_tx"], mvi_n=fb["mvi_n"], mdip=fb["mdip"], mdip_tx=mdip_tx, latro=latro,
                  latro_tx=tx(latro, c=3), estel=fb["estel"], estel_tx=estel_tx, var_estel=var_estel,
                  cel_r_tx=tx(fb["cel_r"]), cel_f_tx=tx(fb["cel_f"]), rv_tx=tx(rv), fv_tx=tx(fv),
                  estupro=fb["estupro"], estupro_tx=estupro_tx, est_s_tx=tx(est_s), vul_s_tx=tx(vul_s),
                  hom_m_tx=hom_m_tx, femin_tx=femin_tx, femin=fb["femin"], socio=fb["socio"], intern=fb["intern"])
    return g, resumo


def secoes(PRESIDENTES, SOMBRAS):
    anos = anos_finais()
    g_sim, r_sim, pop, pop_f = bloco_sim(anos, PRESIDENTES, SOMBRAS)
    g_un, r_un = bloco_unodc(r_sim["agressoes_tx"], PRESIDENTES, SOMBRAS)
    g_pol, r_pol = bloco_policial(pop, pop_f, PRESIDENTES, SOMBRAS)

    def mostra(nome, d, anos_log=(2002, 2003, 2010, 2022)):
        ks = [a for a in anos_log if a in d] + [max(d)]
        print("  %-28s " % nome + "  ".join("%d: %s" % (a, ("%.2f" % d[a]) if isinstance(d[a], float) else d[a]) for a in ks))
    print("Segurança: SIM %d a %d (dados finais)" % (anos[0], anos[-1]))
    for k in ("homic", "tx_hom", "mvci", "terrestre", "moto", "pedestre", "quedas", "suic", "afog", "fem", "fem_dom",
              "idade 0 a 4 anos", "idade 5 a 9 anos", "idade 10 a 14 anos", "idade 15 a 19 anos"):
        mostra(k, r_sim[k])
    print("  UNODC:")
    for k, d in r_un.items():
        mostra(k, d)
    print("  Registros policiais:")
    for k, d in r_pol.items():
        if isinstance(d, dict):
            mostra(k, d)
    print("  estelionato 2018-2025: %+.1f%%" % r_pol["var_estel"])
    return [dict(titulo="Segurança pública: mortes violentas e causas externas", texto="", graficos=g_sim + [g_un]),
            dict(titulo="Segurança pública: registros policiais", texto="", graficos=g_pol)]
