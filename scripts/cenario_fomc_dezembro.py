#!/usr/bin/env python3
"""
Monta dados/cenario-2026-12-09-fomc.json, a análise de cenário "09/12/26 -
Decisão do FOMC", com uma seção só, "Numa visão austríaca" (pedido dele em
09/12 e 10/12/2026): banda da meta dos fed funds com ciclos de alta e de corte,
PCE e a meta de 2%, meses com o PCE acima de 2%, M2 e TMS, meses seguidos de
alta de cada um, ativos do Fed com fed funds e PCE, e a difusão do PCE. Sem
texto (só os gráficos foram pedidos).

Uso:
    python3 scripts/cenario_fomc_dezembro.py

Só biblioteca padrão. Rodado à mão: é o retrato de uma data.

AS FONTES E AS CONTAS

  - Banda da meta dos fed funds e ciclos: FRED (DFEDTAR até 15/12/2008;
    DFEDTARL e DFEDTARU desde 16/12/2008), cruzados e completados até a data
    de vigência mais recente com as notas de implementação oficiais do FOMC
    (federalreserve.gov, monetaryAAAAMMDDa1.htm). Ciclos agrupam mudanças no
    mesmo sentido separadas por menos de 365 dias (mesma regra da Selic na
    Missão Miami): faixas vermelhas para ciclos de alta e azuis para ciclos de
    corte.
  - PCE: FRED (PCEPI, com ajuste sazonal). A meta explícita de 2% foi
    anunciada pelo FOMC em 25/01/2012 (Statement on Longer-Run Goals and
    Monetary Policy Strategy): o gráfico começa em jan/2012.
  - TMS (True Money Supply, Rothbard-Salerno), como o Mises Institute a
    monta: papel-moeda, depósitos à vista, outros depósitos líquidos (que
    desde mai/2020 incluem a poupança) e os depósitos do Tesouro no Fed. Sem
    os depósitos a prazo pequenos e os fundos de money market do varejo, que
    estão no M2.
      * De mai/2020 em diante: M1SL (já com a poupança) + conta do Tesouro.
      * Antes: M1SL + SAVINGSL (poupança, que o Fed deixou de publicar em
        separado em mai/2020) + conta do Tesouro.
      * Conta do Tesouro: WTREGEN (nível das quartas-feiras, US$ milhões),
        média do mês, como o M2 (média de dados diários). Começa em dez/2002:
        a TMS começa em jan/2003. Fica sem ajuste sazonal (não há série
        ajustada); o M1 e a poupança têm.
    Conferências que abortam: M1 = papel-moeda + depósitos à vista + outros
    depósitos líquidos (desde mai/2020, até US$ 1 bilhão) e M1 = papel-moeda
    + depósitos à vista + outros depósitos de cheque (antes, até US$ 10
    bilhões: a diferença são os cheques de viagem). O M2 não fecha pela soma
    das séries do FRED porque o Fed tira dele as contas de aposentadoria
    (IRA e Keogh), que não têm série própria.
  - Ativos do Fed, fed funds e PCE: o gráfico do relatório de dezembro
    (missao_miami.balanco_fed_pce).
  - Difusão do PCE: planilha de detalhamento do BEA (Section2All_xls.xlsx,
    aba U20404-M, índices de preço por produto, com ajuste sazonal). Entram
    os itens sem desdobramento (a hierarquia vem do recuo do nome, 2 espaços
    por nível) entre a linha 2 (Goods) e a véspera de "Net foreign travel",
    isto é, sem viagens ao exterior, sem as instituições sem fins lucrativos
    (que repetem itens) e sem os agregados do fim da tabela. Cada mês conta
    só os itens com preço nos dois meses comparados. Conferência: o PCE da
    planilha (DPCERG) contra o PCEPI do FRED nos últimos 24 meses.
"""
import datetime
import html
import io
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import cenario_fomc as cf                                     # noqa: E402
import missao_miami as mm                                     # noqa: E402

NOME = "cenario-2026-12-09-fomc"
SAIDA = os.path.join(RAIZ, "dados", NOME + ".json")
ASSUNTO = "09/12/26 - Decisão do FOMC"
GRUPO = "Análise de Cenário"
SECAO = "Numa visão austríaca"

