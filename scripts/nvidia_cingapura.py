# -*- coding: utf-8 -*-
"""Seção "Nvidia" de "Lucro no exterior e imposto das empresas dos EUA": receita faturada em Cingapura.

Lê insumos/nvidia/receita-cingapura.csv, extraído dos relatórios 10-K e 10-Q da Nvidia (SEC), com o link de cada
valor. Para refazer o CSV, baixe os relatórios da lista RELATORIOS para uma pasta (a SEC recusa o urllib) e rode:
    python3 scripts/nvidia_cingapura.py --extrair <pasta>
A série vai do trimestre encerrado em abr/2022 ao encerrado em jul/2025 e não cresce mais: desde out/2025 a Nvidia
separa a receita pela sede do cliente, sem linha para Cingapura.
O trimestre que não sai publicado (jul/22 e os encerrados em janeiro) é a diferença entre os acumulados do ano fiscal.

impostos_empresas_eua.py importa secao(). Rodado sozinho, troca só esta seção no JSON.
"""
import csv
import datetime
import html
import json
import os
import re
import sys

from cingapura import AZUL, RAIZ, SAIDA

CSV = os.path.join(RAIZ, "insumos", "nvidia", "receita-cingapura.csv")
TITULO, DEPOIS_DE = "Nvidia", "Micron"
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()
BASE = "https://www.sec.gov/Archives/edgar/data/1045810/"
# relatórios com a linha de Cingapura e, na ordem das colunas da tabela, (ano fiscal, meses acumulados, só o trimestre?)
RELATORIOS = [
    (2024, 3, "000104581023000093/nvda-20230430.htm"),
    (2024, 9, "000104581023000227/nvda-20231029.htm"),
    (2025, 3, "000104581024000124/nvda-20240428.htm"),
    (2025, 6, "000104581024000264/nvda-20240728.htm"),
    (2025, 9, "000104581024000316/nvda-20241027.htm"),
    (2025, 12, "000104581025000023/nvda-20250126.htm"),
    (2026, 3, "000104581025000116/nvda-20250427.htm"),
    (2026, 6, "000104581025000209/nvda-20250727.htm"),
]
# percentuais que a própria Nvidia publica, para conferir a conta: (ano fiscal, meses acumulados, só o trimestre?)
PUBLICADOS = {(2025, 12, False): 18, (2026, 3, True): 20, (2026, 6, True): 22, (2026, 6, False): 21}


def conferir(ok, msg):
    if not ok:
        sys.exit("ERRO nvidia_cingapura: " + msg)


def colunas(fy, meses):
    """Colunas da tabela por país: no 10-K, três anos; no 10-Q, o trimestre e o acumulado, contra um ano antes."""
    if meses == 12:
        return [(fy, 12, False), (fy - 1, 12, False), (fy - 2, 12, False)]
    tri = [(fy, meses, True), (fy - 1, meses, True)]
    return tri if meses == 3 else tri + [(fy, meses, False), (fy - 1, meses, False)]


