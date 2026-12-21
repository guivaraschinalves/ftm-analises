#!/usr/bin/env python3
"""12 anos de Lula, parte 6: educação (chamado por lula_12_anos.py).

Pedido de 21/12/2026 (roteiro do Fernando Ulrich): só gráficos, com a faixa dos
presidentes e sombra nos governos Lula. Tudo baixado das fontes oficiais a cada
rodada, menos o Inaf (constante INAF, tirada do relatório em PDF).

Fontes:
- OCDE, PISA 2025 Results, vol. I, anexo B1.2a (tabelas I.B1.2a.36 a 38):
  nota média em ciências, leitura e matemática de Brasil, Chile, México,
  Colômbia e média da OCDE de 23 países com todas as edições.
- Inep, planilha do Ideb Brasil 2025 (divulgacao_brasil_ideb_2025.zip).
- Ação Educativa e Instituto Itaú (antes Instituto Paulo Montenegro), relatório
  "Alfabetismo: do analógico ao digital" (Inaf 2024), tabela 3.
- IBGE, PNAD (2001 a 2015) e PNAD Contínua (2016 em diante), via SIDRA:
  analfabetismo de 15 anos ou mais (271 e 7113), média de anos de estudo de 25
  anos ou mais (1189 e 7126), trabalho infantil (1926 e 271; 9835, 9836 e
  9785) e jovens que não estudam nem estão ocupados (7162 e 7205).

Quebras de série (cada uma vira linha própria, sem emenda):
- PISA: matemática comparável desde 2003 e ciências desde 2006 (a OCDE não
  publica tendência antes disso); leitura desde 2000.
- Ideb: anos iniciais de 2009 só com escolas urbanas; 2021 afetado pela pandemia
  (notas da própria planilha do Inep).
- Analfabetismo e anos de estudo: PNAD (domicílios particulares permanentes, sem
  2010, ano do Censo) e PNAD Contínua (sem 2020 e 2021 na visita anual). Anos de
  estudo de 25 anos ou mais: o SIDRA tem a PNAD só até 2009 (tabela 1189).
- Trabalho infantil: até 2015, pessoas de 5 a 17 anos ocupadas na semana de
  referência (PNAD); desde 2016, o conceito de trabalho infantil da PNAD Contínua
  (estatística experimental) e o do indicador 8.7.1 dos ODS. Conceitos diferentes.
- Nem-nem: o questionário da PNAD Contínua mudou em 2019 (tabelas 7162 e 7205).
- Inaf: edições 2001-2002 a 2004-2005 marcadas no segundo ano.

Conferências: PISA da OCDE contra o do Banco Mundial (EdStats, até 2018); Ideb
2025 contra a planilha de 2023; analfabetismo calculado da PNAD contra a taxa
publicada (1187) e o da PNAD Contínua contra o indicador dos ODS (10436); anos
de estudo da PNAD Contínua contra o Ipeadata; trabalho infantil em mil contra o
percentual (população implícita estável e igual entre as tabelas); nem-nem em mil
contra a distribuição; Inaf com níveis somando 100 e analfabeto funcional igual
a analfabeto + rudimentar.
"""
import io
import json
import re
import zipfile
from collections import defaultdict

import lula_12_anos_seguranca as seg
import lula_12_anos_trabalho as trab

AZUL, VERMELHO, VERDE, AZUL_ESCURO, AZUL_CLARO, VINHO, AMARELO = (
    seg.AZUL, seg.VERMELHO, seg.VERDE, seg.AZUL_ESCURO, seg.AZUL_CLARO, seg.VINHO, seg.AMARELO)
BRANCO, CINZA = seg.BRANCO, seg.CINZA
baixar, serie, perto, Planilha, num = seg.baixar, seg.serie, seg.perto, seg.Planilha, seg.num
sidra, anual, arred, sobrepoe, SUB = trab.sidra, trab.anual, trab.arred, trab.sobrepoe, trab.SUB

PISA = "https://stat.link/mrq53f"  # PISA 2025 Results, vol. I, anexo B1.2a
PISA_WB = "https://api.worldbank.org/v2/country/BRA;CHL;MEX;COL/indicator/%s?source=12&format=json&per_page=500"
# download.inep.gov.br por https não responde; por http entrega o zip
IDEB = "http://download.inep.gov.br/ideb/resultados/divulgacao_brasil_ideb_%d.zip"
IDEB_ANO, IDEB_ANTERIOR = 2025, 2023  # trocar a cada divulgação do Ideb
IPEA = "https://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='%s')"