BRANCO, AZUL, VERMELHO, VERDE = "#FFFFFF", "#4F81BD", "#C0504D", "#9BBB59"
CINZA = "#8a8a86"
INICIO_META = "2012-01"        # 25/01/2012: o FOMC anuncia a meta de 2% para o PCE
INICIO_BANDA = "2008-12-16"    # 16/12/2008: o FOMC passa da meta única para a banda de 0,25 p.p.
FED_URL = "https://www.federalreserve.gov"
BEA_XLSX = "https://apps.bea.gov/national/Release/XLS/Underlying/Section2All_xls.xlsx"
MESES_EN = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june",
     "july", "august", "september", "october", "november", "december"])}

serie, fred, var, desde, rot_mes = cf.serie, cf.fred, cf.var, cf.desde, cf.rot_mes


def seguidos(s, cond):
    """Meses seguidos em que cond(mês) vale, até cada mês (0 quando não vale)."""
    out, n = {}, 0
    for k in sorted(s):
        n = n + 1 if cond(k) else 0
        out[k] = n
    return out


def faixas(s, cond):
    """Trechos contínuos [(de, até)] em que cond vale (para as sombras)."""
    out, ini, ant = [], None, None
    for k in sorted(s):
        if cond(k) and ini is None:
            ini = k
        if not cond(k) and ini is not None:
            out.append((ini, ant))
            ini = None
        ant = k
    if ini is not None:
        out.append((ini, ant))
    return out


# ================================================================ fed funds e ciclos

def _num_fed(txt):
    t = txt.strip().replace("\u2011", "-").replace("\u2013", "-")
    m = re.fullmatch(r"(\d+)(?:-(\d+)/(\d+))?", t)
    if not m:
        raise RuntimeError("número inesperado na nota do Fed: %r" % txt)
    v = float(m.group(1))
    if m.group(2):
        v += float(m.group(2)) / float(m.group(3))
    return v


def notas_implementacao_fomc(ultimas=5):
    """[(vigencia_iso, piso, teto)] das últimas notas de implementação do FOMC."""
    cal = cf.baixar(FED_URL + "/monetarypolicy/fomccalendars.htm", headers=cf.NAVEGADOR).decode("utf-8", "replace")
    datas = sorted(set(re.findall(r"/newsevents/pressreleases/monetary(\d{8})a1\.htm", cal)))
    if len(datas) < ultimas:
        raise RuntimeError("calendário do FOMC trouxe poucas notas de implementação: %d" % len(datas))
    out = []
    for d in datas[-ultimas:]:
        pag = cf.baixar(FED_URL + "/newsevents/pressreleases/monetary%sa1.htm" % d,
                        headers=cf.NAVEGADOR).decode("utf-8", "replace")
        limpo = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", pag)))
        m = re.search(
            r"Effective ([A-Za-z]+) (\d{1,2}), (\d{4}),.*?target range of "
            r"(\d+(?:[-‑–]\d+/\d+)?) to (\d+(?:[-‑–]\d+/\d+)?) percent", limpo)
        if not m:
            raise RuntimeError("nota de implementação %s sem data de vigência ou banda" % d)
        vig = "%04d-%02d-%02d" % (int(m.group(3)), MESES_EN[m.group(1).lower()], int(m.group(2)))
        out.append((vig, _num_fed(m.group(4)), _num_fed(m.group(5))))
    return sorted(out)


