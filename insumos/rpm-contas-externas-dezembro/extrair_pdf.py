"""Extrai o texto dos PDFs do Relatório de Política Monetária de dezembro de 2026
(BCB, 17/12/2026) para os .txt desta pasta, que scripts/rpm_contas_externas_dezembro.py lê.
Precisa de pypdf (fora do projeto: python3 -m venv /tmp/pdfvenv && /tmp/pdfvenv/bin/pip install pypdf).

Uso: /tmp/pdfvenv/bin/python -I insumos/rpm-contas-externas-dezembro/extrair_pdf.py PASTA_DOS_PDFS

PDFs (https://www.bcb.gov.br/publicacoes/rpm):
  rpm202612p.pdf     relatório inteiro          -> rpm.txt
  rpm202612b1p.pdf   boxe do QPC (distribuições) -> boxe-qpc.txt
  rpm202612b2p.pdf   boxe do PIB                 -> boxe-pib.txt
  rpm202612b4p.pdf   boxe das contas externas    -> boxe-contas-externas.txt

E a nota de estatísticas do setor externo de novembro (18/12/2026):
  202612_Texto_de_estatisticas_do_setor_externo.pdf -> nota-setor-externo.txt
  (https://www.bcb.gov.br/content/estatisticas/hist_estatisticassetorexterno/)
"""
import os
import sys

import pypdf

AQUI = os.path.dirname(os.path.abspath(__file__))
ARQS = {"rpm202612p.pdf": "rpm.txt", "rpm202612b1p.pdf": "boxe-qpc.txt",
        "rpm202612b2p.pdf": "boxe-pib.txt", "rpm202612b4p.pdf": "boxe-contas-externas.txt",
        "202612_Texto_de_estatisticas_do_setor_externo.pdf": "nota-setor-externo.txt"}

pasta = sys.argv[1]
for pdf, txt in ARQS.items():
    r = pypdf.PdfReader(os.path.join(pasta, pdf))
    with open(os.path.join(AQUI, txt), "w", encoding="utf-8") as f:
        for i, p in enumerate(r.pages, 1):
            f.write("=== página %d ===\n" % i)
            f.write(p.extract_text() + "\n")
    print(pdf, "->", txt, len(r.pages), "páginas")