# Inaf, tabela 3 do relatório "Alfabetismo: do analógico ao digital" (Inaf 2024,
# p. 19), % da população de 15 a 64 anos; conferido em 21/12/2026; trocar a cada
# nova edição do Inaf. Edições de dois anos marcadas no segundo.
INAF_ANOS = [2002, 2003, 2004, 2005, 2007, 2009, 2011, 2015, 2018, 2024]
INAF = {
    "Analfabeto": [12, 13, 12, 11, 9, 7, 6, 4, 8, 7],
    "Rudimentar": [27, 26, 26, 26, 25, 20, 21, 23, 22, 22],
    "Elementar": [28, 29, 30, 31, 32, 35, 37, 42, 34, 36],
    "Intermediário": [20, 21, 21, 21, 21, 27, 25, 23, 25, 25],
    "Proficiente": [12, 12, 12, 12, 13, 11, 11, 8, 12, 10],
    "Analfabetos funcionais": [39, 39, 37, 37, 34, 27, 27, 27, 29, 29],
}


def mostra(nome, d, anos_log=(2003, 2010, 2022)):
    ks = [a for a in anos_log if a in d] + [max(d)]
    print("  %-34s " % nome + "  ".join("%d: %s" % (a, ("%.1f" % d[a]) if isinstance(d[a], float) else d[a])
                                        for a in ks))


def linhas_sidra(t, v, cls):
    """Linhas do SIDRA como {rótulo do cabeçalho: valor}."""
    d = json.loads(baixar(trab.SIDRA % (t, v, cls)))
    cab = d[0]
    out = []
    for r in d[1:]:
        lin = {cab[k]: x for k, x in r.items()}
        if lin["Variável (Código)"] != str(v):
            raise RuntimeError("SIDRA %s: variável %s no lugar de %s" % (t, lin["Variável (Código)"], v))
        out.append(lin)
    if not out:
        raise RuntimeError("SIDRA %s v%s%s: vazio" % (t, v, cls))
    return out


# ---------------------------------------------------------------- PISA
def pisa():
    p = Planilha(baixar(PISA))
    paises = {"Brazil": "Brasil", "Chile": "Chile", "Mexico": "México", "Colombia": "Colômbia",
              "OECD average-23": "OCDE"}
    out = {}
    for area, tab in (("Matemática", "Table I.B1.2a.38"), ("Leitura", "Table I.B1.2a.37"),
                      ("Ciências", "Table I.B1.2a.36")):
        f = p.folha(tab)
        n_cab = next(n for n in sorted(f) if any(re.fullmatch(r"PISA \d{4}", str(v).strip()) for v in f[n].values()))
        cols = {}
        for c in sorted(f[n_cab], key=lambda c: (len(c), c)):
            m = re.fullmatch(r"PISA (\d{4})", str(f[n_cab][c]).strip())
            if not m or int(m.group(1)) in cols.values():
                if cols:
                    break
                continue
            if str(f[n_cab + 1].get(c, "")).strip() != "Mean score":
                raise RuntimeError("PISA %s: coluna %s sem 'Mean score'" % (area, c))
            cols[c] = int(m.group(1))
        d = {}
        for r in f.values():
            nome = paises.get(str(r.get("A", "")).strip())
            if nome is None:
                continue
            if nome in d:
                raise RuntimeError("PISA %s: %s repetido" % (area, nome))
            d[nome] = {a: num(r[c]) for c, a in cols.items() if str(r.get(c, "m")).strip() not in ("m", "")}
        if set(d) != set(paises.values()):
            raise RuntimeError("PISA %s: faltam %s" % (area, set(paises.values()) - set(d)))
        if len(d["OCDE"]) != len(cols) or len(d["Brasil"]) != len(cols):
            raise RuntimeError("PISA %s: Brasil ou OCDE sem todas as edições %s" % (area, sorted(cols.values())))
        out[area] = d
    for area, ind in (("Matemática", "LO.PISA.MAT"), ("Leitura", "LO.PISA.REA"), ("Ciências", "LO.PISA.SCI")):
        wb = json.loads(baixar(PISA_WB % ind))[1]
        nomes = dict(BRA="Brasil", CHL="Chile", MEX="México", COL="Colômbia")
        n = 0
        for r in wb:
            nome, a = nomes[r["countryiso3code"]], int(r["date"])
            if r["value"] is None or a not in out[area][nome]:
                continue
            n += 1
            if abs(r["value"] - out[area][nome][a]) > 4:
                raise RuntimeError("PISA %s %s %d: OCDE %.1f x Banco Mundial %.1f"
                                   % (area, nome, a, out[area][nome][a], r["value"]))
        if n < 15:
            raise RuntimeError("PISA %s: só %d pontos em comum com o Banco Mundial" % (area, n))
    return out