def banda_fed_funds():
    """{AAAA-MM-DD: (piso, teto)} desde 27/09/1982, conferida contra o FOMC."""
    tar = fred("DFEDTAR", mensal=False)
    lo = fred("DFEDTARL", mensal=False)
    hi = fred("DFEDTARU", mensal=False)
    if max(tar) != "2008-12-15" or min(lo) != INICIO_BANDA or set(lo) != set(hi):
        raise RuntimeError("emenda inesperada entre DFEDTAR (%s) e DFEDTARL/U (%s)" % (max(tar), min(lo)))
    if any(hi[d] < lo[d] for d in lo):
        raise RuntimeError("DFEDTARU menor que DFEDTARL")
    banda = {d: (v, v) for d, v in tar.items()}
    for d in lo:
        banda[d] = (lo[d], hi[d])

    hoje = datetime.date.today().isoformat()
    notas = notas_implementacao_fomc()
    conferidas = 0
    for vig, n_lo, n_hi in notas:
        if vig in lo:
            if abs(lo[vig] - n_lo) > 1e-6 or abs(hi[vig] - n_hi) > 1e-6:
                raise RuntimeError("FRED (%s: %s-%s) diverge da nota do FOMC (%s-%s)"
                                   % (vig, lo[vig], hi[vig], n_lo, n_hi))
            conferidas += 1
        elif vig <= hoje:
            ult_fred = max(banda)
            cur = datetime.date.fromisoformat(ult_fred) + datetime.timedelta(days=1)
            fim = datetime.date.fromisoformat(hoje)
            while cur <= fim:
                iso = cur.isoformat()
                banda[iso] = (n_lo, n_hi) if iso >= vig else banda[ult_fred]
                cur += datetime.timedelta(days=1)
    if conferidas < 3:
        raise RuntimeError("poucas notas do FOMC conferidas contra o FRED: %d" % conferidas)

    ks = sorted(banda)
    buracos = [(a, b) for a, b in zip(ks, ks[1:])
               if (datetime.date.fromisoformat(b) - datetime.date.fromisoformat(a)).days != 1]
    if buracos:
        raise RuntimeError("buracos na série diária da meta dos fed funds: %r" % (buracos[:3],))
    ult = ks[-1]
    print("  fed funds (banda): %s a %s (%d dias), último %.2f%% a %.2f%% (%d notas conferidas no FRED)"
          % (ks[0], ult, len(ks), banda[ult][0], banda[ult][1], conferidas))
    return banda


def ciclos_fed_funds(banda):
    ks = sorted(banda)
    mid = {d: (a + b) / 2 for d, (a, b) in banda.items()}
    mudancas = [(k, banda[ant], banda[k], mid[ant], mid[k])
                for ant, k in zip(ks, ks[1:]) if banda[k] != banda[ant]]
    if any(para == de for _, _, _, de, para in mudancas):
        raise RuntimeError("mudança de banda sem mudança do ponto médio")
    cs = []
    for d, b_de, b_para, de, para in mudancas:
        sentido = "alta" if para > de else "corte"
        parado = cs and (datetime.date.fromisoformat(d) - datetime.date.fromisoformat(cs[-1]["fim"])).days >= 365
        if cs and cs[-1]["sentido"] == sentido and not parado:
            cs[-1].update(fim=d, para=para, b_para=b_para, n=cs[-1]["n"] + 1)
        else:
            cs.append(dict(sentido=sentido, ini=d, fim=d, de=de, para=para, b_de=b_de, b_para=b_para, n=1))
    return cs