def extrair(pasta):
    linhas = []
    for fy, meses, doc in RELATORIOS:
        with open(os.path.join(pasta, os.path.basename(doc)), encoding="utf-8", errors="replace") as f:
            t = f.read()
        t = re.sub(r"(?is)<(script|style|ix:header).*?</\1>", "", t)
        t = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)</(td|th|tr|p|div)>", " ", t)))
        t = re.sub(r"\s+", " ", t)
        # a tabela por país: a linha de Cingapura e, logo depois, a do total
        m = re.search(r"Singapore (?:\(\d\) )?((?:\$? ?\d[\d,]* ){2,4}).{0,300}?Total revenue ((?:\$ ?\d[\d,]* ?){2,4})", t)
        conferir(m, "sem a tabela por país em " + doc)
        sg, tot = ([int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", m.group(i))] for i in (1, 2))
        cols = colunas(fy, meses)
        conferir(len(sg) == len(tot) == len(cols), "colunas em %s: %s %s" % (doc, sg, tot))
        linhas += [[a, n, "sim" if q else "não", s, v, BASE + doc] for (a, n, q), s, v in zip(cols, sg, tot)]
    os.makedirs(os.path.dirname(CSV), exist_ok=True)
    with open(CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ano_fiscal", "meses_do_ano_fiscal", "so_o_trimestre", "cingapura_us_mi", "total_us_mi", "relatorio"])
        w.writerows(sorted(linhas, key=lambda r: (r[0], r[1], r[2], r[5])))


def trimestres():
    """{(ano fiscal, trimestre): (Cingapura, total)} em US$ milhões."""
    d = {}
    with open(CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            k = (int(r["ano_fiscal"]), int(r["meses_do_ano_fiscal"]), r["so_o_trimestre"] == "sim")
            v = (int(r["cingapura_us_mi"]), int(r["total_us_mi"]))
            conferir(d.setdefault(k, v) == v, "relatórios divergem em %s: %s e %s" % (k, d[k], v))
    for k, p in PUBLICADOS.items():
        conferir(round(100 * d[k][0] / d[k][1]) == p, "participação em %s difere da publicada" % (k,))
    menos = lambda a, *b: tuple(x - sum(y) for x, y in zip(a, zip(*b)))
    tri = {}
    for fy in sorted({k[0] for k in d}):
        for q in (1, 2, 3):
            if (fy, 3 * q, True) in d:
                tri[fy, q] = d[fy, 3 * q, True]
        if (fy, 9, False) in d and (fy, 2) not in tri:
            tri[fy, 2] = menos(d[fy, 9, False], tri[fy, 1], tri[fy, 3])
        if (fy, 12, False) in d and (fy, 9, False) in d:
            tri[fy, 4] = menos(d[fy, 12, False], d[fy, 9, False])
        # identidade: os trimestres somam cada acumulado publicado
        for n in (6, 9, 12):
            if (fy, n, False) in d:
                soma = tuple(sum(x) for x in zip(*(tri[fy, q] for q in range(1, n // 3 + 1))))
                conferir(soma == d[fy, n, False], "trimestres não somam %d meses de %d" % (n, fy))
    return tri


def secao():
    tri = trimestres()
    ks = sorted(tri)
    conferir([a * 4 + q for a, q in ks] == list(range(ks[0][0] * 4 + ks[0][1], ks[-1][0] * 4 + ks[-1][1] + 1)), "falta trimestre")
    fim = {1: 4, 2: 7, 3: 10, 4: 1}    # mês em que o trimestre fiscal termina; o ano fiscal 2026 termina em jan/2026
    rot = ["%s/%02d" % (MESES[fim[q] - 1], (a if q == 4 else a - 1) % 100) for a, q in ks]
    eixo = [r if (len(rot) - i) % 2 else "" for i, r in enumerate(rot)]    # um rótulo sim, um não: no celular os 14 se atropelam
    var = lambda nome, unidade, v: dict(rot=nome, unidade=unidade, categorias=eixo, categoriasLongas=rot, barra=0.7, valores=True, agrupadas=True, series=[
        dict(nome="Receita faturada em Cingapura", cor=AZUL, tipo="barra", legenda=False, dados=[[str(i), x] for i, x in enumerate(v)])])
    g = dict(id="nvidia-receita-cingapura", titulo="Nvidia: receita faturada em Cingapura",
             subtitulo="Por endereço de cobrança do cliente; trimestre fiscal encerrado no mês indicado",
             fonte="Nvidia (relatórios 10-K e 10-Q) e FtM",
             nota="Endereço de cobrança não é destino: no ano fiscal encerrado em jan/25, os envios a Cingapura foram menos de 2% da receita total. "
                  "Jul/25 é o último trimestre publicado: desde out/25, a Nvidia separa a receita pela sede do cliente, sem linha para Cingapura. "
                  "Jul/22 e os trimestres encerrados em janeiro saem por diferença entre acumulados.",
             variantes=[var("US$ bilhões", "ind", [round(tri[k][0] / 1000, 3) for k in ks]),
                        var("% da receita total", "pct1", [round(100 * tri[k][0] / tri[k][1], 1) for k in ks])])
    return dict(titulo=TITULO, graficos=[g])


def main():
    if "--extrair" in sys.argv:
        extrair(sys.argv[sys.argv.index("--extrair") + 1])
    with open(SAIDA, encoding="utf-8") as f:
        doc = json.load(f)
    nova = secao()
    resto = [s for s in doc["secoes"] if s["titulo"] != TITULO]
    i = [s["titulo"] for s in resto].index(DEPOIS_DE) + 1
    doc["secoes"] = resto[:i] + [nova] + resto[i:]
    doc["atualizado"] = datetime.date.today().isoformat()
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, allow_nan=False, indent=1)
    for v in nova["graficos"][0]["variantes"]:
        print(v["rot"], list(zip(v["categoriasLongas"], (x for _, x in v["series"][0]["dados"]))))


if __name__ == "__main__":
    sys.exit(main())