# ---------------------------------------------------------------- Ideb
def ideb_planilha(ano):
    z = zipfile.ZipFile(io.BytesIO(baixar(IDEB % ano)))
    nome = [n for n in z.namelist() if n.endswith(".xlsx")]
    if len(nome) != 1:
        raise RuntimeError("Ideb %d: zip com %s" % (ano, z.namelist()))
    p = Planilha(z.read(nome[0]))
    out = {}
    for etapa, folha in (("Anos iniciais", "Brasil (Anos Iniciais)"), ("Anos finais", "Brasil (Anos Finais)"),
                         ("Ensino médio", "Brasil (EM)")):
        f = p.folha(folha)
        n_cab = next(n for n in sorted(f) if any(str(v).startswith("IDEB") for v in f[n].values()))
        cols = {}
        for c, v in f[n_cab].items():
            m = re.match(r"IDEB\s+(\d{4})", str(v))
            if m:
                cols[c] = int(m.group(1))
        for rede, rot in (("Pública", "Pública"), ("Total", "Total")):
            lin = [r for r in f.values() if str(r.get("B", "")).strip() == rot]
            if len(lin) != 1:
                raise RuntimeError("Ideb %d %s: %d linhas da rede %s" % (ano, etapa, len(lin), rot))
            out[(etapa, rede)] = {a: round(num(lin[0][c]), 1) for c, a in cols.items()
                                  if str(lin[0].get(c, "")).strip() not in ("", "-")}
    return out


def ideb():
    novo, velho = ideb_planilha(IDEB_ANO), ideb_planilha(IDEB_ANTERIOR)
    for k, d in novo.items():
        if max(d) != IDEB_ANO or min(d) != 2005:
            raise RuntimeError("Ideb %s: anos %d a %d" % (k, min(d), max(d)))
        for a, v in velho[k].items():
            if abs(d[a] - v) > 0.05:
                raise RuntimeError("Ideb %s %d: planilha %d %.1f x %d %.1f" % (k, a, IDEB_ANO, d[a], IDEB_ANTERIOR, v))
    return novo


# ---------------------------------------------------------------- Inaf
def inaf():
    out = {k: dict(zip(INAF_ANOS, v)) for k, v in INAF.items()}
    if any(len(v) != len(INAF_ANOS) for v in INAF.values()):
        raise RuntimeError("Inaf: listas de tamanho diferente")
    for a in INAF_ANOS:
        s = sum(out[k][a] for k in ("Analfabeto", "Rudimentar", "Elementar", "Intermediário", "Proficiente"))
        if not 98 <= s <= 102:
            raise RuntimeError("Inaf %d: níveis somam %d" % (a, s))
        if abs(out["Analfabeto"][a] + out["Rudimentar"][a] - out["Analfabetos funcionais"][a]) > 1:
            raise RuntimeError("Inaf %d: analfabeto + rudimentar diferente do analfabetismo funcional" % a)
    return out


# ---------------------------------------------------------------- PNAD e PNAD Contínua
JOVENS = ("5 e 6 anos", "7 anos", "8 e 9 anos", "10 a 14 anos")


def pnad_271():
    """Pessoas de 5 anos ou mais por alfabetização e idade (PNAD): {(ano, alfabetização, idade): mil}."""
    t = {}
    for r in linhas_sidra(271, 121, "/c1/0/c2/0/c59/all/c58/0,2797,2490,3296,1142,2792"):
        if r["Situação do domicílio"] != "Total" or r["Sexo"] != "Total":
            raise RuntimeError("SIDRA 271: recorte inesperado %s" % r)
        t[(int(r["Ano (Código)"]), r["Alfabetização"], r["Grupo de idade"])] = float(r["Valor"])
    return t