def grafico_fed_funds_ciclos():
    banda = banda_fed_funds()
    cs = ciclos_fed_funds(banda)
    ult = max(banda)
    for k, c in enumerate(cs):
        meses = mm.meses_entre(c["ini"], c["fim"])
        c["meses"] = meses
        c["em_curso"] = (k == len(cs) - 1
                         and (datetime.date.fromisoformat(ult) - datetime.date.fromisoformat(c["fim"])).days < 365)
        if c["ini"] >= "1994-01-01":
            print("    %-5s %s a %s: %2d meses, %s -> %s (%d mudanças)%s"
                  % (c["sentido"], c["ini"], c["fim"], meses, c["b_de"], c["b_para"], c["n"],
                     " [em curso]" if c["em_curso"] else ""))

    def sombras_desde(ini):
        out = []
        for c in cs:
            if c["fim"] <= ini:
                continue
            nome = "Alta" if c["sentido"] == "alta" else "Corte"
            d_lo = c["b_para"][0] - c["b_de"][0]
            d_hi = c["b_para"][1] - c["b_de"][1]
            var_txt = ("%s p.p." % cf.br(d_hi, 2, True) if abs(d_lo - d_hi) < 1e-6
                       else "%s a %s p.p." % (cf.br(d_hi, 2, True), cf.br(d_lo, 2, True)))
            suf = " (em curso)" if c["em_curso"] else ""
            if c["ini"] == c["fim"]:
                dica = "%s: %s, 1 mudança, %s%s" % (nome, mm.rot_mes(c["ini"]), var_txt, suf)
            else:
                meses = c["meses"]
                dica = "%s: %s a %s, %d %s, %s%s" % (
                    nome, mm.rot_mes(c["ini"]), mm.rot_mes(c["fim"]),
                    meses, "mês" if meses == 1 else "meses", var_txt, suf)
            out.append(dict(de=max(c["ini"], ini), ate=c["fim"],
                            cor=VERMELHO if c["sentido"] == "alta" else AZUL,
                            rot=str(c["meses"]) if c["meses"] > 0 else "", dica=dica))
        return out

    leg = [dict(nome="Banda da meta", cor=BRANCO, tipo="barra", opacidade=0.45, dados=[]),
           dict(nome="Ciclos de alta", cor=VERMELHO, tipo="barra", opacidade=0.38, dados=[]),
           dict(nome="Ciclos de corte", cor=AZUL, tipo="barra", opacidade=0.38, dados=[])]

    def recorte(rot, ini, sub):
        so_banda = ini >= INICIO_BANDA
        nome_hi = "Limite superior" if so_banda else "Teto (meta até dez/2008)"
        nome_lo = "Limite inferior" if so_banda else "Piso (desde dez/2008)"
        ini_lo = ini if so_banda else "2008-12-15"
        s_hi = {d: banda[d][1] for d in banda if d >= ini}
        s_lo = {d: banda[d][0] for d in banda if d >= ini_lo}
        fx = [[d, round(banda[d][0], 2), round(banda[d][1], 2)]
              for d in sorted(banda) if d >= max(ini, INICIO_BANDA)]
        return dict(
            rot=rot, subtitulo=sub, sombras=sombras_desde(ini),
            series=[
                serie(nome_hi, BRANCO, s_hi, 2, largura=2.2, rotulo=True, legenda=False),
                serie(nome_lo, BRANCO, s_lo, 2, largura=2.2, rotulo=True, legenda=False),
                dict(nome=nome_hi, cor=BRANCO, tipo="faixa", opacidade=0.28, legenda=False, dados=fx),
            ] + leg)

    sub_pre = "% ao ano; até dez/2008, meta única; no alto das faixas, duração em meses"
    sub_pos = "% ao ano; no alto das faixas, duração em meses"
    return dict(
        id="fed-funds-banda-ciclos",
        titulo="Banda da meta dos fed funds: ciclos de alta e de corte",
        subtitulo=sub_pre, unidade="%", diario=True, periodoPadrao="tudo", buracoMax=8,
        varianteNoSubtitulo=False, coresOriginais=True,
        fonte="Federal Reserve (FRED: DFEDTAR, DFEDTARL e DFEDTARU; FOMC) e FtM",
        variantes=[
            recorte("Desde 1994", "1994-01-01", sub_pre),
            recorte("Desde dez/2008", INICIO_BANDA, sub_pos),
            recorte("Desde 1982", "1982-09-27", sub_pre),
        ])


# ================================================================ PCE e a meta

def pce_12m():
    return var(fred("PCEPI"))


def grafico_pce_meta():
    pce = desde(pce_12m(), INICIO_META)
    acima = sum(1 for v in pce.values() if v > 2)
    k = max(pce)
    print("  PCE: %s %.2f%%; desde jan/2012, %d de %d meses acima de 2%%" % (k, pce[k], acima, len(pce)))
    return dict(id="pce-meta", titulo="PCE em 12 meses e a meta de 2% do Fed",
                subtitulo="%; desde jan/2012, quando o Fed anunciou a meta",
                unidade="pct1", fonte="BEA (via FRED: PCEPI) e FtM",
                series=[mm.linha_fixa("Meta de 2%", CINZA, 2.0, pce),
                        serie("PCE", BRANCO, pce, 2, largura=4, rotulo=True)])


