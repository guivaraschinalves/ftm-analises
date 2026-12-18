#!/usr/bin/env python3
"""
Costura a prosa de textos/*.md no JSON que já existe em dados/, sem recalcular
nada.

Uso:
    python3 scripts/aplicar_texto.py

É o que a Action roda. A diferença para o defasagem_combustiveis.py é o que
ela NÃO faz: não abre planilha, não baixa PDF da Petrobras, não consulta o
SIDRA, não precisa do cache da ANP. Roda em segundos, com a biblioteca padrão,
e por isso uma correção de vírgula nunca falha porque a ANP está fora do ar.

Os gráficos ficam como estão. Quem os atualiza é o gerador completo, rodado à
mão quando os números mudam.

O QUE ACONTECE SE AS SEÇÕES NÃO BATEREM

  O casamento é pelo TÍTULO, e a seção sem título casa pela posição. Se você
  renomear uma seção no .md, ela deixa de encontrar os gráficos dela e o
  script avisa em vez de publicar uma seção vazia. Acrescentar seção nova, ou
  reordenar, funciona: a sem gráfico nenhum simplesmente não tem com que
  casar.
"""
import io
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import texto_assunto as ta                                    # noqa: E402

# Comentários do autor, um por gráfico, à direita dele (só a análise de
# cenário). O arquivo é este:
#
#     # Comentários
#
#     ## Votos dissidentes no FOMC
#     Parágrafo do comentário, com **negrito** se precisar.
#
#     Outro parágrafo.
#
# Cada "##" é o TÍTULO do gráfico como aparece no site (ou o id dele). Apagar
# o bloco apaga o comentário.
COMENTARIOS = {"cenario-2026-10-28-fomc.json": "comentarios/cenario-2026-10-28-fomc.md",
               "cenario-2026-11-08.json": "comentarios/cenario-2026-11-08.md",
               "relatorio-wealth-2026-12.json": "comentarios/relatorio-wealth-2026-12.md"}

PARES = [("defasagem-combustiveis.md", "defasagem-combustiveis.json"),
         ("petroleo.md", "petroleo.json"),
         ("cenario-2026-10-28-fomc.md", "cenario-2026-10-28-fomc.json"),
         ("ueno-bank.md", "ueno-bank.json"),
         ("cenario-2026-11-08.md", "cenario-2026-11-08.json"),
         ("missao-global-miami.md", "missao-global-miami.json"),
         ("migracao-europa.md", "migracao-europa.json"),
         ("relatorio-wealth-2026-12.md", "relatorio-wealth-2026-12.json"),
         ("mundo-sobe-juros.md", "mundo-sobe-juros.json"),
         ("bce-boe-dezembro.md", "bce-boe-dezembro.json"),
         ("rpm-contas-externas-dezembro.md", "rpm-contas-externas-dezembro.json")]


def aplicar(nome_texto, nome_json):
    caminho = os.path.join(RAIZ, "dados", nome_json)
    with io.open(caminho, encoding="utf-8") as f:
        doc = json.load(f)
    dt = ta.ler(nome_texto)

    # os gráficos de antes, para reencontrá-los depois do texto novo
    antigos, por_posicao = {}, {}
    for i, s in enumerate(doc["secoes"]):
        por_posicao[i] = s.get("graficos", [])
        if s.get("titulo"):
            antigos[s["titulo"]] = s.get("graficos", [])

    perdidos, novas = [], []
    for i, sec in enumerate(dt["secoes"]):
        if sec["titulo"]:
            graficos = antigos.pop(sec["titulo"], None)
            if graficos is None:
                graficos = []
                novas.append(sec["titulo"])
        else:
            graficos = por_posicao.get(i, [])
        sec_nova = {"titulo": sec["titulo"], "texto": sec["texto"],
                    "fontes": sec["fontes"], "figuras": sec["figuras"],
                    "graficos": graficos}
        if sec.get("parte"):
            sec_nova["parte"] = sec["parte"]
        if i < len(doc["secoes"]):
            doc["secoes"][i] = sec_nova
        else:
            doc["secoes"].append(sec_nova)
    del doc["secoes"][len(dt["secoes"]):]

    perdidos = [t for t, g in antigos.items() if g]
    doc["assunto"] = dt["assunto"]
    erro_coment = aplicar_comentarios(doc, nome_json)

    with io.open(caminho, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))

    print("%s → %s" % (nome_texto, nome_json))
    print("  %d seções, %d gráficos preservados, %d figuras"
          % (len(doc["secoes"]),
             sum(len(s["graficos"]) for s in doc["secoes"]),
             sum(len(s.get("figuras", [])) for s in doc["secoes"])))
    if novas:
        print("  seção nova, ainda sem gráfico: %s" % "; ".join(novas))
    if perdidos:
        print("  AVISO: estes gráficos ficaram órfãos porque a seção mudou de "
              "nome: %s. Rode o gerador completo." % "; ".join(perdidos),
              file=sys.stderr)
        return 1
    return erro_coment


def ler_comentarios(caminho):
    """{título ou id do gráfico: texto}."""
    out, atual, linhas = {}, None, []
    def fecha():
        if atual is not None:
            out[atual] = "\n".join(linhas).strip()
    with io.open(caminho, encoding="utf-8") as f:
        for linha in f:
            linha = linha.rstrip("\n")
            if linha.startswith("## "):
                fecha()
                atual, linhas = linha[3:].strip(), []
            elif linha.startswith("# "):
                continue
            elif atual is not None:
                linhas.append(linha)
    fecha()
    return {k: re.sub(r"\n{3,}", "\n\n", v) for k, v in out.items() if v}


def aplicar_comentarios(doc, nome_json):
    if nome_json not in COMENTARIOS:
        doc.pop("comentarios", None)
        return 0
    # o site escreve neste arquivo (pela API do GitHub), então ele vai no JSON
    doc["comentarios"] = "textos/" + COMENTARIOS[nome_json]
    caminho = os.path.join(RAIZ, "textos", COMENTARIOS[nome_json])
    coment = ler_comentarios(caminho) if os.path.exists(caminho) else {}
    graficos = [g for s in doc["secoes"] for g in s.get("graficos", [])]
    usados = set()
    for g in graficos:
        txt = coment.get(g.get("titulo")) or coment.get(g.get("id"))
        if txt:
            g["comentario"] = txt
            usados.update(k for k in (g.get("titulo"), g.get("id")) if k in coment)
        else:
            g.pop("comentario", None)
    sobra = [k for k in coment if k not in usados]
    print("  %d comentários" % (len(coment) - len(sobra)))
    if sobra:
        print("  AVISO: comentário sem gráfico com esse título: %s. Os títulos são: %s"
              % ("; ".join(sobra), "; ".join(g["titulo"] for g in graficos)), file=sys.stderr)
        return 1
    return 0


def main():
    erros = sum(aplicar(t, j) for t, j in PARES)
    raise SystemExit(1 if erros else 0)


if __name__ == "__main__":
    main()