def analfabetismo(t271):
    anos = sorted({k[0] for k in t271})
    pn = {}
    for a in anos:
        tot = t271[(a, "Total", "Total")] - sum(t271[(a, "Total", g)] for g in JOVENS)
        na = t271[(a, "Não alfabetizadas", "Total")] - sum(t271[(a, "Não alfabetizadas", g)] for g in JOVENS)
        pn[a] = na / tot * 100
    pub = {a: 100 - v for a, v in anual(sidra(1187, 2513, "/c2/6794")).items()}
    sobrepoe("analfabetismo PNAD: calculado x SIDRA 1187", pn, pub, 0.15)
    pc = anual(sidra(7113, 10267, "/c2/6794/c58/2795"))
    ods = {a: 100 - v for a, v in anual(sidra(10436, 2513, "/c58/95253")).items()}
    sobrepoe("analfabetismo PNAD Contínua: 7113 x ODS 10436", pc, ods, 0.15)
    return pn, pc


def anos_estudo():
    pn = {a: v for a, v in anual(sidra(1189, 2514, "/c2/6794")).items() if a >= 2001}  # PNAD desde 1992
    pc = anual(sidra(7126, 3593, "/c2/6794/c58/108866"))
    ip = {int(r["VALDATA"][:4]): r["VALVALOR"] for r in json.loads(baixar(IPEA % "PNADCA_NMAE25UF"))["value"]
          if r["NIVNOME"] == "Brasil" and r["VALVALOR"] is not None}
    sobrepoe("anos de estudo PNAD Contínua: SIDRA 7126 x Ipeadata", pc, ip, 0.051)
    return pn, pc


def trabalho_infantil(t271):
    ocup = defaultdict(float)
    for r in linhas_sidra(1926, 792, "/c12051/99517/c12028/0/c2/0/c58/1141,1142,2792"):
        if r["Período de referência"] != "Na semana de referência" or r["Sexo"] != "Total":
            raise RuntimeError("SIDRA 1926: recorte inesperado %s" % r)
        ocup[int(r["Ano (Código)"])] += float(r["Valor"])
    pop = {a: sum(t271[(a, "Total", g)] for g in JOVENS + ("15 a 17 anos",)) for a in {k[0] for k in t271}}
    pn_mil = dict(ocup)
    pn_pct = {a: v / pop[a] * 100 for a, v in pn_mil.items()}
    pc_mil = anual(sidra(9835, 13058, "/c58/95253"))
    pc_pct = anual(sidra(9836, 9489, "/c58/95253"))
    ods_mil = anual(sidra(9785, 9482, "/c2/6794"))
    ods_pct = anual(sidra(9785, 9480, "/c2/6794"))
    # população de 5 a 17 implícita: estável de um ano para o outro e igual nas duas tabelas
    imp = {a: pc_mil[a] / pc_pct[a] * 100 for a in pc_mil}
    imp_ods = {a: ods_mil[a] / ods_pct[a] * 100 for a in ods_mil}
    for a in imp:
        if not 30000 < imp[a] < 50000:
            raise RuntimeError("trabalho infantil %d: população de 5 a 17 implícita de %.0f mil" % (a, imp[a]))
        perto("trabalho infantil %d: população implícita 9835/9836 x 9785" % a, imp[a], imp_ods[a], 0.06)
    for a, b in zip(sorted(imp), sorted(imp)[1:]):
        perto("trabalho infantil: população implícita %d x %d" % (a, b), imp[b], imp[a], 0.06)
    return pn_mil, pn_pct, pc_mil, pc_pct, ods_mil, ods_pct


def nem_nem():
    out = []
    for t, cat in ((7162, 47891), (7205, 47981)):
        pct = anual(sidra(t, 10315, "/c58/95253/c876/%d" % cat))
        mil = anual(sidra(t, 10313, "/c58/95253/c876/%d" % cat))
        tot = anual(sidra(t, 10313, "/c58/95253/c876/47887"))
        sobrepoe("nem-nem %d: mil x distribuição" % t, pct, {a: mil[a] / tot[a] * 100 for a in mil}, 0.15)
        out.append(pct)
    return out