def grafico_pce_meses_acima():
    pce = desde(pce_12m(), "1960-01")
    seq = seguidos(pce, lambda k: pce[k] > 2)
    desde_meta = desde(pce, INICIO_META)
    total, n = {}, 0
    for k in sorted(desde_meta):
        n += desde_meta[k] > 2
        total[k] = n
    ult = max(seq)
    if seq[ult] == 0:
        raise RuntimeError("PCE: o último mês não está acima de 2%; revisar o gráfico")
    ini_atual = cf.mes_mais(ult, -seq[ult] + 1)
    maiores = sorted(faixas(pce, lambda k: pce[k] > 2), key=lambda f: -seq[f[1]])[:3]
    print("  PCE acima de 2%%: %d meses seguidos (desde %s); maiores: %s; total desde 2012: %d"
          % (seq[ult], ini_atual, ", ".join("%s a %s (%d)" % (a, b, seq[b]) for a, b in maiores), total[ult]))
    return dict(id="pce-meses-acima-meta", titulo="Meses com o PCE acima de 2%",
                subtitulo="número de meses; PCE em 12 meses", unidade="int",
                fonte="BEA (via FRED: PCEPI) e FtM",
                variantes=[dict(rot="Meses seguidos, desde 2012",
                                series=[serie("Meses seguidos acima de 2%", BRANCO, desde(seq, INICIO_META), 0,
                                              largura=3, rotulo=True)]),
                           dict(rot="Meses seguidos, desde 1960",
                                series=[serie("Meses seguidos acima de 2%", BRANCO, seq, 0, largura=3, rotulo=True)]),
                           dict(rot="Total acumulado desde jan/2012",
                                series=[serie("Meses acima de 2% desde jan/2012", BRANCO, total, 0, largura=3,
                                              rotulo=True)])])


# ================================================================ M2 e TMS

def tesouro_mensal():
    """Conta do Tesouro no Fed: média mensal dos níveis de quarta-feira, US$ bilhões."""
    acc = {}
    for d, v in fred("WTREGEN", mensal=False).items():
        acc.setdefault(d[:7], []).append(v / 1000)
    return {m: sum(x) / len(x) for m, x in acc.items()}


def m2_tms():
    m1, m2, poup = fred("M1SL"), fred("M2SL"), fred("SAVINGSL")
    curr, dem, liq = fred("CURRSL"), fred("DEMDEPSL"), fred("MDLM")
    ocd = fred("OCDSL")
    tga = tesouro_mensal()
    # conferências: o M1 fecha com os componentes nos dois conceitos
    pior1 = max(abs(curr[k] + dem[k] + liq[k] - m1[k]) for k in liq)
    if pior1 > 1:
        raise RuntimeError("M1 (desde mai/2020) não fecha com seus componentes: %.1f bi" % pior1)
    # antes de mai/2020 sobram os cheques de viagem (até US$ 9 bi, zerados em 2019)
    pior2 = max(abs(curr[k] + dem[k] + ocd[k] - m1[k]) for k in ocd)
    if pior2 > 10:
        raise RuntimeError("M1 (até abr/2020) não fecha com seus componentes: %.1f bi" % pior2)
    print("  M1 = componentes: desde mai/2020 pior %.2f bi; antes, pior %.2f bi (cheques de viagem)"
          % (pior1, pior2))
    nucleo = {k: m1[k] + (poup[k] if k < "2020-05" else 0) for k in m1 if k >= "2020-05" or k in poup}
    tms = {k: nucleo[k] + tga[k] for k in nucleo if k in tga and k >= "2003-01"}
    k = max(tms)
    print("  TMS %s: US$ %.1f bi (M1 %.1f + Tesouro %.1f); M2 US$ %.1f bi" % (k, tms[k], m1[k], tga[k], m2[k]))
    a, b = nucleo["2020-04"], nucleo["2020-05"]
    print("  emenda da poupança: abr/20 %.1f, mai/20 %.1f (%+.1f%%)" % (a, b, 100 * (b / a - 1)))
    return m2, tms


