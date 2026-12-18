"""Extrai o JBA TIBOR (iene, 3 meses) diário dos PDFs da JBA TIBOR Administration para tibor-3m.csv.

Os PDFs anuais (JAPANESEYENAAAA.pdf, em https://www.jbatibor.or.jp/rate/log.html) trazem um dia por linha com
os prazos publicados: até março de 2019, 1 semana, 1, 2, 3, 6 e 12 meses (6 números); depois, sem o de 2 meses
(5 números). O PDF do dia (JAPANESEYENTIBORAAMMDD.pdf, em https://www.jbatibor.or.jp/english/rate/) traz o mês
corrente e completa o ano. Precisa de pypdf (fora da biblioteca padrão), por isso fica em insumos:

    /tmp/pdfvenv/bin/python -I extrair_tibor.py PDF [PDF ...]
"""
import csv
import os
import re
import sys

import pypdf

dias = {}
for arq in sys.argv[1:]:
    for pag in pypdf.PdfReader(arq).pages:
        for linha in pag.extract_text().splitlines():
            m = re.match(r"^(\d{4})/(\d\d)/(\d\d) ((?:-?\d+\.\d+ ?)+)$", linha.strip())
            if not m:
                continue
            v = [float(x) for x in m.group(4).split()]
            if len(v) not in (5, 6):
                raise SystemExit("linha com %d prazos: %s" % (len(v), linha))
            dia = "%s-%s-%s" % m.group(1, 2, 3)
            tres = v[3] if len(v) == 6 else v[2]
            if dia in dias and dias[dia] != tres:
                raise SystemExit("%s aparece com dois valores: %s e %s" % (dia, dias[dia], tres))
            dias[dia] = tres
saida = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tibor-3m.csv")
with open(saida, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["data", "tibor_3m"])
    for d in sorted(dias):
        w.writerow([d, "%.5f" % dias[d]])
print("%d dias, de %s a %s" % (len(dias), min(dias), max(dias)))