# ---------------------------------------------------------------- gráficos
def secoes(PRESIDENTES, SOMBRAS):
    print("Educação")
    ps = pisa()
    for area, d in ps.items():
        mostra("PISA %s Brasil" % area, d["Brasil"])
        mostra("PISA %s OCDE" % area, d["OCDE"])
    idb = ideb()
    for k, d in idb.items():
        mostra("Ideb %s, %s" % k, d)
    inf = inaf()
    mostra("Inaf analfabetos funcionais", inf["Analfabetos funcionais"])
    t271 = pnad_271()
    an_pn, an_pc = analfabetismo(t271)
    mostra("analfabetismo PNAD", an_pn)
    mostra("analfabetismo PNAD Contínua", an_pc)
    ae_pn, ae_pc = anos_estudo()
    mostra("anos de estudo PNAD", ae_pn)
    mostra("anos de estudo PNAD Contínua", ae_pc)
    ti = trabalho_infantil(t271)
    for nome, d in zip(("ocupados 5-17 PNAD (mil)", "ocupados 5-17 PNAD (%)", "trab. infantil PNADC (mil)",
                        "trab. infantil PNADC (%)", "trab. infantil ODS (mil)", "trab. infantil ODS (%)"), ti):
        mostra(nome, d)
    nn_ant, nn = nem_nem()
    mostra("nem-nem 2016-2018", nn_ant)
    mostra("nem-nem desde 2019", nn)

    base = dict(buracoMax=12, presidentes=PRESIDENTES, sombras=SOMBRAS)
    g1, g2 = [], []

    def s_pisa(area):
        d = ps[area]
        return [serie("Colômbia", VERDE, d["Colômbia"]), serie("México", VERMELHO, d["México"]),
                serie("Chile", AZUL, d["Chile"]),
                serie("Média da OCDE (23 países)", AZUL_ESCURO, d["OCDE"], traco="pontilhado", rotulo=True),
                serie("Brasil", BRANCO, d["Brasil"], rotulo=True)]
    f_pisa = "OCDE (PISA 2025)"
    ult_pisa = max(ps["Leitura"]["Brasil"])
    g1.append(dict(base, id="lula12-edu-pisa", unidade="n", buracoMax=48,
                   titulo="Nota média no PISA: Brasil, Chile, México, Colômbia e OCDE, 2000 a %d" % ult_pisa,
                   subtitulo="Pontos" + SUB, fonte=f_pisa, series=s_pisa("Matemática"),
                   variantes=[dict(rot="Matemática, desde 2003", series=s_pisa("Matemática"), fonte=f_pisa),
                              dict(rot="Leitura, desde 2000", series=s_pisa("Leitura"), fonte=f_pisa),
                              dict(rot="Ciências, desde 2006", series=s_pisa("Ciências"), fonte=f_pisa)]))

    def s_ideb(rede):
        return [serie("Anos iniciais", AZUL, idb[("Anos iniciais", rede)], rotulo=True),
                serie("Anos finais", VERMELHO, idb[("Anos finais", rede)], rotulo=True),
                serie("Ensino médio", VERDE, idb[("Ensino médio", rede)], rotulo=True)]
    f_ideb = "Inep (Ideb)"
    g1.append(dict(base, id="lula12-edu-ideb", unidade="n2", buracoMax=24,
                   titulo="Ideb por etapa de ensino, 2005 a %d" % IDEB_ANO,
                   subtitulo="Índice de 0 a 10; anos iniciais de 2009 só com escolas urbanas; 2021 na pandemia" + SUB,
                   fonte=f_ideb, series=s_ideb("Pública"),
                   variantes=[dict(rot="Rede pública", series=s_ideb("Pública"), fonte=f_ideb),
                              dict(rot="Todas as redes", series=s_ideb("Total"), fonte=f_ideb)]))

    f_inaf = "Ação Educativa e Instituto Itaú (Inaf 2024)"
    s_func = [serie("Rudimentar", VERMELHO, inf["Rudimentar"], rotulo=True),
              serie("Analfabeto", AZUL, inf["Analfabeto"], rotulo=True),
              serie("Analfabetos funcionais (analfabeto + rudimentar)", BRANCO, inf["Analfabetos funcionais"],
                    rotulo=True)]
    s_niveis = [serie("Analfabeto", AZUL, inf["Analfabeto"]), serie("Rudimentar", VERMELHO, inf["Rudimentar"]),
                serie("Elementar", VERDE, inf["Elementar"], rotulo=True),
                serie("Intermediário", AZUL_ESCURO, inf["Intermediário"], rotulo=True),
                serie("Proficiente", AZUL_CLARO, inf["Proficiente"], rotulo=True)]
    g1.append(dict(base, id="lula12-edu-inaf", unidade="pct1", eixo=dict(min=0), buracoMax=72,
                   titulo="Níveis de alfabetismo no Inaf, 2002 a %d" % max(INAF_ANOS),
                   subtitulo="% da população de 15 a 64 anos; edições de 2001-2002 a 2004-2005 no 2º ano" + SUB,
                   fonte=f_inaf, series=s_func,
                   variantes=[dict(rot="Analfabetismo funcional", series=s_func, fonte=f_inaf),
                              dict(rot="Todos os níveis", series=s_niveis, fonte=f_inaf)]))

    f_pnad = "IBGE (PNAD e PNAD Contínua) e FtM"
    g2.append(dict(base, id="lula12-edu-analfabetismo", unidade="pct1", eixo=dict(min=0), buracoMax=36,
                   titulo="Taxa de analfabetismo de 15 anos ou mais, 2001 a %d" % max(an_pc),
                   subtitulo="% da população de 15 anos ou mais; PNAD até 2015 e PNAD Contínua desde 2016" + SUB,
                   fonte=f_pnad,
                   series=[serie("PNAD", AZUL, arred(an_pn), rotulo=True),
                           serie("PNAD Contínua", BRANCO, arred(an_pc), rotulo=True)]))
    g2.append(dict(base, id="lula12-edu-anos-estudo", unidade="anos1", buracoMax=36,
                   titulo="Média de anos de estudo de 25 anos ou mais, 2001 a %d" % max(ae_pc),
                   subtitulo="Anos; PNAD até 2009 (o IBGE não publica 2011 a 2015) e PNAD Contínua desde 2016" + SUB,
                   fonte="IBGE (PNAD e PNAD Contínua)",
                   series=[serie("PNAD", AZUL, arred(ae_pn), rotulo=True),
                           serie("PNAD Contínua", BRANCO, arred(ae_pc), rotulo=True)]))
    pn_mil, pn_pct, pc_mil, pc_pct, ods_mil, ods_pct = ti

    def s_ti(pn, pc, ods, c):
        return [serie("Ocupados de 5 a 17 anos (PNAD)", AZUL, arred(pn, c), rotulo=True),
                serie("Trabalho infantil (PNAD Contínua)", BRANCO, arred(pc, c), rotulo=True),
                serie("Trabalho infantil, indicador 8.7.1 dos ODS (PNAD Contínua)", VERMELHO, arred(ods, c),
                      rotulo=True)]
    sub_ti = "conceitos diferentes antes e depois de 2016" + SUB
    g2.append(dict(base, id="lula12-edu-trabalho-infantil", unidade="pct1", eixo=dict(min=0), buracoMax=36,
                   varianteNoSubtitulo=False,
                   titulo="Trabalho de crianças e adolescentes de 5 a 17 anos, 2002 a %d" % max(pc_mil),
                   subtitulo="% das pessoas de 5 a 17 anos; " + sub_ti, fonte=f_pnad,
                   series=s_ti(pn_pct, pc_pct, ods_pct, 1),
                   variantes=[dict(rot="% de 5 a 17 anos", series=s_ti(pn_pct, pc_pct, ods_pct, 1), fonte=f_pnad,
                                   titulo="Trabalho de crianças e adolescentes de 5 a 17 anos, 2002 a %d"
                                   % max(pc_mil),
                                   subtitulo="% das pessoas de 5 a 17 anos; " + sub_ti),
                              dict(rot="Mil pessoas", unidade="n", series=s_ti(pn_mil, pc_mil, ods_mil, 0),
                                   fonte="IBGE (PNAD e PNAD Contínua)",
                                   titulo="Trabalho de crianças e adolescentes de 5 a 17 anos, 2002 a %d"
                                   % max(pc_mil),
                                   subtitulo="Mil pessoas; " + sub_ti)]))
    g2.append(dict(base, id="lula12-edu-nem-nem", unidade="pct1", eixo=dict(min=0), buracoMax=36,
                   titulo="Jovens de 15 a 29 anos que não estudam nem estão ocupados, 2016 a %d" % max(nn),
                   subtitulo="% das pessoas de 15 a 29 anos; questionário novo em 2019" + SUB,
                   fonte="IBGE (PNAD Contínua)",
                   series=[serie("2016 a 2018", AZUL, arred(nn_ant), rotulo=True),
                           serie("Desde 2019", BRANCO, arred(nn), rotulo=True)]))
    return [dict(titulo="Educação: aprendizado (PISA, Ideb e Inaf)", texto="", graficos=g1),
            dict(titulo="Educação: alfabetização, escolaridade, trabalho infantil e nem-nem", texto="", graficos=g2)]