def grafico_m2_tms(m2, tms):
    ini = "2004-01"
    pct = dict(m2=desde(var(m2), ini), tms=var(tms))
    abso = dict(m2=desde(cf.dif(m2, 12), ini), tms=cf.dif(tms, 12))
    k = max(tms)
    print("  12 meses até %s: M2 %+.1f%% (US$ %+.0f bi); TMS %+.1f%% (US$ %+.0f bi)"
          % (k, pct["m2"][k], abso["m2"][k], pct["tms"][k], abso["tms"][k]))
    s = lambda d, casas, **u: [serie("M2", AZUL, d["m2"], casas, largura=3, rotulo=True, **u),   # noqa: E731
                               serie("TMS", BRANCO, d["tms"], casas, largura=3, rotulo=True, **u)]
    return dict(id="m2-tms", titulo="M2 e TMS (Rothbard-Salerno): variação em 12 meses",
                subtitulo="TMS = papel-moeda, depósitos à vista e de poupança e conta do Tesouro no Fed",
                fonte="Federal Reserve (H.6 e H.4.1, via FRED: M2SL, M1SL, SAVINGSL e WTREGEN) e FtM",
                variantes=[dict(rot="% em 12 meses", unidade="pct1", series=s(pct, 2)),
                           dict(rot="US$ bilhões em 12 meses", unidade="usd-bi-tri", series=s(abso, 1))])


def grafico_meses_alta(nome, ident, s, cor_fonte, inicio):
    alta = seguidos(s, lambda k: cf.mes_mais(k, -1) in s and s[k] > s[cf.mes_mais(k, -1)])
    alta = desde(alta, inicio)
    k = max(alta)
    maior = max(alta, key=lambda m: alta[m])
    print("  %s: %d meses seguidos de alta até %s; maior sequência %d (até %s)"
          % (nome, alta[k], k, alta[maior], maior))
    return dict(id=ident, titulo="Meses seguidos de alta do " + nome if nome == "M2"
                else "Meses seguidos de alta da " + nome,
                subtitulo="número de meses; alta sobre o mês anterior", unidade="int", fonte=cor_fonte,
                series=[serie("Meses seguidos de alta", BRANCO, alta, 0, largura=3, rotulo=True)])


# ================================================================ difusão do PCE

def pce_detalhe():
    """{código: {"AAAA-MM": índice}} dos itens sem desdobramento da tabela 2.4.4U."""
    z = zipfile.ZipFile(io.BytesIO(cf.baixar(BEA_XLSX, headers=cf.NAVEGADOR)))
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    rns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    textos = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    alvo = next(rels[a.get(rns + "id")] for a in ET.fromstring(z.read("xl/workbook.xml")).iter(ns + "sheet")
                if a.get("name") == "U20404-M").lstrip("/")
    alvo = alvo if alvo.startswith("xl/") else "xl/" + alvo
    cel = {}
    for c in ET.fromstring(z.read(alvo)).iter(ns + "c"):
        v = c.find(ns + "v")
        if v is None or v.text is None:
            continue
        ref = c.get("r")
        col = re.match(r"[A-Z]+", ref).group(0)
        cel.setdefault(int(ref[len(col):]), {})[col] = textos[int(v.text)] if c.get("t") == "s" else v.text
    titulo = cel[1].get("A", "")
    if not titulo.startswith("Table 2.4.4U. Price Indexes for Personal Consumption"):
        raise RuntimeError("aba U20404-M inesperada: %r" % titulo)
    cab = next(r for r in sorted(cel) if cel[r].get("A") == "Line")
    periodos = {col: p for col, p in cel[cab].items() if re.match(r"\d{4}M\d\d$", p)}
    linhas = []                                  # (linha, recuo, nome, código, dados)
    for r in sorted(cel):
        if r <= cab or not cel[r].get("A", "").isdigit():
            continue
        nome = cel[r].get("B", "")
        dados = {}
        for col, p in periodos.items():
            x = cel[r].get(col)
            try:
                dados["%s-%s" % (p[:4], p[5:])] = float(x)
            except (TypeError, ValueError):
                pass
        linhas.append((int(cel[r]["A"]), len(nome) - len(nome.lstrip(" ")), nome.strip(), cel[r].get("C"), dados))
    por_nome = {n: (ln, c, d) for ln, _, n, c, d in linhas}
    if por_nome.get("Goods", (0,))[0] != 2:
        raise RuntimeError("linha 2 da U20404 não é Goods")
    fim = next(ln for ln, _, n, _, _ in linhas if n == "Net foreign travel")
    pce_bea = por_nome["Personal consumption expenditures"][2]
    folhas = {}
    for i, (ln, rec, nome, cod, dados) in enumerate(linhas):
        if not 2 <= ln < fim or not dados:
            continue
        prox = linhas[i + 1][1] if i + 1 < len(linhas) else 0
        if prox <= rec:
            folhas[cod] = dados
    return pce_bea, folhas


def grafico_difusao():
    pce_bea, folhas = pce_detalhe()
    fr = fred("PCEPI")
    ult = sorted(pce_bea)[-24:]
    pior = max(abs(pce_bea[k] - fr[k]) for k in ult)
    if pior > 0.002:
        raise RuntimeError("PCE da planilha do BEA não bate com o PCEPI do FRED: %.4f" % pior)
    meses = sorted({k for d in folhas.values() for k in d})
    alta, acima2, n_itens = {}, {}, {}
    for k in meses:
        ant, ano = cf.mes_mais(k, -1), cf.mes_mais(k, -12)
        mm_ = [d[k] > d[ant] for d in folhas.values() if k in d and ant in d]
        aa = [100 * (d[k] / d[ano] - 1) > 2 for d in folhas.values() if k in d and ano in d]
        if mm_:
            alta[k], n_itens[k] = 100 * sum(mm_) / len(mm_), len(mm_)
        if aa:
            acima2[k] = 100 * sum(aa) / len(aa)
    ini = "1990-01"
    alta, acima2 = desde(alta, ini), desde(acima2, ini)
    alta3 = desde(cf.media(alta, 3), "1990-03")
    k = max(alta)
    print("  difusão do PCE (%d itens, PCE da planilha = FRED, desvio máx. %.4f): %s alta no mês %.1f%% "
          "(média 3m %.1f%%), acima de 2%% em 12m %.1f%%; itens em %s: %d"
          % (len(folhas), pior, k, alta[k], alta3[k], acima2[k], ini, n_itens[ini]))
    return dict(id="pce-difusao", titulo="Índice de difusão do PCE",
                subtitulo="%% dos %d itens mais desagregados do PCE; com ajuste sazonal" % n_itens[k],
                unidade="pct1", fonte="BEA (tabela 2.4.4U) e FtM",
                variantes=[dict(rot="Com alta no mês", series=[
                               mm.linha_fixa("50%", CINZA, 50.0, alta),
                               serie("No mês", AZUL, alta, 1, largura=1.5),
                               serie("Média de 3 meses", BRANCO, alta3, 1, largura=3, rotulo=True)]),
                           dict(rot="Com alta acima de 2% em 12 meses", series=[
                               mm.linha_fixa("50%", CINZA, 50.0, acima2),
                               serie("Itens acima de 2% em 12 meses", BRANCO, acima2, 1, largura=3, rotulo=True)])])


# ================================================================ montagem

def main():
    print(SECAO + "…")
    m2, tms = m2_tms()
    fonte_m = "Federal Reserve (H.6 e H.4.1, via FRED: M1SL, SAVINGSL e WTREGEN) e FtM"
    graficos = [grafico_fed_funds_ciclos(),
                grafico_pce_meta(), grafico_pce_meses_acima(), grafico_m2_tms(m2, tms),
                grafico_meses_alta("M2", "m2-meses-alta", m2, "Federal Reserve (H.6, via FRED: M2SL) e FtM", "1960-01"),
                grafico_meses_alta("TMS", "tms-meses-alta", tms, fonte_m, "2003-02"),
                mm.balanco_fed_pce(), grafico_difusao()]
    doc = dict(atualizado=datetime.date.today().isoformat(), referencia=max(fred("PCEPI")), formato="artigo",
               grupo=GRUPO, assunto=ASSUNTO, fonte="FRED, BEA, Federal Reserve e FtM",
               secoes=[dict(titulo=SECAO, texto="", fontes=[], figuras=[], graficos=graficos)])
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    print("gravado %s (%.0f KB)" % (SAIDA, os.path.getsize(SAIDA) / 1024))


if __name__ == "__main__":
    main()
