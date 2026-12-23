/* FtM Análises — desenha os gráficos de cada assunto no estilo dos slides do FtM.
 *
 * Mesmo motor do ftm-dados: tudo vira SVG com as cores em atributos (nada de
 * CSS dentro do SVG), então o mesmo desenho serve para a tela, para o SVG
 * baixado e para o PNG (que serializa o SVG num canvas por cima da imagem de
 * fundo).
 *
 * Os dados já chegam prontos: as contas ficam nos scripts de cada assunto
 * (scripts/gave.py e afins).
 *
 * O mesmo desenho serve para o cartão da página e para o visor (um gráfico só,
 * grande, com tela cheia e anotação à mão por cima, num <canvas>).
 */
(function () {
  "use strict";

  var NS = "http://www.w3.org/2000/svg";
  var FONT = "Calibri, Carlito, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif";
  var MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
  var MESES_LONGOS = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto",
    "Setembro", "Outubro", "Novembro", "Dezembro"];

  var NOTAS_MOODYS = ["Aaa", "Aa1", "Aa2", "Aa3", "A1", "A2", "A3", "Baa1", "Baa2", "Baa3", "Ba1", "Ba2", "Ba3",
                      "B1", "B2", "B3", "Caa1", "Caa2", "Caa3", "Ca", "C"];
  // a mesma régua na notação de S&P e Fitch (AAA = 21, BBB− = 12)
  var NOTAS_SP = ["AAA", "AA+", "AA", "AA\u2212", "A+", "A", "A\u2212", "BBB+", "BBB", "BBB\u2212", "BB+", "BB", "BB\u2212",
                  "B+", "B", "B\u2212", "CCC+", "CCC", "CCC\u2212", "CC", "C"];

  var PALETAS = {
    dark: {
      texto: "#ffffff", eixo: "#ffffff", suave: "rgba(255,255,255,.78)", grade: "rgba(255,255,255,.09)",
      zero: "rgba(255,255,255,.85)", logo: "#a3a3a3", bg: "#000000",
      tipBg: "rgba(0,0,0,.9)", tipBorda: "rgba(255,255,255,.3)", fundo: "assets/fundo.jpg"
    },
    light: {
      texto: "#1b1f23", eixo: "#30363d", suave: "#5b6570", grade: "#e3e6e9",
      zero: "#4a525a", logo: "#595959", bg: "#ffffff",
      tipBg: "rgba(255,255,255,.96)", tipBorda: "#b9c1c9", fundo: null
    }
  };

  var LAYOUTS = {
    wide: {
      W: 1920, H: 1080, x0: 108, y1: 945, rotuloX: 14,
      titulo: { x: 35, y: 66, fs: 40, max: 1600 }, sub: { x: 36, y: 104, fs: 24, max: 1600 },
      logo: { x: 1712, y: 20, w: 180 }, legenda: { y: 181, fs: 24, passo: 40, colunas: 5, larguraCol: 318 },
      tick: 24, xlab: 22, xRot: -45, rotulo: 26, fonte: { x: 1905, y: 1070, fs: 16 },
      tip: 22, linha: 7, eixoDuplo: true
    },
    narrow: vertical(1350, 0, 0)
  };

  // Layout em pé (largura 1080). topo/base = margem livre para a interface do
  // Instagram nos Stories (o gráfico fica dentro da área segura).
  function vertical(H, topo, base) {
    var b = H - base;
    return {
      W: 1080, H: H, x0: 96, y1: b - 160, rotuloX: 12,
      titulo: { x: 30, y: topo + 150, fs: 48, max: 1020 }, sub: { x: 31, y: topo + 196, fs: 28, max: 1020 },
      logo: { x: 860, y: topo + 26, w: 190 }, legenda: { y: 0, fs: 28, passo: 42, colunas: 2, larguraCol: 505 },
      tick: 30, xlab: 27, xRot: -60, rotulo: 30, fonte: { x: 1060, y: b - 14, fs: 22 },
      tip: 30, linha: 7, eixoDuplo: false
    };
  }

  // meia lâmina em pé (960 × 1080 na apresentação): o terceiro gráfico de um slide com três
  var LAYOUT_ALTO = Object.assign({}, LAYOUTS.wide, {
    W: 1440, H: 1620, y1: 1620 - 135,
    titulo: { x: 35, y: 66, fs: 40, max: 1180 }, sub: { x: 36, y: 104, fs: 24, max: 1180 },
    logo: { x: 1440 - 208, y: 20, w: 180 }, fonte: { x: 1425, y: 1610, fs: 16 },
    legenda: { y: 181, fs: 24, passo: 40, colunas: 3, larguraCol: 440 }
  });

  // Tamanhos para baixar. escala = quantas vezes os pixels do layout (o desenho
  // é vetorial, então 2× sai nítido, não esticado).
  var TAMANHOS = [
    { id: "slide", nome: "Apresentação 16:9", layout: LAYOUTS.wide, escala: 2 },
    { id: "ig-4x5", nome: "Instagram feed 4:5", layout: LAYOUTS.narrow, escala: 2 },
    { id: "ig-3x4", nome: "Instagram feed 3:4", layout: vertical(1440, 0, 0), escala: 2 },
    { id: "ig-1x1", nome: "Instagram quadrado 1:1", layout: vertical(1080, 0, 0), escala: 2 },
    { id: "ig-story", nome: "Instagram Stories 9:16", layout: vertical(1920, 250, 340), escala: 2 }
  ];

  var cartoes = [];
  // Um arquivo por assunto. Cada um traz assunto, fonte, data de referência,
  // uma apresentação e as suas seções; um que faltar é só ignorado. A ordem
  // aqui é a ordem da página.
  // A ordem aqui é a da página inicial e do índice, e também a do ftm.app.br
  // (o montar_protegido.py do lps-ftm lê esta lista). Assuntos do mesmo
  // "grupo" ficam juntos; dentro do grupo, o mais recente primeiro. Os grupos:
  // Análise de Cenário (os relatórios e lives, por data), O Ciclo Econômico
  // (Gave, que se atualiza sozinho), Eventos e Análises Variadas.
  var FONTES = ["dados/rpm-contas-externas-dezembro.json", "dados/bce-boe-dezembro.json", "dados/mundo-sobe-juros.json", "dados/cenario-2026-12-09-fomc.json", "dados/relatorio-wealth-2026-12.json", "dados/leituras-de-ciclo.json",
                "dados/cenario-2026-11-08.json", "dados/cenario-2026-10-28-fomc.json",
                "dados/gave.json",
                "dados/missao-global-miami.json",
                "dados/impostos-empresas-eua.json", "dados/lula-12-anos.json", "dados/china-shock-uk.json", "dados/gasto-publico.json", "dados/migracao-europa.json", "dados/ministros-fazenda.json",
                "dados/petroleo.json", "dados/argentina.json", "dados/orcamento-2027.json",
                "dados/midterms-2026.json", "dados/ueno-bank.json", "dados/eleicoes.json",
                "dados/defasagem-combustiveis.json"];
  // Uma página pode pedir outros arquivos: <body data-fontes="dados/x.json">.
  if (document.body && document.body.getAttribute("data-fontes")) {
    FONTES = document.body.getAttribute("data-fontes").split(/\s*,\s*/);
  }
  // ---------- os dois endereços e o portão ----------
  // O mesmo app.js roda em guivaraschinalves.github.io/ftm-analises (aberto) e
  // em ftm.app.br/interno/analises (assinante). Lá, o index.html traz
  // data-manifesto="protegido/fontes.json": a lista das análises e os próprios
  // dados moram em protegido/, que o Caddy só entrega com o token do portão
  // (o mesmo do Follow the News e do /interno/dados). Este portão é a porta de
  // entrada; a fechadura é o Caddy. "?gate=1" liga o portão fora do domínio,
  // para testar.
  var GATE = {
    ligado: location.hostname === "ftm.app.br" || /[?&]gate=1(&|$)/.test(location.search),
    chave: "ftn_access",
    // sem token válido, a porta leva à mesa, que devolve a pessoa a esta página
    mesa: "/interno/noticias-diarias?volta=/interno/analises/"
  };
  var MANIFESTO = document.body && document.body.getAttribute("data-manifesto");
  // "Em produção" (só no ftm.app.br): análises que ainda não foram liberadas
  // aos assinantes, numa pasta que o servidor só entrega aos e-mails adm. Para
  // os outros a resposta é 403 e a página segue sem a seção, sem perder o login.
  // A pasta no servidor continua se chamando rascunhos/ (data-rascunhos).
  var RASCUNHOS = document.body && document.body.getAttribute("data-rascunhos");
  var GRUPO_PRODUCAO = "Em produção";
  function tokenSalvo() {
    try { return localStorage.getItem(GATE.chave) || null; } catch (e) { return null; }
  }
  function esquecerToken() {
    try { localStorage.removeItem(GATE.chave); } catch (e) {}
  }

  var docs = [], atual = 0;
  var IMAGENS = {};     // {caminho: "data:image/jpeg;base64,…"} (a nota do real), embutida para o PNG baixado
  var logoSvg = null;   // {viewBox, nos}

  // ---------- utilidades ----------
  function el(nome, attrs, filhos) {
    var n = document.createElementNS(NS, nome);
    for (var k in attrs) if (attrs[k] !== null && attrs[k] !== undefined) n.setAttribute(k, attrs[k]);
    (filhos || []).forEach(function (f) { n.appendChild(f); });
    return n;
  }
  function texto(conteudo, attrs) {
    var t = el("text", Object.assign({ "font-family": FONT }, attrs));
    t.textContent = conteudo;
    return t;
  }
  function html(tag, attrs, filhos) {
    var n = document.createElement(tag);
    for (var k in (attrs || {})) {
      if (k === "texto") n.textContent = attrs[k];
      else n.setAttribute(k, attrs[k]);
    }
    (filhos || []).forEach(function (f) { n.appendChild(f); });
    return n;
  }
  // Prosa vinda do arquivo de dados. Aceita duas marcações, e só duas: linha
  // em branco separa parágrafo, **assim** fica em negrito. É o suficiente para
  // definir um termo técnico no meio da explicação sem o texto virar um bloco
  // só — e não é Markdown, para não abrir a porta a HTML vindo do arquivo.
  // Usada na apresentação do assunto, no texto da seção e na nota do gráfico.
  function paragrafos(txt, classe) {
    if (!txt) return [];
    return String(txt).split(/\n\s*\n/).map(function (paragrafo) {
      return LISTA.test(paragrafo) ? lista(paragrafo, classe)
                                   : paragrafo1(paragrafo, classe);
    });
  }

  // Um bloco cujas linhas todas comecam por "- " vira lista. Dois espacos
  // antes do traco aninham um nivel. Serve ao esqueleto de uma secao ainda em
  // rascunho, e ao texto final que precise de uma enumeracao — negrito e
  // citacao continuam valendo dentro de cada item.
  var LISTA = /^\s*-\s+\S/;
  function lista(bloco, classe) {
    var raiz = html("ul", { "class": classe ? classe + " lista" : "lista" });
    var dentro = null;
    bloco.split(/\n/).forEach(function (linha) {
      var m = /^(\s*)-\s+(.*)$/.exec(linha);
      if (!m) return;
      var item = html("li");
      m[2].split(/\*\*/).forEach(function (pedaco, i) {
        if (pedaco) trecho(pedaco, i % 2 === 1, item);
      });
      if (m[1].length >= 2) {
        if (!dentro) {
          dentro = html("ul");
          (raiz.lastChild || raiz).appendChild(dentro);
        }
        dentro.appendChild(item);
      } else {
        dentro = null;
        raiz.appendChild(item);
      }
    });
    return raiz;
  }
  // "[trecho](fonte:id)" marca de onde veio a informação. O trecho fica
  // sublinhado e a fonte vai para a margem na altura dele, ligada por uma
  // linha. A marcação é tratada ANTES do negrito, e o que sobra de cada
  // pedaço continua passando pelo **negrito** normalmente.
  // Linhas de dados mais grossas na Missão (pedido dele em 16/11/2026: +20% e depois mais 10%,
  // 1,2 x 1,1); eixos, grades, legenda e o resto ficam como estão.
  // Na Missão, linha azul some no fundo azul-escuro (pedido do chefe, 16/11/2026): a linha azul
  // vira azul claro e a azul clara vira verde, como no varejo ampliado. Só linhas (barras não
  // mudam). Se o recorte já tem linha verde e azul clara, ele fica como está, para não repetir cor.
  var LINHA_CLARA = { "#4F81BD": "#8EB4E3", "#8EB4E3": "#9BBB59" };
  function clarearLinhasAzuis(g) {
    if (g._linhasClaras || g.coresOriginais) return;
    g._linhasClaras = true;
    function ehLinha(x) { return x && typeof x.cor === "string" && x.tipo !== "barra" && x.tipo !== "faixa"; }
    function recorte(series) {
      if (!series) return;
      var linhas = series.filter(ehLinha), cores = linhas.map(function (x) { return x.cor.toUpperCase(); });
      var temVerde = cores.indexOf("#9BBB59") >= 0, temClaro = cores.indexOf("#8EB4E3") >= 0;
      linhas.forEach(function (x) {
        var c = x.cor.toUpperCase();
        // azul claro só vira verde se não houver verde; azul só vira azul claro se o azul claro sair
        if (c === "#8EB4E3" && !temVerde) x.cor = LINHA_CLARA[c];
        else if (c === "#4F81BD" && (!temClaro || !temVerde)) x.cor = LINHA_CLARA[c];
      });
    }
    if (g.variantes) g.variantes.forEach(function (v) { recorte(v.series || g.series); });
    recorte(g.series);
  }
  function espessuraDaLinha(w) {
    return document.documentElement.getAttribute("data-marca") === "missao" ? w * 1.32 : w;
  }
  var MARCA_CITA = /\[([^\]]+)\]\(fonte:([\w-]+)\)/g;

  // O negrito é resolvido ANTES da citação, e não ao contrário: o ** alterna
  // um estado que vale para o parágrafo inteiro, então "**[x](fonte:y)**"
  // precisa fechar o negrito no ** de fora. Processar a citação primeiro
  // quebrava o par e pintava o resto do parágrafo de negrito.
  function trecho(texto, forte, destino) {
    var fim = 0, m;
    MARCA_CITA.lastIndex = 0;
    var por = function (t, fonte) {
      if (!t) return;
      var no = forte ? html("b", { texto: t }) : document.createTextNode(t);
      if (!fonte) return destino.appendChild(no);
      var marca = html("span", { "class": "cita", "data-fonte": fonte });
      marca.appendChild(no);
      destino.appendChild(marca);
    };
    while ((m = MARCA_CITA.exec(texto)) !== null) {
      por(texto.slice(fim, m.index), null);
      por(m[1], m[2]);
      fim = m.index + m[0].length;
    }
    por(texto.slice(fim), null);
  }
  function paragrafo1(paragrafo, classe) {
    var p = html("p", { "class": classe });
    paragrafo.split(/\*\*/).forEach(function (pedaco, i) {
      if (pedaco) trecho(pedaco, i % 2 === 1, p);
    });
    return p;
  }

  // Imagem no meio do texto. Um parágrafo que seja só "[figura:nome]" vira a
  // figura de mesmo id declarada na seção — é assim que uma tabela da Abicom
  // entra entre dois parágrafos, e não num amontoado no fim.
  var MARCA_FIGURA = /^\[figura:([\w-]+)\]$/;
  // "youtube:ID@inicio-fim" (segundos) no lugar do arquivo vira o player do
  // YouTube só naquele trecho: começa em `inicio` e para em `fim`.
  var MARCA_YOUTUBE = /^youtube:([\w-]{11})(?:@(\d+)-(\d+))?$/;
  function figura(f) {
    var fig = html("figure", { "class": "figura" });
    var yt = String(f.arquivo || "").match(MARCA_YOUTUBE);
    if (yt) {
      var q = "?rel=0&modestbranding=1&playsinline=1" + (yt[2] ? "&start=" + yt[2] + "&end=" + yt[3] : "");
      fig.className = "figura figura-video";
      // aberto do disco (o HTML avulso), o YouTube recusa o player embutido:
      // vira a miniatura, que abre o trecho no YouTube
      if (location.protocol === "file:") {
        fig.appendChild(html("a", {
          "class": "figura-video-quadro figura-video-capa", target: "_blank", rel: "noopener noreferrer",
          href: "https://www.youtube.com/watch?v=" + yt[1] + (yt[2] ? "&t=" + yt[2] + "s" : ""),
          title: "Assistir no YouTube"
        }, [html("img", { src: "https://i.ytimg.com/vi/" + yt[1] + "/hqdefault.jpg", alt: f.legenda || "", loading: "lazy" }),
            html("span", { "class": "figura-video-play", "aria-hidden": "true" })]));
      } else
      fig.appendChild(html("div", { "class": "figura-video-quadro" }, [html("iframe", {
        src: "https://www.youtube-nocookie.com/embed/" + yt[1] + q,
        title: f.legenda || "Vídeo", loading: "lazy", allowfullscreen: "",
        referrerpolicy: "strict-origin-when-cross-origin",
        allow: "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
      })]));
    } else {
      var quadro = html("div", { "class": "figura-imagem" }, [html("img", {
        src: f.arquivo, alt: f.legenda || "", loading: "lazy"
      })]);
      // "Apresentar daqui" no canto da imagem: abre a apresentação nesta lâmina
      // (o CSS só mostra o botão nas análises em artigo, as que se apresentam)
      var bAp = html("button", { type: "button", "class": "visor-btn figura-apresentar",
                                 title: "Apresentar em slides a partir desta imagem" });
      bAp.innerHTML = '<svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor" aria-hidden="true">' +
        '<path d="M7 4.5v15l12-7.5z"/></svg>';
      bAp.appendChild(html("span", { texto: "Apresentar daqui" }));
      bAp.addEventListener("click", function () {
        var ss = slidesDaPagina();
        for (var j = 0; j < ss.length; j++) if (ss[j].fig === fig) { abrirApresentacao(j); return; }
      });
      quadro.appendChild(bAp);
      fig.appendChild(quadro);
    }
    var legenda = html("figcaption", {});
    if (f.legenda) legenda.appendChild(document.createTextNode(f.legenda + " "));
    if (f.fonte) {
      var credito = f.url
        ? html("a", { href: f.url, target: "_blank", rel: "noopener noreferrer", texto: f.fonte })
        : html("span", { texto: f.fonte });
      legenda.appendChild(html("span", { "class": "figura-fonte" }, [credito]));
    }
    fig.appendChild(legenda);
    return fig;
  }

  // Prosa e figuras na ordem em que o texto pede.
  function blocos(txt, classe, figuras) {
    var porId = {};
    (figuras || []).forEach(function (f) { porId[f.id] = f; });
    return String(txt || "").split(/\n\s*\n/).filter(Boolean).map(function (b) {
      var m = b.trim().match(MARCA_FIGURA);
      if (m && porId[m[1]]) return figura(porId[m[1]]);
      return LISTA.test(b) ? lista(b, classe) : paragrafo1(b, classe);
    });
  }

  function tema() { return document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark"; }

  var medidor = document.createElement("canvas").getContext("2d");
  function largura(str, fs, estilo) {
    medidor.font = (estilo || "normal") + " " + fs + "px " + FONT;
    return medidor.measureText(str).width;
  }
  function corpoQueCabe(str, fsMax, disponivel, estilo) {
    return Math.min(fsMax, disponivel / largura(str, 100, estilo) * 100);
  }

  var nfCache = {};
  function nf(casas) {
    if (!nfCache[casas]) {
      nfCache[casas] = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
    }
    return nfCache[casas];
  }
  var NF_ATE2 = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });
  function pct(v, casas) { return nf(casas === undefined ? 2 : casas).format(v) + "%"; }

  // Como cada gráfico escreve os seus números: no eixo (curto) e no valor
  // cheio (rótulo do último ponto e caixa do mouse). "%" é o padrão.
  // casas do eixo conforme o passo da grade: numa janela curta (7,0% a 9,5%) o
  // eixo sem decimal repetiria "7%, 8%, 8%, 9%"
  function casasDoPasso(p) {
    // as casas que o passo pede: 20 → 0, 1,6 → 1, 0,25 → 2
    p = Math.abs(p || 1);
    for (var c = 0; c < 2; c++) {
      if (Math.abs(p * Math.pow(10, c) - Math.round(p * Math.pow(10, c))) < 1e-6) return c;
    }
    return 2;
  }
  var UNIDADES = {
    // diferença entre dois partidos em pontos percentuais, com sinal
    margem: { eixo: function (v) { return nf(0).format(v); },
              valor: function (v) { return (v > 0 ? "+" : "") + nf(0).format(v); } },
    // dólares: inteiros (prestação) e centavos abaixo de US$ 1 (escala log do bitcoin)
    usd: { eixo: function (v) { var a = Math.abs(v); return "US$ " + (a > 0 && a < 1 ? nf(2).format(v) : nf(0).format(v)); },
           valor: function (v) { var a = Math.abs(v); return "US$ " + (a > 0 && a < 100 && Math.abs(v - Math.round(v)) > 1e-6 ? nf(2).format(v) : nf(0).format(v)); } },
    "usd-mil": { eixo: function (v) { return nf(0).format(v); }, valor: function (v) { return "US$ " + nf(0).format(v) + " mil"; } },
    // contagem (cadeiras, eleições): número inteiro, sem unidade
    n: { eixo: function (v) { return nf(0).format(v); }, valor: function (v) { return nf(0).format(v); } },
    // graus Celsius com sinal (anomalia de temperatura do Pacífico: El Niño)
    oc: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v) + "°"; },
          valor: function (v) { return (v > 0 ? "+" : "") + nf(2).format(v) + " °C"; } },
    // número-índice (volume de vendas, 2022 = 100; índices de confiança)
    ind: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); }, valor: function (v) { return nf(1).format(v); } },
    "%": { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v) + "%"; },
           valor: function (v) { return pct(v, 2); } },
    // variação de uma casa (rankings de alta e queda)
    pct1: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v) + "%"; },
            valor: function (v) { return pct(v, 1); } },
    bi: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
          valor: function (v) { return "R$ " + nf(1).format(v) + " bi"; } },
    // guarani em trilhões (balanço de banco paraguaio): "₲ 16,85 tri"
    "gs-tri": { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
                valor: function (v) { return "₲ " + nf(2).format(v) + " tri"; } },
    anos: { eixo: function (v, passo) { return nf(Math.max(1, casasDoPasso(passo))).format(v); },
            valor: function (v) { return nf(2).format(v) + " anos"; } },
    anos1: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
             valor: function (v) { return nf(1).format(v) + " anos"; } },
    // desvio-padrão: o tamanho do movimento medido na régua do próprio ano
    dp: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
          valor: function (v) { return nf(2).format(v) + " dp"; } },
    // razão entre duas medidas (volatilidade depois ÷ antes)
    // número com duas casas (escala de −2 a 2 da Pesquisa Trimestral de Condições de Crédito)
    n2: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); }, valor: function (v) { return nf(2).format(v); } },
    // número com três casas (IDH, de 0 a 1)
    n3: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); }, valor: function (v) { return nf(3).format(v); } },
    x: { eixo: function (v, passo) { return nf(Math.max(1, casasDoPasso(passo))).format(v); },
         valor: function (v) { return nf(2).format(v) + "\u00d7"; } },
    // reais por litro: preço de combustível, onde o centavo é a unidade que
    // o leitor reconhece
    "R$/l": { eixo: function (v, passo) { return "R$ " + nf(casasDoPasso(passo)).format(v); },
              valor: function (v) { return "R$ " + nf(2).format(v); } },
    // volume de combustível: o eixo fica só com o número, e a unidade vai no
    // subtítulo; no valor cheio ela aparece, porque ali não há contexto
    "mil m³": { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
                    valor: function (v) { return nf(0).format(v) + " mil m³"; } },
    // comércio exterior em bilhões de dólares, e índice (IC-Br, dez/2005 = 100)
    // bilhões de dólares sem casa decimal, para o número em cima de cada coluna caber
    "usd-bi0": { eixo: function (v, passo) { return "US$ " + nf(casasDoPasso(passo)).format(v); },
                 valor: function (v) { return "US$ " + nf(0).format(v); } },
    // nota de crédito da Moody's: o valor é 21 − posição na escala (Aaa = 21,
    // Baa3 = 12, C = 1), para a nota melhor ficar em cima; eixo e caixa do
    // mouse mostram o nome da nota (arredondado: o desvio que separa linhas
    // na mesma nota não aparece)
    "moodys": { eixo: function (v) { return NOTAS_MOODYS[21 - Math.round(v)] || ""; },
                valor: function (v) { return NOTAS_MOODYS[21 - Math.round(v)] || ""; } },
    "usd-bi": { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
                valor: function (v) { return "US$ " + nf(1).format(v) + " bi"; } },
    // libras (Reino Unido): bilhões com uma casa e milhões sem casa
    "gbp-bi": { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
                valor: function (v) { return "£ " + nf(1).format(v) + " bi"; } },
    // euros (União Europeia): bilhões com uma casa
    "eur-bi": { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
                valor: function (v) { return "\u20ac " + nf(1).format(v) + " bi"; } },
    "gbp-mi": { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
                valor: function (v) { return "£ " + nf(0).format(v) + " mi"; } },
    // nota de S&P e Fitch na mesma régua da Moody's (BBB− = Baa3 = 12)
    "nota-sp": { eixo: function (v) { return NOTAS_SP[21 - Math.round(v)] || ""; },
                 valor: function (v) { return NOTAS_SP[21 - Math.round(v)] || ""; } },
    // do ftm-dados (SpaceX e Anthropic): duas casas para o passo pequeno da
    // cascata, bilhões que viram trilhões, % sem casas e múltiplo com uma casa
    "usd-bi2": { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
                 valor: function (v) { return "US$ " + nf(2).format(v) + " bi"; } },
    "usd-bi-tri": { eixo: function (v) { return nf(0).format(v); },
                    valor: function (v) {
                      return Math.abs(v) >= 1000 ? "US$ " + NF_ATE2.format(v / 1000) + " tri" : "US$ " + nf(0).format(v) + " bi";
                    } },
    pct0: { eixo: function (v) { return nf(0).format(v) + "%"; }, valor: function (v) { return nf(0).format(v) + "%"; } },
    // razão com duas casas (crédito ÷ poupança), como no ftm-dados
    "x2": { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v) + "x"; }, valor: function (v) { return nf(2).format(v) + "x"; } },
    x1: { eixo: function (v) { return nf(0).format(v) + "x"; }, valor: function (v) { return nf(1).format(v) + "x"; } },
    pts: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
           valor: function (v) { return nf(1).format(v); } },
    // petróleo e derivados em mil barris por dia; contribuição em pontos percentuais
    kbd: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
           valor: function (v) { return nf(0).format(v) + " mil b/d"; } },
    // pontos-base (contribuição de um item pequeno, onde 0,03 p.p. não diz nada)
    pb: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
          valor: function (v) { return nf(1).format(v) + " pb"; } },
    // milhares (vagas, pedidos de seguro-desemprego) e horas por semana
    mil: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
           valor: function (v) { return nf(0).format(v) + " mil"; } },
    h: { eixo: function (v, passo) { return nf(Math.max(1, casasDoPasso(passo))).format(v); },
         valor: function (v) { return nf(1).format(v) + " h"; } },
    h0: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
          valor: function (v) { return nf(0).format(v) + " h"; } },
    "int": { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
             valor: function (v) { return nf(0).format(v); } },
    pp: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
          valor: function (v) { return nf(2).format(v) + " p.p."; } },
    pp1: { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
           valor: function (v) { return nf(1).format(v) + " p.p."; } },
    votos: { eixo: function (v, passo) { return nf(0).format(Math.abs(v)); },
             valor: function (v) { var n = Math.abs(v); return nf(0).format(n) + (n === 1 ? " voto" : " votos"); } },
    "usd-tri": { eixo: function (v, passo) { return v === 0 ? "0" : "US$ " + nf(casasDoPasso(passo)).format(v) + " tri"; },
                 valor: function (v) { return "US$ " + nf(2).format(v) + " tri"; } },
    "usd-bbl": { eixo: function (v, passo) { return nf(casasDoPasso(passo)).format(v); },
                 valor: function (v) { return "US$ " + nf(2).format(v) + "/barril"; } },
    // câmbio: reais por dólar, com centavos ("R$ 5,49")
    brl: { eixo: function (v, passo) { return nf(Math.max(2, casasDoPasso(passo))).format(v); },
           valor: function (v) { return "R$ " + nf(2).format(v); } },
    // yuans por dólar
    cny: { eixo: function (v, passo) { return nf(Math.max(1, casasDoPasso(passo))).format(v); },
           valor: function (v) { return "\u00a5 " + nf(2).format(v); } }
  };
  function unidade(g) { return UNIDADES[g.unidade] || UNIDADES["%"]; }
  // a série pode ter unidade própria (a que vai no eixo da direita, quando o
  // gráfico tem "eixoDireita"): vale para o rótulo do último ponto e a caixa
  function unidadeDe(g, s) { return (s && UNIDADES[s.unidade]) || unidade(g); }

  function idxMes(m) { var p = m.split("-"); return (+p[0]) * 12 + (+p[1] - 1); }
  // eixo diário: o índice é o dia corrido (UTC, para não pegar fuso nem horário de verão)
  function idxDia(iso) { var p = iso.split("-"); return Math.round(Date.UTC(+p[0], +p[1] - 1, +p[2]) / 86400000); }
  function dataDeIdx(i) { return new Date(i * 86400000); }
  // eixo intradiário: o índice é o bloco de 15 minutos. A chave é a hora de
  // Nova York escrita por extenso ("2026-09-16T14:00") e lida como se fosse
  // UTC — o que importa é o espaçamento, e assim o rótulo sai direto da chave,
  // sem conta de fuso no navegador. (Na virada do horário de verão americano a
  // hora repetida some: o script grava uma chave só.)
  var BLOCO = 900000;
  function idxIntra(k) {
    var p = k.split("T"), d = p[0].split("-"), h = (p[1] || "00:00").split(":");
    return Math.round(Date.UTC(+d[0], +d[1] - 1, +d[2], +h[0], +h[1]) / BLOCO);
  }
  function dataDeIdxIntra(i) { return new Date(i * BLOCO); }
  function hhmm(d) { return d.getUTCHours() + "h" + ("0" + d.getUTCMinutes()).slice(-2); }
  function mesDeIdx(i) { return Math.floor(i / 12) + "-" + ("0" + (i % 12 + 1)).slice(-2); }
  function rotuloMesCurto(i) { return MESES[i % 12] + "/" + String(Math.floor(i / 12)).slice(-2); }
  function rotuloMesLongo(i) { return MESES_LONGOS[i % 12] + " de " + Math.floor(i / 12); }

  // Eixo X: normalmente é o tempo (um passo por mês); com "categorias" no
  // gráfico, é uma lista de rótulos (o acumulado do cronograma de vencimentos).
  function idxDe(g, chave) {
    return g.categorias ? +chave : g.intradiario ? idxIntra(chave) : g.diario ? idxDia(chave) : idxMes(chave);
  }
  function rotuloX(g, i, longo) {
    // categoriasLongas: o rótulo por extenso da caixa do mouse (o eixo usa o curto)
    if (g.categorias) return (longo && g.categoriasLongas ? g.categoriasLongas[i] : g.categorias[i]) || "";
    if (g.intradiario) {
      var t = dataDeIdxIntra(i), dia = t.getUTCDate(), mes = t.getUTCMonth();
      if (!longo) return dia + "/" + ("0" + (mes + 1)).slice(-2);
      return dia + " de " + MESES_LONGOS[mes].toLowerCase() + ", " + hhmm(t);
    }
    if (g.diario) {
      var d = dataDeIdx(i);
      if (!longo) return MESES[d.getUTCMonth()] + "/" + String(d.getUTCFullYear()).slice(-2);
      return d.getUTCDate() + " de " + MESES_LONGOS[d.getUTCMonth()].toLowerCase() + " de " + d.getUTCFullYear();
    }
    return longo ? rotuloMesLongo(i) : rotuloMesCurto(i);
  }
  // Quantos passos do eixo cabem num ano — o que separa "mês" de "dia" nas
  // contas de período (Tudo / 10 anos / 5 anos…).
  function passosPorAno(g) { return g.intradiario ? 365.25 * 96 : g.diario ? 365.25 : 12; }

  // Um cartão pode ter variantes (agência, moeda, "% ou R$"…): o gráfico que
  // vale é a base com a variante escolhida por cima. O objeto fica guardado
  // para as séries manterem a identidade entre desenho e interação.
  // os passos de um gráfico com "revelar": cada índice do eixo com dado, em ordem
  function passosDe(g) {
    var u = {};
    (g.series || []).forEach(function (s) { s.dados.forEach(function (d) { u[idxDe(g, d[0])] = 1; }); });
    return Object.keys(u).map(Number).sort(function (a, b) { return a - b; });
  }
  function graficoDe(cartao) {
    var g = graficoBruto(cartao), fora = cartao.ocultas, ativo = cartao.ministroAtivo;
    if (g.series && ativo && g.series.some(function (s) { return s.ministro; })) {
      g = Object.assign({}, g, {
        series: g.series.filter(function (s) { return !s.ministro || s.ministro === ativo; })
          .map(function (s) { return s.ministro ? Object.assign({}, s, { legenda: true, rotulo: true }) : s; })
      });
    }
    if (!fora || !g.series || !Object.keys(fora).some(function (n) { return fora[n]; })) return g;
    // "escolherSeries": as contas que o leitor desligou nos botões do cartão
    return Object.assign({}, g, { series: g.series.filter(function (x) { return !fora[x.nome]; }) });
  }
  function graficoBruto(cartao) {
    var base = cartao.grafico;
    if (!base.variantes) return base;
    var k = cartao.variante || 0;
    if (!cartao.montados) cartao.montados = {};
    if (!cartao.montados[k]) {
      var v = base.variantes[k] || base.variantes[0], fora = {};
      for (var a in base) if (a !== "variantes") fora[a] = base[a];
      for (var b in v) if (b !== "rot") fora[b] = v[b];
      // o recorte escolhido entra no subtítulo: sem isso, a imagem baixada não
      // diz qual deles está na tela
      // "varianteNoSubtitulo": false deixa o subtítulo como está (o rating, onde o botão já diz a agência)
      if (base.varianteNoSubtitulo !== false) fora.subtitulo = (base.subtitulo ? base.subtitulo + " · " : "") + v.rot;
      cartao.montados[k] = fora;
    }
    return cartao.montados[k];
  }

  // Branco e amarelo somem no fundo claro: no tema claro viram tinta escura / ocre.
  function corNoTema(cor, pal) {
    if (tema() !== "light") return cor;
    var c = cor.toUpperCase();
    if (c === "#FFFFFF") return pal.texto;
    if (c === "#FFFF00") return "#C9A800";
    return cor;
  }

  // ---------- escala Y ----------
  function passoBonito(faixa, alvo) {
    var bruto = faixa / alvo;
    var mag = Math.pow(10, Math.floor(Math.log10(bruto)));
    var cands = [1, 2, 5, 10];   // sem 2,5: o eixo mostra % sem casas decimais
    for (var i = 0; i < cands.length; i++) if (cands[i] * mag >= bruto) return cands[i] * mag;
    return 10 * mag;
  }
  // Escala do eixo da direita (séries com "dir", noutra unidade): o mesmo
  // número de intervalos da esquerda, para cada número cair numa linha da
  // grade. Vem do ftm-dados.
  var DEGRAUS_DIR = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10];
  function escalaCasada(mn, mx, eixo, n) {
    eixo = eixo || {};
    var baixo = mn, alto = mx;
    if (eixo.zero !== false && mn >= 0 && mn <= mx * 0.6) baixo = 0;
    if (eixo.min !== undefined) baixo = eixo.min;
    if (eixo.max !== undefined) alto = eixo.max;
    if (alto - baixo <= 0) alto = baixo + 1;
    var base = Math.pow(10, Math.floor(Math.log10((alto - baixo) / n)) - 1), degraus = [];
    for (var d = 0; d < 4; d++) {
      for (var c = 0; c < DEGRAUS_DIR.length; c++) degraus.push(DEGRAUS_DIR[c] * base * Math.pow(10, d));
    }
    var passo = degraus[degraus.length - 1], min = 0;
    for (var i = 0; i < degraus.length; i++) {
      var p = degraus[i];
      var m = eixo.min !== undefined ? eixo.min : Math.floor(baixo / p + 1e-9) * p;
      if (m + n * p >= alto - 1e-9) { passo = p; min = m; break; }
    }
    var ticks = [];
    for (var k = 0; k <= n; k++) ticks.push(+(min + k * passo).toFixed(6));
    return { min: min, max: min + n * passo, passo: passo, ticks: ticks };
  }

  function escalaY(mn, mx, eixo) {
    eixo = eixo || {};
    var baixo = mn, alto = mx;
    // Série que não chega perto de zero pede "zero: false": aí o piso acompanha
    // os dados, em vez de descer até zero e espremer a linha na metade de cima.
    // (É o caso da razão de volatilidade, que vive em torno de 1.)
    if (eixo.zero !== false && mn >= 0 && mn <= mx * 0.6) baixo = 0;
    if (eixo.min !== undefined) baixo = eixo.min;
    if (eixo.max !== undefined) alto = eixo.max;
    if (alto - baixo <= 0) alto = baixo + 1;
    // "passo" fixa o intervalo das marcas (a escala de notas pede um degrau por linha)
    var passo = eixo.passo || passoBonito(alto - baixo, 8);
    var min = eixo.min !== undefined ? eixo.min : Math.floor(baixo / passo + 1e-9) * passo;
    var max = eixo.max !== undefined ? eixo.max : Math.ceil(alto / passo - 1e-9) * passo;
    // "folga": a série que encosta no limite (a menos de 1/5 de passo) ganha
    // mais um passo, para a linha e o rótulo não ficarem colados na borda
    if (eixo.folga) {
      if (eixo.max === undefined && alto > 0 && max - alto < passo * 0.2) max += passo;
      // embaixo: série negativa, ou eixo que não parte do zero (índice em torno de 90);
      // um piso positivo nunca desce abaixo de zero por causa da folga
      if (eixo.min === undefined && (baixo < 0 || min - passo >= 0) && baixo - min < passo * 0.2) min -= passo;
    }
    var ticks = [];
    for (var k = 0; min + k * passo <= max + passo / 2; k++) ticks.push(+(min + k * passo).toFixed(6));
    return { min: min, max: max, passo: passo, ticks: ticks };
  }

  // marcador de uma série "pontos": triângulo para cima, losango ou círculo
  function marcaPonto(forma, cx, cy, r, cor, fundo, nome) {
    var at = { fill: cor, stroke: fundo, "stroke-width": r * 0.28, "data-serie": nome || null };
    if (forma === "triangulo") {
      return el("polygon", Object.assign({ points:
        [cx, cy - r * 1.2, cx + r * 1.15, cy + r * 0.85, cx - r * 1.15, cy + r * 0.85].join(" ") }, at));
    }
    if (forma === "losango") {
      return el("polygon", Object.assign({ points:
        [cx, cy - r * 1.3, cx + r * 1.1, cy, cx, cy + r * 1.3, cx - r * 1.1, cy].join(" ") }, at));
    }
    return el("circle", Object.assign({ cx: cx, cy: cy, r: r }, at));
  }

  // ---------- legenda ----------
  function itensLegenda(g) {
    return g.series.filter(function (s) { return s.legenda !== false; });
  }
  function montarLegenda(g, L) {
    var itens = itensLegenda(g), lg = L.legenda, fs = lg.fs, sw = 34, gap = 8;
    var larg = itens.map(function (s) { return sw + gap + largura(s.nome, fs); });
    var pos = [];
    var total = larg.reduce(function (a, b) { return a + b; }, 0) + 40 * (itens.length - 1);
    if (itens.length <= lg.colunas && total <= L.W - 80) {
      var x = (L.W - total) / 2;
      itens.forEach(function (s, k) { pos.push({ s: s, x: x, linha: 0 }); x += larg[k] + 40; });
    } else {
      // em grade, como os slides com muitas séries (contribuição por grupo)
      var cols = lg.colunas, cw = lg.larguraCol;
      var fsCab = Math.min.apply(null, itens.map(function (s) { return corpoQueCabe(s.nome, fs, cw - sw - gap - 6); }));
      fs = Math.max(fs * 0.8, fsCab);
      var x0 = (L.W - cols * cw) / 2;
      itens.forEach(function (s, k) { pos.push({ s: s, x: x0 + (k % cols) * cw, linha: Math.floor(k / cols) }); });
    }
    var linhas = pos.length ? pos[pos.length - 1].linha + 1 : 0;
    return { pos: pos, fs: fs, sw: sw, gap: gap, linhas: linhas };
  }

  // ---------- desenho ----------
  // Ranking: barras deitadas, um item abaixo do outro, do maior para o menor.
  // "itens": [[rótulo, valor, cor?]]. Mesmo título, subtítulo, fonte e logo
  // dos outros gráficos, sem eixo de tempo e sem caixa do mouse (o valor já
  // vai escrito na ponta de cada barra).
  // Mapa de bolhas: os estados (IBGE) ao fundo e uma bolha por item, com a
  // área proporcional ao valor. "vista" é o recorte do mapa ([x0, y0, x1, y1],
  // nas coordenadas já projetadas do "mapa"). Bolha com "abre" leva, no
  // clique, à variante de número "abre" (mar ou terra → o detalhe).
  function construirMapa(cartao, L0, nomeTema) {
    var g = graficoDe(cartao), pal = PALETAS[nomeTema], F = unidade(g);
    var L = Object.assign({}, L0);
    var svg = el("svg", {
      xmlns: NS, viewBox: "0 0 " + L.W + " " + L.H, width: L.W, height: L.H,
      role: "img", "aria-label": g.titulo + (g.subtitulo ? " — " + g.subtitulo : "")
    });
    var ax0 = L.titulo.x, ax1 = L.W - L.titulo.x, ay0 = L.sub.y + L.sub.fs * 1.6, ay1 = L.fonte.y - L.fonte.fs * 2;
    var v = g.vista, sx = (ax1 - ax0) / (v[2] - v[0]), sy = (ay1 - ay0) / (v[3] - v[1]), esc = Math.min(sx, sy);
    var tx = ax0 + ((ax1 - ax0) - (v[2] - v[0]) * esc) / 2, ty = ay0 + ((ay1 - ay0) - (v[3] - v[1]) * esc) / 2;
    var X = function (x) { return tx + (x - v[0]) * esc; }, Y = function (y) { return ty + (y - v[1]) * esc; };
    var idClip = "clip-mapa-" + g.id + "-" + nomeTema;
    svg.appendChild(el("defs", {}, [el("clipPath", { id: idClip }, [
      el("rect", { x: ax0, y: ay0, width: ax1 - ax0, height: ay1 - ay0 })])]));
    var fundo = el("g", { "clip-path": "url(#" + idClip + ")" });
    var estados = el("g", { transform: "translate(" + tx + " " + ty + ") scale(" + esc + ") translate(" + (-v[0]) + " " + (-v[1]) + ")" });
    (g.mapa || []).forEach(function (uf) {
      estados.appendChild(el("path", { d: uf[1], fill: pal.suave, "fill-opacity": 0.22, stroke: pal.suave,
                                       "stroke-width": 1.2, "vector-effect": "non-scaling-stroke" }));
    });
    fundo.appendChild(estados);
    svg.appendChild(fundo);

    // bolhas: a área é proporcional ao valor; as que se encostam são
    // afastadas, com um traço até o lugar de verdade
    var bolhas = g.bolhas || [], mx = Math.max.apply(null, [0].concat(bolhas.map(function (b) { return b.pct; }))) || 1;
    var rMax = Math.min(ax1 - ax0, ay1 - ay0) * (g.raio || 0.17);
    var pos = bolhas.map(function (b) {
      var r = Math.max(7, rMax * Math.sqrt(b.pct / mx));
      return { b: b, ax: X(b.x), ay: Y(b.y), x: X(b.x), y: Y(b.y), r: r };
    });
    for (var it = 0; it < 400; it++) {
      for (var i = 0; i < pos.length; i++) {
        for (var j = i + 1; j < pos.length; j++) {
          var p = pos[i], q = pos[j], dx = q.x - p.x, dy = q.y - p.y, dist = Math.sqrt(dx * dx + dy * dy) || 0.01;
          var falta = p.r + q.r + 4 - dist;
          if (falta > 0) {
            var wp = q.r / (p.r + q.r), wq = p.r / (p.r + q.r);
            p.x -= dx / dist * falta * wp; p.y -= dy / dist * falta * wp;
            q.x += dx / dist * falta * wq; q.y += dy / dist * falta * wq;
          }
        }
      }
      pos.forEach(function (o) {
        o.x += (o.ax - o.x) * 0.02; o.y += (o.ay - o.y) * 0.02;
        o.x = Math.min(Math.max(o.x, ax0 + o.r), ax1 - o.r);
        o.y = Math.min(Math.max(o.y, ay0 + o.r), ay1 - o.r);
      });
    }
    var fs = Math.round(L.tick * 1.05), rotulos = [];
    var cxm = pos.reduce(function (a, o) { return a + o.x; }, 0) / (pos.length || 1);
    // rótulo por cima de tudo, com contorno da cor do fundo: legível mesmo
    // quando encosta numa bolha vizinha
    var halo = { stroke: pal.bg, "stroke-width": 6, "stroke-linejoin": "round" };
    pos.forEach(function (o) {
      if (Math.abs(o.x - o.ax) + Math.abs(o.y - o.ay) > 6) {
        svg.appendChild(el("line", { x1: o.ax, y1: o.ay, x2: o.x, y2: o.y, stroke: pal.texto, "stroke-width": 1.2,
                                     opacity: 0.6 }));
        svg.appendChild(el("circle", { cx: o.ax, cy: o.ay, r: 3.5, fill: pal.texto, opacity: 0.8 }));
      }
    });
    pos.forEach(function (o) {
      var b = o.b, grupo = el("g", {});
      var c = el("circle", { cx: o.x, cy: o.y, r: o.r, fill: corNoTema(b.cor || "#4F81BD", pal), "fill-opacity": 0.95,
                             stroke: pal.bg, "stroke-width": 1.5 });
      var dica = el("title", {});
      dica.textContent = b.nome + ": " + F.valor(b.pct) + " da produção do país (" + nf(0).format(b.kbd) + " mil b/d)";
      c.appendChild(dica);
      grupo.appendChild(c);
      // dentro da bolha, numa letra que caiba (até 60% da normal)
      var fsIn = Math.min(fs, fs * o.r * 1.8 / Math.max(largura(b.nome, fs, "bold"), 1), o.r / 1.15);
      var dentro = fsIn >= fs * 0.6;
      if (dentro) {
        grupo.appendChild(texto(b.nome, { x: o.x, y: o.y - fsIn * 0.15, "font-size": fsIn, "font-weight": "bold",
                                          fill: "#000", "text-anchor": "middle", "pointer-events": "none" }));
        grupo.appendChild(texto(F.valor(b.pct), { x: o.x, y: o.y + fsIn * 1.05, "font-size": fsIn, fill: "#000",
                                                   "text-anchor": "middle", "pointer-events": "none" }));
      } else {
        // fora da bolha: à direita, à esquerda, em cima ou embaixo, o lado que
        // bater em menos bolhas (e não sair do quadro)
        var txt = b.nome + " " + F.valor(b.pct), fsr = fs * 0.85, w = largura(txt, fsr), h = fsr * 1.2;
        var lados = [
          { x: o.x + o.r + 8, y: o.y, a: "start", bx: o.x + o.r + 8 },
          { x: o.x - o.r - 8, y: o.y, a: "end", bx: o.x - o.r - 8 - w },
          { x: o.x, y: o.y - o.r - h * 0.7, a: "middle", bx: o.x - w / 2 },
          { x: o.x, y: o.y + o.r + h * 0.7, a: "middle", bx: o.x - w / 2 }
        ];
        var melhor = null;
        lados.forEach(function (l, k) {
          var fora = l.bx < ax0 || l.bx + w > ax1 ? 100 : 0, bate = 0;
          pos.forEach(function (q) {
            if (q === o) return;
            var nx = Math.max(l.bx, Math.min(q.x, l.bx + w)), ny = Math.max(l.y - h / 2, Math.min(q.y, l.y + h / 2));
            if ((nx - q.x) * (nx - q.x) + (ny - q.y) * (ny - q.y) < q.r * q.r) bate++;
          });
          var custo = fora + bate * 10 + k;
          if (!melhor || custo < melhor.custo) melhor = { l: l, custo: custo };
        });
        var at = { x: melhor.l.x, y: melhor.l.y, "font-size": fsr, "dominant-baseline": "central",
                   "text-anchor": melhor.l.a, "pointer-events": "none" };
        rotulos.push(texto(txt, Object.assign({}, at, halo, { fill: pal.bg })));
        rotulos.push(texto(txt, Object.assign({}, at, { fill: pal.texto })));
      }
      if (b.abre !== undefined && cartao.trocarVariante) {
        grupo.setAttribute("style", "cursor:pointer");
        grupo.addEventListener("click", function () { cartao.trocarVariante(b.abre); });
      }
      svg.appendChild(grupo);
    });
    rotulos.forEach(function (t) { svg.appendChild(t); });

    svg.appendChild(texto(g.titulo, {
      x: L.titulo.x, y: L.titulo.y, "font-weight": "bold", fill: pal.texto,
      "font-size": corpoQueCabe(g.titulo, L.titulo.fs, L.titulo.max, "bold")
    }));
    if (g.subtitulo) {
      svg.appendChild(texto(g.subtitulo, {
        x: L.sub.x, y: L.sub.y, "font-style": "italic", fill: pal.texto,
        "font-size": corpoQueCabe(g.subtitulo, L.sub.fs, L.sub.max, "italic")
      }));
    }
    svg.appendChild(texto("Fonte: " + g.fonte + ".", {
      x: L.fonte.x, y: L.fonte.y, "font-size": L.fonte.fs, fill: pal.texto, "text-anchor": "end"
    }));
    if (logoSvg) {
      var lh = L.logo.w * logoSvg.razao;
      var gl = el("svg", { x: L.logo.x, y: L.logo.y, width: L.logo.w, height: lh, viewBox: logoSvg.viewBox });
      var gg = el("g", { fill: pal.logo });
      logoSvg.nos.forEach(function (n) { gg.appendChild(n.cloneNode(true)); });
      gl.appendChild(gg);
      svg.appendChild(gl);
    }
    return { svg: svg, L: L, pal: pal, ranking: true };
  }

  function construirRankingPar(g, L, pal, svg, itens) {
    var F1 = unidade(g), F2 = UNIDADES[g.unidade2] || F1;
    var leg = g.legendaPar || [["", "#4F81BD"], ["", "#8a8a86"]];
    var fs = Math.round(L.tick * 0.95), fsV = Math.round(L.tick * 0.85);
    var yLeg = L.sub.y + L.sub.fs * 2.2, y0 = yLeg + fs * 1.6, y1 = L.y1;
    var passo = (y1 - y0) / Math.max(itens.length, 1), alt = passo * 0.36;
    var lim = g.limite || Infinity, corta = function (v) { return Math.max(-lim, Math.min(lim, v)); };
    var r1 = function (v) { return F1.valor(v); }, r2 = function (v) { return F2.valor(v); };
    var lw = Math.max.apply(null, [0].concat(itens.map(function (it) { return largura(it[0], fs, it[3] ? "bold" : "normal"); })));
    var vw = Math.max.apply(null, [0].concat(itens.map(function (it) {
      return Math.max(largura(r1(it[1]), fsV, "bold"), it[4] == null ? 0 : largura(r2(it[4]), fsV, "bold"));
    })));
    var x0 = L.titulo.x + lw + 18 + vw + 12, x1 = L.W - L.titulo.x - vw - 16;
    var vals = [0];
    itens.forEach(function (it) { vals.push(corta(it[1])); if (it[4] != null) vals.push(corta(it[4])); });
    var mx = Math.max.apply(null, vals), mn = Math.min.apply(null, vals);
    if (mx - mn <= 0) mx = mn + 1;
    var X = function (v) { return x0 + (x1 - x0) * (corta(v) - mn) / (mx - mn); }, xz = X(0);
    // legenda das duas barras, no alto à direita
    var xl = x1 + vw;
    [leg[1], leg[0]].forEach(function (l) {
      var tw = largura(l[0], fs);
      svg.appendChild(texto(l[0], { x: xl, y: yLeg, "font-size": fs, fill: pal.texto, "text-anchor": "end",
                                     "dominant-baseline": "central" }));
      svg.appendChild(el("rect", { x: xl - tw - 22, y: yLeg - fs * 0.4, width: 14, height: fs * 0.8, rx: 2,
                                   fill: corNoTema(l[1], pal) }));
      xl -= tw + 44;
    });
    function barra(v, y, cor, rot) {
      var xa = X(Math.min(0, v)), xb = X(Math.max(0, v)), w = Math.max(1, xb - xa);
      svg.appendChild(el("rect", { x: xa, y: y, width: w, height: alt, rx: 2, fill: corNoTema(cor, pal) }));
      if (Math.abs(v) > lim) {          // marca de corte: dois traços na ponta cortada
        var xc = v > 0 ? xb - 18 : xa + 10;
        [0, 7].forEach(function (d) {
          svg.appendChild(el("line", { x1: xc + d, x2: xc + d + 5, y1: y + alt + 2, y2: y - 2,
                                       stroke: pal.bg, "stroke-width": 3 }));
        });
      }
      svg.appendChild(texto(rot, { x: v >= 0 ? xb + 8 : xa - 8, y: y + alt / 2, "font-size": fsV, "font-weight": "bold",
                                   fill: pal.texto, "text-anchor": v >= 0 ? "start" : "end", "dominant-baseline": "central" }));
    }
    itens.forEach(function (it, k) {
      var yc = y0 + passo * (k + 0.5);
      if (k % 2 === 1) {
        svg.appendChild(el("rect", { x: L.titulo.x, y: yc - passo / 2, width: L.W - 2 * L.titulo.x, height: passo,
                                     fill: pal.texto, opacity: 0.04 }));
      }
      svg.appendChild(texto(it[0], { x: L.titulo.x + lw, y: yc, "font-size": fs, fill: pal.texto, "text-anchor": "end",
                                     "dominant-baseline": "central", "font-weight": it[3] ? "bold" : null }));
      if (it[4] == null) {
        barra(it[1], yc - alt / 2, it[2] || leg[0][1], r1(it[1]));
      } else {
        barra(it[1], yc - alt - 1, it[2] || leg[0][1], r1(it[1]));
        barra(it[4], yc + 1, leg[1][1], r2(it[4]));
      }
    });
    svg.appendChild(el("line", { x1: xz, x2: xz, y1: y0, y2: y1, stroke: pal.zero || pal.texto, "stroke-width": 1.5 }));
    svg.appendChild(texto(g.titulo, {
      x: L.titulo.x, y: L.titulo.y, "font-weight": "bold", fill: pal.texto,
      "font-size": corpoQueCabe(g.titulo, L.titulo.fs, L.titulo.max, "bold")
    }));
    if (g.subtitulo) {
      svg.appendChild(texto(g.subtitulo, {
        x: L.sub.x, y: L.sub.y, "font-style": "italic", fill: pal.texto,
        "font-size": corpoQueCabe(g.subtitulo, L.sub.fs, L.sub.max, "italic")
      }));
    }
    svg.appendChild(texto("Fonte: " + g.fonte + ".", {
      x: L.fonte.x, y: L.fonte.y, "font-size": L.fonte.fs, fill: pal.texto, "text-anchor": "end"
    }));
    if (logoSvg) {
      var lh = L.logo.w * logoSvg.razao;
      var gl = el("svg", { x: L.logo.x, y: L.logo.y, width: L.logo.w, height: lh, viewBox: logoSvg.viewBox });
      var gg = el("g", { fill: pal.logo });
      logoSvg.nos.forEach(function (n) { gg.appendChild(n.cloneNode(true)); });
      gl.appendChild(gg);
      svg.appendChild(gl);
    }
    return { svg: svg, L: L, pal: pal, ranking: true };
  }

  // Ranking empilhado: uma barra deitada por item com as partes lado a lado
  // (composição). O número de cada parte vai dentro dela quando cabe; o total
  // vai na ponta, a não ser com "semTotal" (partes que somam 100%). "eixoMax"
  // fixa o fim da escala (100 numa composição em %).
  function construirRankingPilha(g, L, pal, svg, itens) {
    var F = unidade(g), partes = g.partes || [];
    var fs = Math.round(L.tick * 1.0), fsV = Math.round(L.tick * 0.78);
    var yLeg = L.sub.y + L.sub.fs * 2.2, y0 = yLeg + fs * 1.4, y1 = L.y1;
    var passo = (y1 - y0) / Math.max(itens.length, 1), alt = passo * 0.7;
    var lw = Math.max.apply(null, [0].concat(itens.map(function (it) { return largura(it[0], fs, it[3] ? "bold" : "normal"); })));
    var tot = function (it) { return it[5].reduce(function (a, v) { return a + Math.max(0, v); }, 0); };
    var vw = g.semTotal ? 0 : Math.max.apply(null, [0].concat(itens.map(function (it) { return largura(F.valor(tot(it)), fsV, "bold"); })));
    var x0 = L.titulo.x + lw + 16, x1 = L.W - L.titulo.x - (vw ? vw + 14 : 4);
    var mx = g.eixoMax || Math.max.apply(null, [1].concat(itens.map(tot)));
    var X = function (v) { return x0 + (x1 - x0) * v / mx; };
    // legenda das partes, em linha
    var xl = x0;
    partes.forEach(function (pt) {
      svg.appendChild(el("rect", { x: xl, y: yLeg - fs * 0.4, width: 14, height: fs * 0.8, rx: 2, fill: corNoTema(pt.cor, pal) }));
      svg.appendChild(texto(pt.nome, { x: xl + 20, y: yLeg, "font-size": fs, fill: pal.texto, "dominant-baseline": "central" }));
      xl += 20 + largura(pt.nome, fs) + 28;
    });
    function claro(hex) {
      var h = String(hex).replace("#", "");
      if (h.length !== 6) return false;
      var r = parseInt(h.slice(0, 2), 16), gg = parseInt(h.slice(2, 4), 16), b = parseInt(h.slice(4, 6), 16);
      return (0.299 * r + 0.587 * gg + 0.114 * b) > 150;
    }
    itens.forEach(function (it, k) {
      var yc = y0 + passo * (k + 0.5), xa = x0;
      if (k % 2 === 1) {
        svg.appendChild(el("rect", { x: L.titulo.x, y: yc - passo / 2, width: L.W - 2 * L.titulo.x, height: passo,
                                     fill: pal.texto, opacity: 0.04 }));
      }
      svg.appendChild(texto(it[0], { x: x0 - 12, y: yc, "font-size": fs, fill: pal.texto, "text-anchor": "end",
                                     "dominant-baseline": "central", "font-weight": it[3] ? "bold" : null }));
      it[5].forEach(function (v, j) {
        if (!(v > 0)) return;
        var cor = corNoTema((partes[j] || {}).cor || "#4F81BD", pal), w = X(v) - x0;
        var r = el("rect", { x: xa, y: yc - alt / 2, width: Math.max(0.5, w), height: alt, fill: cor,
                             stroke: pal.bg, "stroke-width": 1 });
        var t = el("title", {}); t.textContent = it[0] + " · " + (partes[j] || {}).nome + ": " + F.valor(v); r.appendChild(t);
        svg.appendChild(r);
        var rot = F.valor(v);
        if (largura(rot, fsV, "bold") + 10 < w) {
          svg.appendChild(texto(rot, { x: xa + w / 2, y: yc, "font-size": fsV, "font-weight": "bold", "text-anchor": "middle",
                                       "dominant-baseline": "central", fill: claro(cor) ? "#000" : "#fff",
                                       "pointer-events": "none" }));
        }
        xa += w;
      });
      if (!g.semTotal) {
        svg.appendChild(texto(F.valor(tot(it)), { x: xa + 8, y: yc, "font-size": fsV, "font-weight": "bold", fill: pal.texto,
                                                   "dominant-baseline": "central" }));
      }
    });
    svg.appendChild(texto(g.titulo, {
      x: L.titulo.x, y: L.titulo.y, "font-weight": "bold", fill: pal.texto,
      "font-size": corpoQueCabe(g.titulo, L.titulo.fs, L.titulo.max, "bold")
    }));
    if (g.subtitulo) {
      svg.appendChild(texto(g.subtitulo, {
        x: L.sub.x, y: L.sub.y, "font-style": "italic", fill: pal.texto,
        "font-size": corpoQueCabe(g.subtitulo, L.sub.fs, L.sub.max, "italic")
      }));
    }
    svg.appendChild(texto("Fonte: " + g.fonte + ".", {
      x: L.fonte.x, y: L.fonte.y, "font-size": L.fonte.fs, fill: pal.texto, "text-anchor": "end"
    }));
    if (logoSvg) {
      var lh = L.logo.w * logoSvg.razao;
      var gl = el("svg", { x: L.logo.x, y: L.logo.y, width: L.logo.w, height: lh, viewBox: logoSvg.viewBox });
      var gg = el("g", { fill: pal.logo });
      logoSvg.nos.forEach(function (n) { gg.appendChild(n.cloneNode(true)); });
      gl.appendChild(gg);
      svg.appendChild(gl);
    }
    return { svg: svg, L: L, pal: pal, ranking: true };
  }

  function construirRanking(cartao, L0, nomeTema) {
    var g = graficoDe(cartao), pal = PALETAS[nomeTema], F = unidade(g);
    var L = Object.assign({}, L0);
    var svg = el("svg", {
      xmlns: NS, viewBox: "0 0 " + L.W + " " + L.H, width: L.W, height: L.H,
      role: "img", "aria-label": g.titulo + (g.subtitulo ? " — " + g.subtitulo : "")
    });
    var itens = g.itens || [];
    // par: o item traz um segundo valor (it[4]), desenhado numa segunda barra
    // logo abaixo, na mesma escala (incidência e variação de cada setor, como
    // no gráfico do INDEC); "legendaPar" [[rot, cor], [rot, cor]] nomeia as
    // duas; "limite" corta a barra que passa dele, com a marca de corte e o
    // valor cheio no rótulo; "unidade2" formata o segundo valor
    var par = itens.some(function (it) { return it[4] !== undefined && it[4] !== null; });
    if (par) return construirRankingPar(g, L, pal, svg, itens);
    // pilha: o item traz as partes em it[5] ([v1, v2, ...], na ordem de
    // "partes": [{nome, cor}]), empilhadas na mesma barra deitada
    if (itens.some(function (it) { return Array.isArray(it[5]); })) return construirRankingPilha(g, L, pal, svg, itens);
    var fs = Math.round(L.tick * 1.15);
    var y0 = L.sub.y + L.sub.fs * 2.4, y1 = L.y1;
    var passo = (y1 - y0) / Math.max(itens.length, 1), alt = passo * 0.66;
    // "sinal": o valor sai com + quando é alta (ranking de variação)
    var rotulo = function (v) { return (g.sinal && v > 0 ? "+" : "") + F.valor(v); };
    // item com valor null é separador: só o rótulo (as reticências entre os
    // primeiros, os vizinhos do Brasil e os últimos no ranking do IDH)
    var lw = Math.max.apply(null, [0].concat(itens.map(function (it) { return largura(it[0], fs); })));
    var vw = Math.max.apply(null, [0].concat(itens.map(function (it) { return it[1] === null ? 0 : largura(rotulo(it[1]), fs, "bold"); })));
    var x0 = L.titulo.x + lw + 18, x1 = L.W - L.titulo.x - vw - 16;
    // valores negativos (quedas) saem para a esquerda de uma linha do zero; o
    // número deles fica do lado direito do zero, para não bater nos nomes
    var mx = Math.max.apply(null, [0].concat(itens.map(function (it) { return it[1]; })));
    var mn = Math.min.apply(null, [0].concat(itens.map(function (it) { return it[1]; })));
    if (mx - mn <= 0) mx = mn + 1;
    var xz = x0 + (x1 - x0) * (-mn) / (mx - mn);
    itens.forEach(function (it, k) {
      var yc = y0 + passo * (k + 0.5), w = Math.max(1, (x1 - x0) * Math.abs(it[1]) / (mx - mn));
      if (it[1] === null) {
        svg.appendChild(texto(it[0], { x: x0 - 14, y: yc, "font-size": fs, fill: pal.suave, "text-anchor": "end",
                                       "dominant-baseline": "central" }));
        return;
      }
      svg.appendChild(texto(it[0], { x: x0 - 14, y: yc, "font-size": fs, fill: pal.texto, "text-anchor": "end",
                                     "dominant-baseline": "central", "font-weight": it[3] ? "bold" : null }));
      svg.appendChild(el("rect", { x: it[1] >= 0 ? xz : xz - w, y: yc - alt / 2, width: w, height: alt, rx: 3,
                                   fill: corNoTema(it[2] || "#4F81BD", pal) }));
      svg.appendChild(texto(rotulo(it[1]), { x: (it[1] >= 0 ? xz + w : xz) + 10, y: yc, "font-size": fs,
                                              "font-weight": "bold", fill: pal.texto, "dominant-baseline": "central" }));
    });
    if (mn < 0) {
      svg.appendChild(el("line", { x1: xz, x2: xz, y1: y0, y2: y1, stroke: pal.zero || pal.texto, "stroke-width": 1.5 }));
    }
    svg.appendChild(texto(g.titulo, {
      x: L.titulo.x, y: L.titulo.y, "font-weight": "bold", fill: pal.texto,
      "font-size": corpoQueCabe(g.titulo, L.titulo.fs, L.titulo.max, "bold")
    }));
    if (g.subtitulo) {
      svg.appendChild(texto(g.subtitulo, {
        x: L.sub.x, y: L.sub.y, "font-style": "italic", fill: pal.texto,
        "font-size": corpoQueCabe(g.subtitulo, L.sub.fs, L.sub.max, "italic")
      }));
    }
    svg.appendChild(texto("Fonte: " + g.fonte + ".", {
      x: L.fonte.x, y: L.fonte.y, "font-size": L.fonte.fs, fill: pal.texto, "text-anchor": "end"
    }));
    if (logoSvg) {
      var lh = L.logo.w * logoSvg.razao;
      var gl = el("svg", { x: L.logo.x, y: L.logo.y, width: L.logo.w, height: lh, viewBox: logoSvg.viewBox });
      var gg = el("g", { fill: pal.logo });
      logoSvg.nos.forEach(function (n) { gg.appendChild(n.cloneNode(true)); });
      gl.appendChild(gg);
      svg.appendChild(gl);
    }
    return { svg: svg, L: L, pal: pal, ranking: true };
  }

  // ---------- desenhos sem eixo: mapa por estado, hemiciclo, distritos ----------
  // Os três usam a mesma moldura dos outros gráficos (título, subtítulo,
  // fonte, logo) e uma legenda simples em linha. Como o ranking, saem sem a
  // caixa do mouse do eixo de tempo: cada peça traz a sua dica (<title>).
  function svgNovo(g, L) {
    return el("svg", {
      xmlns: NS, viewBox: "0 0 " + L.W + " " + L.H, width: L.W, height: L.H,
      role: "img", "aria-label": g.titulo + (g.subtitulo ? ": " + g.subtitulo : "")
    });
  }
  // devolve a altura onde termina o subtítulo
  function moldura(svg, g, L, pal) {
    svg.appendChild(texto(g.titulo, {
      x: L.titulo.x, y: L.titulo.y, "font-weight": "bold", fill: pal.texto,
      "font-size": corpoQueCabe(g.titulo, L.titulo.fs, L.titulo.max, "bold")
    }));
    var fim = L.titulo.y;
    if (g.subtitulo) {
      // o que não cabe numa linha quebra no "; ", como nos outros gráficos
      var linhas = [g.subtitulo];
      if (largura(g.subtitulo, L.sub.fs, "italic") > L.sub.max) {
        var partes = g.subtitulo.split("; ");
        if (partes.length > 1) linhas = [partes[0] + ";", partes.slice(1).join("; ")];
      }
      linhas.forEach(function (t, k) {
        var y = L.sub.y + k * L.sub.fs * 1.2;
        svg.appendChild(texto(t, { x: L.sub.x, y: y, "font-style": "italic", fill: pal.texto,
                                   "font-size": corpoQueCabe(t, L.sub.fs, L.sub.max, "italic") }));
        fim = y;
      });
    }
    svg.appendChild(texto("Fonte: " + g.fonte + ".", {
      x: L.fonte.x, y: L.fonte.y, "font-size": L.fonte.fs, fill: pal.texto, "text-anchor": "end"
    }));
    if (logoSvg) {
      var gl = el("svg", { x: L.logo.x, y: L.logo.y, width: L.logo.w, height: L.logo.w * logoSvg.razao,
                           viewBox: logoSvg.viewBox });
      var gg = el("g", { fill: pal.logo });
      logoSvg.nos.forEach(function (n) { gg.appendChild(n.cloneNode(true)); });
      gl.appendChild(gg);
      svg.appendChild(gl);
    }
    return fim;
  }
  // amostra de cor: "nenhuma" é o cinza de quem fica de fora, "vazio" é só o
  // contorno (vaga), apagado é a cor fraca com contorno cheio
  function amostra(it, x, y, t, pal, redonda) {
    var cor = it.cor, at;
    if (cor === "vazio") at = { fill: "none", stroke: pal.suave, "stroke-width": 2 };
    else if (cor === "nenhuma") at = { fill: pal.suave, "fill-opacity": 0.16 };
    else if (cor === "pendente") at = { fill: pal.suave, "fill-opacity": 0.5 };
    else if (cor === "borda") at = { fill: "none", stroke: pal.texto, "stroke-width": 3 };
    else at = { fill: corNoTema(cor, pal), "fill-opacity": it.apagado ? 0.32 : (it.opacidade || 1),
                stroke: it.apagado ? corNoTema(cor, pal) : null, "stroke-width": it.apagado ? 2 : null };
    return redonda
      ? el("circle", Object.assign({ cx: x + t / 2, cy: y, r: t / 2 - 1 }, at))
      : el("rect", Object.assign({ x: x, y: y - t / 2, width: t, height: t, rx: 4 }, at));
  }
  // legenda em linha, centrada; quebra em quantas linhas precisar. Devolve o
  // y de baixo.
  function legendaLinha(svg, itens, y, L, pal, redonda) {
    var fs = L.legenda.fs, t = fs * 0.9, gap = 10, entre = 36, max = L.W - 2 * L.titulo.x;
    var larg = itens.map(function (it) { return t + gap + largura(it.rot, fs); });
    var linhas = [[]], soma = 0;
    larg.forEach(function (w, k) {
      if (soma && soma + entre + w > max) { linhas.push([]); soma = 0; }
      soma += (soma ? entre : 0) + w;
      linhas[linhas.length - 1].push(k);
    });
    linhas.forEach(function (ks, n) {
      var total = ks.reduce(function (a, k) { return a + larg[k]; }, 0) + entre * (ks.length - 1);
      var x = (L.W - total) / 2, yl = y + n * L.legenda.passo;
      ks.forEach(function (k) {
        if (itens[k].linha) {
          svg.appendChild(el("line", { x1: x, x2: x + t, y1: yl, y2: yl, stroke: corNoTema(itens[k].linha, pal),
                                       "stroke-width": 2.5, "stroke-dasharray": "3 5", "stroke-linecap": "round" }));
        } else svg.appendChild(amostra(itens[k], x, yl, t, pal, redonda));
        svg.appendChild(texto(itens[k].rot, { x: x + t + gap, y: yl, "font-size": fs, fill: pal.texto,
                                              "dominant-baseline": "central" }));
        x += larg[k] + entre;
      });
    });
    return y + (linhas.length - 1) * L.legenda.passo + fs / 2;
  }

  // Pirâmide etária bilateral: barras horizontais espelhadas (esquerda/direita
  // do eixo central de faixas etárias) e contorno em degraus opcional para a
  // população nativa de comparação.
  function construirPiramide(cartao, L0, nomeTema) {
    var g = graficoDe(cartao), pal = PALETAS[nomeTema], F = unidade(g);
    var L = Object.assign({}, L0), svg = svgNovo(g, L);
    var subFim = moldura(svg, g, L, pal);
    var cats = g.categorias || [], n = cats.length || 1;
    var sEsq = (g.series && g.series[0]) || { nome: "Homens", cor: "#4F81BD", dados: [] };
    var sDir = (g.series && g.series[1]) || { nome: "Mulheres", cor: "#C0504D", dados: [] };
    var nEsq = g.series && g.series[2], nDir = g.series && g.series[3];
    var itensLeg = [
      { cor: g.esqCor || sEsq.cor || "#4F81BD", rot: g.esqRot || sEsq.nome },
      { cor: g.dirCor || sDir.cor || "#C0504D", rot: g.dirRot || sDir.nome }
    ];
    if (nEsq && nDir) itensLeg.push({ cor: "borda", rot: g.linhaRot || "Residentes nativos" });
    var legFim = legendaLinha(svg, itensLeg, subFim + L.legenda.fs * 2.1, L, pal, false);
    var y0 = legFim + 24, y1 = L.y1 - 10;
    var x0 = L.titulo.x + 36, x1 = L.W - L.titulo.x - 36;
    var fsCat = Math.min(L.tick, (y1 - y0) / n * 0.72);
    var maxCatW = Math.max.apply(null, [28].concat(cats.map(function (c) { return largura(c, fsCat); })));
    var gapC = maxCatW + 24, xc = (x0 + x1) / 2;
    var ladoW = Math.max(40, (x1 - x0 - gapC) / 2);
    var xE0 = xc - gapC / 2, xD0 = xc + gapC / 2;

    var mx = 0;
    [sEsq, sDir, nEsq, nDir].forEach(function (s) {
      if (!s || !s.dados) return;
      s.dados.forEach(function (d) { if (d[1] > mx) mx = d[1]; });
    });
    var esc = escalaY(0, mx || 1, g.eixo);
    var passo = (y1 - y0) / n, alt = passo * 0.74;
    var corEsq = corNoTema(g.esqCor || sEsq.cor || "#4F81BD", pal);
    var corDir = corNoTema(g.dirCor || sDir.cor || "#C0504D", pal);
    var corLin = corNoTema(g.linhaCor || "#FFFFFF", pal);

    // grade vertical simétrica e rótulos do eixo X
    esc.ticks.forEach(function (t) {
      var dx = (t / esc.max) * ladoW;
      if (t === 0) {
        [xE0, xD0].forEach(function (gx) {
          svg.appendChild(el("line", { x1: gx, x2: gx, y1: y0, y2: y1, stroke: pal.zero, "stroke-width": 1.4 }));
        });
        svg.appendChild(texto(F.eixo(0, esc.passo), {
          x: xc, y: y1 + 14, "font-size": L.tick, fill: pal.eixo,
          "text-anchor": "middle", "dominant-baseline": "hanging"
        }));
        return;
      }
      [-1, 1].forEach(function (sgn) {
        var gx = (sgn < 0 ? xE0 : xD0) + sgn * dx;
        svg.appendChild(el("line", {
          x1: gx, x2: gx, y1: y0, y2: y1,
          stroke: pal.grade, "stroke-width": 1, "stroke-dasharray": "4 4"
        }));
        svg.appendChild(texto(F.eixo(t, esc.passo), {
          x: gx, y: y1 + 14, "font-size": L.tick, fill: pal.eixo,
          "text-anchor": "middle", "dominant-baseline": "hanging"
        }));
      });
    });

    // barras horizontais (k = 0 embaixo .. n - 1 no topo)
    var ptsE = [], ptsD = [];
    for (var k = 0; k < n; k++) {
      var yc = y1 - passo * (k + 0.5), yb = y1 - passo * k, yt = yb - passo;
      var vE = (sEsq.dados[k] && sEsq.dados[k][1]) || 0;
      var vD = (sDir.dados[k] && sDir.dados[k][1]) || 0;
      var wE = (vE / esc.max) * ladoW, wD = (vD / esc.max) * ladoW;
      var rE = el("rect", { x: xE0 - wE, y: yc - alt / 2, width: Math.max(0.8, wE), height: alt, rx: 2, fill: corEsq });
      var tE = el("title"); tE.textContent = cats[k] + " · " + (g.esqRot || sEsq.nome) + ": " + F.valor(vE);
      rE.appendChild(tE);
      svg.appendChild(rE);
      var rD = el("rect", { x: xD0, y: yc - alt / 2, width: Math.max(0.8, wD), height: alt, rx: 2, fill: corDir });
      var tD = el("title"); tD.textContent = cats[k] + " · " + (g.dirRot || sDir.nome) + ": " + F.valor(vD);
      rD.appendChild(tD);
      svg.appendChild(rD);
      svg.appendChild(texto(cats[k], {
        x: xc, y: yc, "font-size": fsCat, fill: pal.texto,
        "text-anchor": "middle", "dominant-baseline": "central"
      }));
      if (nEsq && nDir) {
        var vnE = (nEsq.dados[k] && nEsq.dados[k][1]) || 0;
        var vnD = (nDir.dados[k] && nDir.dados[k][1]) || 0;
        var xnE = xE0 - (vnE / esc.max) * ladoW, xnD = xD0 + (vnD / esc.max) * ladoW;
        ptsE.push(xnE.toFixed(1) + "," + yb.toFixed(1), xnE.toFixed(1) + "," + yt.toFixed(1));
        ptsD.push(xnD.toFixed(1) + "," + yb.toFixed(1), xnD.toFixed(1) + "," + yt.toFixed(1));
      }
    }
    if (ptsE.length) {
      svg.appendChild(el("polyline", { points: ptsE.join(" "), fill: "none", stroke: corLin, "stroke-width": 2.4, "stroke-linejoin": "miter" }));
      svg.appendChild(el("polyline", { points: ptsD.join(" "), fill: "none", stroke: corLin, "stroke-width": 2.4, "stroke-linejoin": "miter" }));
    }
    return { svg: svg, L: L, pal: pal, ranking: true };
  }

  // Mapa dos EUA pintado por estado. As formas vêm uma vez só, no topo do
  // arquivo ("formas": {UF: {d, c}}, na tela de 975 x 610 do us-atlas, com o
  // centroide em c); cada estado do cartão diz a cor ("cor"), ou a
  // intensidade de uma cor só ("int", de 0 a 1, na "cor" do cartão), o
  // rótulo e a dica. Estado sem cor fica no cinza de "fora da disputa". Os
  // pequenos demais ("foraDoMapa") têm o rótulo numa coluna à direita.
  function construirEstados(cartao, L0, nomeTema) {
    var g = graficoDe(cartao), pal = PALETAS[nomeTema], L = Object.assign({}, L0);
    var svg = svgNovo(g, L), formas = g.formas || {};
    var yLeg = legendaLinha(svg, (g.legenda || []).map(function (it) {
      var m = /^escala:([\d.]+)$/.exec(it.cor);
      return m ? { rot: it.rot, cor: g.cor, opacidade: preenchimento(+m[1]) } : it;
    }), moldura(svg, g, L, pal) + L.legenda.fs * 2.2, L, pal);
    function preenchimento(v) { return 0.12 + 0.88 * v; }
    var fs = Math.round(L.tick * 0.72), fora = g.foraDoMapa || [];
    var colW = fora.length ? largura("WW 88", fs) + fs * 2.6 : 0;
    var ax0 = L.titulo.x, ax1 = L.W - L.titulo.x - colW, ay0 = yLeg + L.legenda.fs * 1.4,
        ay1 = L.fonte.y - L.fonte.fs * 2.4;
    var v = g.vista || [0, 0, 975, 610], esc = Math.min((ax1 - ax0) / (v[2] - v[0]), (ay1 - ay0) / (v[3] - v[1]));
    var tx = ax0 + ((ax1 - ax0) - (v[2] - v[0]) * esc) / 2, ty = ay0 + ((ay1 - ay0) - (v[3] - v[1]) * esc) / 2;
    var X = function (x) { return tx + (x - v[0]) * esc; }, Y = function (y) { return ty + (y - v[1]) * esc; };
    var camada = el("g", { transform: "translate(" + tx + " " + ty + ") scale(" + esc + ") translate(" + (-v[0]) + " " + (-v[1]) + ")" });
    var porUf = {};
    (g.estados || []).forEach(function (e) { porUf[e.uf] = e; });
    function corDe(e) {
      if (e.cor === "pendente") return { fill: pal.suave, "fill-opacity": 0.5 };
      if (e.cor) return { fill: corNoTema(e.cor, pal), "fill-opacity": 1 };
      if (e.int !== undefined) return { fill: corNoTema(g.cor, pal), "fill-opacity": preenchimento(e.int) };
      return { fill: pal.suave, "fill-opacity": 0.16 };
    }
    // escuro sobre cor forte, a do texto sobre o resto
    function corRotulo(e) {
      var forte = (e.cor && e.cor !== "pendente") || (e.int !== undefined && preenchimento(e.int) > 0.55);
      return forte ? "#ffffff" : pal.texto;
    }
    Object.keys(formas).forEach(function (uf) {
      var e = porUf[uf] || { uf: uf };
      var p = el("path", Object.assign({ d: formas[uf].d, stroke: pal.bg, "stroke-width": 1.4,
                                         "vector-effect": "non-scaling-stroke", "stroke-linejoin": "round" }, corDe(e)));
      if (e.dica) { var t = el("title", {}); t.textContent = e.dica; p.appendChild(t); }
      p.addEventListener("mouseenter", function () { p.setAttribute("stroke", pal.texto); p.setAttribute("stroke-width", 2.6); camada.appendChild(p); });
      p.addEventListener("mouseleave", function () { p.setAttribute("stroke", pal.bg); p.setAttribute("stroke-width", 1.4); });
      camada.appendChild(p);
    });
    svg.appendChild(camada);
    // "destaque": contorno grosso, numa camada por cima, para não ficar
    // escondido sob a divisa do vizinho
    var contornos = el("g", { transform: camada.getAttribute("transform"), "pointer-events": "none" });
    (g.estados || []).forEach(function (e) {
      if (!e.destaque || !formas[e.uf]) return;
      contornos.appendChild(el("path", { d: formas[e.uf].d, fill: "none", stroke: pal.texto, "stroke-width": 3,
                                         "vector-effect": "non-scaling-stroke", "stroke-linejoin": "round" }));
    });
    svg.appendChild(contornos);
    var rotulos = el("g", { "pointer-events": "none" });
    Object.keys(formas).forEach(function (uf) {
      var e = porUf[uf];
      if (!e || !e.rot || fora.indexOf(uf) >= 0) return;
      var c = formas[uf].c;
      rotulos.appendChild(texto(e.rot, { x: X(c[0]), y: Y(c[1]), "font-size": fs, "font-weight": "bold",
                                         fill: corRotulo(e), "text-anchor": "middle", "dominant-baseline": "central" }));
    });
    // coluna dos pequenos: em ordem de altura, afastados o bastante para não
    // se encostarem, com um traço até o estado
    var col = fora.filter(function (uf) { return formas[uf] && porUf[uf]; })
      .map(function (uf) { return { uf: uf, ay: Y(formas[uf].c[1]), ax: X(formas[uf].c[0]) }; })
      .sort(function (a, b) { return a.ay - b.ay; });
    var passo = fs * 1.75;
    col.forEach(function (o, k) { o.y = Math.max(o.ay, k ? col[k - 1].y + passo : -Infinity); });
    var excesso = col.length ? col[col.length - 1].y - (ay1 - fs) : 0;
    if (excesso > 0) col.forEach(function (o) { o.y -= excesso; });
    var xc = ax1 + fs * 1.6;
    col.forEach(function (o) {
      var e = porUf[o.uf], t = fs * 0.95;
      rotulos.appendChild(el("polyline", { points: o.ax + "," + o.ay + " " + (xc - fs * 0.9) + "," + o.y + " " + (xc - 4) + "," + o.y,
                                           fill: "none", stroke: pal.suave, "stroke-width": 1.2, opacity: 0.7 }));
      rotulos.appendChild(el("circle", { cx: o.ax, cy: o.ay, r: 2.5, fill: pal.texto, opacity: 0.8 }));
      rotulos.appendChild(amostra({ cor: e.cor || (e.int !== undefined ? g.cor : "nenhuma"),
                                    opacidade: e.int !== undefined ? preenchimento(e.int) : 1 }, xc, o.y, t, pal));
      var rot = e.rot && e.rot !== o.uf && e.rot.indexOf(o.uf) !== 0 ? o.uf + " " + e.rot : (e.rot || o.uf);
      rotulos.appendChild(texto(rot, { x: xc + t + 8, y: o.y, "font-size": fs, fill: pal.texto,
                                       "dominant-baseline": "central" }));
    });
    svg.appendChild(rotulos);
    return { svg: svg, L: L, pal: pal, ranking: true };
  }

  // Hemiciclo: uma bolinha por cadeira, em fileiras de meia-lua, os grupos em
  // fatias da esquerda para a direita na ordem do arquivo ("grupos": [{nome,
  // n, cor, apagado}]). A linha do meio marca a metade da Casa.
  function construirHemiciclo(cartao, L0, nomeTema) {
    var g = graficoDe(cartao), pal = PALETAS[nomeTema], L = Object.assign({}, L0);
    var svg = svgNovo(g, L), grupos = g.grupos || [];
    var N = grupos.reduce(function (a, gr) { return a + gr.n; }, 0);
    var yLeg = legendaLinha(svg, grupos.map(function (gr) {
      return { rot: gr.nome + ": " + gr.n, cor: gr.cor, apagado: gr.apagado };
    }), moldura(svg, g, L, pal) + L.legenda.fs * 2.2, L, pal, true);
    // a conta é feita num hemiciclo de raio 1 e depois levada à tela: assim
    // a bolinha de fora e o rótulo da maioria entram na medida do espaço
    var nr, s, cap, rIn = 0.36;
    for (nr = 2; nr < 40; nr++) {
      s = (1 - rIn) / (nr - 1);
      cap = [];
      for (var i = 0; i < nr; i++) cap.push(Math.floor(Math.PI * (rIn + i * s) / s) + 1);
      if (cap.reduce(function (a, b) { return a + b; }, 0) >= N) break;
    }
    var topoRot = g.maioria ? L.tick * 2.2 : 0;
    var ay0 = yLeg + L.legenda.fs * 1.4 + topoRot, ay1 = L.fonte.y - L.fonte.fs * 3;
    var Rout = Math.min((L.W - 2 * L.titulo.x) / 2 / (1 + 0.45 * s), (ay1 - ay0) / (1 + 0.9 * s));
    rIn *= Rout; s *= Rout;
    var cx = L.W / 2, cy = ay0 + Rout + 0.45 * s;
    // distribui as N cadeiras pelas fileiras na proporção da capacidade
    var totalCap = cap.reduce(function (a, b) { return a + b; }, 0);
    var k = cap.map(function (c) { return Math.floor(N * c / totalCap); });
    var resto = N - k.reduce(function (a, b) { return a + b; }, 0);
    for (var j = nr - 1; resto > 0; j = (j - 1 + nr) % nr) { if (k[j] < cap[j]) { k[j]++; resto--; } }
    var lugares = [];
    k.forEach(function (n, i) {
      var r = rIn + i * s;
      for (var m = 0; m < n; m++) lugares.push({ th: n > 1 ? Math.PI * (1 - m / (n - 1)) : Math.PI / 2, r: r });
    });
    lugares.sort(function (a, b) { return b.th - a.th || b.r - a.r; });
    var raio = s * 0.4, p = 0;
    var bolas = el("g", {});
    grupos.forEach(function (gr) {
      var dica = gr.nome + ": " + gr.n + (gr.n === 1 ? " cadeira" : " cadeiras");
      var cg = el("g", {});
      for (var m = 0; m < gr.n; m++, p++) {
        var lu = lugares[p], x = cx + lu.r * Math.cos(lu.th), y = cy - lu.r * Math.sin(lu.th), at;
        if (gr.cor === "vazio") at = { fill: "none", stroke: pal.suave, "stroke-width": 2 };
        else at = { fill: corNoTema(gr.cor, pal), "fill-opacity": gr.apagado ? 0.3 : 1,
                    stroke: gr.apagado ? corNoTema(gr.cor, pal) : null, "stroke-width": gr.apagado ? 1.8 : null };
        cg.appendChild(el("circle", Object.assign({ cx: x, cy: y, r: gr.cor === "vazio" ? raio - 1 : raio }, at)));
      }
      var t = el("title", {}); t.textContent = dica; cg.appendChild(t);
      cg.addEventListener("mouseenter", function () { cg.setAttribute("opacity", 0.75); });
      cg.addEventListener("mouseleave", function () { cg.removeAttribute("opacity"); });
      bolas.appendChild(cg);
    });
    // a metade: um traço vertical no meio, acima das cadeiras
    svg.appendChild(el("line", { x1: cx, x2: cx, y1: cy - rIn + raio * 2, y2: cy - Rout - raio * 2.2, stroke: pal.texto,
                                 "stroke-width": 1.5, "stroke-dasharray": "5 5", opacity: 0.55 }));
    svg.appendChild(bolas);
    if (g.maioria) {
      svg.appendChild(texto("maioria: " + g.maioria, { x: cx, y: cy - Rout - raio * 2.2 - L.tick * 0.5,
        "font-size": L.tick * 0.85, fill: pal.texto, "text-anchor": "middle" }));
    }
    if (g.centro) {
      // o número grande encolhe até caber no vão do meio ("54 x 44" é largo)
      svg.appendChild(texto(g.centro[0], { x: cx, y: cy - rIn * 0.42, "font-weight": "bold",
                                           "font-size": corpoQueCabe(g.centro[0], rIn * 0.5, rIn * 1.45, "bold"),
                                           fill: pal.texto, "text-anchor": "middle" }));
      svg.appendChild(texto(g.centro[1], { x: cx, y: cy - rIn * 0.08, "font-size": Math.min(rIn * 0.2, L.tick * 1.1),
                                           fill: pal.texto, "text-anchor": "middle" }));
    }
    return { svg: svg, L: L, pal: pal, ranking: true };
  }

  // Distritos: a mesma grade de eleitores ("eleitores": linhas de letras, uma
  // por eleitor, e "partidos": {letra: {nome, cor}}) partida em distritos de
  // jeitos diferentes, um quadro por "painel" ({rot, distritos: linhas com o
  // número do distrito de cada eleitor}). O fundo do distrito tem a cor de
  // quem ganha nele; a linha grossa é a divisa.
  function contarDistritos(g, pn) {
    var cont = {};
    g.eleitores.forEach(function (lin, i) {
      lin.split("").forEach(function (e, j) {
        var d = pn.distritos[i][j];
        cont[d] = cont[d] || {};
        cont[d][e] = (cont[d][e] || 0) + 1;
      });
    });
    var venc = {};
    Object.keys(cont).forEach(function (d) {
      venc[d] = Object.keys(cont[d]).sort(function (a, b) { return cont[d][b] - cont[d][a]; })[0];
    });
    return { cont: cont, venc: venc };
  }
  function construirDistritos(cartao, L0, nomeTema) {
    var g = graficoDe(cartao), pal = PALETAS[nomeTema], L = Object.assign({}, L0);
    var svg = svgNovo(g, L), letras = Object.keys(g.partidos);
    var yLeg = legendaLinha(svg, letras.map(function (a) {
      return { rot: "Eleitor " + g.partidos[a].nome.toLowerCase(), cor: g.partidos[a].cor };
    }), moldura(svg, g, L, pal) + L.legenda.fs * 2.2, L, pal, true);
    var nl = g.eleitores.length, nc = g.eleitores[0].length, P = g.paineis.length;
    var fs = L.tick, rotH = fs * 2.1, resH = fs * 2.3;
    var ax0 = L.titulo.x, ax1 = L.W - L.titulo.x, ay0 = yLeg + L.legenda.fs * 1.2, ay1 = L.fonte.y - L.fonte.fs * 2;
    var lado = L.W > 1500, gapP = lado ? 70 : fs * 0.8, cel;
    if (lado) cel = Math.min(((ax1 - ax0) - gapP * (P - 1)) / P / nc, (ay1 - ay0 - rotH - resH) / nl);
    else cel = Math.min((ax1 - ax0) / nc, (ay1 - ay0 - P * (rotH + resH) - gapP * (P - 1)) / (P * nl));
    var gw = cel * nc, gh = cel * nl;
    var totalW = lado ? gw * P + gapP * (P - 1) : gw, totalH = lado ? rotH + gh + resH : P * (rotH + gh + resH) + gapP * (P - 1);
    var x0 = (L.W - totalW) / 2, y0 = ay0 + (ay1 - ay0 - totalH) / 2;
    g.paineis.forEach(function (pn, k) {
      var px = lado ? x0 + k * (gw + gapP) : x0, py = lado ? y0 : y0 + k * (rotH + gh + resH + gapP);
      var gy = py + rotH, r = contarDistritos(g, pn);
      svg.appendChild(texto(pn.rot, { x: px + gw / 2, y: py + rotH * 0.45, "font-size": corpoQueCabe(pn.rot, fs, gw, "bold"),
                                      "font-weight": "bold", fill: pal.texto, "text-anchor": "middle" }));
      // fundo por célula, agrupado por distrito para a dica
      var grupos = {};
      Object.keys(r.cont).sort().forEach(function (d, n) {
        var c = r.cont[d], p = g.partidos[r.venc[d]];
        var gd = el("g", {}), t = el("title", {});
        t.textContent = "Distrito " + (n + 1) + ": " + letras.map(function (a) {
          return (c[a] || 0) + " " + g.partidos[a].nome.toLowerCase();
        }).join(", ") + "; vence o " + p.nome.toLowerCase();
        gd.appendChild(t);
        grupos[d] = { g: gd, cor: corNoTema(p.cor, pal) };
        svg.appendChild(gd);
      });
      for (var i = 0; i < nl; i++) {
        for (var j = 0; j < nc; j++) {
          var d = pn.distritos[i][j], gr = grupos[d], x = px + j * cel, y = gy + i * cel;
          gr.g.appendChild(el("rect", { x: x, y: y, width: cel, height: cel, fill: gr.cor, "fill-opacity": 0.4 }));
          gr.g.appendChild(el("circle", { cx: x + cel / 2, cy: y + cel / 2, r: cel * 0.3,
                                          fill: corNoTema(g.partidos[g.eleitores[i][j]].cor, pal) }));
        }
      }
      // divisas: cada lado de célula que encosta em outro distrito ou na borda
      var tr = [];
      for (i = 0; i < nl; i++) {
        for (j = 0; j < nc; j++) {
          var dd = pn.distritos[i][j], xx = px + j * cel, yy = gy + i * cel;
          if (i === 0 || pn.distritos[i - 1][j] !== dd) tr.push("M" + xx + "," + yy + "h" + cel);
          if (i === nl - 1 || pn.distritos[i + 1][j] !== dd) tr.push("M" + xx + "," + (yy + cel) + "h" + cel);
          if (j === 0 || pn.distritos[i][j - 1] !== dd) tr.push("M" + xx + "," + yy + "v" + cel);
          if (j === nc - 1 || pn.distritos[i][j + 1] !== dd) tr.push("M" + (xx + cel) + "," + yy + "v" + cel);
        }
      }
      svg.appendChild(el("path", { d: tr.join(""), stroke: pal.texto, "stroke-width": Math.max(3, cel * 0.07),
                                   "stroke-linecap": "round", fill: "none", "pointer-events": "none" }));
      var placar = letras.map(function (a) {
        var n = Object.keys(r.venc).filter(function (d) { return r.venc[d] === a; }).length;
        return g.partidos[a].nome + " " + n;
      }).join("  x  ");
      svg.appendChild(texto("Deputados: " + placar, { x: px + gw / 2, y: gy + gh + resH * 0.62, "font-size": fs * 1.05,
                                                      fill: pal.texto, "text-anchor": "middle", "font-weight": "bold" }));
    });
    return { svg: svg, L: L, pal: pal, ranking: true };
  }

  // Dispersão: um ponto por item ("pontos": [{x, y, ate, rot, cor, destaque,
  // dica}]), eixos numéricos com rótulo ("eixoX"/"eixoY": {rot, min, max,
  // zero}) e, se houver, a reta de tendência ("reta": {a, b, de, ate, rot}:
  // y = a + b·x entre x = de e x = ate). "ate" num ponto desenha um traço
  // vertical de y até ate (o resultado parcial e o que falta apurar). O ponto
  // com "destaque" sai maior, com o rótulo em negrito e a "nota" ao lado.
  // "eixoX": {log: true} põe o eixo X em escala logarítmica (marcas 1, 2 e 5
  // vezes potências de 10) e a reta passa a ser y = a + b·log10(x). "eixoY":
  // {log: true} faz o mesmo no eixo Y, e a reta vira log10(y) = a + b·x (ou
  // b·log10(x), com os dois eixos em log). "raio" num
  // ponto multiplica o tamanho da bolinha (ex.: pela população) e
  // "opacidade" deixa as bolinhas grandes sem esconder as de baixo.
  // ---------- simulador de valuation (tipo "simulador") ----------
  // Trazido do ftm-dados. A receita cresce "cresc"% ao ano a partir da base
  // escolhida; o preço/vendas de hoje (preço × ações ÷ receita) vai em linha
  // reta até o de saída, P/L × margem, no último ano. A meta é o preço de hoje
  // corrigido pelo retorno exigido. As premissas moram no cartão (cartao.sim).
  function simular(g, e) {
    var r0 = g.bases[e.base || 0].v, n = Math.max(1, Math.round(e.anos)), ac = g.acoes;
    var ps0 = g.preco * ac / r0, psf = e.pl * e.margem / 100;
    var anos = [], precos = [], metas = [], receitas = [];
    for (var a = 0; a <= n; a++) {
      var rec = r0 * Math.pow(1 + e.cresc / 100, a), ps = ps0 + (psf - ps0) * a / n;
      anos.push(a); receitas.push(rec);
      precos.push(rec * ps / ac);
      metas.push(g.preco * Math.pow(1 + e.retorno / 100, a));
    }
    var pN = precos[n], mN = metas[n];
    return { n: n, anos: anos, precos: precos, metas: metas, receitas: receitas, r0: r0,
             precoN: pN, metaN: mN, retornoAno: (Math.pow(Math.max(pN, 0) / g.preco, 1 / n) - 1) * 100 };
  }
  function usdSim(v) { return (v < 0 ? "−" : "") + "US$ " + nf(0).format(Math.abs(v)); }

  function construirSimulador(cartao, L0, nomeTema) {
    var g = graficoDe(cartao), pal = PALETAS[nomeTema], L = Object.assign({}, L0);
    var e = cartao.sim || g.padrao, s = simular(g, e);
    var svg = svgNovo(g, L), fimSub = moldura(svg, g, L, pal);
    var estreito = L.W < L.H * 1.2, u = estreito ? 30 : 26;
    var c = { x0: L.titulo.x, x1: L.W - L.titulo.x, y0: fimSub + u * 1.4, y1: L.fonte.y - L.fonte.fs * 1.6 };
    var AZ = "#4F81BD", VD = "#9BBB59", VM = "#C0504D", bate = s.precoN >= s.metaN, corRes = bate ? VD : VM;
    var qs = [
      { rot: "Meta no ano " + s.n, valor: usdSim(s.metaN), det: usdSim(g.preco) + " a " + pct(e.retorno, 1) + " ao ano", cor: VD },
      { rot: "Preço projetado no ano " + s.n, valor: usdSim(s.precoN), det: bate ? "acima da meta" : "abaixo da meta", cor: corRes },
      { rot: "Retorno anual implícito", valor: pct(s.retornoAno, 1), det: "contra " + pct(e.retorno, 1) + " exigidos", cor: corRes },
      { rot: "Receita no ano " + s.n, valor: usdSim(s.receitas[s.n]) + " bi",
        det: nf(1).format(s.receitas[s.n] / s.r0) + "× a de hoje", cor: "#FFFFFF" }
    ];
    var nc = estreito ? 2 : 4, nl = Math.ceil(qs.length / nc), gap = u * 0.6, hq = u * 3.7;
    var wq = (c.x1 - c.x0 - gap * (nc - 1)) / nc;
    qs.forEach(function (q, k) {
      var x = c.x0 + (k % nc) * (wq + gap), y = c.y0 + Math.floor(k / nc) * (hq + gap), p = u * 0.7;
      svg.appendChild(el("rect", { x: x, y: y, width: wq, height: hq, rx: 10, fill: pal.texto, "fill-opacity": 0.05,
                                   stroke: pal.grade, "stroke-width": 1.5 }));
      svg.appendChild(texto(q.rot, { x: x + p, y: y + u * 1.05, "font-size": corpoQueCabe(q.rot, u * 0.85, wq - 2 * p), fill: pal.suave }));
      svg.appendChild(texto(q.valor, { x: x + p, y: y + u * 2.55, "font-size": corpoQueCabe(q.valor, u * 1.6, wq - 2 * p, "bold"),
                                       "font-weight": "bold", fill: corNoTema(q.cor, pal) }));
      svg.appendChild(texto(q.det, { x: x + p, y: y + u * 3.3, "font-size": corpoQueCabe(q.det, u * 0.75, wq - 2 * p), fill: pal.suave }));
    });
    var yL = c.y0 + nl * (hq + gap) + u * 0.6, fsL = u * 0.85, premio = e.retorno - g.juros.v;
    var itens = [
      { cor: AZ, t: "Preço da ação (o preço/vendas converge para P/L × margem)" },
      { cor: VD, t: "Meta: " + pct(e.retorno, 1) + " ao ano (" + g.juros.rot + ", " + pct(g.juros.v, 2) +
        (Math.abs(premio) >= 0.05 ? (premio > 0 ? ", + " : ", − ") + nf(1).format(Math.abs(premio)) + " p.p." : "") + ")" }
    ];
    var xl = c.x0, linhaL = 0;
    itens.forEach(function (it) {
      var w = fsL * 1.6 + largura(it.t, fsL) + fsL * 2;
      if (xl > c.x0 && xl + w > c.x1) { xl = c.x0; linhaL++; }
      var yy = yL + linhaL * fsL * 1.6;
      svg.appendChild(el("rect", { x: xl, y: yy, width: fsL, height: fsL, rx: 2, fill: it.cor }));
      svg.appendChild(texto(it.t, { x: xl + fsL * 1.5, y: yy + fsL * 0.85, "font-size": fsL, fill: pal.suave }));
      xl += w;
    });
    var gx0 = c.x0 + u * 3.6, gx1 = c.x1 - u * (estreito ? 4.2 : 5.2);
    var gy0 = yL + (linhaL + 1) * fsL * 1.6 + u * 0.8, gy1 = c.y1 - u * 1.6;
    var mx = Math.max.apply(null, s.precos.concat(s.metas)), mn = Math.min(0, Math.min.apply(null, s.precos));
    var passo = passoBonito(mx - mn, 5), topo = Math.ceil(mx * 1.05 / passo) * passo, piso = Math.floor(mn / passo) * passo;
    function X(a) { return gx0 + (gx1 - gx0) * a / s.n; }
    function Y(v) { return gy1 - (gy1 - gy0) * (v - piso) / (topo - piso); }
    for (var v = piso; v <= topo + 1e-9; v += passo) {
      svg.appendChild(el("line", { x1: gx0, x2: gx1, y1: Y(v), y2: Y(v), stroke: Math.abs(v) < 1e-9 ? pal.zero : pal.grade,
                                   "stroke-width": Math.abs(v) < 1e-9 ? 2 : 1.5 }));
      svg.appendChild(texto(usdSim(v), { x: gx0 - u * 0.4, y: Y(v) + u * 0.32, "font-size": u * 0.8, fill: pal.suave, "text-anchor": "end" }));
    }
    s.anos.forEach(function (a) {
      svg.appendChild(texto(a === 0 ? "Hoje" : "Ano " + a, { x: X(a), y: gy1 + u * 1.15, "font-size": u * 0.8, fill: pal.suave,
                                                             "text-anchor": "middle" }));
    });
    function caminho(vs) { return vs.map(function (v, a) { return (a ? "L" : "M") + X(a) + "," + Y(v); }).join(" "); }
    svg.appendChild(el("path", { d: caminho(s.precos) + " L" + X(s.n) + "," + Y(Math.max(piso, 0)) + " L" + X(0) + "," +
                                    Y(Math.max(piso, 0)) + " Z", fill: AZ, "fill-opacity": 0.18 }));
    [[s.metas, VD], [s.precos, AZ]].forEach(function (par) {
      svg.appendChild(el("path", { d: caminho(par[0]), fill: "none", stroke: par[1], "stroke-width": u * 0.22, "stroke-linejoin": "round" }));
      par[0].forEach(function (v, a) { svg.appendChild(el("circle", { cx: X(a), cy: Y(v), r: u * 0.22, fill: par[1] })); });
    });
    var yP = Y(s.precoN), yM = Y(s.metaN), dist = u * 1.1;
    if (Math.abs(yP - yM) < dist) { var meio = (yP + yM) / 2, sg = yP <= yM ? -1 : 1; yP = meio + sg * dist / 2; yM = meio - sg * dist / 2; }
    svg.appendChild(texto(usdSim(s.precoN), { x: X(s.n) + u * 0.5, y: yP + u * 0.33, "font-size": u * 0.9, "font-weight": "bold", fill: AZ }));
    svg.appendChild(texto(usdSim(s.metaN), { x: X(s.n) + u * 0.5, y: yM + u * 0.33, "font-size": u * 0.9, "font-weight": "bold", fill: VD }));
    svg.appendChild(texto(usdSim(g.preco), { x: X(0) + u * 0.4, y: Y(g.preco) + u * 1.2, "font-size": u * 0.85, "font-weight": "bold",
                                             fill: pal.texto }));
    return { svg: svg, L: L, pal: pal, ranking: true };
  }

  // Os controles: a receita-base em botões e, para cada premissa, um
  // deslizador com caixa de número. Mexer em qualquer um redesenha.
  function controlesSimulador(cartao) {
    var g = cartao.grafico, e = cartao.sim = Object.assign({}, g.padrao);
    var box = html("div", { "class": "sim-controles" });
    var bases = html("div", { "class": "periodos sim-bases", role: "group", "aria-label": "Receita-base" });
    bases.appendChild(html("span", { "class": "sim-rotulo", texto: "Receita de hoje:" }));
    g.bases.forEach(function (b, k) {
      var bt = html("button", { type: "button", texto: b.rot + " (US$ " + nf(1).format(b.v) + " bi)", "aria-pressed": String(k === e.base) });
      bt.addEventListener("click", function () {
        e.base = k;
        Array.prototype.forEach.call(bases.querySelectorAll("button"), function (x, j) { x.setAttribute("aria-pressed", String(j === k)); });
        desenhar(cartao, true);
      });
      bases.appendChild(bt);
    });
    box.appendChild(bases);
    var grade = html("div", { "class": "sim-grade" });
    [["cresc", "Crescimento anual da receita (%)", 0, 150, 1],
     ["margem", "Margem líquida no fim (%)", 0, 60, 1],
     ["pl", "P/L de saída (x)", 5, 80, 1],
     ["retorno", "Retorno exigido ao ano (%)", 0, 25, 0.1],
     ["anos", "Horizonte (anos)", 1, 10, 1]].forEach(function (c) {
      var k = c[0], id = g.id + "-" + k;
      var campo = html("div", { "class": "sim-campo" });
      campo.appendChild(html("label", { "for": id, texto: c[1] }));
      var linha = html("div", { "class": "sim-linha" });
      var r = html("input", { type: "range", id: id, min: c[2], max: c[3], step: c[4], value: e[k] });
      var n = html("input", { type: "number", min: c[2], max: c[3], step: c[4], value: e[k], "aria-label": c[1] });
      function aplicar(v, origem) {
        v = parseFloat(String(v).replace(",", "."));
        if (isNaN(v)) return;
        v = Math.min(c[3], Math.max(c[2], v));
        e[k] = v;
        if (origem !== r) r.value = v;
        if (origem !== n) n.value = v;
        desenhar(cartao, true);
      }
      r.addEventListener("input", function () { aplicar(r.value, r); });
      n.addEventListener("change", function () { aplicar(n.value, n); });
      linha.appendChild(r);
      linha.appendChild(n);
      campo.appendChild(linha);
      grade.appendChild(campo);
    });
    box.appendChild(grade);
    var volta = html("button", { type: "button", "class": "btn sim-voltar", texto: "Voltar ao padrão" });
    volta.addEventListener("click", function () {
      var novo = controlesSimulador(cartao);
      box.replaceWith(novo);
      desenhar(cartao, true);
    });
    box.appendChild(volta);
    return box;
  }

  // "quadros": {ano: {pontos, reta, legenda}} faz uma dispersão por ano; o ano
  // vem da barra abaixo do gráfico (cartao.ano) e o título troca o anoPadrao
  // pelo ano escolhido. "regioes" filtra os pontos por região (cartao.regiao),
  // recalcula a reta de tendência e a legenda, ajusta os eixos e rotula os
  // países que couberem. "pontoPadrao" completa cada ponto (cor, opacidade) e
  // "dicaModelo" monta a caixa do mouse: linhas com {campo} ou {campo:casas}.
  function pontosDaRegiao(pontos, regId) {
    if (!regId || regId === "todas") return pontos || [];
    // "ocde" e grupos extras (ex.: "brics", marcado no ponto em "grupo") cruzam as regiões
    return (pontos || []).filter(function (p) { return regId === "ocde" ? !!p.ocde : (p.reg === regId || p.grupo === regId); });
  }
  function quadroDispersao(cartao) {
    var g0 = graficoDe(cartao), g = g0;
    if (g0.quadros) {
      var ano = cartao.ano && g0.quadros[cartao.ano] ? cartao.ano : g0.anoPadrao;
      g = Object.assign({}, g0, g0.quadros[ano], { anoAtual: ano,
        titulo: ano === g0.anoPadrao ? g0.titulo : String(g0.titulo).replace(new RegExp(g0.anoPadrao + "(?!.*" + g0.anoPadrao + ")"), ano) });
    }
    var regId = cartao.regiao;
    if (!regId || regId === "todas" || !g.regioes) return g;
    var regObj = g.regioes.filter(function (r) { return r.id === regId; })[0];
    var filtrados = pontosDaRegiao(g.pontos, regId);
    if (!filtrados.length) return g;
    var autoRot = filtrados.length <= 35;
    var pts = filtrados.map(function (p) {
      var q = Object.assign({}, p);
      if (autoRot && !q.rot && q.n) q.rot = q.n;
      return q;
    });
    var logX = !!(g.eixoX || {}).log, logY = !!(g.eixoY || {}).log;
    var tx = function (v) { return logX ? Math.log(v) / Math.LN10 : v; };
    var ty = function (v) { return logY ? Math.log(v) / Math.LN10 : v; };
    var reta = null, rVal = null;
    if (pts.length >= 3) {
      var n = pts.length, sx = 0, sy = 0;
      pts.forEach(function (p) { sx += tx(p.x); sy += ty(p.y); });
      var mx = sx / n, my = sy / n, sxx = 0, syy = 0, sxy = 0;
      pts.forEach(function (p) {
        var dx = tx(p.x) - mx, dy = ty(p.y) - my;
        sxx += dx * dx; syy += dy * dy; sxy += dx * dy;
      });
      if (sxx > 0 && syy > 0) {
        var b = sxy / sxx, a = my - b * mx;
        rVal = sxy / Math.sqrt(sxx * syy);
        var xsR = pts.map(function (p) { return p.x; });
        reta = { a: a, b: b, de: Math.min.apply(null, xsR), ate: Math.max.apply(null, xsR),
                 cor: (g.reta && g.reta.cor) || "#FFFFFF" };
      }
    }
    var dest = pts.filter(function (p) { return p.destaque; })[0];
    var corPad = (g.pontoPadrao && g.pontoPadrao.cor) || "#8a8a86";
    var nomeReg = regObj ? regObj.rot : regId;
    var leg = dest
      ? [{ rot: dest.rot || dest.n || "Brasil", cor: dest.cor || "#C0504D" },
         { rot: "Demais países (" + (pts.length - 1) + ")", cor: corPad }]
      : [{ rot: nomeReg + " (" + pts.length + " países)", cor: corPad }];
    if (reta && rVal !== null) {
      leg.push({ rot: "Tendência linear (r = " + nf(2).format(rVal).replace("-", "\u2212") + ")", cor: "linha:" + reta.cor });
    }
    var exNovo = Object.assign({}, g.eixoX);
    delete exNovo.min; delete exNovo.max;
    var eyNovo = Object.assign({}, g.eixoY);
    delete eyNovo.min; delete eyNovo.max;
    if (pts.some(function (p) { return p.y < 0; })) eyNovo.zero = false;
    return Object.assign({}, g, {
      pontos: pts, reta: reta, legenda: leg, eixoX: exNovo, eixoY: eyNovo,
      subtitulo: (g.subtitulo ? g.subtitulo + " · " : "") + nomeReg,
    });
  }
  function linhasDica(g, p) {
    // "Nome: um dado; outro dado" vira uma linha para o nome e uma por dado
    if (!g.dicaModelo) return p.dica ? p.dica.replace(": ", "; ").split("; ") : [];
    return g.dicaModelo.map(function (m) {
      return m.replace(/\{(\w+)(?::(\d))?\}/g, function (_, k, c) {
        var v = p[k];
        return typeof v === "number" ? nf(c === undefined ? 0 : +c).format(v) : (v === undefined ? "" : v);
      });
    });
  }

  function construirDispersao(cartao, L0, nomeTema) {
    var g = quadroDispersao(cartao), pal = PALETAS[nomeTema], L = Object.assign({}, L0);
    var Fx = UNIDADES[(g.eixoX || {}).unidade] || UNIDADES.n, Fy = UNIDADES[(g.eixoY || {}).unidade] || UNIDADES.n;
    // "oculto" num ponto: entra na reta e no r (calculados antes), mas não é desenhado nem conta na escala
    var svg = svgNovo(g, L), pts = (g.pontos || []).filter(function (p) { return !p.oculto; })
      .map(function (p) { return Object.assign({}, g.pontoPadrao || {}, p); });
    var logX = !!(g.eixoX || {}).log, tx = function (v) { return logX ? Math.log(v) / Math.LN10 : v; };
    var logY = !!(g.eixoY || {}).log, ty = function (v) { return logY ? Math.log(v) / Math.LN10 : v; };
    var yReta = function (r, x) { var v = r.a + r.b * tx(x); return logY ? Math.pow(10, v) : v; };
    var itensLeg = (g.legenda || []).map(function (it) {
      return it.cor && it.cor.indexOf("linha:") === 0 ? { rot: it.rot, cor: "nenhuma", linha: it.cor.slice(6) } : it;
    });
    var yLeg = legendaLinha(svg, itensLeg, moldura(svg, g, L, pal) + L.legenda.fs * 2.2, L, pal, true);
    var xs = pts.map(function (p) { return p.x; }), ys = [];
    pts.forEach(function (p) { ys.push(p.y); if (p.ate !== undefined) ys.push(p.ate); });
    if (g.reta) { ys.push(yReta(g.reta, g.reta.de), yReta(g.reta, g.reta.ate)); }
    // escala log: marcas 1, 2 e 5 vezes potências de 10 (ou mais densas, se a faixa for curta)
    function escalaLog(vals, eixo) {
      var lo = eixo.min !== undefined ? eixo.min : Math.min.apply(null, vals) / 1.15;
      var hi = eixo.max !== undefined ? eixo.max : Math.max.apply(null, vals) * 1.15;
      var l10 = function (v) { return Math.log(v) / Math.LN10; };
      function ticksLog(mults) {
        var out = [];
        for (var e10 = Math.floor(l10(lo)); e10 <= Math.ceil(l10(hi)); e10++) {
          mults.forEach(function (d) { var t = +(d * Math.pow(10, e10)).toPrecision(6); if (t >= lo && t <= hi) out.push(t); });
        }
        return out;
      }
      var tk = ticksLog([1, 2, 5]);
      if (tk.length < 3) tk = ticksLog([1, 1.5, 2, 3, 5, 7]);
      return { min: l10(lo), max: l10(hi), passo: 1, ticks: tk };
    }
    var ex = logX ? escalaLog(xs, g.eixoX)
      : escalaY(Math.min.apply(null, xs), Math.max.apply(null, xs), Object.assign({ zero: false }, g.eixoX));
    var ey = logY ? escalaLog(ys.filter(function (v) { return v > 0; }), g.eixoY)
      : escalaY(Math.min.apply(null, ys.concat([0])), Math.max.apply(null, ys.concat([0])), Object.assign({ zero: false }, g.eixoY));
    var fs = L.tick, tw = Math.max.apply(null, ey.ticks.map(function (t) { return largura(Fy.eixo(t, ey.passo), fs); }));
    var x0 = L.titulo.x + fs * 1.6 + tw + 14, x1 = L.W - L.titulo.x - 20;
    var y0 = yLeg + L.legenda.fs * 1.6, y1 = L.fonte.y - L.fonte.fs * 2 - fs * 3.2;
    var X = function (v) { return x0 + (tx(v) - ex.min) / (ex.max - ex.min) * (x1 - x0); };
    var Y = function (v) { return y1 - (ty(v) - ey.min) / (ey.max - ey.min) * (y1 - y0); };
    // grade e eixos
    ey.ticks.forEach(function (t) {
      var ehZeroY = !logY && t === 0;
      svg.appendChild(el("line", { x1: x0, x2: x1, y1: Y(t), y2: Y(t), stroke: ehZeroY ? (pal.zero || pal.texto) : pal.grade,
                                   "stroke-width": ehZeroY ? 1.5 : 1 }));
      svg.appendChild(texto(Fy.eixo(t, ey.passo), { x: x0 - 12, y: Y(t), "font-size": fs, fill: pal.texto,
                                                     "text-anchor": "end", "dominant-baseline": "central" }));
    });
    ex.ticks.forEach(function (t) {
      var ehZeroX = !logX && t === 0 && ex.min < 0 && ex.max > 0;
      svg.appendChild(el("line", { x1: X(t), x2: X(t), y1: y0, y2: y1, stroke: ehZeroX ? (pal.zero || pal.texto) : pal.grade,
                                   "stroke-width": ehZeroX ? 1.5 : 1 }));
      svg.appendChild(texto(Fx.eixo(t, ex.passo), { x: X(t), y: y1 + fs * 1.3, "font-size": fs, fill: pal.texto,
                                                     "text-anchor": "middle" }));
    });
    if ((g.eixoX || {}).rot) {
      svg.appendChild(texto(g.eixoX.rot, { x: (x0 + x1) / 2, y: y1 + fs * 2.9, "font-size": fs, fill: pal.texto,
                                           "text-anchor": "middle" }));
    }
    if ((g.eixoY || {}).rot) {
      var yr = (y0 + y1) / 2, xr = L.titulo.x + fs * 0.6;
      svg.appendChild(texto(g.eixoY.rot, { x: xr, y: yr, "font-size": fs, fill: pal.texto, "text-anchor": "middle",
                                           transform: "rotate(-90 " + xr + " " + yr + ")" }));
    }
    if (g.reta) {
      var r = g.reta, idClipD = "clip-disp-" + g.id + "-" + nomeTema;
      // a reta não sai da área do gráfico (passaria de zero vetos, por exemplo)
      svg.appendChild(el("defs", {}, [el("clipPath", { id: idClipD }, [
        el("rect", { x: x0, y: y0, width: x1 - x0, height: y1 - y0 })])]));
      svg.appendChild(el("line", { "clip-path": "url(#" + idClipD + ")",
                                   x1: X(r.de), x2: X(r.ate), y1: Y(yReta(r, r.de)), y2: Y(yReta(r, r.ate)),
                                   stroke: corNoTema(r.cor || "#FFFFFF", pal), "stroke-width": 2.5,
                                   "stroke-dasharray": "3 7", "stroke-linecap": "round", opacity: 0.85 }));
    }
    var raio = Math.max(7, fs * 0.36), fsR = Math.round(fs * 0.72);
    function raioDe(p) { return p.raio ? raio * p.raio : (p.destaque ? raio * 1.5 : raio); }
    // rótulos: o destaque primeiro; cada um tenta direita, esquerda, cima e
    // baixo, e fica no primeiro lado que não bate em outro rótulo nem sai da
    // área. Quem não couber em lado nenhum fica sem rótulo (a dica continua).
    var caixas = [];
    function livre(b) {
      if (b.x < x0 - 4 || b.x + b.w > L.W - L.titulo.x || b.y < y0 - fs || b.y + b.h > y1 + 2) return false;
      return !caixas.some(function (c) { return b.x < c.x + c.w && c.x < b.x + b.w && b.y < c.y + c.h && c.y < b.y + b.h; });
    }
    var posRot = {};
    pts.map(function (p, k) { return k; }).sort(function (a, b) {
      var d = (pts[b].destaque ? 1 : 0) - (pts[a].destaque ? 1 : 0);
      return d || (pts[b].raio || 0) - (pts[a].raio || 0);
    })
      .forEach(function (k) {
        var p = pts[k];
        if (!p.rot) return;
        var cx = X(p.x), cy = Y(p.y), rr = raioDe(p), f = p.destaque ? fs : fsR;
        var w = largura(p.rot, f, p.destaque ? "bold" : "normal"), h = f * 1.15;
        var lados = [
          { x: cx + rr + 6, y: cy, a: "start", b: { x: cx + rr + 6, y: cy - h / 2, w: w, h: h } },
          { x: cx - rr - 6, y: cy, a: "end", b: { x: cx - rr - 6 - w, y: cy - h / 2, w: w, h: h } },
          { x: cx, y: cy - rr - h * 0.6, a: "middle", b: { x: cx - w / 2, y: cy - rr - h * 1.1, w: w, h: h } },
          { x: cx, y: cy + rr + h * 0.6, a: "middle", b: { x: cx - w / 2, y: cy + rr + h * 0.1, w: w, h: h } }
        ];
        var lado = lados.filter(function (l) { return livre(l.b); })[0] || (p.destaque ? lados[0] : null);
        if (!lado) return;
        caixas.push(lado.b);
        if (p.nota) {
          var wn = largura(p.nota, fsR), bn = { x: lado.a === "end" ? lado.x - wn : lado.x, y: lado.y + h * 0.6, w: wn, h: fsR * 1.15 };
          caixas.push(bn);
        }
        posRot[k] = lado;
      });
    pts.forEach(function (p, k) {
      var cor = corNoTema(p.cor || "#4F81BD", pal), cx = X(p.x), cy = Y(p.y), rr = raioDe(p);
      var gp = el("g", {});
      if (p.ate !== undefined) {
        gp.appendChild(el("line", { x1: cx, x2: cx, y1: cy, y2: Y(p.ate), stroke: cor, "stroke-width": 3,
                                    "stroke-dasharray": "4 4" }));
        gp.appendChild(el("circle", { cx: cx, cy: Y(p.ate), r: rr * 0.8, fill: pal.bg, stroke: cor, "stroke-width": 2.5 }));
      }
      gp.appendChild(el("circle", { cx: cx, cy: cy, r: rr, fill: cor, "fill-opacity": p.opacidade || null,
                                    stroke: pal.bg, "stroke-width": p.raio ? 1 : 2 }));
      svg.appendChild(gp);
      var lado = posRot[k];
      if (lado) {
        var at = { x: lado.x, y: lado.y, "font-size": p.destaque ? fs : fsR, "dominant-baseline": "central",
                   "text-anchor": lado.a, "font-weight": p.destaque ? "bold" : null, "pointer-events": "none" };
        svg.appendChild(texto(p.rot, Object.assign({}, at, { stroke: pal.bg, "stroke-width": 5, "stroke-linejoin": "round", fill: pal.bg })));
        svg.appendChild(texto(p.rot, Object.assign({}, at, { fill: p.destaque ? cor : pal.texto })));
      }
      if (p.nota && lado) {
        var an = { x: lado.x, y: lado.y + fs * 1.15, "font-size": fsR, "dominant-baseline": "central",
                   "text-anchor": lado.a, "pointer-events": "none" };
        svg.appendChild(texto(p.nota, Object.assign({}, an, { stroke: pal.bg, "stroke-width": 5, "stroke-linejoin": "round", fill: pal.bg })));
        svg.appendChild(texto(p.nota, Object.assign({}, an, { fill: cor })));
      }
    });
    // O mouse vale pelo ponto mais próximo, até ALCANCE da borda dele, e não só
    // em cima da bolinha. Dentro de bolhas sobrepostas ganha a de centro mais
    // perto na proporção do raio (senão a grande esconderia a pequena).
    var ALCANCE = fs * 3;
    function pontoPerto(mx, my) {
      var melhor = null, nota = ALCANCE;
      pts.forEach(function (p) {
        if (!g.dicaModelo && !p.dica) return;
        var rr = raioDe(p), cx = X(p.x), d = Math.hypot(mx - cx, my - Y(p.y));
        if (p.ate !== undefined) d = Math.min(d, Math.hypot(mx - cx, my - Y(p.ate)));
        var n = d <= rr ? d / rr - 1 : d - rr;
        if (n < nota) { nota = n; melhor = p; }
      });
      return melhor;
    }
    var alvo = el("rect", { x: x0 - ALCANCE, y: y0 - ALCANCE, width: x1 - x0 + 2 * ALCANCE, height: y1 - y0 + 2 * ALCANCE,
                            fill: "transparent" });
    function apontar(ev) {
      var m = svg.createSVGPoint();
      m.x = ev.clientX; m.y = ev.clientY;
      m = m.matrixTransform(svg.getScreenCTM().inverse());
      var p = pontoPerto(m.x, m.y);
      if (p) mostrarDica(p, X(p.x), Y(p.y), raioDe(p)); else esconderDica();
    }
    alvo.addEventListener("pointermove", apontar);
    alvo.addEventListener("pointerdown", apontar);
    alvo.addEventListener("pointerleave", esconderDica);
    svg.appendChild(alvo);
    // a caixa do mouse fica numa camada por cima de tudo e não captura o mouse
    var camadaDica = el("g", { "pointer-events": "none" });
    svg.appendChild(camadaDica);
    function esconderDica() { while (camadaDica.firstChild) camadaDica.removeChild(camadaDica.firstChild); }
    function mostrarDica(p, cx, cy, rr) {
      esconderDica();
      var linhas = linhasDica(g, p), f = Math.round(fs * 0.8), pad = f * 0.7, lh = f * 1.4;
      var w = Math.max.apply(null, linhas.map(function (t, k) { return largura(t, f, k ? "normal" : "bold"); })) + pad * 2;
      var h = linhas.length * lh + pad * 0.9;
      var bx = cx + rr + 10 + w > x1 ? Math.max(x0, cx - rr - 10 - w) : cx + rr + 10;
      var by = Math.max(y0, Math.min(y1 - h, cy - h / 2));
      camadaDica.appendChild(el("circle", { cx: cx, cy: cy, r: rr + 3, fill: "none", stroke: pal.texto, "stroke-width": 2 }));
      camadaDica.appendChild(el("rect", { x: bx, y: by, width: w, height: h, rx: 6, fill: pal.bg, "fill-opacity": 0.95,
                                          stroke: pal.grade, "stroke-width": 1.5 }));
      linhas.forEach(function (t, k) {
        camadaDica.appendChild(texto(t, { x: bx + pad, y: by + pad * 0.45 + lh * (k + 0.75), "font-size": f, fill: pal.texto,
                                          "font-weight": k ? null : "bold" }));
      });
    }
    return { svg: svg, L: L, pal: pal, ranking: true };
  }

  // A barra de anos da dispersão com "quadros": arrastar escolhe o ano, e o
  // botão anima de um ano para o outro até o último. Atualiza quando a variante
  // muda para uma faixa de anos diferente (ex.: GFS 2010–2024 vs ICSD 2001–2019).
  function controlesAno(cartao) {
    var box = html("div", { "class": "ano-controles" });
    var play = html("button", { type: "button", "class": "btn", texto: "▶ Animar" });
    var pontaIni = html("span", { "class": "ano-ponta" });
    var r = html("input", { type: "range", min: 0, max: 0, step: 1, value: 0, "aria-label": "Ano" });
    var pontaFim = html("span", { "class": "ano-ponta" });
    var rot = html("span", { "class": "ano-rotulo" });
    var anos = [], timer = null;
    function parar() { if (timer) { clearInterval(timer); timer = null; } play.textContent = "▶ Animar"; }
    function sincronizar(forcarPadrao) {
      parar();
      var g = graficoDe(cartao);
      if (!g.quadros) { box.hidden = true; return; }
      box.hidden = false;
      anos = Object.keys(g.quadros).sort();
      if (forcarPadrao || !cartao.ano || !g.quadros[cartao.ano]) cartao.ano = g.anoPadrao;
      r.max = anos.length - 1;
      var k = Math.max(0, anos.indexOf(cartao.ano));
      r.value = k;
      pontaIni.textContent = anos[0];
      pontaFim.textContent = anos[anos.length - 1];
      rot.textContent = cartao.ano;
    }
    function ir(k) {
      cartao.ano = anos[k]; r.value = k; rot.textContent = anos[k];
      if (cartao.atualizarRegioes) cartao.atualizarRegioes();
      desenhar(cartao, true);
      if (visor && visor.cartao === cartao && !visor.box.hidden) pintarVisor();
    }
    r.addEventListener("input", function () { parar(); ir(+r.value); });
    play.addEventListener("click", function () {
      if (timer) { parar(); return; }
      var k = +r.value;
      if (k >= anos.length - 1) { k = 0; ir(0); }
      play.textContent = "❚❚ Pausar";
      timer = setInterval(function () {
        k++;
        if (k >= anos.length) { parar(); return; }
        ir(k);
        if (k === anos.length - 1) parar();
      }, 700);
    });
    box.appendChild(play);
    box.appendChild(pontaIni);
    box.appendChild(r);
    box.appendChild(pontaFim);
    box.appendChild(rot);
    cartao.atualizarAnos = function () { sincronizar(true); };
    sincronizar(false);
    return box;
  }

  // Botões de região na dispersão: filtra os pontos (ex.: América Latina),
  // recalcula a reta e a legenda e esconde regiões com menos de 3 países.
  function regioesDisponiveis(cartao) {
    var g0 = graficoDe(cartao), regs = g0.regioes || [];
    var pts = g0.quadros ? (g0.quadros[cartao.ano && g0.quadros[cartao.ano] ? cartao.ano : g0.anoPadrao] || {}).pontos : g0.pontos;
    return regs.filter(function (rg) {
      return rg.id === "todas" || pontosDaRegiao(pts, rg.id).length >= 3;
    });
  }
  function controlesRegiao(cartao) {
    var regs = cartao.grafico.regioes || [];
    cartao.regiao = cartao.regiao || "todas";
    var box = html("div", { "class": "regiao-controles" });
    box.appendChild(html("span", { "class": "regiao-rotulo", texto: "Região:" }));
    var grupo = html("div", { "class": "periodos", role: "group", "aria-label": "Região de " + cartao.grafico.titulo });
    var botoes = {};
    function pintarBotoes() {
      Object.keys(botoes).forEach(function (id) {
        botoes[id].setAttribute("aria-pressed", String(id === cartao.regiao));
      });
    }
    cartao.atualizarRegioes = function () {
      var vis = {};
      regioesDisponiveis(cartao).forEach(function (rg) { vis[rg.id] = true; });
      if (!vis[cartao.regiao]) cartao.regiao = "todas";
      Object.keys(botoes).forEach(function (id) { botoes[id].hidden = !vis[id]; });
      pintarBotoes();
    };
    cartao.trocarRegiao = function (id) {
      cartao.regiao = id;
      pintarBotoes();
      desenhar(cartao, true);
      if (visor && visor.cartao === cartao && !visor.box.hidden) { montarRecortesDoVisor(); pintarVisor(); }
      repintarApresentacao(cartao, true);
    };
    regs.forEach(function (rg) {
      var b = html("button", { type: "button", texto: rg.rot, "aria-pressed": String(rg.id === cartao.regiao) });
      b.addEventListener("click", function () { cartao.trocarRegiao(rg.id); });
      botoes[rg.id] = b;
      grupo.appendChild(b);
    });
    box.appendChild(grupo);
    cartao.atualizarRegioes();
    return box;
  }

  // ---------- painéis (portados do ftm-dados) ----------
  // Cartões que não são série no tempo: pares (um período contra o outro),
  // colunas por trimestre com a faixa de guidance, cascata e lista. A
  // moldura é a mesma dos outros gráficos; sem caixa do mouse nem período.
  function quebrar(str, fs, maxW, estilo) {
    var linhas = [], atual = "";
    String(str).split(" ").forEach(function (p) {
      var t = atual ? atual + " " + p : p;
      if (atual && largura(t, fs, estilo) > maxW) { linhas.push(atual); atual = p; } else atual = t;
    });
    if (atual) linhas.push(atual);
    return linhas;
  }
  function linhasDeTexto(alvo, linhas, x, y, fs, attrs, entre) {
    var passo = fs * (entre || 1.25);
    linhas.forEach(function (l, k) {
      alvo.appendChild(texto(l, Object.assign({ x: x, y: y + k * passo + fs * 0.8, "font-size": fs }, attrs)));
    });
    return linhas.length * passo;
  }
  // valor com o sinal na frente da moeda: "−US$ 80,7 bi", e não "US$ -80,7 bi"
  function valorPainel(F, b) {
    var v = b.v, s = (b.prefixo || "") + (b.aprox ? "≈ " : "") + F.valor(Math.abs(v));
    return v < 0 ? "−" + s : s;
  }
  function variacao(a, b) {
    var v = (Math.abs(b) / Math.abs(a) - 1) * 100;
    return (v >= 0 ? "+" : "−") + nf(0).format(Math.abs(v)) + "%";
  }
  function subtituloEmLinhas(g, L) {
    if (!g.subtitulo || largura(g.subtitulo, L.sub.fs, "italic") <= L.sub.max) return [g.subtitulo || ""];
    var partes = g.subtitulo.split("; ");
    return partes.length > 1 ? [partes[0] + ";", partes.slice(1).join("; ")] : [g.subtitulo];
  }
  function pintarMoldura(svg, g, L, pal, subLinhas) {
    svg.appendChild(texto(g.titulo, {
      x: L.titulo.x, y: L.titulo.y, "font-weight": "bold", fill: pal.texto,
      "font-size": corpoQueCabe(g.titulo, L.titulo.fs, L.titulo.max, "bold")
    }));
    subLinhas.forEach(function (linha, k) {
      if (!linha) return;
      svg.appendChild(texto(linha, {
        x: L.sub.x, y: L.sub.y + k * L.sub.fs * 1.2, "font-style": "italic", fill: pal.texto,
        "font-size": corpoQueCabe(linha, L.sub.fs, L.sub.max, "italic")
      }));
    });
    svg.appendChild(texto("Fonte: " + g.fonte + ".", {
      x: L.fonte.x, y: L.fonte.y, "font-size": corpoQueCabe("Fonte: " + g.fonte + ".", L.fonte.fs, L.fonte.x - 30),
      fill: pal.texto, "text-anchor": "end"
    }));
    if (logoSvg) {
      var lh = L.logo.w * logoSvg.razao;
      var gl = el("svg", { x: L.logo.x, y: L.logo.y, width: L.logo.w, height: lh, viewBox: logoSvg.viewBox });
      var gg = el("g", { fill: pal.logo });
      logoSvg.nos.forEach(function (n) { gg.appendChild(n.cloneNode(true)); });
      gl.appendChild(gg);
      svg.appendChild(gl);
    }
  }
  var PAINEIS = {
    pares: function (svg, g, c, ctx) {
      // "colunas" pode ter uma, duas ou mais barras por grupo; a variação em
      // cima só existe com duas (e sem "semVariacao"), comparando a segunda à primeira
      var u = ctx.u, pal = ctx.pal, F = ctx.F, ms = g.metricas, nM = ms.length, cols = g.colunas, nC = cols.length;
      var cores = g.cores || ["#95A5A6", "#4F81BD", "#C0504D"], est = ctx.estreito;
      var comVar = nC === 2 && !g.semVariacao;
      var fsL = u * 0.95, xl = c.x0;
      if (nC > 1) cols.forEach(function (rot, k) {
        svg.appendChild(el("rect", { x: xl, y: c.y0, width: fsL * 0.85, height: fsL * 0.85, fill: corNoTema(cores[k], pal) }));
        svg.appendChild(texto(rot, { x: xl + fsL * 1.2, y: c.y0 + fsL * 0.75, "font-size": fsL, fill: pal.texto }));
        xl += fsL * 2.6 + largura(rot, fsL);
      });
      var slot = (c.x1 - c.x0) / nM, gap = 4;
      var bw = Math.min(nC === 1 ? slot * 0.5 : slot * (est ? 0.72 : 0.6) / nC, 150);
      var largGrupo = nC * bw + (nC - 1) * gap;
      // com muitas barras (em pé, ou três por grupo), o valor em US$ bi vai sem
      // "US$ … bi" (o subtítulo diz a unidade); o que arredonda a zero ganha duas casas
      var curto = /^usd-bi/.test(g.unidade || "") && ((est && nM * nC > 6) || nC >= 3);
      function numCurto(v) { var m = Math.abs(v); return nf(m === 0 ? 1 : m < 0.01 ? 3 : m < 0.1 ? 2 : 1).format(m); }
      function rotV(v) { return curto ? (v < 0 ? "−" : "") + numCurto(v) : valorPainel(F, { v: v }); }
      function rotD(d) { return (d >= 0 ? "+" : "−") + (curto ? numCurto(d) : F.valor(Math.abs(d))); }
      function rotVar(m) {
        var a = m.v[0], b = m.v[1];
        return a !== 0 && (a > 0) === (b > 0) ? variacao(a, b) : rotD(b - a);
      }
      var fsVar = 0;
      if (comVar) {
        var maisLargo = ms.reduce(function (r, m) { return Math.max(r, largura(rotVar(m), 100, "bold")); }, 0);
        fsVar = Math.min(u * 1.35, slot * 0.9 / maisLargo * 100);
      }
      var fsV = Math.min(u * 0.95, ms.reduce(function (r, m) {
        return m.v.reduce(function (r2, v) { return Math.min(r2, corpoQueCabe(rotV(v), u * 0.95, bw + gap + 2, "bold")); }, r);
      }, u * 0.95) * (curto ? 1 : 1.25));
      var fsM = u * (est ? 0.82 : 0.95);
      var linhasM = ms.map(function (m) { return quebrar(m.rot, fsM, slot * 0.92); });
      var hM = Math.max.apply(null, linhasM.map(function (l) { return l.length; })) * fsM * 1.2 + u * 0.4;
      var yVar = c.y0 + (nC > 1 ? fsL * 2.4 : 0);
      var yPlot0 = yVar + (comVar ? fsVar * 1.2 + fsV * 1.6 : fsV * 0.4), yPlot1 = c.y1 - hM;
      var mx = 0, mn = 0;
      ms.forEach(function (m) { m.v.forEach(function (v) { mx = Math.max(mx, v); mn = Math.min(mn, v); }); });
      var lab = fsV * 1.5, hUtil = yPlot1 - yPlot0 - (mx > 0 ? lab : 0) - (mn < 0 ? lab : 0);
      var k1 = hUtil / (mx - mn || 1), yZero = yPlot0 + (mx > 0 ? lab : 0) + mx * k1;
      svg.appendChild(el("line", { x1: c.x0, x2: c.x1, y1: yZero, y2: yZero, stroke: pal.zero, "stroke-width": 1.5 }));
      ms.forEach(function (m, j) {
        var cx = c.x0 + slot * (j + 0.5);
        m.v.forEach(function (v, k) {
          if (v === null || v === undefined) return;
          var x = cx - largGrupo / 2 + k * (bw + gap), h = Math.abs(v) * k1, ultima = k === nC - 1;
          svg.appendChild(el("rect", { x: x, y: v >= 0 ? yZero - h : yZero, width: bw, height: Math.max(1, h), fill: corNoTema(cores[k], pal) }));
          svg.appendChild(texto(rotV(v), {
            x: x + bw / 2, y: v >= 0 ? yZero - h - fsV * 0.4 : yZero + h + fsV * 1.05, "font-size": fsV,
            "font-weight": ultima ? "bold" : null, fill: ultima ? pal.texto : pal.suave, "text-anchor": "middle"
          }));
        });
        if (comVar) {
          var a = m.v[0], b = m.v[1];
          svg.appendChild(texto(rotVar(m), {
            x: cx, y: yVar + fsVar * 0.9, "font-size": fsVar, "font-weight": "bold", fill: pal.texto, "text-anchor": "middle"
          }));
          if (a !== 0 && (a > 0) === (b > 0)) {
            svg.appendChild(texto(rotD(b - a), { x: cx, y: yVar + fsVar * 0.9 + fsV * 1.25, "font-size": fsV * 0.9, fill: pal.suave, "text-anchor": "middle" }));
          }
        }
        linhasDeTexto(svg, linhasM[j], cx, yPlot1 + u * 0.3, fsM, { fill: pal.texto, "text-anchor": "middle", "font-weight": "bold" }, 1.2);
      });
    },

    // Colunas por trimestre, empilhadas por série, com o total em cima. Um
    // período sem número fica vazio, com "n.d."; "guia" desenha a faixa de
    // guidance da empresa (tracejada até o topo, preenchida entre o piso e o teto).
    // Valor negativo empilha para baixo do zero (receita em cima, despesas
    // embaixo); "linhas" ([{nome, cor, v}]) passa por cima das colunas, com o
    // valor em cada ponto; "semTotal" tira o número do topo da pilha.
    colunas: function (svg, g, c, ctx) {
      var u = ctx.u, pal = ctx.pal, F = ctx.F, ps = g.periodos, nP = ps.length, est = ctx.estreito;
      var guia = {};
      (g.guia || []).forEach(function (x) { guia[x.p] = x; });
      // legenda
      var fsL = u * (est ? 0.82 : 0.92), xl = c.x0, yl = c.y0;
      var itensL = g.series.map(function (s) { return { nome: s.nome, cor: s.cor }; });
      (g.linhas || []).forEach(function (l) { itensL.push({ nome: l.nome, cor: l.cor, linha: true }); });
      if (g.guia) itensL.push({ nome: "Guidance", cor: g.corGuia || "#F79646", guia: true });
      itensL.forEach(function (it) {
        var w = fsL * 2 + largura(it.nome, fsL);
        if (xl + w > c.x1) { xl = c.x0; yl += fsL * 1.6; }
        var cor = corNoTema(it.cor, pal);
        svg.appendChild(el(it.linha ? "line" : "rect", it.linha
          ? { x1: xl, x2: xl + fsL * 0.85, y1: yl + fsL * 0.42, y2: yl + fsL * 0.42, stroke: cor, "stroke-width": 3 }
          : it.guia
          ? { x: xl + 1, y: yl + 1, width: fsL * 0.85 - 2, height: fsL * 0.85 - 2, fill: cor, "fill-opacity": 0.35, stroke: cor, "stroke-width": 2, "stroke-dasharray": "4 3" }
          : { x: xl, y: yl, width: fsL * 0.85, height: fsL * 0.85, fill: cor }));
        svg.appendChild(texto(it.nome, { x: xl + fsL * 1.2, y: yl + fsL * 0.75, "font-size": fsL, fill: pal.texto }));
        xl += w + fsL * 1.2;
      });
      var tot = ps.map(function (p, k) {
        var t = null;
        g.series.forEach(function (s) { if (s.v[k] !== null && s.v[k] !== undefined) t = (t || 0) + s.v[k]; });
        return t;
      });
      // as pilhas de cima e de baixo, separadas: a escala vai do fundo de uma ao topo da outra
      var somaPos = ps.map(function (p, k) { return g.series.reduce(function (a, s) { return a + (s.v[k] > 0 ? s.v[k] : 0); }, 0); });
      var somaNeg = ps.map(function (p, k) { return g.series.reduce(function (a, s) { return a + (s.v[k] < 0 ? s.v[k] : 0); }, 0); });
      var valsL = [];
      (g.linhas || []).forEach(function (l) { l.v.forEach(function (v) { if (v !== null && v !== undefined) valsL.push(v); }); });
      var mx = Math.max.apply(null, somaPos.concat(valsL, [0]).concat((g.guia || []).map(function (x) { return x.hi; })));
      var mn = Math.min.apply(null, somaNeg.concat(valsL, [0]));
      var esc = escalaY(mn, mx, { alvo: mn < 0 ? 6 : 5 });
      var fsX = u * (est ? 0.85 : 1), fsT = u * (est ? 0.9 : 1.05);
      var y0 = yl + fsL * 1.6 + fsT * 1.8, y1 = c.y1 - fsX * 1.8;
      var Y = function (v) { return y1 - (v - esc.min) / (esc.max - esc.min) * (y1 - y0); };
      var tw = Math.max.apply(null, esc.ticks.map(function (t) { return largura(F.eixo(t, esc.passo), u * 0.9); }));
      var xg0 = c.x0 + tw + u * 0.6, slot = (c.x1 - xg0) / nP, bw = slot * 0.62;
      esc.ticks.forEach(function (t) {
        svg.appendChild(el("line", { x1: xg0, x2: c.x1, y1: Y(t), y2: Y(t), stroke: t === 0 ? pal.zero : pal.grade, "stroke-width": t === 0 ? 1.5 : 1.2 }));
        svg.appendChild(texto(F.eixo(t, esc.passo), { x: xg0 - u * 0.4, y: Y(t), "font-size": u * 0.9, fill: pal.eixo, "text-anchor": "end", "dominant-baseline": "central" }));
      });
      ps.forEach(function (p, k) {
        var cx = xg0 + slot * (k + 0.5), baseP = 0, baseN = 0;
        g.series.forEach(function (s) {
          var v = s.v[k];
          if (!v) return;
          var a = v > 0 ? baseP : baseN, b = a + v;
          if (v > 0) baseP = b; else baseN = b;
          svg.appendChild(el("rect", { x: cx - bw / 2, y: Math.min(Y(a), Y(b)) + 0.5, width: bw, height: Math.max(1, Math.abs(Y(a) - Y(b)) - 1), fill: corNoTema(s.cor, pal) }));
        });
        var gk = guia[p], topo;
        if (gk) {
          var cg = corNoTema(g.corGuia || "#F79646", pal);
          svg.appendChild(el("rect", { x: cx - bw / 2 + 1.5, y: Y(gk.hi), width: bw - 3, height: Y(0) - Y(gk.hi), fill: "none", stroke: cg, "stroke-width": 2.5, "stroke-dasharray": "10 7" }));
          svg.appendChild(el("rect", { x: cx - bw / 2 + 1.5, y: Y(gk.hi), width: bw - 3, height: Y(gk.lo) - Y(gk.hi), fill: cg, "fill-opacity": 0.35 }));
          topo = Y(gk.hi);
          var cg2 = g.casasGuia || 0;
          svg.appendChild(texto(nf(cg2).format(gk.lo) + "–" + nf(cg2).format(gk.hi), {
            x: cx, y: topo - fsT * 0.4, "font-size": corpoQueCabe("00–00", fsT, slot * 0.95, "bold"), "font-weight": "bold", fill: cg, "text-anchor": "middle"
          }));
        } else if (tot[k] === null) {
          // "vazio": o texto do período sem número ("nenhum acima de 10%"), no lugar do "n.d."
          var tv = g.vazio || "n.d.";
          if (!g.linhas || g.vazio) svg.appendChild(texto(tv, { x: cx, y: Y(0) - fsT * 0.4, "font-size": corpoQueCabe(tv, fsT * 0.8, slot * 0.95), fill: pal.suave, "text-anchor": "middle" }));
        } else if (!g.semTotal) {
          // "totais": o total publicado, quando ele não é a soma das partes
          // arredondadas (massa em órbita: 119 + 358 = 477, publicado 476)
          var totK = g.totais && g.totais[k] !== null && g.totais[k] !== undefined ? g.totais[k] : tot[k];
          var casasK = g.casas === undefined ? 1 : g.casas;
          if (casasK >= 1 && Math.abs(totK) < 0.1 && totK !== 0) casasK = 2;   // 0,04 em vez de 0,0
          var tx = nf(casasK).format(totK);
          svg.appendChild(texto(tx, { x: cx, y: Y(Math.max(tot[k], somaPos[k])) - fsT * 0.4, "font-size": corpoQueCabe(tx, fsT, slot * 0.95, "bold"), "font-weight": "bold", fill: pal.texto, "text-anchor": "middle" }));
        }
        svg.appendChild(texto(p, { x: cx, y: y1 + fsX * 1.25, "font-size": corpoQueCabe(p, fsX, slot * 0.95), fill: pal.texto, "text-anchor": "middle" }));
      });
      // linhas por cima das colunas: traço, ponto e o valor numa etiqueta
      // escura, para ler por cima das barras
      (g.linhas || []).forEach(function (l) {
        var cor = corNoTema(l.cor, pal), pts = [];
        l.v.forEach(function (v, k) { if (v !== null && v !== undefined) pts.push([xg0 + slot * (k + 0.5), Y(v), v]); });
        if (pts.length > 1) svg.appendChild(el("polyline", { points: pts.map(function (q) { return q[0] + "," + q[1]; }).join(" "), fill: "none", stroke: cor, "stroke-width": espessuraDaLinha(3.5) }));
        var casasL = l.casas === undefined ? (g.casas === undefined ? 1 : g.casas) : l.casas;
        pts.forEach(function (q) {
          svg.appendChild(el("circle", { cx: q[0], cy: q[1], r: u * 0.32, fill: cor, stroke: pal.bg, "stroke-width": 2 }));
          var tx = nf(casasL).format(q[2]).replace("-", "−"), fs = corpoQueCabe(tx, fsT, slot * 0.9, "bold");
          var w = largura(tx, fs, "bold") + fs * 0.6, yT = q[1] - fs * 1.5;
          svg.appendChild(el("rect", { x: q[0] - w / 2, y: yT - fs * 0.62, width: w, height: fs * 1.24, rx: fs * 0.25, fill: pal.bg, "fill-opacity": 0.85 }));
          svg.appendChild(texto(tx, { x: q[0], y: yT, "font-size": fs, "font-weight": "bold", fill: cor, "text-anchor": "middle", "dominant-baseline": "central" }));
        });
      });
    },

    // Cascata deitada: o primeiro e o último são totais (saem do zero), os
    // do meio andam a partir do acumulado. Valor numa coluna à direita.
    cascata: function (svg, g, c, ctx) {
      var u = ctx.u, pal = ctx.pal, F = ctx.F, est = ctx.estreito;
      var linhas = [{ rot: g.inicio.rot, v: g.inicio.v, total: true }]
        .concat(g.passos).concat([{ rot: g.fim.rot, v: g.fim.v, total: true }]);
      var acum = 0, mn = 0, mx = 0;
      linhas.forEach(function (l) {
        // "subtotal" no meio dos passos (o resultado operacional entre a
        // receita e o prejuízo): barra cheia do zero até o acumulado
        if (l.subtotal) { l.v = acum; l.total = true; }
        if (l.total) { l.a = 0; l.b = l.v; acum = l.v; } else { l.a = acum; acum += l.v; l.b = acum; }
        mn = Math.min(mn, l.a, l.b); mx = Math.max(mx, l.a, l.b);
      });
      var n = linhas.length, hRow = (c.y1 - c.y0) / n;
      var fsN = Math.min(u * (est ? 0.82 : 0.95), hRow * 0.36), fsV = fsN * 1.05;
      var wNome = (c.x1 - c.x0) * (est ? 0.36 : 0.3);
      var wVal = Math.max.apply(null, linhas.map(function (l) { return largura(valorPainel(F, l), fsV, "bold"); })) + u;
      var xb0 = c.x0 + wNome + u, xb1 = c.x1 - wVal;
      var X = function (v) { return xb0 + (v - mn) / (mx - mn || 1) * (xb1 - xb0); };
      var hb = Math.min(hRow * 0.62, 64);
      svg.appendChild(el("line", { x1: X(0), x2: X(0), y1: c.y0, y2: c.y1, stroke: pal.zero, "stroke-width": 1.5 }));
      linhas.forEach(function (l, k) {
        var y = c.y0 + k * hRow, yb = y + (hRow - hb) / 2;
        var cor = corNoTema(l.cor || (l.total ? (g.corTotal || "#4F81BD") : l.v >= 0 ? "#9BBB59" : "#C0504D"), pal);
        var xa = X(Math.min(l.a, l.b)), xz = X(Math.max(l.a, l.b));
        svg.appendChild(el("rect", { x: xa, y: yb, width: Math.max(2, xz - xa), height: hb, fill: cor }));
        if (k < n - 1) {
          // fio do acumulado até a linha de baixo
          svg.appendChild(el("line", { x1: X(l.b), x2: X(l.b), y1: yb + hb, y2: yb + hRow, stroke: pal.suave, "stroke-width": 1.2, "stroke-dasharray": "4 4" }));
        }
        var nome = quebrar(l.rot, fsN, wNome, l.total ? "bold" : null);
        linhasDeTexto(svg, nome, c.x0, y + hRow / 2 - nome.length * fsN * 1.15 / 2, fsN,
          { fill: l.total ? pal.texto : pal.suave, "font-weight": l.total ? "bold" : null }, 1.15);
        // passo pequeno (câmbio de −US$ 43 mi) com duas casas, senão vira "US$ 0,0 bi"
        var Fp = Math.abs(l.v) < 0.1 && UNIDADES[g.unidade + "2"] ? UNIDADES[g.unidade + "2"] : F;
        var txt = l.total ? valorPainel(F, l) : (l.v >= 0 ? "+" : "−") + Fp.valor(Math.abs(l.v));
        svg.appendChild(texto(txt, { x: c.x1, y: y + hRow / 2, "font-size": fsV, "font-weight": "bold", fill: l.total ? pal.texto : cor,
          "text-anchor": "end", "dominant-baseline": "central" }));
      });
    },

    // Lista de tópicos (as curiosidades do prospecto): título em negrito e o
    // texto embaixo, em duas colunas no formato largo e uma no em pé; a fonte
    // encolhe até tudo caber.
    // Dot plot do FOMC (o mesmo desenho do ftm-dados): uma coluna por ano, um
    // ponto por participante no ponto médio da meta que ele projeta; a mediana
    // em traço vermelho e a da reunião anterior em traço cinza. A escala
    // (min/max) é a mesma nos botões, para a troca de reunião não mexer no
    // eixo. Embaixo de cada ano, as medianas publicadas (a atual e a anterior).
    pontos: function (svg, g, c, ctx) {
      var u = ctx.u, pal = ctx.pal, est = ctx.estreito, anos = g.anos;
      var corP = corNoTema(g.cor || "#FFFFFF", pal), corM = corNoTema("#C0504D", pal), corA = "#8a8a86";
      var ant = g.anterior || { v: [], publicadas: [] };
      var fsL = u * (est ? 0.82 : 0.92), xl = c.x0, yl = c.y0;
      [{ nome: "Participante", ponto: true, cor: corP }, { nome: "Mediana", cor: corM },
       { nome: ant.rot, cor: corA }].forEach(function (it) {
        if (!it.nome) return;
        var w = fsL * 2 + largura(it.nome, fsL);
        if (xl + w > c.x1) { xl = c.x0; yl += fsL * 1.6; }
        svg.appendChild(el(it.ponto ? "circle" : "line", it.ponto
          ? { cx: xl + fsL * 0.42, cy: yl + fsL * 0.42, r: fsL * 0.36, fill: it.cor }
          : { x1: xl - fsL * 0.1, x2: xl + fsL * 0.95, y1: yl + fsL * 0.42, y2: yl + fsL * 0.42, stroke: it.cor, "stroke-width": 3, "stroke-dasharray": "5 3" }));
        svg.appendChild(texto(it.nome, { x: xl + fsL * 1.2, y: yl + fsL * 0.75, "font-size": fsL, fill: pal.texto }));
        xl += w + fsL * 1.2;
      });
      var esc = escalaY(g.min - 0.125, g.max + 0.125, { zero: false });
      var fsX = u * (est ? 0.85 : 1);
      var y0 = yl + fsL * 2.4, y1 = c.y1 - fsX * 3.9;
      var Y = function (v) { return y1 - (v - esc.min) / (esc.max - esc.min) * (y1 - y0); };
      var casas = casasDoPasso(esc.passo);
      var tw = Math.max.apply(null, esc.ticks.map(function (t) { return largura(nf(casas).format(t), u * 0.9); }));
      var xg0 = c.x0 + tw + u * 0.6;
      esc.ticks.forEach(function (t) {
        svg.appendChild(el("line", { x1: xg0, x2: c.x1, y1: Y(t), y2: Y(t), stroke: pal.grade, "stroke-width": 1.2 }));
        svg.appendChild(texto(nf(casas).format(t), { x: xg0 - u * 0.4, y: Y(t), "font-size": u * 0.9, fill: pal.eixo, "text-anchor": "end", "dominant-baseline": "central" }));
      });
      // a largura de cada ano acompanha a fila mais longa dele, com um piso
      // para ano de pontos espalhados; o raio cabe no degrau de 0,125
      var maxK = g.pontos.map(function (p) { return Math.max.apply(null, p.map(function (q) { return q[1]; }).concat([1])); });
      var pesos = maxK.map(function (m) { return Math.max(m, 6); });
      var somaP = pesos.reduce(function (a, b) { return a + b; }, 0), larguraT = c.x1 - xg0;
      var slots = pesos.map(function (p) { return larguraT * p / somaP; });
      var degrau = Math.abs(Y(0) - Y(0.125));
      var r = Math.min(u * 0.4, degrau * 0.42, Math.min.apply(null, slots.map(function (w, k) { return w * 0.88 / (pesos[k] * 2.3); })));
      var passoX = r * 2.3, xk = xg0;
      anos.forEach(function (a, k) {
        var slot = slots[k], cx = xk + slot / 2, larg = 0;
        if (k > 0) svg.appendChild(el("line", { x1: xk, x2: xk, y1: y0, y2: y1, stroke: pal.grade, "stroke-width": 1, "stroke-dasharray": "2 4" }));
        xk += slot;
        g.pontos[k].forEach(function (q) { larg = Math.max(larg, q[1] * passoX); });
        var meia = Math.min(slot * 0.47, Math.max(larg / 2 + r * 1.6, slot * 0.3));
        [[ant.v[k], corA], [g.medianas[k], corM]].forEach(function (m) {
          if (m[0] === null || m[0] === undefined) return;
          svg.appendChild(el("line", { x1: cx - meia, x2: cx + meia, y1: Y(m[0]), y2: Y(m[0]), stroke: m[1], "stroke-width": 3, "stroke-dasharray": "7 4" }));
        });
        g.pontos[k].forEach(function (q) {
          var n = q[1], yq = Y(q[0]);
          for (var j = 0; j < n; j++) {
            svg.appendChild(el("circle", { cx: cx + (j - (n - 1) / 2) * passoX, cy: yq, r: r, fill: corP }));
          }
        });
        var fsA = corpoQueCabe(a, fsX, slot * 0.95);
        svg.appendChild(texto(a, { x: cx, y: y1 + fsX * 1.3, "font-size": fsA, fill: pal.texto, "text-anchor": "middle" }));
        var pm = g.publicadas[k], pa = ant.publicadas ? ant.publicadas[k] : null;
        if (pm !== null && pm !== undefined)
          svg.appendChild(texto(nf(1).format(pm), { x: cx, y: y1 + fsX * 2.5, "font-size": fsX * 0.95, "font-weight": "bold", fill: corM, "text-anchor": "middle" }));
        if (pa !== null && pa !== undefined)
          svg.appendChild(texto(nf(1).format(pa), { x: cx, y: y1 + fsX * 3.6, "font-size": fsX * 0.9, fill: corA, "text-anchor": "middle" }));
      });
      var fsR = fsX * 0.8;
      svg.appendChild(texto("Mediana", { x: c.x0, y: y1 + fsX * 2.5, "font-size": fsR, fill: corM }));
      if (ant.rot) svg.appendChild(texto(ant.rot.replace(/^Mediana de /, ""), { x: c.x0, y: y1 + fsX * 3.6, "font-size": fsR, fill: corA }));
    },

    lista: function (svg, g, c, ctx) {
      // "umaColuna": um item abaixo do outro mesmo na tela larga. "intro": um
      // parágrafo antes dos itens, para contextualizar a lista.
      var u = ctx.u, pal = ctx.pal, itens = g.itens, nc = ctx.estreito || g.umaColuna ? 1 : 2, gapC = u * 2.2;
      var w = (c.x1 - c.x0 - gapC * (nc - 1)) / nc, H = c.y1 - c.y0, fs = u * 1.8, cols = [];
      var corP = corNoTema(g.cor || "#F79646", pal);
      if (g.intro) {
        var fsI = u * 1.15, linhasI = quebrar(g.intro, fsI, c.x1 - c.x0);
        while (linhasI.length * fsI * 1.35 > H * 0.4 && fsI > u * 0.7) { fsI *= 0.95; linhasI = quebrar(g.intro, fsI, c.x1 - c.x0); }
        var hI = linhasDeTexto(svg, linhasI, c.x0, c.y0, fsI, { fill: pal.suave }, 1.35) + u * 1.4;
        c = { x0: c.x0, x1: c.x1, y0: c.y0 + hI, y1: c.y1 };
        H = c.y1 - c.y0;
      }
      function altura(cl, gap) { return cl.reduce(function (a, b) { return a + b.h + gap; }, 0) - gap; }
      for (var tent = 0; tent < 40; tent++) {
        var fsD = fs * 0.9, rec = fs * 1.15, gap = fs * 1.0;
        var blocos = itens.map(function (it) {
          var t = quebrar(it.t, fs, w - rec, "bold"), d = it.d ? quebrar(it.d, fsD, w - rec) : [];
          return { t: t, d: d, h: t.length * fs * 1.2 + d.length * fsD * 1.28 };
        });
        // reparte em colunas, na ordem, com alturas parecidas
        var alvo = (altura(blocos, gap) + gap) / nc, acc = 0;
        cols = [[]];
        blocos.forEach(function (b) {
          if (acc > 0 && acc + b.h / 2 > alvo && cols.length < nc) { cols.push([]); acc = 0; }
          cols[cols.length - 1].push(b); acc += b.h + gap;
        });
        if (Math.max.apply(null, cols.map(function (cl) { return altura(cl, gap); })) <= H) break;
        fs *= 0.96;
      }
      cols.forEach(function (cl, j) {
        var x = c.x0 + j * (w + gapC), y = c.y0;
        cl.forEach(function (b) {
          svg.appendChild(el("circle", { cx: x + fs * 0.34, cy: y + fs * 0.48, r: fs * 0.24, fill: corP }));
          var yy = y + linhasDeTexto(svg, b.t, x + fs * 1.15, y, fs, { "font-weight": "bold", fill: pal.texto }, 1.2);
          linhasDeTexto(svg, b.d, x + fs * 1.15, yy, fs * 0.9, { fill: pal.suave }, 1.28);
          y += b.h + fs;
        });
      });
    },
  };
  function construirPainel(cartao, L, nomeTema) {
    var g = graficoDe(cartao), pal = PALETAS[nomeTema], F = unidade(g);
    var subLinhas = subtituloEmLinhas(g, L);
    var svg = el("svg", {
      xmlns: NS, viewBox: "0 0 " + L.W + " " + L.H, width: L.W, height: L.H,
      role: "img", "aria-label": g.titulo + (g.subtitulo ? ". " + g.subtitulo : "")
    });
    var estreito = L.W < L.H * 1.2;
    var caixa = {
      x0: estreito ? 44 : 80, x1: L.W - (estreito ? 44 : 80),
      y0: L.sub.y + (subLinhas.length - 1) * L.sub.fs * 1.2 + (estreito ? 74 : 70),
      y1: L.fonte.y - (estreito ? 56 : 50)
    };
    PAINEIS[g.painel](svg, g, caixa, { pal: pal, F: F, estreito: estreito, u: L.tick });
    pintarMoldura(svg, g, L, pal, subLinhas);
    return { svg: svg, L: L, pal: pal, ranking: true };
  }
  // o que vai no CSV de um painel: um rótulo e um valor por linha
  function linhasDoPainel(g) {
    if (g.painel === "pares") return g.metricas.map(function (m) { return [m.rot].concat(m.v); });
    if (g.painel === "colunas") {
      var r2 = g.periodos.map(function (p, k) {
        var gk = (g.guia || []).filter(function (x) { return x.p === p; })[0];
        return [p].concat(g.series.map(function (s) { return s.v[k] === null ? "" : s.v[k]; }))
          .concat(g.guia ? [gk ? gk.lo + " a " + gk.hi : ""] : []);
      });
      return [["período"].concat(g.series.map(function (s) { return s.nome; })).concat(g.guia ? ["guidance"] : [])].concat(r2);
    }
    if (g.painel === "cascata") {
      return [[g.inicio.rot, g.inicio.v]].concat(g.passos.map(function (p) { return [p.rot, p.v === undefined ? "" : p.v]; })).concat([[g.fim.rot, g.fim.v]]);
    }
    if (g.painel === "lista") return g.itens.map(function (it) { return [it.t, it.d || ""]; });
    if (g.painel === "pontos") {
      // uma linha por nível da meta, com quantos participantes em cada ano;
      // no fim, as medianas (a atual e a da reunião anterior)
      var niv = {};
      g.pontos.forEach(function (p) { p.forEach(function (q) { niv[q[0]] = true; }); });
      var semNulo = function (l) { return l.map(function (v) { return v === null || v === undefined ? "" : v; }); };
      return [["ponto médio da meta (%)"].concat(g.anos)].concat(Object.keys(niv).map(Number)
        .sort(function (a, b) { return b - a; }).map(function (v) {
          return [v].concat(g.pontos.map(function (p) {
            var q = p.filter(function (x) { return x[0] === v; })[0];
            return q ? q[1] : "";
          }));
        }))
        .concat([["mediana"].concat(semNulo(g.publicadas))])
        .concat(g.anterior ? [[g.anterior.rot.toLowerCase()].concat(semNulo(g.anterior.publicadas))] : []);
    }
    return [];
  }

  // Faixas alternadas (dois tons do texto, para não depender de cor) com um
  // fio tracejado em cada troca de ministro, e a fila de retratos: cada foto
  // quer ficar sobre o meio da faixa dela; as que se encostam (mandatos curtos
  // lado a lado) são afastadas o mínimo, e um fio liga a foto à faixa.
  function desenharMandatos(g, svg, pal, L, X, d0, d1, retr, idClip, ativo) {
    var claro = tema() === "light";
    var faixasVis = g.ministros.map(function (m, k) {
      var a = Math.max(idxDe(g, m.de), d0), b = Math.min(idxDe(g, m.ate) + 1, d1);
      return { m: m, k: k, a: a, b: b };
    }).filter(function (v) { return v.b > v.a; });
    if (!faixasVis.length) return [];
    var ph = L.y1 - L.y0;
    faixasVis.forEach(function (v) {
      svg.appendChild(el("rect", { x: X(v.a), y: L.y0, width: X(v.b) - X(v.a), height: ph, fill: pal.texto,
                                   opacity: v.k % 2 ? (claro ? 0.085 : 0.13) : (claro ? 0.03 : 0.045) }));
      if (v.a > d0 && v.a === idxDe(g, v.m.de)) {
        svg.appendChild(el("line", { x1: X(v.a), x2: X(v.a), y1: L.y0, y2: L.y1, stroke: pal.suave,
                                     "stroke-width": 1.2, "stroke-dasharray": "4 6", opacity: 0.7 }));
      }
    });
    var vis = faixasVis;
    if (ativo) {
      var soAtivo = faixasVis.filter(function (v) { return v.m.id === ativo; });
      if (soAtivo.length) vis = soAtivo;
    } else if (faixasVis.length > 1 && faixasVis[0].a === d0 && faixasVis[0].b === d0 + 1 &&
               idxDe(g, faixasVis[1].m.de) === d0 + 1) {
      vis = faixasVis.slice(1);
    }
    // largura das fotos: a cheia, ou a que couber com todas lado a lado
    var gap = 10, n = vis.length, lo = 12, hi = L.W - 12;
    var fw = Math.min(retr.fotoH * 0.75, (hi - lo - gap * (n - 1)) / n), fh = fw / 0.75;
    var pos = vis.map(function (v) { return (X(v.a) + X(v.b)) / 2; });
    var xs = pos.slice(), passo = fw + gap;
    for (var i = 0; i < n; i++) xs[i] = Math.max(xs[i], i ? xs[i - 1] + passo : lo + fw / 2);
    for (var j = n - 1; j >= 0; j--) xs[j] = Math.min(xs[j], j < n - 1 ? xs[j + 1] - passo : hi - fw / 2);
    for (var q = 0; q < n; q++) xs[q] = Math.max(xs[q], q ? xs[q - 1] + passo : lo + fw / 2);
    var yF = retr.topo + (retr.fotoH - fh), yNome = retr.topo + retr.fotoH + retr.nomeFs * 1.05;
    var fsN = Math.min(retr.nomeFs, Math.max.apply(null, vis.map(function (v) {
      return corpoQueCabe(v.m.curto || v.m.nome, retr.nomeFs, passo - 4, "bold");
    })));
    fsN = Math.min.apply(null, vis.map(function (v) { return corpoQueCabe(v.m.curto || v.m.nome, fsN, passo - 4, "bold"); }));
    var retratos = [];
    vis.forEach(function (v, k) {
      var x = xs[k], xf = x - fw / 2, idF = idClip + "-retrato-" + v.k;
      svg.appendChild(el("defs", {}, [el("clipPath", { id: idF }, [
        el("rect", { x: xf, y: yF, width: fw, height: fh, rx: 8 })])]));
      var grp = el("g", { "class": "retrato-ministro", "data-ministro-id": v.m.id || "" });
      if (v.m.foto) {
        grp.appendChild(el("image", { href: IMAGENS[v.m.foto] || v.m.foto, x: xf, y: yF, width: fw, height: fh,
                                      preserveAspectRatio: "xMidYMid slice", "clip-path": "url(#" + idF + ")" }));
      }
      grp.appendChild(el("rect", { x: xf, y: yF, width: fw, height: fh, rx: 8, fill: "none",
                                   stroke: pal.suave, "stroke-width": 1.2, opacity: 0.6 }));
      grp.appendChild(texto(v.m.curto || v.m.nome, { x: x, y: yNome, "font-size": fsN, "font-weight": "bold",
                                                      fill: pal.texto, "text-anchor": "middle" }));
      grp.appendChild(el("rect", { x: xf, y: yF, width: fw, height: yNome + fsN * 0.4 - yF, fill: "transparent" }));
      svg.appendChild(grp);
      retratos.push({ grp: grp, m: v.m });
      // o fio sai de baixo do nome e desce até o alto da faixa
      var yFio = yNome + fsN * 0.45;
      svg.appendChild(el("polyline", {
        points: x + "," + yFio + " " + x + "," + (yFio + 6) + " " + pos[k] + "," + (L.y0 - 3) + " " + pos[k] + "," + L.y0,
        fill: "none", stroke: pal.suave, "stroke-width": 1.2, opacity: 0.8 }));
    });
    return retratos;
  }

  // Faixa de mandatos presidenciais abaixo dos rótulos do eixo X.
  function desenharPresidentes(g, svg, pal, L, X, d0, d1, yP, hP) {
    var claro = tema() === "light";
    var vis = g.presidentes.map(function (p, k) {
      var a = Math.max(idxDe(g, p.de), d0), b = Math.min(idxDe(g, p.ate) + 1, d1);
      return { p: p, k: k, a: a, b: b };
    }).filter(function (v) { return v.b > v.a; });
    if (!vis.length) return;
    var fsMax = Math.round(L.xlab * 0.88);
    vis.forEach(function (v) {
      var x0 = X(v.a), x1 = X(v.b), w = x1 - x0;
      svg.appendChild(el("rect", {
        x: x0, y: yP, width: w, height: hP, fill: pal.texto,
        opacity: v.k % 2 ? (claro ? 0.11 : 0.16) : (claro ? 0.045 : 0.07)
      }));
      if (v.a > d0 && v.a === idxDe(g, v.p.de)) {
        svg.appendChild(el("line", {
          x1: x0, x2: x0, y1: yP, y2: yP + hP,
          stroke: pal.suave, "stroke-width": 1.2, opacity: 0.7
        }));
      }
      if (w >= 26) {
        var fs = corpoQueCabe(v.p.nome, fsMax, w - 10, "bold");
        if (fs >= 9) {
          svg.appendChild(texto(v.p.nome, {
            x: (x0 + x1) / 2, y: yP + hP / 2, "font-size": fs, "font-weight": "bold",
            fill: pal.texto, "text-anchor": "middle", "dominant-baseline": "central"
          }));
        }
      }
    });
    var bx0 = X(vis[0].a), bx1 = X(vis[vis.length - 1].b);
    svg.appendChild(el("rect", {
      x: bx0, y: yP, width: bx1 - bx0, height: hP, fill: "none",
      stroke: pal.suave, "stroke-width": 1, opacity: 0.45
    }));
  }

  function construir(cartao, L0, nomeTema) {
    var g = graficoDe(cartao), pal = PALETAS[nomeTema], F = unidade(g);
    if (g.painel) return construirPainel(cartao, L0, nomeTema);
    if (g.tipo === "ranking") return construirRanking(cartao, L0, nomeTema);
    if (g.tipo === "piramide") return construirPiramide(cartao, L0, nomeTema);
    if (g.tipo === "mapa") return construirMapa(cartao, L0, nomeTema);
    if (g.tipo === "estados") return construirEstados(cartao, L0, nomeTema);
    if (g.tipo === "hemiciclo") return construirHemiciclo(cartao, L0, nomeTema);
    if (g.tipo === "distritos") return construirDistritos(cartao, L0, nomeTema);
    if (g.tipo === "dispersao") return construirDispersao(cartao, L0, nomeTema);
    if (g.tipo === "simulador") return construirSimulador(cartao, L0, nomeTema);
    var L = Object.assign({}, L0);
    // "categoriasInclinadas": nomes compridos (países) inclinados, como no
    // slide; o gráfico sobe para dar lugar a eles
    if (g.categoriasInclinadas && g.categorias) {
      var maiorCat = Math.max.apply(null, g.categorias.map(function (c) { return largura(c, L.xlab * 1.1); }));
      L.y1 = Math.min(L.y1, L.H - 44 - maiorCat * 0.72);
    }
    var presH = (g.presidentes && g.presidentes.length) ? Math.round(L.xlab * 1.55) : 0;
    if (presH) L.y1 -= presH + (L.xRot <= -55 ? 28 : 22);

    // subtítulo que não cabe numa linha quebra em duas (versão estreita)
    var subLinhas = [g.subtitulo || ""];
    if (g.subtitulo && largura(g.subtitulo, L.sub.fs, "italic") > L.sub.max) {
      var partes = g.subtitulo.split("; ");
      subLinhas = partes.length > 1 ? [partes[0] + ";", partes.slice(1).join("; ")] : [g.subtitulo];
    }
    var legenda = montarLegenda(g, L);
    var topoLegenda = L.legenda.y || (L.sub.y + (subLinhas.length - 1) * L.sub.fs * 1.2 + 62);
    var y0 = topoLegenda + (legenda.linhas - 1) * L.legenda.passo + 42;
    // "ministros" (ou qualquer lista de mandatos com retrato): uma fila de
    // retratos acima do gráfico, cada um ligado por um fio à faixa do período
    // dele. A fila fica fora da área do gráfico, então a escala não muda.
    var retr = null;
    if (g.ministros && g.ministros.length) {
      var fotoH = Math.round(L.W >= 1500 ? 132 : 112), nomeFs = Math.round(L.xlab * 0.92);
      if (!itensLegenda(g).length) y0 -= 22;                 // sem legenda, a fila sobe para o lugar dela
      retr = { topo: y0, fotoH: fotoH, nomeFs: nomeFs };
      y0 += fotoH + nomeFs * 1.45 + 26;
    }

    // período visível
    // tipo "faixa": cada ponto é [chave, mínimo, máximo] e o desenho é a
    // área entre os dois (a sazonalidade contra os anos anteriores)
    var todas = g.series.map(function (s) {
      return s.dados.map(function (d) { return { i: idxDe(g, d[0]), v: d[1], v2: d[2], k: d[0] }; });
    });
    var ini = Infinity, fim = -Infinity;
    todas.forEach(function (pts) { pts.forEach(function (p) { if (p.i < ini) ini = p.i; if (p.i > fim) fim = p.i; }); });
    var d0 = cartao.inicioIdx === null ? ini : Math.max(ini, cartao.inicioIdx);
    var d1 = cartao.fimIdx === null ? fim + 1 : Math.min(fim + 1, cartao.fimIdx + 1);
    if (d1 - d0 < 2) { d0 = ini; d1 = fim + 1; }     // faixa degenerada volta a ser tudo
    var vis = todas.map(function (pts) { return pts.filter(function (p) { return p.i >= d0 && p.i < d1; }); });

    // extremos: barras entram empilhadas (positivas e negativas em separado)
    var mn = Infinity, mx = -Infinity, pilhaPos = {}, pilhaNeg = {};
    // série com "dir" mede noutra unidade: escala própria, no eixo da direita
    var mnD = Infinity, mxD = -Infinity, naDireita = g.series.filter(function (s) { return s.dir; });
    g.series.forEach(function (s, k) {
      vis[k].forEach(function (p) {
        if (s.dir) {
          if (p.v < mnD) mnD = p.v;
          if (p.v > mxD) mxD = p.v;
        } else if (s.tipo === "barra" && g.agrupadas) {
          // lado a lado: cada barra vale por si, e o zero entra na escala
          mn = Math.min(mn, p.v, 0); mx = Math.max(mx, p.v, 0);
        } else if (s.tipo === "barra" && s.recorte) {
          // "recorte" (do ftm-dados): uma parcela dentro da ponta da coluna já
          // contada (a revisão do payroll), sem somar na escala. Com
          // "sobreTotal", vai da ponta da coluna até o valor anterior, que pode
          // passar dela (mês revisado para baixo): esse ponto entra na escala.
          if (s.sobreTotal) {
            var antesR = (pilhaPos[p.i] || 0) + (pilhaNeg[p.i] || 0) - p.v;
            mn = Math.min(mn, antesR); mx = Math.max(mx, antesR);
          }
        } else if (s.tipo === "barra") {
          if (p.v >= 0) pilhaPos[p.i] = (pilhaPos[p.i] || 0) + p.v;
          else pilhaNeg[p.i] = (pilhaNeg[p.i] || 0) + p.v;
        } else {
          if (p.v < mn) mn = p.v;
          if (p.v > mx) mx = p.v;
          if (p.v2 !== undefined) { mn = Math.min(mn, p.v2); mx = Math.max(mx, p.v2); }
        }
      });
    });
    Object.keys(pilhaPos).forEach(function (i) { mx = Math.max(mx, pilhaPos[i]); mn = Math.min(mn, 0); });
    // barra sai do zero: o zero entra na escala mesmo com todas negativas
    Object.keys(pilhaNeg).forEach(function (i) { mn = Math.min(mn, pilhaNeg[i]); mx = Math.max(mx, 0); });
    // Acontecimentos: cada um ganha uma linha vertical e um rótulo curto no
    // alto do gráfico. Os rótulos entram em fileiras — a próxima fileira só é
    // usada quando o texto encostaria no anterior — e quem cai perto da borda
    // direita escreve para a esquerda da linha.
    var fsEv = Math.round(L.xlab * 0.95);
    var eventos = (g.eventos || []).map(function (e) {
      return { i: idxDe(g, e.em), rot: e.rot };
    }).filter(function (e) {
      return e.i >= d0 && e.i < d1;
    }).sort(function (a, b) { return a.i - b.i; });
    function disporEventos(fx, xDir) {
      var fimFileira = [];
      return eventos.map(function (e) {
        var xe = fx(e.i + 0.5), w = largura(e.rot, fsEv), paraEsq = xe + w + 10 > xDir;
        var ini = paraEsq ? xe - w - 8 : xe + 6, fila = 0;
        while (fimFileira[fila] !== undefined && ini < fimFileira[fila] + 12) fila++;
        fimFileira[fila] = ini + w;
        return { i: e.i, rot: e.rot, x: xe, paraEsq: paraEsq, fila: fila,
                 y: y0 + fsEv * (1 + fila * 1.25) };
      });
    }

    // Antes de fechar a escala, abre espaço no alto para esses rótulos: sem
    // isso eles caem em cima da linha justamente quando a taxa está no topo.
    // Duas passadas, porque a largura do eixo depende da escala e a posição do
    // rótulo depende da largura — a primeira é só para contar as fileiras.
    if (eventos.length && mx > mn) {
      var esc0 = escalaY(mn, mx, g.eixo);
      var tw0 = Math.max.apply(null, esc0.ticks.map(function (t) { return largura(F.eixo(t, esc0.passo), L.tick); }));
      var xa = 26 + tw0 + 14, xb = L.W - (22 + (L.eixoDuplo ? tw0 + 14 : 0) + 60);
      var filas = disporEventos(function (i) { return xa + (i - d0) / (d1 - d0) * (xb - xa); }, xb)
        .reduce(function (n, e) { return Math.max(n, e.fila + 1); }, 0);
      var folga = (filas * fsEv * 1.25 + fsEv * 0.8) / (L.y1 - y0);
      mx = mn + (mx - mn) / (1 - Math.min(0.45, folga));
    }
    // do ftm-dados: "setasVar" (a variação em cima de cada coluna) e "valores"
    // numa série de barras empilhada (o número em cima) pedem folga no alto
    if (g.series.some(function (s) { return s.setasVar; })) mx *= 1.14;
    if (g.series.some(function (s) { return s.tipo === "barra" && s.valores && !s.dentro; })) { mx *= 1.1; if (mn < 0) mn *= 1.1; }
    // "limiteEixo": teto do eixo Y que corta um pico extremo (o seguro-desemprego
    // na pandemia). A linha passa do teto e é cortada; duplo clique no gráfico
    // mostra a escala inteira, e outro duplo clique volta ao teto.
    var eixoY = g.eixo;
    if (g.limiteEixo !== undefined && !cartao.eixoLivre && mx > g.limiteEixo) {
      eixoY = Object.assign({}, g.eixo, { max: g.limiteEixo });
      mx = g.limiteEixo;
    }
    var esc = escalaY(mn, mx, eixoY);
    var escDir = mnD === Infinity ? null : escalaCasada(mnD, mxD, g.eixo2, esc.ticks.length - 1);
    // "eixo2": {log: true} põe o eixo da direita em escala logarítmica (marcas
    // nas potências de 10), como no MVRV com o preço do bitcoin
    if (escDir && (g.eixo2 || {}).log && mnD > 0) {
      var e2 = g.eixo2 || {}, semRecorte = d0 <= ini && d1 >= fim + 1;
      var loD = e2.min !== undefined && semRecorte ? Math.min(mnD, e2.min) : mnD;
      var hiD = e2.max !== undefined && semRecorte ? Math.max(mxD, e2.max) : mxD;
      var lmin = Math.log10(loD), lmax = Math.log10(hiD);
      if (lmax <= lmin) lmax = lmin + 1;
      var folgaL = (lmax - lmin) * 0.04;
      if (e2.min === undefined || !semRecorte) lmin -= folgaL;
      if (e2.max === undefined || !semRecorte) lmax += folgaL;
      var mults = lmax - lmin <= 3 ? [1, 2, 5] : [1], tl = [];
      for (var pot = Math.floor(lmin); pot <= Math.ceil(lmax); pot++) {
        var b10 = Math.pow(10, pot);
        mults.forEach(function (m) {
          var vL = +(m * b10).toPrecision(10), lv = Math.log10(vL);
          if (lv >= lmin - 1e-9 && lv <= lmax + 1e-9) tl.push(vL);
        });
      }
      escDir = { log: true, lmin: lmin, lmax: lmax, min: Math.pow(10, lmin), max: Math.pow(10, lmax), passo: 1, ticks: tl };
    }
    var FD = escDir ? (UNIDADES[g.unidade2] || F) : F;
    var twD = escDir ? Math.max.apply(null, escDir.ticks.map(function (t) { return largura(FD.eixo(t, escDir.passo), L.tick); })) : 0;
    // "revelar": o gráfico se completa um passo por vez (o Levy semana a
    // semana). Escala e período são os do gráfico inteiro; só o desenho para
    // no passo escolhido (cartao.passo, de 1 ao total)
    if (g.revelar) {
      var passosRev = passosDe(g);
      var nRev = cartao.passo == null ? passosRev.length : Math.max(1, Math.min(passosRev.length, cartao.passo));
      var corteRev = passosRev[nRev - 1];
      vis = vis.map(function (pts) { return pts.filter(function (p) { return p.i <= corteRev; }); });
    }

    var tw = Math.max.apply(null, esc.ticks.map(function (t) { return largura(F.eixo(t, esc.passo), L.tick); }));
    var rotulos = [];
    g.series.forEach(function (s, k) {
      if (!s.rotulo || !vis[k].length) return;
      var u = vis[k][vis[k].length - 1];
      rotulos.push({ s: s, p: u, txt: unidadeDe(g, s).valor(u.v) });
    });
    var rw = Math.max.apply(null, [0].concat(rotulos.map(function (r) { return largura(r.txt, L.rotulo, "bold"); })));
    // "eixoDireita": o eixo da direita repete a escala com outra unidade
    // (ativos em US$ tri à esquerda, juros em % à direita, um para um)
    var F2 = g.eixoDireita ? UNIDADES[g.eixoDireita] : F, duplo = L.eixoDuplo || !!g.eixoDireita;
    var tw2 = Math.max.apply(null, esc.ticks.map(function (t) { return largura(F2.eixo(t, esc.passo), L.tick); }));
    L.x0 = 26 + tw + 14;
    L.x1 = L.W - (22 + Math.max(escDir ? twD + 14 : duplo ? tw2 + 14 : 0, rw + L.rotuloX + 10));
    L.y0 = y0;
    var pw = L.x1 - L.x0, ph = L.y1 - L.y0;
    var X = function (i) { return L.x0 + (i - d0) / (d1 - d0) * pw; };
    // "eixo": {inverter: true} (e "eixo2": {inverter: true}) põe o menor valor
    // no alto, como no câmbio em yuans por dólar (alta = yuan mais forte)
    var invY = !!(g.eixo || {}).inverter, invD = !!(g.eixo2 || {}).inverter;
    var Y = function (v) {
      var f = (v - esc.min) / (esc.max - esc.min);
      return L.y1 - (invY ? 1 - f : f) * ph;
    };
    var YD = !escDir ? Y : escDir.log
      ? function (v) { return L.y1 - (Math.log10(Math.max(v, 1e-12)) - escDir.lmin) / (escDir.lmax - escDir.lmin) * ph; }
      : function (v) {
        var f = (v - escDir.min) / (escDir.max - escDir.min);
        return L.y1 - (invD ? 1 - f : f) * ph;
      };
    var yDe = function (s) { return s.dir && escDir ? YD : Y; };
    var pxMes = pw / (d1 - d0);

    var svg = el("svg", {
      xmlns: NS, viewBox: "0 0 " + L.W + " " + L.H, width: L.W, height: L.H,
      role: "img", "aria-label": g.titulo + (g.subtitulo ? " — " + g.subtitulo : "")
    });
    var idClip = "clip-" + g.id + "-" + nomeTema;
    svg.appendChild(el("defs", {}, [el("clipPath", { id: idClip }, [
      el("rect", { x: L.x0, y: L.y0 - 2, width: pw, height: ph + 4 })
    ])]));

    // Onde cada rótulo do último ponto vai ficar, afastando os que se
    // encostam. Fica antes do eixo porque o eixo da direita só imprime o
    // número onde não houver rótulo — e o que vale é a posição final dele.
    // Série que acaba antes do fim do eixo (o PIB, quando o Focus segue
    // pontilhado) leva o número ao lado do próprio último ponto, não na
    // coluna da direita com um fio: o fio levava o número para longe da linha
    // e, olhando rápido, parecia que ela ia até lá.
    var fimEixo = d1 - 1, folgaFim = Math.max(1, (d1 - d0) * 0.015);
    var dentro = rotulos.filter(function (r) { return fimEixo - r.p.i > folgaFim; });
    rotulos = rotulos.filter(function (r) { return dentro.indexOf(r) < 0; });
    var rotY = rotulos.map(function (r) { return Math.min(Math.max(yDe(r.s)(r.p.v), L.y0), L.y1); });
    var ordem = rotulos.map(function (r, k) { return { r: r, y: rotY[k] }; }).sort(function (a, b) { return a.y - b.y; });
    var passoRot = L.rotulo * 1.08;
    for (var a = 1; a < ordem.length; a++) {
      if (ordem[a].y - ordem[a - 1].y < passoRot) ordem[a].y = ordem[a - 1].y + passoRot;
    }
    for (var b2 = ordem.length - 1; b2 >= 0; b2--) {
      var teto = b2 === ordem.length - 1 ? L.y1 : ordem[b2 + 1].y - passoRot;
      if (ordem[b2].y > teto) ordem[b2].y = teto;
    }

    // Os de dentro: à direita do último ponto, na altura dele; se ali passa
    // outra linha (ou já há um número), tenta logo acima, logo abaixo, e
    // assim por diante, ficando com a altura que esbarra em menos coisa.
    var trilhas = g.series.map(function (s, k) {
      if (s.tipo === "barra" || s.tipo === "faixa" || s.tipo === "pontos") return [];
      var YS = yDe(s), pts = [];
      vis[k].forEach(function (p) {
        var x = X(p.i + 0.5), y = YS(p.v), a = pts[pts.length - 1];
        if (a) {
          var n = Math.ceil(Math.max(Math.abs(x - a[0]), Math.abs(y - a[1])) / 3);
          for (var t = 1; t < n; t++) pts.push([a[0] + (x - a[0]) * t / n, a[1] + (y - a[1]) * t / n]);
        }
        pts.push([x, y]);
      });
      return pts;
    });
    var caixas = ordem.map(function (o) {
      var x = L.x1 + L.rotuloX;
      return [x, x + largura(o.r.txt, L.rotulo, "bold"), o.y - L.rotulo * 0.6, o.y + L.rotulo * 0.6];
    });
    var noMeio = dentro.map(function (r) {
      var w = largura(r.txt, L.rotulo, "bold"), h = L.rotulo, py = yDe(r.s)(r.p.v);
      var x = Math.min(X(r.p.i + 0.5) + 10, L.W - 10 - w), melhor = null;
      [0, -1, 1, -2, 2].forEach(function (m, k) {
        var y = Math.min(Math.max(py + m * h, L.y0), L.y1);
        var cx = [x - 4, x + w + 4, y - h * 0.6, y + h * 0.6], bate = 0;
        trilhas.forEach(function (pts) {
          pts.forEach(function (p) { if (p[0] >= cx[0] && p[0] <= cx[1] && p[1] >= cx[2] && p[1] <= cx[3]) bate++; });
        });
        caixas.forEach(function (c) { if (c[0] < cx[1] && cx[0] < c[1] && c[2] < cx[3] && cx[2] < c[3]) bate += 100; });
        var custo = bate * 10 + k;
        if (!melhor || custo < melhor.custo) melhor = { y: y, custo: custo, cx: cx };
      });
      caixas.push(melhor.cx);
      return { r: r, x: x, y: melhor.y };
    });

    // Faixas de fundo ("sombras": [{de, ate}]), como as recessões: um
    // retângulo translúcido do primeiro ao último período de cada uma, atrás
    // da grade e das séries. Quem explica o que a faixa é, é o subtítulo.
    // Faixa com "cor" (ciclos de alta e de corte) sai na cor dela, um pouco
    // mais forte; "rot" é um número curto escrito no alto da faixa, que desce
    // uma linha quando bate no da faixa anterior e some se não couber.
    var retratos = [];
    if (retr) retratos = desenharMandatos(g, svg, pal, L, X, d0, d1, retr, idClip, cartao.ministroAtivo);
    var fsSomb = L.tick * 0.85, fimRot = [-Infinity, -Infinity];
    (g.sombras || []).forEach(function (sb) {
      var ia = Math.max(idxDe(g, sb.de), d0), ib = Math.min(idxDe(g, sb.ate) + 1, d1);
      if (ib <= ia) return;
      var claro = tema() === "light";
      svg.appendChild(el("rect", { x: X(ia), y: L.y0, width: X(ib) - X(ia), height: ph,
                                   fill: sb.cor ? corNoTema(sb.cor, pal) : pal.texto,
                                   opacity: sb.cor ? (claro ? 0.2 : 0.26) : (claro ? 0.09 : 0.14) }));
      if (!sb.rot) return;
      var cx = (X(ia) + X(ib)) / 2, meia = largura(sb.rot, fsSomb, "bold") / 2 + 4;
      var fila = cx - meia > fimRot[0] ? 0 : cx - meia > fimRot[1] ? 1 : -1;
      if (fila < 0) return;
      fimRot[fila] = cx + meia;
      svg.appendChild(texto(sb.rot, { x: cx, y: L.y0 + fsSomb * (0.9 + fila * 1.15), "font-size": fsSomb,
                                      "font-weight": "bold", "text-anchor": "middle",
                                      fill: sb.cor ? corNoTema(sb.cor, pal) : pal.suave }));
    });

    // grade e eixo Y (dos dois lados, como nos slides)
    esc.ticks.forEach(function (t) {
      var y = Y(t), zero = Math.abs(t) < 1e-9;
      svg.appendChild(el("line", {
        x1: L.x0, x2: L.x1, y1: y, y2: y, stroke: zero && esc.min < 0 ? pal.zero : pal.grade,
        "stroke-width": zero && esc.min < 0 ? 1.5 : 1.2
      }));
      var at = { y: y, "font-size": L.tick, fill: pal.eixo, "dominant-baseline": "central" };
      svg.appendChild(texto(F.eixo(t, esc.passo), Object.assign({ x: L.x0 - 14, "text-anchor": "end" }, at)));
      var livre = ordem.every(function (o) { return Math.abs(o.y - y) > L.rotulo * 0.9; });
      if (escDir && escDir.log) {
        // eixo log: as marcas da direita vão nas potências de 10 (abaixo)
      } else if (escDir) {
        // a mesma marca na unidade da direita; com uma série só ali, o número
        // sai na cor dela, que é o que diz a quem a escala pertence
        // (só um dos eixos invertido: a marca do alto de um é a de baixo do outro)
        var iT = esc.ticks.indexOf(t);
        var tD = escDir.ticks[invY !== invD ? escDir.ticks.length - 1 - iT : iT];
        if (tD !== undefined && livre) {
          svg.appendChild(texto(FD.eixo(tD, escDir.passo), Object.assign({}, at, {
            x: L.x1 + 14, "text-anchor": "start",
            fill: naDireita.length === 1 ? corNoTema(naDireita[0].cor, pal) : pal.eixo })));
        }
      } else if (duplo && livre) {
        svg.appendChild(texto(F2.eixo(t, esc.passo), Object.assign({ x: L.x1 + 14, "text-anchor": "start" }, at)));
      }
    });
    if (escDir && escDir.log) {
      escDir.ticks.forEach(function (tD) {
        var yD = YD(tD);
        if (yD < L.y0 - 2 || yD > L.y1 + 2) return;
        if (!ordem.every(function (o) { return Math.abs(o.y - yD) > L.rotulo * 0.9; })) return;
        svg.appendChild(texto(FD.eixo(tD, escDir.passo), { y: yD, "font-size": L.tick, "dominant-baseline": "central",
          x: L.x1 + 14, "text-anchor": "start",
          fill: naDireita.length === 1 ? corNoTema(naDireita[0].cor, pal) : pal.eixo }));
      });
    }
    // eixo X: linha de base (zero, se estiver no gráfico; senão a base)
    var yBase = esc.min <= 0 && esc.max >= 0 ? Y(0) : L.y1;
    if (!(esc.min < 0)) {
      svg.appendChild(el("line", { x1: L.x0, x2: L.x1, y1: yBase, y2: yBase, stroke: pal.zero, "stroke-width": 1.5 }));
    }

    // rótulos do eixo X
    if (g.categorias) {
      // Rótulo do tamanho que couber ENTRE DOIS RÓTULOS, e não dentro de uma
      // coluna: num eixo de 121 posições que mostra só de vinte em vinte, a
      // largura da coluna é de poucos pixels e a fonte sairia invisível.
      var comRotulo = [];
      for (var cr = d0; cr < d1; cr++) if (rotuloX(g, cr)) comRotulo.push(cr);
      var vao = comRotulo.length > 1 ? X(comRotulo[1] + 0.5) - X(comRotulo[0] + 0.5) : pw;
      var fsCat = Math.min(L.xlab * 1.2, corpoQueCabe(
        g.categorias.reduce(function (a, b) { return a.length > b.length ? a : b; }, ""),
        L.xlab * 1.2, vao * 0.95));
      for (var ci = d0; ci < d1; ci++) {
        // categoria de rótulo vazio não ganha marca nem texto: é assim que um
        // eixo de 121 posições mostra só de dez em dez sem virar borrão
        if (!rotuloX(g, ci)) continue;
        var cxc = X(ci + 0.5);
        svg.appendChild(el("line", { x1: cxc, x2: cxc, y1: L.y1, y2: L.y1 + 7, stroke: pal.zero, "stroke-width": 1.5 }));
        if (g.categoriasInclinadas) {
          svg.appendChild(texto(rotuloX(g, ci), {
            x: cxc + 6, y: L.y1 + 14, "font-size": L.xlab * 1.1, fill: pal.eixo, "text-anchor": "end",
            "dominant-baseline": "hanging", transform: "rotate(-45 " + (cxc + 6) + " " + (L.y1 + 14) + ")"
          }));
          continue;
        }
        svg.appendChild(texto(rotuloX(g, ci), {
          x: cxc, y: L.y1 + 14, "font-size": fsCat, fill: pal.eixo,
          "text-anchor": "middle", "dominant-baseline": "hanging"
        }));
      }
    } else if (g.intradiario) {
      // janela longa: a virada de cada dia; janela curta: de hora em hora
      var marcasI = [], porDia = d1 - d0 > 96 * 4;
      var passoI = porDia ? 96 : 4;
      for (var ii = Math.ceil(d0 / passoI) * passoI; ii < d1; ii += passoI) marcasI.push(ii);
      var espacoI = marcasI.length > 1 ? pw / (marcasI.length - 1) : pw;
      var puloI = Math.max(1, Math.ceil(L.xlab * 1.4 / espacoI));
      [1, 2, 3, 4, 6, 8, 12, 24].some(function (n) { if (n >= puloI) { puloI = n; return true; } });
      marcasI.forEach(function (im, k4) {
        if (k4 % puloI !== 0) return;
        var cxi = X(im + 0.5), t = dataDeIdxIntra(im);
        svg.appendChild(el("line", { x1: cxi, x2: cxi, y1: L.y1, y2: L.y1 + 7, stroke: pal.zero, "stroke-width": 1.5 }));
        svg.appendChild(texto(porDia ? t.getUTCDate() + "/" + ("0" + (t.getUTCMonth() + 1)).slice(-2) : hhmm(t), {
          x: cxi + 4, y: L.y1 + 16, "font-size": L.xlab, fill: pal.eixo, "text-anchor": "end",
          "dominant-baseline": "hanging", transform: "rotate(" + L.xRot + " " + (cxi + 4) + " " + (L.y1 + 16) + ")"
        }));
      });
    } else if (g.diario) {
      // 1º de janeiro de cada ano (de 1, 2, 5 ou 10 em 10, conforme couber);
      // em janela curta, o primeiro dia de cada mês
      var marcas = [], ini0 = dataDeIdx(d0), fim0 = dataDeIdx(d1);
      var anual = d1 - d0 > 365.25 * 2.5;   // marca de ano ganha rótulo de ano ("1981", não "jan/81")
      if (anual) {
        for (var y = ini0.getUTCFullYear(); y <= fim0.getUTCFullYear(); y++) {
          var iy = Math.round(Date.UTC(y, 0, 1) / 86400000);
          if (iy >= d0 && iy < d1) marcas.push(iy);
        }
      } else {
        var ym = ini0.getUTCFullYear(), mm = ini0.getUTCMonth();
        for (var k2 = 0; k2 < 400; k2++) {
          var im = Math.round(Date.UTC(ym, mm, 1) / 86400000);
          if (im >= d1) break;
          if (im >= d0) marcas.push(im);
          if (++mm > 11) { mm = 0; ym++; }
        }
      }
      // rareia até os rótulos não se encostarem, em degraus redondos
      var espaco = marcas.length > 1 ? pw / (marcas.length - 1) : pw;
      var pulo = Math.max(1, Math.ceil(L.xlab * 1.3 / espaco));
      [1, 2, 3, 5, 6, 10, 12, 20, 24].some(function (n) { if (n >= pulo) { pulo = n; return true; } });
      marcas.forEach(function (im, k3) {
        if (k3 % pulo !== 0) return;
        var cxd = X(im + 0.5);
        svg.appendChild(el("line", { x1: cxd, x2: cxd, y1: L.y1, y2: L.y1 + 7, stroke: pal.zero, "stroke-width": 1.5 }));
        svg.appendChild(texto(anual ? String(dataDeIdx(im).getUTCFullYear()) : rotuloX(g, im), {
          x: cxd + 4, y: L.y1 + 16, "font-size": L.xlab, fill: pal.eixo, "text-anchor": "end",
          "dominant-baseline": "hanging", transform: "rotate(" + L.xRot + " " + (cxd + 4) + " " + (L.y1 + 16) + ")"
        }));
      });
    } else {
      // janeiro de cada ano; trimestral em janela curta
      var passoX = g.passoX || 12;
      if (d1 - d0 <= 72) passoX = Math.min(passoX, 3);
      var degraus = [3, 6, 12, 24, 36, 60];
      while (pxMes * passoX < L.xlab * 1.3) {
        var prox = degraus.filter(function (n) { return n > passoX; })[0];
        if (!prox) break;
        passoX = prox;
      }
      // marca de ano inteiro ganha rótulo de ano ("1981", não "jan/81"), como no eixo diário
      var anualM = passoX % 12 === 0;
      for (var i = d0; i < d1; i++) {
        if (i % passoX !== 0) continue;
        var cx = X(i + 0.5);
        svg.appendChild(el("line", { x1: cx, x2: cx, y1: L.y1, y2: L.y1 + 7, stroke: pal.zero, "stroke-width": 1.5 }));
        svg.appendChild(texto(anualM ? String(Math.floor(i / 12)) : rotuloMesCurto(i), {
          x: cx + 4, y: L.y1 + 16, "font-size": L.xlab, fill: pal.eixo, "text-anchor": "end",
          "dominant-baseline": "hanging", transform: "rotate(" + L.xRot + " " + (cx + 4) + " " + (L.y1 + 16) + ")"
        }));
      }
    }
    if (presH) {
      var yP = L.y1 + Math.round(L.xlab * (L.xRot <= -55 ? 3.4 : 3.1)) + 12;
      desenharPresidentes(g, svg, pal, L, X, d0, d1, yP, presH);
    }

    // acontecimentos: linha vertical fina na data, rótulo curto no alto. A
    // disposição já foi calculada (as fileiras), então aqui é só desenhar; o
    // texto vai por cima da linha do gráfico, no fim.
    var rotulosEventos = [];
    disporEventos(X, L.x1).forEach(function (e) {
      svg.appendChild(el("line", {
        x1: e.x, x2: e.x, y1: e.y + fsEv * 0.3, y2: L.y1,
        stroke: pal.suave, "stroke-width": 1.2, "stroke-dasharray": "3 7", opacity: 0.75
      }));
      rotulosEventos.push(texto(e.rot, {
        x: e.paraEsq ? e.x - 8 : e.x + 6, y: e.y, "font-size": fsEv, fill: pal.suave,
        "text-anchor": e.paraEsq ? "end" : "start"
      }));
    });

    // barras empilhadas
    var area = el("g", { "clip-path": "url(#" + idClip + ")" });
    svg.appendChild(area);
    // barra=1 (composição): 1px a mais tira a fresta entre uma coluna e outra,
    // e a pilha fica com cara de área empilhada
    var fBarra = g.barra || 0.86;
    var baseP = {}, baseN = {}, bw = Math.max(2, pxMes * fBarra + (fBarra >= 1 ? 1 : 0));
    // "agrupadas": as séries de barra ficam lado a lado dentro da categoria,
    // em vez de empilhadas; "valores" escreve o número na ponta de cada uma
    var barrasAg = g.agrupadas ? g.series.filter(function (s) { return s.tipo === "barra" && !s.dentro; }) : [];
    if (barrasAg.length) {
      var wb = bw / barrasAg.length, fsV = Math.round(L.xlab * 0.85);
      barrasAg.forEach(function (s, kb) {
        var cor = corNoTema(s.cor, pal), k = g.series.indexOf(s);
        vis[k].forEach(function (p) {
          var y0b = Y(0), y1b = Y(p.v), xb0 = X(p.i + 0.5) - bw / 2 + kb * wb;
          // "cores": {categoria: cor} pinta uma barra de outra cor (as stablecoins entre os países)
          var corB = s.cores && s.cores[p.i] ? corNoTema(s.cores[p.i], pal) : cor;
          area.appendChild(el("rect", { x: xb0 + 1, y: Math.min(y0b, y1b), width: Math.max(1, wb - 2),
                                        height: Math.max(0.6, Math.abs(y1b - y0b)), fill: corB, rx: 3,
                                        "data-serie": s.nome }));
          if (g.valores) {
            svg.appendChild(texto((p.v > 0 && g.sinal ? "+" : "") + F.valor(p.v), {
              x: xb0 + wb / 2, y: p.v >= 0 ? y1b - fsV * 0.45 : y1b + fsV * 1.05, "font-size": fsV,
              fill: pal.texto, "text-anchor": "middle" }));
          }
        });
      });
    }
    // "dentro": barra fina por cima da coluna, a partir do zero (a variação em
    // 12 meses dentro do estoque de cada país); com o valor escrito ao lado
    g.series.forEach(function (s, k) {
      if (s.tipo !== "barra" || !s.dentro) return;
      var cor = corNoTema(s.cor, pal), wd = bw * (s.dentro === true ? 0.32 : s.dentro), fsD = Math.round(L.xlab * 0.8);
      vis[k].forEach(function (p) {
        var y0d = Y(0), y1d = Y(p.v), xc = X(p.i + 0.5);
        area.appendChild(el("rect", { x: xc - wd / 2, y: Math.min(y0d, y1d), width: wd,
                                      height: Math.max(0.6, Math.abs(y1d - y0d)), fill: cor, rx: 2 }));
        if (s.valores) {
          var tx = (p.v > 0 ? "+" : p.v < 0 ? "\u2212" : "") + nf(0).format(Math.abs(p.v));
          svg.appendChild(texto(tx, { x: xc, y: p.v >= 0 ? Math.min(y0d, y1d) - fsD * 0.4 : y1d + fsD * 1.05,
                                      "font-size": fsD, "font-weight": "bold", fill: cor, "text-anchor": "middle",
                                      stroke: pal.bg, "stroke-width": 3, "paint-order": "stroke" }));
        }
      });
    });
    g.series.forEach(function (s, k) {
      if (s.tipo !== "barra" || g.agrupadas || s.dentro) return;
      var cor = corNoTema(s.cor, pal), idHach = null, degraus = [], ultRec = null;
      // "areaEmpilhada": em vez de uma coluna por ponto, a camada vira uma área
      // entre a pilha de baixo e a de cima, ligando os pontos (a fatia de cada
      // resposta no principal problema do país, pesquisa a pesquisa)
      var camadaCima = [], camadaBaixo = [];
      // "hachura" (do ftm-dados): listras na cor da série sobre o fundo
      if (s.hachura) {
        idHach = idClip + "-hach-" + k;
        svg.insertBefore(el("defs", {}, [
          el("pattern", { id: idHach, patternUnits: "userSpaceOnUse", width: 10, height: 10,
                          patternTransform: "rotate(45)" }, [
            el("rect", { width: 10, height: 10, fill: pal.bg, "fill-opacity": s.recorte ? 0.65 : 0.25 }),
            el("line", { x1: 0, y1: 0, x2: 0, y2: 10, stroke: cor, "stroke-width": 2.4, "stroke-opacity": 0.9 })
          ])
        ]), svg.firstChild);
      }
      vis[k].forEach(function (p) {
        if (!p.v && !g.areaEmpilhada) return;
        var b = p.v >= 0 ? baseP : baseN, antes, depois;
        if (s.recorte) {
          // a parcela fica na ponta da coluna já desenhada, sem mexer na pilha;
          // "sobreTotal": a revisão pode ter sinal contrário ao da coluna
          depois = s.sobreTotal ? (baseP[p.i] || 0) + (baseN[p.i] || 0) : (b[p.i] || 0);
          antes = depois - p.v;
        } else {
          antes = b[p.i] || 0; depois = antes + p.v;
          b[p.i] = depois;
        }
        var ya = Y(antes), yb = Y(depois), h = Math.max(0.6, Math.abs(yb - ya)), xb = X(p.i + 0.5) - bw / 2;
        if (g.areaEmpilhada && !s.recorte) {
          camadaCima.push(X(p.i + 0.5).toFixed(1) + " " + yb.toFixed(1));
          camadaBaixo.unshift(X(p.i + 0.5).toFixed(1) + " " + ya.toFixed(1));
          return;
        }
        // "tracejado" no recorte: degrau pontilhado na primeira divulgação
        if (s.recorte && s.tracejado) {
          var xEsq = X(p.i), xDir = X(p.i + 1);
          degraus.push((ultRec === null || p.i - ultRec > 1 ? "M" : "L") + xEsq.toFixed(1) + " " + ya.toFixed(1));
          degraus.push("L" + xDir.toFixed(1) + " " + ya.toFixed(1));
          ultRec = p.i;
        }
        if (idHach) {
          area.appendChild(el("rect", { x: xb, y: Math.min(ya, yb), width: bw, height: h,
                                        fill: "url(#" + idHach + ")", "data-serie": s.nome }));
          return;
        }
        // "contorno" (vem do ftm-dados): só a borda, vazada, como as reservas
        // no slide do balanço de pagamentos; o traço entra meio traço para dentro
        area.appendChild(el("rect", s.contorno ? {
          x: xb + 0.6, y: Math.min(ya, yb) + 0.6, width: Math.max(0.6, bw - 1.2), height: Math.max(0.6, h - 1.2),
          fill: "none", stroke: cor, "stroke-width": 1.2
        } : {
          x: xb, y: Math.min(ya, yb), width: bw, height: h, fill: cor, opacity: s.opacidade || null,
          "data-serie": s.nome
        }));
      });
      if (camadaCima.length > 1) {
        // contorno fino na mesma cor tapa a fresta de antialias entre camadas
        area.appendChild(el("path", {
          d: "M" + camadaCima.join("L") + "L" + camadaBaixo.join("L") + "Z", fill: cor, stroke: cor,
          "stroke-width": 0.6, "stroke-linejoin": "round", opacity: s.opacidade || null, "data-serie": s.nome
        }));
      }
      if (degraus.length) {
        area.appendChild(el("path", {
          d: degraus.join(""), fill: "none", stroke: pal.texto, "stroke-width": 2.4,
          "stroke-dasharray": "5 4", "stroke-linejoin": "round", opacity: 0.92
        }));
      }
    });
    // "valores" numa série de barras fora do "agrupadas": o número em cima
    // de cada coluna (as empresas lado a lado, uma série por grupo)
    g.series.forEach(function (s, k) {
      if (s.tipo !== "barra" || !s.valores || g.agrupadas || s.dentro) return;
      var fsV = L.xlab * 1.05;
      vis[k].forEach(function (p) {
        var tx = F.valor(Math.abs(p.v));
        if (p.v < 0) tx = "\u2212" + tx;
        // "rotulos": {índice: texto} troca o número pelo texto pedido (o valor e o crescimento, por exemplo)
        if (s.rotulos && s.rotulos[p.i] != null) tx = s.rotulos[p.i];
        var cresc = s.crescimentos && s.crescimentos[p.i];
        if (cresc) {
          // um selo por crescimento, lado a lado, acima do valor: verde se sobe, vermelho se cai
          var fsC = fsV * 1.25, gap = fsC * 0.6, selos = cresc.map(function (c) {
            var t = (c[1] >= 0 ? "\u25B2 +" : "\u25BC \u2212") + nf(0).format(Math.abs(c[1])) + "% " + c[0];
            return { t: t, w: largura(t, fsC) + fsC * 1.2, cor: corNoTema(c[1] >= 0 ? "#9BBB59" : "#C0504D", pal) };
          });
          var tot = selos.reduce(function (a, x) { return a + x.w; }, 0) + gap * (selos.length - 1);
          var xs = X(p.i + 0.5) - tot / 2, yS = (p.v >= 0 ? Y(p.v) - fsV * 0.45 : Y(p.v) + fsV * 1.15) - fsV * 1.9;
          selos.forEach(function (x) {
            svg.appendChild(el("rect", { x: xs, y: yS - fsC * 0.95, width: x.w, height: fsC * 1.45, rx: fsC * 0.72,
                                         fill: x.cor, opacity: 0.18, stroke: x.cor, "stroke-width": 1.5,
                                         "data-serie": s.nome }));
            svg.appendChild(texto(x.t, { x: xs + x.w / 2, y: yS - fsC * 0.22, "font-size": fsC, "font-weight": "bold",
                                         fill: x.cor, "text-anchor": "middle", "dominant-baseline": "central",
                                         "data-serie": s.nome }));
            xs += x.w + gap;
          });
        }
        var yV = p.v >= 0 ? Y(p.v) - fsV * 0.45 : Y(p.v) + fsV * 1.15;
        svg.appendChild(texto(tx, { x: X(p.i + 0.5), y: yV, "font-size": corpoQueCabe(tx, fsV, Math.max(pxMes * 0.98, 10), "bold"),
          "font-weight": "bold", fill: pal.texto, "text-anchor": "middle" }));
      });
    });
    // "setasVar": em cima de cada coluna, uma seta e a variação sobre a coluna
    // anterior (a mudança dividida pela base em módulo, para valer com negativos)
    g.series.forEach(function (s, k) {
      if (s.tipo !== "barra" || !s.setasVar) return;
      var fsS = L.xlab * 1.05, verde = corNoTema("#9BBB59", pal), verm = corNoTema("#C0504D", pal);
      vis[k].forEach(function (p, j) {
        var ant = vis[k][j - 1];
        if (!ant || !ant.v) return;
        var pctV = (p.v - ant.v) / Math.abs(ant.v) * 100, sobe = pctV >= 0, cor = sobe ? verde : verm;
        var tx = (sobe ? "+" : "\u2212") + nf(0).format(Math.abs(pctV)) + "%";
        var cxS = X(p.i + 0.5), yTopo = Y(Math.max(p.v, 0)) - fsS * 0.5;
        var t = fsS * 0.42, ySeta = yTopo - fsS * 0.15;
        svg.appendChild(el("polygon", {
          points: sobe
            ? (cxS - t) + "," + ySeta + " " + (cxS + t) + "," + ySeta + " " + cxS + "," + (ySeta - t * 1.5)
            : (cxS - t) + "," + (ySeta - t * 1.5) + " " + (cxS + t) + "," + (ySeta - t * 1.5) + " " + cxS + "," + ySeta,
          fill: cor
        }));
        svg.appendChild(texto(tx, { x: cxS, y: ySeta - t * 1.5 - fsS * 0.35, "font-size": fsS, "font-weight": "bold", fill: cor, "text-anchor": "middle" }));
      });
    });
    // faixas: o máximo de ida, o mínimo de volta, fechado e translúcido
    g.series.forEach(function (s, k) {
      if (s.tipo !== "faixa" || vis[k].length < 2) return;
      var ida = vis[k].map(function (p) { return X(p.i + 0.5).toFixed(1) + " " + Y(p.v2).toFixed(1); });
      var volta = vis[k].slice().reverse().map(function (p) { return X(p.i + 0.5).toFixed(1) + " " + Y(p.v).toFixed(1); });
      area.appendChild(el("path", {
        d: "M" + ida.join("L") + "L" + volta.join("L") + "Z", fill: corNoTema(s.cor, pal),
        opacity: s.opacidade || 0.3, stroke: "none"
      }));
    });
    // linhas, na ordem da lista (a última fica por cima)
    // no eixo diário, todo fim de semana é um salto de 3 dias: a linha só corta
    // quando o buraco for maior que isso (ali o título não estava em oferta)
    // no intradiário o pregão é quase 24 h: só o fim de semana (mais de 2 h
    // sem cotação) corta a linha
    var buracoMax = g.buracoMax || (g.intradiario ? 8 : g.diario ? 6 : 1);
    g.series.forEach(function (s, k) {
      if (s.tipo === "barra" || s.tipo === "faixa" || s.tipo === "pontos" || !vis[k].length) return;
      var d = "", ant = null, bm = s.buracoMax || buracoMax, YS = yDe(s);  // série anual num eixo mensal liga de 12 em 12
      var trechos = [], atualT = [];
      vis[k].forEach(function (p) {
        var corta = ant === null || p.i - ant > bm;
        if (corta && atualT.length) { trechos.push(atualT); atualT = []; }
        atualT.push([X(p.i + 0.5), YS(p.v)]);
        d += (corta ? "M" : "L") + X(p.i + 0.5).toFixed(1) + " " + YS(p.v).toFixed(1);
        ant = p.i;
      });
      if (atualT.length) trechos.push(atualT);
      // "area" (vem do ftm-dados): fecha cada trecho contínuo até o zero e
      // pinta; com "imagem", a área é o recorte de uma figura que cobre o
      // quadro (a nota de R$ 100 na perda de poder de compra do real)
      if (s.area) {
        var yz = YS(0), formas = [];
        trechos.forEach(function (tr) {
          if (tr.length < 2) return;
          var da = "M" + tr[0][0].toFixed(1) + " " + yz.toFixed(1);
          tr.forEach(function (q) { da += "L" + q[0].toFixed(1) + " " + q[1].toFixed(1); });
          formas.push(da + "L" + tr[tr.length - 1][0].toFixed(1) + " " + yz.toFixed(1) + "Z");
        });
        var fonteImg = s.imagem && IMAGENS[s.imagem];
        if (fonteImg && formas.length) {
          var idImg = idClip + "-nota-" + k;
          svg.insertBefore(el("defs", {}, [el("clipPath", { id: idImg },
            formas.map(function (d2) { return el("path", { d: d2 }); }))]), svg.firstChild);
          area.appendChild(el("image", {
            href: fonteImg, x: L.x0, y: L.y0, width: pw, height: ph,
            preserveAspectRatio: "none", "clip-path": "url(#" + idImg + ")", opacity: s.opacidadeImagem || 1
          }));
        } else {
          formas.forEach(function (d2) {
            area.appendChild(el("path", { d: d2, fill: corNoTema(s.cor, pal), opacity: s.opacidadeArea || 0.5,
                                          stroke: "none" }));
          });
        }
      }
      var w = espessuraDaLinha(s.largura || L.linha);
      if (s.corNegativa) {
        var yzCor = YS(0), idPos = idClip + "-pos-" + k, idNeg = idClip + "-neg-" + k;
        var hPos = Math.max(0, yzCor - (L.y0 - 4)), hNeg = Math.max(0, L.y1 + 4 - yzCor);
        svg.insertBefore(el("defs", {}, [
          el("clipPath", { id: idPos }, [el("rect", { x: L.x0, y: L.y0 - 4, width: pw, height: hPos })]),
          el("clipPath", { id: idNeg }, [el("rect", { x: L.x0, y: yzCor, width: pw, height: hNeg })])
        ]), svg.firstChild);
        var atLin = {
          d: d, fill: "none", "stroke-width": w, "stroke-linejoin": "round",
          "stroke-linecap": s.traco ? "butt" : "round",
          "stroke-dasharray": s.traco === "pontilhado" ? (w * 1.2) + " " + (w * 1.6) : null,
          opacity: s.opacidade || null
        };
        area.appendChild(el("path", Object.assign({ stroke: corNoTema(s.cor, pal), "clip-path": "url(#" + idPos + ")", "data-serie": s.nome }, atLin)));
        area.appendChild(el("path", Object.assign({ stroke: corNoTema(s.corNegativa, pal), "clip-path": "url(#" + idNeg + ")", "data-serie": s.nome }, atLin)));
      } else {
        area.appendChild(el("path", {
          d: d, fill: "none", stroke: corNoTema(s.cor, pal), "stroke-width": w, "data-serie": s.nome,
          "stroke-linejoin": "round", "stroke-linecap": s.traco ? "butt" : "round",
          "stroke-dasharray": s.traco === "pontilhado" ? (w * 1.2) + " " + (w * 1.6) : null,
          opacity: s.opacidade || null
        }));
      }
    });

    // "pontos" (a ideia do Poder & Mercado no rating): um marcador solto em
    // cada ponto, sem linha, por cima das linhas; "forma": triangulo, losango
    // ou circulo, para continuar legível sem cor (impresso em preto e branco)
    g.series.forEach(function (s, k) {
      if (s.tipo !== "pontos") return;
      var YS = yDe(s), r = s.raio || L.linha * 1.35, cor = corNoTema(s.cor, pal);
      vis[k].forEach(function (p) {
        area.appendChild(marcaPonto(s.forma, X(p.i + 0.5), YS(p.v), r, cor, pal.bg, s.nome));
      });
    });

    // "variacoes": {chave: texto} na série; o texto do último ponto à vista sai
    // ao lado dele (com "revelar", some quando o passo seguinte aparece)
    g.series.forEach(function (s, k) {
      if (!s.variacoes || !vis[k].length) return;
      var p = vis[k][vis[k].length - 1], txt = s.variacoes[p.k];
      var YS = yDe(s), px = X(p.i + 0.5), py = YS(p.v), corV = corNoTema(s.cor, pal);
      area.appendChild(el("circle", { cx: px, cy: py, r: L.linha * 1.1, fill: corV, stroke: pal.bg, "stroke-width": 2 }));
      if (!txt) return;
      // posição: a primeira, entre as candidatas em volta do ponto, que não
      // encosta na linha nem no número do valor (à direita do ponto, na altura dele)
      var fsV = L.rotulo, wV = largura(txt, fsV, "bold"), amostra = [];
      vis[k].forEach(function (q, j) {
        var x2 = X(q.i + 0.5), y2 = YS(q.v);
        if (j) {
          var a0 = vis[k][j - 1], x1 = X(a0.i + 0.5), y1 = YS(a0.v);
          var nP = Math.ceil(Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1)) / 3);
          for (var t = 1; t < nP; t++) amostra.push([x1 + (x2 - x1) * t / nP, y1 + (y2 - y1) * t / nP]);
        }
        amostra.push([x2, y2]);
      });
      var wVal = largura(unidadeDe(g, s).valor(p.v), fsV, "bold");
      var candidatas = [[1, -1.2], [-1, -1.2], [1, 1.5], [-1, 1.5], [-1, -2.4], [1, -2.4], [-1, 2.7], [1, 2.7]];
      var melhor = null;
      candidatas.forEach(function (c) {
        var bx0 = c[0] > 0 ? px + 14 : px - 14 - wV, bx1 = bx0 + wV, by = py + c[1] * fsV;
        if (bx0 < L.x0 || bx1 > L.x1 || by - fsV * 0.6 < L.y0 || by + fsV * 0.6 > L.y1) return;
        var bate = amostra.filter(function (q) {
          return q[0] > bx0 - 4 && q[0] < bx1 + 4 && Math.abs(q[1] - by) < fsV * 0.75;
        }).length;
        if (bx1 > px + 4 && bx0 < px + 10 + wVal && Math.abs(by - py) < fsV * 1.1) bate += 1000;
        if (!melhor || bate < melhor.bate) melhor = { c: c, bate: bate, by: by };
      });
      if (!melhor) melhor = { c: [-1, -1.2], by: py - fsV * 1.2 };
      var atV = { x: melhor.c[0] > 0 ? px + 14 : px - 14, y: melhor.by, "font-size": fsV, "font-weight": "bold",
                  "text-anchor": melhor.c[0] > 0 ? "start" : "end", "dominant-baseline": "central" };
      area.appendChild(texto(txt, Object.assign({}, atV, { fill: "none", stroke: pal.bg, "stroke-width": 7,
                                                          "stroke-linejoin": "round" })));
      area.appendChild(texto(txt, Object.assign({}, atV, { fill: corV })));
    });

    ordem.forEach(function (o) {
      var cor = corNoTema(o.r.s.corNegativa && o.r.p.v < 0 ? o.r.s.corNegativa : o.r.s.cor, pal);
      var px = X(o.r.p.i + 0.5), py = yDe(o.r.s)(o.r.p.v), lx = L.x1 + L.rotuloX;
      svg.appendChild(el("polyline", {
        points: px + "," + py + " " + (lx - 4) + "," + o.y, fill: "none", stroke: pal.suave, "stroke-width": 1.2
      }));
      svg.appendChild(texto(o.r.txt, {
        x: lx, y: o.y, "font-size": L.rotulo, "font-weight": "bold", fill: cor, "dominant-baseline": "central",
        "data-serie": o.r.s.nome
      }));
    });
    noMeio.forEach(function (o) {
      var at = { x: o.x, y: o.y, "font-size": L.rotulo, "font-weight": "bold", "dominant-baseline": "central" };
      var corM = corNoTema(o.r.s.corNegativa && o.r.p.v < 0 ? o.r.s.corNegativa : o.r.s.cor, pal);
      svg.appendChild(texto(o.r.txt, Object.assign({}, at, { fill: "none", stroke: pal.bg, "stroke-width": 6,
                                                             "stroke-linejoin": "round" })));
      svg.appendChild(texto(o.r.txt, Object.assign({}, at, { fill: corM })));
    });

    // legenda
    legenda.pos.forEach(function (it) {
      var y = topoLegenda + it.linha * L.legenda.passo, s = it.s, cor = corNoTema(s.cor, pal);
      if (s.tipo === "barra" && s.contorno) {
        svg.appendChild(el("rect", { x: it.x + 7, y: y - 9, width: 20, height: 18, fill: "none", stroke: cor,
                                     "stroke-width": 2 }));
      } else if (s.tipo === "barra" && s.hachura) {
        svg.appendChild(el("rect", { x: it.x + 6, y: y - 10, width: 22, height: 20, fill: cor }));
        svg.appendChild(el("rect", {
          x: it.x + 6, y: y - 10, width: 22, height: 20, fill: "url(#" + idClip + "-hach-" + g.series.indexOf(s) + ")",
          stroke: s.tracejado ? pal.texto : cor, "stroke-width": 1.2, "stroke-dasharray": s.tracejado ? "3 2" : null
        }));
      } else if (s.tipo === "barra" || s.tipo === "faixa") {
        svg.appendChild(el("rect", { x: it.x + 6, y: y - 10, width: 22, height: 20, fill: cor,
                                     opacity: s.tipo === "faixa" ? (s.opacidade || 0.3) * 1.6 : (s.opacidade || null) }));
      } else if (s.tipo === "pontos") {
        svg.appendChild(marcaPonto(s.forma, it.x + legenda.sw / 2, y, Math.min(s.raio || L.linha * 1.35, 10), cor, pal.bg));
      } else if (s.area && s.legendaQuadrado) {
        // área com "legendaQuadrado": quadrado na cor e na transparência da área, não um traço
        svg.appendChild(el("rect", { x: it.x + 6, y: y - 10, width: 22, height: 20, fill: cor,
                                     opacity: s.opacidadeArea || 0.5 }));
      } else {
        var w = Math.min(s.largura || L.linha, 8);
        svg.appendChild(el("line", {
          x1: it.x + 4, x2: it.x + legenda.sw - 2, y1: y, y2: y, stroke: cor, "stroke-width": w,
          "stroke-linecap": s.traco ? "butt" : "round",
          "stroke-dasharray": s.traco === "pontilhado" ? (w * 1.2) + " " + (w * 1.6) : null
        }));
      }
      svg.appendChild(texto(s.nome, {
        x: it.x + legenda.sw + legenda.gap, y: y, "font-size": legenda.fs, fill: pal.texto, "dominant-baseline": "central"
      }));
    });

    // título, subtítulo, fonte e logo
    svg.appendChild(texto(g.titulo, {
      x: L.titulo.x, y: L.titulo.y, "font-weight": "bold", fill: pal.texto,
      "font-size": corpoQueCabe(g.titulo, L.titulo.fs, L.titulo.max, "bold")
    }));
    subLinhas.forEach(function (linha, k) {
      if (!linha) return;
      svg.appendChild(texto(linha, {
        x: L.sub.x, y: L.sub.y + k * L.sub.fs * 1.2, "font-style": "italic", fill: pal.texto,
        "font-size": corpoQueCabe(linha, L.sub.fs, L.sub.max, "italic")
      }));
    });
    svg.appendChild(texto("Fonte: " + g.fonte + ".", {
      x: L.fonte.x, y: L.fonte.y, "font-size": L.fonte.fs, fill: pal.texto, "text-anchor": "end"
    }));
    if (logoSvg) {
      var lh = L.logo.w * logoSvg.razao;
      var gl = el("svg", { x: L.logo.x, y: L.logo.y, width: L.logo.w, height: lh, viewBox: logoSvg.viewBox });
      var gg = el("g", { fill: pal.logo });
      logoSvg.nos.forEach(function (n) { gg.appendChild(n.cloneNode(true)); });
      gl.appendChild(gg);
      svg.appendChild(gl);
    }

    rotulosEventos.forEach(function (t) { svg.appendChild(t); });

    return { svg: svg, L: L, pal: pal, X: X, Y: Y, yDe: yDe, d0: d0, d1: d1, vis: vis, esc: esc, retratos: retratos };
  }

  // ---------- passar o mouse ----------
  // Mouse fino: a faixa é escolhida arrastando no gráfico. Dedo não arrasta
  // (ali o arrasto é a rolagem da página), e o celular fica com os botões.
  function mouseFino() {
    try { return window.matchMedia("(pointer: fine)").matches; } catch (e) { return true; }
  }

  // Um só ouvinte para o Esc: `ligarHover` roda a cada pintura do cartão.
  var cancelarArrasto = null;
  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape" && cancelarArrasto) cancelarArrasto();
  });

  function aplicarJanela(cartao, ini, fim) {
    cartao.inicioIdx = ini;
    cartao.fimIdx = fim;
    cartao.periodo = ini === null && fim === null ? "tudo" : "faixa";
    if (ini === null && fim === null) cartao.ministroAtivo = null;
    if (cartao.atualizarPeriodos) cartao.atualizarPeriodos();
    desenhar(cartao, true);
    if (visor && visor.cartao === cartao && !visor.box.hidden) pintarVisor();
    repintarApresentacao(cartao, false);
  }

  function ligarHover(cartao, desenho) {
    if (desenho.ranking) return;            // o valor já está escrito na barra
    var svg = desenho.svg, L = desenho.L, pal = desenho.pal, g = graficoDe(cartao), F = unidade(g);
    var camada = el("g", { "pointer-events": "none" });
    var alvo = el("rect", { x: L.x0, y: L.y0, width: L.x1 - L.x0, height: L.y1 - L.y0, fill: "transparent" });
    svg.appendChild(alvo);
    svg.appendChild(camada);
    var porSerie = desenho.vis.map(function (pts) {
      return pts.reduce(function (o, p) { o[p.i] = p.v2 === undefined ? p.v : [p.v, p.v2]; return o; }, {});
    });

    // posições do eixo em que alguma série à vista tem valor, em ordem
    var comValor = Object.keys(porSerie.reduce(function (o, m) {
      Object.keys(m).forEach(function (j) { o[j] = 1; });
      return o;
    }, {})).map(Number).sort(function (a, b) { return a - b; });
    function maisPerto(alvoX) {
      if (!comValor.length) return null;
      var a = 0, b = comValor.length - 1;
      while (b - a > 1) {
        var m = (a + b) >> 1;
        if (comValor[m] <= alvoX) a = m; else b = m;
      }
      return alvoX - comValor[a] <= comValor[b] - alvoX ? comValor[a] : comValor[b];
    }

    function limpar() { while (camada.firstChild) camada.removeChild(camada.firstChild); }
    // a faixa mostra os dois extremos
    function valorTip(v, s) {
      var Fs = unidadeDe(g, s);
      return Array.isArray(v) ? Fs.valor(v[0]) + " a " + Fs.valor(v[1]) : Fs.valor(v);
    }
    function mover(ev) {
      var pt = svg.createSVGPoint();
      pt.x = ev.clientX; pt.y = ev.clientY;
      var p = pt.matrixTransform(svg.getScreenCTM().inverse());
      // o mouse vale pelo ponto mais próximo na horizontal: num gráfico anual o
      // eixo anda mês a mês, e exigir o mês exato deixava 11 de cada 12
      // posições sem caixa (o mesmo no fim de semana e no feriado do diário)
      var alvoX = desenho.d0 + (p.x - L.x0) / (L.x1 - L.x0) * (desenho.d1 - desenho.d0) - 0.5;
      var i = maisPerto(alvoX);
      if (i === null) { limpar(); return; }
      // ficar fora da legenda não é ficar fora da caixa: o que sai daqui é a
      // série repetida (mesmo nome), como as duas metades de uma banda
      var linhas = [];
      g.series.forEach(function (s, k) {
        if (porSerie[k][i] === undefined) return;
        if (linhas.some(function (l) { return l.s.nome === s.nome; })) return;
        linhas.push({ s: s, v: porSerie[k][i] });
      });
      limpar();
      if (!linhas.length) return;
      var x = desenho.X(i + 0.5), fs = L.tip, pad = fs * 0.6;
      camada.appendChild(el("line", {
        x1: x, x2: x, y1: L.y0, y2: L.y1, stroke: pal.suave, "stroke-width": 1.5, "stroke-dasharray": "6 6"
      }));
      var titulo = rotuloX(g, i, true);
      // a faixa de fundo sob o mouse, se ela tiver o que dizer ("dica")
      var somb = (g.sombras || []).concat((g.ministros || []).map(function (m) {
        var pr = (g.presidentes || []).filter(function (p) {
          return idxDe(g, p.de) <= i && i <= idxDe(g, p.ate);
        })[0];
        return { de: m.de, ate: m.ate, dica: pr ? m.nome + " (" + pr.nome + ")" : m.nome };
      })).filter(function (sb) {
        return sb.dica && idxDe(g, sb.de) <= i && i <= idxDe(g, sb.ate);
      })[0];
      var extra = somb ? 1 : 0;
      var w = Math.max(largura(titulo, fs, "bold"), somb ? largura(somb.dica, fs) : 0,
                       Math.max.apply(null, linhas.map(function (l) {
        return largura(l.s.nome + "  " + valorTip(l.v, l.s), fs) + fs * 1.1;
      }))) + pad * 2;
      var h = (linhas.length + 1 + extra) * fs * 1.3 + pad;
      var bx = x + 22; if (bx + w > L.x1) bx = x - 22 - w;
      // caixa larga que não cabe de nenhum lado fica presa dentro do gráfico
      if (bx < L.x0) bx = Math.max(L.x0, L.x1 - w);
      var by = Math.max(L.y0 + 8, Math.min(p.y - h / 2, L.y1 - h - 8));
      camada.appendChild(el("rect", { x: bx, y: by, width: w, height: h, rx: 8, fill: pal.tipBg, stroke: pal.tipBorda, "stroke-width": 1.5 }));
      camada.appendChild(texto(titulo, { x: bx + pad, y: by + pad + fs * 0.8, "font-size": fs, "font-weight": "bold", fill: pal.texto }));
      if (somb) {
        camada.appendChild(texto(somb.dica, { x: bx + pad, y: by + pad + fs * 0.8 + fs * 1.3, "font-size": fs,
                                              fill: somb.cor ? corNoTema(somb.cor, pal) : pal.suave }));
      }
      linhas.forEach(function (l, k) {
        var ty = by + pad + fs * 0.8 + (k + 1 + extra) * fs * 1.3;
        var corPt = corNoTema(l.s.corNegativa && l.v < 0 ? l.s.corNegativa : l.s.cor, pal);
        camada.appendChild(el("rect", { x: bx + pad, y: ty - fs * 0.62, width: fs * 0.7, height: fs * 0.7, rx: 2, fill: corPt }));
        camada.appendChild(texto(l.s.nome, { x: bx + pad + fs * 1.1, y: ty, "font-size": fs, fill: pal.suave }));
        camada.appendChild(texto(valorTip(l.v, l.s), { x: bx + w - pad, y: ty, "font-size": fs, "font-weight": "bold", fill: pal.texto, "text-anchor": "end" }));
        if (desenho.vis[g.series.indexOf(l.s)] && l.s.tipo !== "barra") {
          camada.appendChild(el("circle", { cx: x, cy: (desenho.yDe ? desenho.yDe(l.s) : desenho.Y)(l.v), r: 6, fill: corPt, stroke: pal.bg, "stroke-width": 2 }));
        }
      });
    }
    // ---- escolher o período arrastando, como no FRED ----
    // A faixa fica numa camada própria, abaixo da do mouse: `limpar()` apaga a
    // caixa de valores a cada movimento, e levaria o retângulo junto.
    var faixa = el("rect", {
      y: L.y0, height: L.y1 - L.y0, width: 0, fill: pal.suave, opacity: 0.2,
      "pointer-events": "none", visibility: "hidden"
    });
    svg.insertBefore(faixa, camada);
    var arrasto = null;

    function xNoSvg(ev) {
      var pt = svg.createSVGPoint();
      pt.x = ev.clientX; pt.y = ev.clientY;
      return pt.matrixTransform(svg.getScreenCTM().inverse()).x;
    }
    function idxNoX(x) {
      var t = Math.min(Math.max(x, L.x0), L.x1);
      return Math.floor(desenho.d0 + (t - L.x0) / (L.x1 - L.x0) * (desenho.d1 - desenho.d0));
    }
    function pintarFaixa() {
      var a = Math.min(arrasto.a, arrasto.b), b = Math.max(arrasto.a, arrasto.b);
      faixa.setAttribute("x", Math.max(L.x0, a));
      faixa.setAttribute("width", Math.max(0, Math.min(L.x1, b) - Math.max(L.x0, a)));
      faixa.setAttribute("visibility", "visible");
    }
    function encerrar() {
      arrasto = null;
      cancelarArrasto = null;
      faixa.setAttribute("visibility", "hidden");
    }

    if (!g.categorias && mouseFino()) {
      alvo.addEventListener("pointerdown", function (ev) {
        if (ev.button !== 0 || ev.pointerType === "touch") return;
        arrasto = { a: xNoSvg(ev), b: xNoSvg(ev) };
        cancelarArrasto = encerrar;
        try { alvo.setPointerCapture(ev.pointerId); } catch (e) {}
        ev.preventDefault();
      });
      alvo.addEventListener("pointermove", function (ev) {
        if (!arrasto) return;
        arrasto.b = xNoSvg(ev);
        pintarFaixa();
      });
      alvo.addEventListener("pointerup", function () {
        if (!arrasto) return;
        var a = Math.min(arrasto.a, arrasto.b), b = Math.max(arrasto.a, arrasto.b);
        var i0 = idxNoX(a), i1 = idxNoX(b);
        encerrar();
        // arrasto curto é clique, não seleção
        if (b - a < 8 || i1 - i0 < 1) return;
        aplicarJanela(cartao, i0, i1);
      });
      alvo.addEventListener("pointercancel", encerrar);
      alvo.addEventListener("dblclick", function () {
        if (graficoDe(cartao).limiteEixo !== undefined) cartao.eixoLivre = !cartao.eixoLivre;
        aplicarJanela(cartao, null, null);
      });
    }

    alvo.addEventListener("pointermove", function (ev) { if (!arrasto) mover(ev); else limpar(); });
    alvo.addEventListener("pointerdown", function (ev) { if (!arrasto) mover(ev); });
    alvo.addEventListener("pointerleave", function () { if (!arrasto) limpar(); });

    (desenho.retratos || []).forEach(function (r) {
      if (!r.m.id) return;
      r.grp.style.cursor = "pointer";
      r.grp.appendChild(el("title", {
        texto: cartao.ministroAtivo === r.m.id ? "Clique para ver todos os ministros" : "Clique para ver só " + r.m.nome
      }));
      r.grp.addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (cartao.ministroAtivo === r.m.id) {
          aplicarJanela(cartao, null, null);
        } else {
          cartao.ministroAtivo = r.m.id;
          var gBase = graficoBruto(cartao);
          aplicarJanela(cartao, idxDe(gBase, r.m.base || r.m.de), idxDe(gBase, r.m.ate));
        }
      });
    });
  }

  // ---------- retrátil (categorias, seções e cartões) ----------
  // Tudo começa fechado, toda vez que o site abre: a página inicial é o índice
  // dos gráficos, e o usuário abre o que quiser ver.
  function seta() {
    return el("svg", { "class": "seta", viewBox: "0 0 16 16", width: "13", height: "13", "aria-hidden": "true" }, [
      el("path", {
        d: "M5 3l5 5-5 5", fill: "none", stroke: "currentColor",
        "stroke-width": "1.8", "stroke-linecap": "round", "stroke-linejoin": "round"
      })
    ]);
  }
  function icone(d, tam) {
    return el("svg", { viewBox: "0 0 24 24", width: tam || 16, height: tam || 16, fill: "none",
      stroke: "currentColor", "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round",
      "aria-hidden": "true" }, [el("path", { d: d })]);
  }
  var ICO_ENTRAR = "M3 9V3h6M21 9V3h-6M3 15v6h6M21 15v6h-6";
  var ICO_COMENTARIO = "M4 5h16v11H9l-5 4z";
  var ICO_ZOOM = "M11 4a7 7 0 1 0 0 14a7 7 0 0 0 0-14zM20 20l-4.2-4.2M11 8v6M8 11h6";

  // ---------- tela cheia (API do navegador, com o prefixo do Safari) ----------
  // requestFullscreen devolve Promise nos navegadores atuais e undefined nos
  // antigos — daí o teste antes do .catch. Uma recusa (gesto fora do clique,
  // política de permissão) não deve virar erro no console.
  function elFullscreen() { return document.fullscreenElement || document.webkitFullscreenElement || null; }
  function fullscreenSuportado(n) { return !!(n.requestFullscreen || n.webkitRequestFullscreen); }
  function entrarFullscreen(n) {
    var p = n.requestFullscreen ? n.requestFullscreen()
          : n.webkitRequestFullscreen ? n.webkitRequestFullscreen() : null;
    if (p && p.catch) p.catch(function () {});
  }
  function sairFullscreen() {
    if (!elFullscreen()) return;
    var p = document.exitFullscreen ? document.exitFullscreen()
          : document.webkitExitFullscreen ? document.webkitExitFullscreen() : null;
    if (p && p.catch) p.catch(function () {});
  }
  function telaCheiaDaPagina() {
    var btn = document.getElementById("tela-cheia-pagina");
    if (!btn) return;
    if (!fullscreenSuportado(document.documentElement)) { btn.hidden = true; return; }
    function sincronizar() {
      var ativo = !!elFullscreen() && !(visor && !visor.box.hidden);
      btn.setAttribute("aria-pressed", ativo ? "true" : "false");
      var rot = ativo ? "Sair da tela cheia" : "Ver a página em tela cheia";
      btn.setAttribute("aria-label", rot);
      btn.title = rot;
    }
    btn.addEventListener("click", function () {
      if (elFullscreen()) sairFullscreen(); else entrarFullscreen(document.documentElement);
    });
    ["fullscreenchange", "webkitfullscreenchange"].forEach(function (t) {
      document.addEventListener(t, sincronizar);
    });
    sincronizar();
  }

  // ---------- anotação à mão sobre o gráfico ----------
  // Os traços ficam guardados como listas de pontos nas coordenadas do layout
  // (1920×1080 e afins) e são repintados do zero a cada mudança: por isso o
  // canvas acompanha o SVG em qualquer tamanho de tela, e o mesmo traço pode
  // ser redesenhado em escala 2× no PNG baixado.
  function anotacao(tela) {
    var ctx = tela.getContext("2d"), tracos = [], atual = null;
    function cor() { return tema() === "light" ? "#D92B1F" : "#FF4B3E"; }
    function espessura() { return Math.max(3, tela.width / 320); }
    function tracar(c) {
      c.strokeStyle = cor(); c.lineWidth = espessura(); c.lineCap = "round"; c.lineJoin = "round";
      tracos.forEach(function (t) {
        if (t.length < 2) return;
        c.beginPath(); c.moveTo(t[0].x, t[0].y);
        for (var i = 1; i < t.length; i++) c.lineTo(t[i].x, t[i].y);
        c.stroke();
      });
    }
    function repintar() { ctx.clearRect(0, 0, tela.width, tela.height); tracar(ctx); }
    function ponto(ev) {
      var r = tela.getBoundingClientRect();
      return { x: (ev.clientX - r.left) * (tela.width / r.width), y: (ev.clientY - r.top) * (tela.height / r.height) };
    }
    tela.addEventListener("pointerdown", function (ev) {
      ev.preventDefault();
      try { tela.setPointerCapture(ev.pointerId); } catch (e) {}
      atual = [ponto(ev)]; tracos.push(atual);
    });
    tela.addEventListener("pointermove", function (ev) {
      if (!atual) return;
      atual.push(ponto(ev)); repintar();
    });
    ["pointerup", "pointercancel", "pointerleave"].forEach(function (t) {
      tela.addEventListener(t, function () { atual = null; });
    });
    return {
      tamanho: function (w, h) { tela.width = w; tela.height = h; repintar(); },
      limpar: function () { tracos = []; atual = null; repintar(); },
      desfazer: function () { tracos.pop(); repintar(); },
      desenhando: function () { return !!atual; },
      tem: function () { return tracos.length > 0; },
      // para o PNG baixado: mesmo traço, na escala do arquivo
      pintar: function (c, k) { c.save(); c.scale(k, k); tracar(c); c.restore(); }
    };
  }

  // ---------- visor: um gráfico só, grande, em tela cheia e anotável ----------
  var visor = null;

  function montarVisor() {
    var box = html("div", { "class": "visor", role: "dialog", "aria-modal": "true",
      "aria-label": "Gráfico ampliado", hidden: "" });

    var btnFechar = html("button", { type: "button", "class": "visor-fechar", "aria-label": "Fechar", texto: "✕" });
    btnFechar.addEventListener("click", fecharVisor);

    var palco = html("div", { "class": "visor-palco" });
    var tela = html("canvas", { "class": "visor-tela", "aria-hidden": "true" });
    palco.appendChild(tela);
    var anot = anotacao(tela);

    var barra = html("div", { "class": "visor-barra" });
    var inline = html("div", { "class": "visor-barra-inline" });
    var dica = html("span", { "class": "visor-dica" });

    var btnFs = html("button", { type: "button", "class": "visor-btn", texto: "Tela cheia", "aria-pressed": "false" });
    btnFs.hidden = !fullscreenSuportado(box);
    // a tela cheia é a do visor: se a página inteira estiver em tela cheia,
    // o botão leva o gráfico para a tela cheia, em vez de tirar a página dela
    btnFs.addEventListener("click", function () {
      if (elFullscreen() === box) sairFullscreen(); else entrarFullscreen(box);
    });
    // no Zoom, a saída tem nome: volta à página
    var btnSairZoom = html("button", { type: "button", "class": "visor-btn", texto: "Sair do Zoom" });
    btnSairZoom.addEventListener("click", function () { fecharVisor(); });

    var desenhando = false;
    function alternarDesenho(ligar) {
      desenhando = ligar === undefined ? !desenhando : ligar;
      box.classList.toggle("desenhando", desenhando);
      btnDesenho.setAttribute("aria-pressed", String(desenhando));
      btnDesenho.textContent = desenhando ? "Parar de desenhar" : "Desenhar";
      itemDesenho.textContent = btnDesenho.textContent;
      dica.textContent = desenhando ? "Arraste sobre o gráfico para anotar" : "";
    }
    var btnDesenho = html("button", { type: "button", "class": "visor-btn", "aria-pressed": "false", texto: "Desenhar" });
    btnDesenho.addEventListener("click", function () { alternarDesenho(); });
    var btnDesfazer = html("button", { type: "button", "class": "visor-btn", texto: "Desfazer" });
    btnDesfazer.addEventListener("click", function () { anot.desfazer(); });
    var btnLimpar = html("button", { type: "button", "class": "visor-btn", texto: "Limpar anotações" });
    btnLimpar.addEventListener("click", function () { anot.limpar(); });

    // Recortes do gráfico: ficam fora de "inline", que em tela cheia vira o
    // hambúrguer, para dar para trocar sem sair dela
    var recortes = html("div", { "class": "visor-recortes", role: "group", "aria-label": "Recorte do gráfico" });
    barra.appendChild(recortes);
    inline.appendChild(btnSairZoom);
    inline.appendChild(btnFs);
    inline.appendChild(btnDesenho);
    inline.appendChild(btnDesfazer);
    inline.appendChild(btnLimpar);
    inline.appendChild(dica);

    // Em tela cheia os controles passam a flutuar sobre o próprio gráfico —
    // então viram um hambúrguer só, que abre com um clique, em vez de quatro
    // botões brotando a cada movimento do mouse (é assim no chart book).
    var btnMenu = html("button", { type: "button", "class": "visor-menu-btn",
      "aria-haspopup": "true", "aria-expanded": "false", "aria-label": "Menu" });
    btnMenu.appendChild(el("svg", { viewBox: "0 0 16 16", width: "16", height: "16", "aria-hidden": "true" },
      [4, 8, 12].map(function (y) {
        return el("line", { x1: 2, y1: y, x2: 14, y2: y, stroke: "currentColor", "stroke-width": "1.6", "stroke-linecap": "round" });
      })));
    var menu = html("div", { "class": "visor-menu", role: "menu", hidden: "" });
    var menuAberto = false;
    function abrirMenu() {
      menuAberto = true; menu.hidden = false;
      btnMenu.setAttribute("aria-expanded", "true");
      mostrarChrome(false);   // enquanto o menu está aberto, nada some
    }
    function fecharMenu() {
      menuAberto = false; menu.hidden = true;
      btnMenu.setAttribute("aria-expanded", "false");
    }
    btnMenu.addEventListener("click", function (ev) { ev.stopPropagation(); if (menuAberto) fecharMenu(); else abrirMenu(); });
    document.addEventListener("click", function (ev) {
      if (!menuAberto || ev.target === btnMenu || menu.contains(ev.target)) return;
      fecharMenu();
    });

    function itemMenu(rot, acao) {
      var b = html("button", { type: "button", role: "menuitem", texto: rot });
      b.addEventListener("click", function () { fecharMenu(); acao(); });
      menu.appendChild(b);
      return b;
    }
    itemMenu("Sair da tela cheia", function () { sairFullscreen(); });
    var itemDesenho = itemMenu("Desenhar", function () { alternarDesenho(); });
    itemMenu("Desfazer", function () { anot.desfazer(); });
    itemMenu("Limpar anotações", function () { anot.limpar(); });
    itemMenu("Baixar PNG", function () { baixarDoVisor(); });

    var caixaMenu = html("div", { "class": "visor-menu-caixa" });
    caixaMenu.appendChild(btnMenu);
    caixaMenu.appendChild(menu);
    barra.appendChild(inline);
    barra.appendChild(caixaMenu);

    var btnBaixar = html("button", { type: "button", "class": "visor-baixar", texto: "Baixar PNG" });
    btnBaixar.addEventListener("click", function () { baixarDoVisor(); });

    function baixarDoVisor() {
      if (!visor.cartao) return;
      exportar(visor.cartao, visor.tamanho, "png", anot.tem() ? anot.pintar : null);
    }

    // Controles que somem sozinhos depois de um tempo parado e voltam a
    // qualquer movimento, toque ou foco de teclado — como num player de vídeo.
    // Só vale em tela cheia: fora dela eles ficam na margem escura, longe do
    // gráfico, e não atrapalham ninguém.
    var OCULTAR_APOS = 2600, timerChrome = null;
    function focoDeTeclado() {
      var a = document.activeElement;
      if (!a || a === box || !box.contains(a)) return false;
      try { return a.matches(":focus-visible"); } catch (e) { return false; }
    }
    function mostrarChrome(agendar) {
      box.classList.remove("chrome-oculto");
      if (timerChrome) { clearTimeout(timerChrome); timerChrome = null; }
      if (!agendar || !elFullscreen()) return;
      timerChrome = setTimeout(function () {
        timerChrome = null;
        if (focoDeTeclado() || menuAberto) return;   // não some com o foco ou o menu dentro
        box.classList.add("chrome-oculto");
      }, OCULTAR_APOS);
    }
    box.addEventListener("pointermove", function () { if (!anot.desenhando()) mostrarChrome(true); });
    box.addEventListener("pointerdown", function () { mostrarChrome(true); });
    box.addEventListener("focusin", function () { mostrarChrome(true); });
    box.addEventListener("focusout", function () { mostrarChrome(true); });

    // Em tela cheia os controles passam a flutuar sobre o gráfico. Colados no
    // topo eles cobririam o título — então descem para ~11,5% da altura do
    // palco (entre o subtítulo e a legenda), medida do retângulo real dele:
    // numa tela que não seja 16:9 o gráfico entra centralizado, com faixa
    // preta em volta, e a mesma porcentagem da janela cairia em outro lugar.
    function posicionarChrome() {
      if (!elFullscreen()) {
        barra.style.top = barra.style.left = "";
        btnFechar.style.top = btnFechar.style.right = "";
        return;
      }
      var r = palco.getBoundingClientRect();
      if (!r.height) return;
      var topo = (r.top + r.height * 0.115) + "px";
      barra.style.top = topo;
      barra.style.left = (r.left + 22) + "px";
      btnFechar.style.top = topo;
      btnFechar.style.right = (window.innerWidth - r.right + 22) + "px";
    }
    window.addEventListener("resize", posicionarChrome);

    // "Tela cheia" e "Zoom" são dois modos do visor. Sair da tela cheia (pelo
    // Esc ou pelo botão) volta à página, não ao Zoom: quem quis tela cheia não
    // pediu o zoom. Exceção: quem abriu o Zoom e de lá foi à tela cheia, ao
    // sair dela volta ao Zoom (visor.doZoom), que é de onde veio.
    var emTelaCheia = false;
    function sincronizarFs() {
      var ativo = elFullscreen() === box;
      if (!ativo && emTelaCheia && !box.hidden && !visor.doZoom) { emTelaCheia = false; fecharVisor(); return; }
      emTelaCheia = ativo;
      btnFs.textContent = ativo ? "Sair da tela cheia" : "Tela cheia";
      btnSairZoom.hidden = ativo;
      btnFs.setAttribute("aria-pressed", String(ativo));
      if (!ativo) fecharMenu();   // o hambúrguer nem aparece fora da tela cheia
      mostrarChrome(ativo);
      posicionarChrome();
      // o retângulo do palco só vale depois que o navegador repinta em tela cheia
      requestAnimationFrame(posicionarChrome);
    }
    ["fullscreenchange", "webkitfullscreenchange"].forEach(function (t) {
      document.addEventListener(t, sincronizarFs);
    });

    box.addEventListener("click", function (ev) { if (ev.target === box) fecharVisor(); });
    document.addEventListener("keydown", function (ev) {
      if (ev.key !== "Escape" || box.hidden) return;
      // Esc fecha o visor nos dois modos e volta à página (de tela cheia, o
      // navegador costuma sair sozinho e quem fecha é o sincronizarFs)
      fecharVisor();
    });

    // setas para o gráfico anterior e o seguinte, na ordem da página
    function seta(dir) {
      var b = html("button", { type: "button", "class": "visor-seta visor-seta-" + (dir < 0 ? "ant" : "prox"),
        "aria-label": dir < 0 ? "Gráfico anterior" : "Próximo gráfico" });
      b.appendChild(el("svg", { viewBox: "0 0 24 24", width: "22", height: "22", "aria-hidden": "true" }, [
        el("path", { d: dir < 0 ? "M15 5l-7 7 7 7" : "M9 5l7 7-7 7", fill: "none", stroke: "currentColor",
          "stroke-width": "2.4", "stroke-linecap": "round", "stroke-linejoin": "round" })
      ]));
      b.addEventListener("click", function (ev) { ev.stopPropagation(); irNoVisor(dir); });
      box.appendChild(b);
      return b;
    }
    var setaAnt = seta(-1), setaProx = seta(1);
    // ← e → do teclado fazem o mesmo (menos desenhando ou com modificador)
    document.addEventListener("keydown", function (ev) {
      if (box.hidden || desenhando || ev.altKey || ev.ctrlKey || ev.metaKey) return;
      if (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight") return;
      ev.preventDefault();
      irNoVisor(ev.key === "ArrowLeft" ? -1 : 1);
    });

    box.appendChild(btnFechar);
    box.appendChild(barra);
    box.appendChild(palco);
    box.appendChild(btnBaixar);
    document.body.appendChild(box);

    visor = { box: box, palco: palco, tela: tela, anot: anot, fechar: btnFechar, recortes: recortes,
              setaAnt: setaAnt, setaProx: setaProx,
              mostrarChrome: mostrarChrome, fecharMenu: fecharMenu, desenho: alternarDesenho,
              cartao: null, tamanho: TAMANHOS[0], layout: "wide" };
    alternarDesenho(false);
  }

  function pintarVisor() {
    if (!visor || !visor.cartao) return;
    var L = LAYOUTS[visor.layout];
    var d = construir(visor.cartao, L, tema());
    ligarHover(visor.cartao, d);
    var antigo = visor.palco.querySelector("svg");
    if (antigo) visor.palco.removeChild(antigo);
    visor.palco.insertBefore(d.svg, visor.tela);
    visor.palco.style.setProperty("--ar", L.W / L.H);
  }

  // Os recortes do cartão, também no visor (em tela cheia não há outro jeito
  // de trocar). trocarVariante e trocarRegiao repintam o cartão e o visor.
  function montarRecortesDoVisor() {
    var box = visor.recortes, c = visor.cartao, vs = c.grafico.variantes;
    var regs = c.grafico.regioes ? regioesDisponiveis(c) : null;
    box.innerHTML = "";
    box.hidden = !vs && !(regs && regs.length > 1);
    if (box.hidden) return;
    if (vs) {
      var texto = vs.reduce(function (n, v) { return n + v.rot.length; }, 0);
      if (vs.length > 3 || texto > 70 || regs) {
        var sel = html("select", { "class": "visor-btn visor-select", "aria-label": "Recorte do gráfico" });
        vs.forEach(function (v, k) {
          var o = html("option", { value: String(k), texto: v.rot });
          if (k === (c.variante || 0)) o.selected = true;
          sel.appendChild(o);
        });
        sel.addEventListener("click", function (ev) { ev.stopPropagation(); });
        sel.addEventListener("change", function () { c.trocarVariante(+sel.value); });
        box.appendChild(sel);
      } else {
        vs.forEach(function (v, k) {
          var b = html("button", { type: "button", "class": "visor-btn", texto: v.rot, "aria-pressed": String(k === (c.variante || 0)) });
          b.addEventListener("click", function (ev) {
            ev.stopPropagation();
            c.trocarVariante(k);
            Array.prototype.forEach.call(box.children, function (x, j) { x.setAttribute("aria-pressed", String(j === k)); });
          });
          box.appendChild(b);
        });
      }
    }
    if (regs && regs.length > 1) {
      var selR = html("select", { "class": "visor-btn visor-select", "aria-label": "Região do gráfico" });
      regs.forEach(function (rg) {
        var o = html("option", { value: rg.id, texto: rg.id === "todas" ? "Região: Todas" : rg.rot });
        if (rg.id === (c.regiao || "todas")) o.selected = true;
        selR.appendChild(o);
      });
      selR.addEventListener("click", function (ev) { ev.stopPropagation(); });
      selR.addEventListener("change", function () { c.trocarRegiao(selR.value); });
      box.appendChild(selR);
    }
  }

  // Os cartões que abrem no visor, na ordem da página (tabela não abre: não
  // há desenho para ampliar)
  function navegaveis() {
    return cartoes.filter(function (c) {
      return c.grafico.tipo !== "tabela" && c.grafico.tipo !== "comunicados" && c.grafico.tipo !== "figura";
    });
  }
  // Passa o visor para o gráfico vizinho (dir = −1 ou 1). Não dá a volta: no
  // primeiro e no último a seta daquele lado some.
  function irNoVisor(dir) {
    if (!visor || !visor.cartao) return;
    var lista = navegaveis(), j = lista.indexOf(visor.cartao) + dir;
    if (j < 0 || j >= lista.length) return;
    visor.cartao = lista[j];
    montarRecortesDoVisor();
    visor.anot.limpar();
    visor.desenho(false);
    pintarVisor();
    atualizarSetas();
    visor.mostrarChrome(true);
  }
  function atualizarSetas() {
    var lista = navegaveis(), i = lista.indexOf(visor.cartao);
    [[visor.setaAnt, lista[i - 1], "Anterior: "], [visor.setaProx, lista[i + 1], "Próximo: "]].forEach(function (x) {
      x[0].hidden = !x[1];
      if (x[1]) x[0].title = x[2] + x[1].grafico.titulo;
    });
  }

  function abrirVisor(cartao, comTelaCheia) {
    if (!visor) montarVisor();
    visor.cartao = cartao;
    visor.abertoEm = cartao;
    visor.doZoom = !comTelaCheia;
    montarRecortesDoVisor();
    atualizarSetas();
    visor.layout = window.innerWidth < 700 ? "narrow" : "wide";
    visor.tamanho = visor.layout === "wide" ? TAMANHOS[0] : TAMANHOS[1];
    pintarVisor();
    visor.anot.tamanho(LAYOUTS[visor.layout].W, LAYOUTS[visor.layout].H);
    visor.anot.limpar();
    visor.desenho(false);
    visor.box.hidden = false;
    document.body.classList.add("visor-aberto");
    visor.mostrarChrome(false);
    visor.fechar.focus();
    // o clique é o gesto que a API exige — pedir a tela cheia aqui funciona;
    // se o navegador recusar, o visor continua aberto com o botão à mão.
    if (comTelaCheia && fullscreenSuportado(visor.box)) entrarFullscreen(visor.box);
  }

  function fecharVisor() {
    if (!visor || visor.box.hidden) return;
    // sem isto, fechar pelo ✕ estando em tela cheia deixaria o navegador em
    // tela cheia exibindo um elemento já escondido (tela preta). Só a tela
    // cheia do visor: a da página inteira, se estiver ligada, continua.
    if (elFullscreen() === visor.box) sairFullscreen();
    visor.mostrarChrome(false);
    visor.fecharMenu();
    visor.box.hidden = true;
    visor.anot.limpar();
    var antigo = visor.palco.querySelector("svg");
    if (antigo) visor.palco.removeChild(antigo);
    document.body.classList.remove("visor-aberto");
    var volta = visor.cartao;
    visor.cartao = null;
    // andou pelas setas: a página vai até o último gráfico visto (abrindo o
    // que estiver fechado no caminho), em vez de voltar ao de partida
    if (volta && volta !== visor.abertoEm) {
      // depois de a tela cheia terminar de sair, senão a rolagem se perde
      setTimeout(function () {
        irPara(volta.grafico.id);
        if (volta.botaoTelaCheia) volta.botaoTelaCheia.focus({ preventScroll: true });
      }, 150);
    } else if (volta && volta.botaoTelaCheia) volta.botaoTelaCheia.focus({ preventScroll: true });
  }

  // ---------- apresentação ----------
  // A análise inteira em slides, na ordem da página (a gravada): a capa, a
  // divisória de cada parte e um gráfico por slide. O gráfico entra se
  // desenhando: título, eixos e legenda aparecem, a área dos dados abre da
  // esquerda para a direita (é o próprio recorte do gráfico que cresce, então
  // vale para linha, barra, área e faixa) e os rótulos do último ponto chegam
  // por último. → espaço e PageDown passam; ← e PageUp voltam; ↑ e ↓ trocam o
  // recorte; T abre o texto da seção; F, tela cheia; Esc sai.
  var apres = null;
  var SEM_MOVIMENTO = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  var AP_ABRE = 1500, AP_ESPERA = 350;     // a área dos dados: quanto leva para abrir e quando começa

  function slidesDaPagina() {
    var art = document.querySelector("#graficos .artigo");
    if (!art) return [];
    var dados = docs[atual] || {}, porRaiz = [], lista = [], secao = "", parte = "";
    cartoes.forEach(function (c) { porRaiz.push([c.raiz, c]); });
    function cartaoDe(raiz) {
      for (var k = 0; k < porRaiz.length; k++) if (porRaiz[k][0] === raiz) return porRaiz[k][1];
      return null;
    }
    lista.push({ tipo: "capa", img: dados.capa || null, titulo: dados.assunto || "", assinatura: dados.assinatura || "",
                 ftm: dados.capaFtm || null });
    [].forEach.call(art.children, function (no) {
      if (no.classList.contains("artigo-parte")) {
        parte = no.textContent.trim();
        secao = "";
        lista.push({ tipo: "parte", titulo: parte });
        return;
      }
      if (!no.classList.contains("artigo-secao")) return;
      var h = no.querySelector(".artigo-secao-titulo");
      if (h) secao = h.textContent.trim();
      var textos = [].filter.call(no.children, function (x) { return x.classList.contains("artigo-texto"); });
      var onde = [parte, secao].filter(Boolean).join(" · ");
      [].forEach.call(no.querySelectorAll(".card, figure.figura"), function (raiz) {
        // imagem do texto ("figura:" no .md, como os slides do RPM): uma lâmina
        // só dela, na ordem da página; vídeo não entra
        if (raiz.tagName === "FIGURE") {
          var im = raiz.querySelector(".figura-imagem > img");
          if (!im) return;
          var fonte = raiz.querySelector(".figura-fonte");
          lista.push({ tipo: "imagem", fig: raiz, src: im.getAttribute("src"), alt: im.getAttribute("alt") || "",
                       fonte: fonte ? fonte.textContent.trim() : "", onde: onde, textos: textos });
          return;
        }
        var c = cartaoDe(raiz);
        if (!c) return;
        // "slideJunto": cartões seguidos com a mesma marca dividem um slide (em grade)
        var junto = c.grafico.slideJunto, ult = lista[lista.length - 1];
        if (junto && ult && ult.tipo === "grafico" && ult.junto === junto) { ult.cartoes.push(c); return; }
        lista.push({ tipo: "grafico", cartao: c, cartoes: [c], junto: junto || null,
                     onde: onde, textos: textos });
      });
    });
    return lista;
  }

  // O SVG do slide é um segundo desenho do mesmo gráfico que já está na
  // página, com os mesmos ids; o url(#…) acharia o recorte do cartão, e a
  // animação mexeria num recorte que ninguém está vendo.
  function idsProprios(svg) {
    var mapa = {};
    [].forEach.call(svg.querySelectorAll("[id]"), function (n) { mapa[n.id] = n.id + "-ap"; n.id += "-ap"; });
    [].forEach.call(svg.querySelectorAll("*"), function (n) {
      ["clip-path", "mask", "fill", "stroke", "filter"].forEach(function (a) {
        var v = n.getAttribute(a), m = v && v.match(/^url\(#([^)]+)\)$/);
        if (m && mapa[m[1]]) n.setAttribute(a, "url(#" + mapa[m[1]] + ")");
      });
    });
  }

  // Só as séries novas abrem (da esquerda para a direita), e o resto fica parado: a troca de recorte
  // que acrescenta uma empresa, ou o guidance por cima da receita.
  function animarNovas(svg, novas) {
    if (SEM_MOVIMENTO) return;
    var area = null;
    [].some.call(svg.children, function (x) {
      if (x.tagName === "g" && x.getAttribute("clip-path")) { area = x; return true; }
      return false;
    });
    var id0 = area && (area.getAttribute("clip-path").match(/#([^)]+)/) || [])[1];
    var rect = id0 && svg.querySelector('[id="' + id0 + '"] rect');
    if (!rect) return;
    var NS = "http://www.w3.org/2000/svg", defs = svg.querySelector("defs");
    if (!defs) defs = svg.insertBefore(document.createElementNS(NS, "defs"), svg.firstChild);
    var id = "novas-" + Math.random().toString(36).slice(2), cp = document.createElementNS(NS, "clipPath");
    cp.setAttribute("id", id);
    var r2 = rect.cloneNode(false), largura = +rect.getAttribute("width");
    r2.setAttribute("width", "0");
    cp.appendChild(r2);
    defs.appendChild(cp);
    var fora = [];
    [].forEach.call(svg.querySelectorAll("[data-serie]"), function (x) {
      if (novas.indexOf(x.getAttribute("data-serie")) < 0) return;
      if (area.contains(x)) {
        var gr = document.createElementNS(NS, "g");
        gr.setAttribute("clip-path", "url(#" + id + ")");
        x.parentNode.insertBefore(gr, x);
        gr.appendChild(x);
      } else {
        x.style.opacity = "0";
        x.style.transition = "opacity .4s ease";
        fora.push(x);
      }
    });
    var t0 = null;
    function passo(t) {
      if (!r2.isConnected) return;
      if (t0 === null) t0 = t;
      var k = Math.min(1, Math.max(0, (t - t0 - 150) / AP_ABRE));
      var e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      r2.setAttribute("width", (largura * e).toFixed(1));
      if (k < 1) requestAnimationFrame(passo);
      else fora.forEach(function (x) { x.style.opacity = "1"; });
    }
    requestAnimationFrame(passo);
  }

  function animarGrafico(svg, tipo) {
    if (SEM_MOVIMENTO) return;
    if (tipo === "ranking") return animarRanking(svg);
    if (tipo === "hemiciclo") return animarHemiciclo(svg);
    var area = null;
    [].some.call(svg.children, function (x) {
      if (x.tagName === "g" && x.getAttribute("clip-path")) { area = x; return true; }
      return false;
    });
    var id = area && (area.getAttribute("clip-path").match(/#([^)]+)/) || [])[1];
    var rect = id && svg.querySelector('[id="' + id + '"] rect');
    if (!rect) { svg.classList.add("ap-tudo"); return; }
    var rx = +rect.getAttribute("x"), ry = +rect.getAttribute("y"), rh = +rect.getAttribute("height");
    var largura = +rect.getAttribute("width"), depois = false;
    // o que vem depois da área e cai dentro da faixa do gráfico (os rótulos
    // do último ponto, os valores em cima das barras) espera a área abrir; o
    // resto (título, eixos, legenda, fonte) entra logo
    [].forEach.call(svg.children, function (x) {
      if (x === area) { depois = true; return; }
      if (x.tagName === "defs") return;
      var noMeio = false;
      if (depois) {
        try {
          var b = x.getBBox(), cy = b.y + b.height / 2;
          noMeio = b.width > 0 && cy >= ry && cy <= ry + rh && b.x + b.width > rx;
        } catch (e) {}
      }
      x.classList.add(noMeio ? "ap-depois" : "ap-antes");
    });
    rect.setAttribute("width", "0");
    var t0 = null;
    function passo(t) {
      if (!rect.isConnected) return;
      if (t0 === null) t0 = t;
      var k = Math.min(1, Math.max(0, (t - t0 - AP_ESPERA) / AP_ABRE));
      var e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      rect.setAttribute("width", (largura * e).toFixed(1));
      if (k < 1) requestAnimationFrame(passo);
    }
    requestAnimationFrame(passo);
  }

  // ranking: as barras crescem a partir do zero, uma depois da outra, e o
  // valor de cada uma chega no fim; nomes e eixo entram logo
  function animarRanking(svg) {
    var zero = null;
    [].some.call(svg.querySelectorAll("line"), function (l) {
      if (l.getAttribute("x1") === l.getAttribute("x2")) { zero = +l.getAttribute("x1"); return true; }
      return false;
    });
    if (zero === null) { svg.classList.add("ap-tudo"); return; }
    var n = 0;
    [].forEach.call(svg.children, function (x) {
      if (x.tagName === "defs") return;
      var bx = +x.getAttribute("x"), bw = +x.getAttribute("width");
      if (x.tagName === "rect" && bw && (Math.abs(bx - zero) < 1 || Math.abs(bx + bw - zero) < 1)) {
        x.style.transformOrigin = zero + "px 0";
        x.style.animationDelay = (250 + n++ * 45) + "ms";
        x.classList.add("ap-cresce");
      } else if (x.tagName === "text" && bx >= zero - 2) {
        x.classList.add("ap-depois");
      } else x.classList.add("ap-antes");
    });
  }
  // hemiciclo: as cadeiras pingam da esquerda para a direita
  function animarHemiciclo(svg) {
    var cad = svg.querySelectorAll("circle");
    if (!cad.length) { svg.classList.add("ap-tudo"); return; }
    var lista = [].slice.call(cad).sort(function (a, b) { return a.getAttribute("cx") - b.getAttribute("cx"); });
    lista.forEach(function (c, k) {
      c.style.animationDelay = (200 + k * 1100 / lista.length).toFixed(0) + "ms";
      c.classList.add("ap-pinga");
    });
  }

  // Figura, tabela e comparador não são desenho: vão numa lâmina de 1920×1080
  // (a mesma medida do gráfico), escalada para o palco
  function lamina(classe) {
    var l = html("div", { "class": "apres-lamina" + (classe ? " " + classe : "") });
    apres.palco.appendChild(l);
    escalarLamina();
    return l;
  }
  function escalarLamina() {
    if (!apres) return;
    var l = apres.palco.querySelector(".apres-lamina");
    if (!l) return;
    // zoom, e não transform: com transform o navegador desenha a lâmina numa
    // camada e estica a imagem, e o texto (tabela, comparador) sai borrado;
    // com zoom ele redesenha a letra no tamanho final
    var f = apres.palco.clientWidth / 1920;
    if (window.CSS && CSS.supports && CSS.supports("zoom", "1")) { l.style.transform = ""; l.style.zoom = f; }
    else l.style.transform = "scale(" + f + ")";
  }
  // tabela comprida: diminui a letra até caber na lâmina, em vez de cortar
  function caberTabela(corpo) {
    var tab = corpo.querySelector(".tabela");
    if (!tab) return;
    var z = 2.1;
    tab.style.zoom = z;
    while (z > 1.05 && corpo.scrollHeight > corpo.clientHeight + 1) {
      z -= 0.05;
      tab.style.zoom = z;
    }
  }
  function cabecalhoLamina(l, g) {
    l.appendChild(html("h2", { "class": "apres-l-titulo", texto: g.titulo }));
    if (g.subtitulo) l.appendChild(html("p", { "class": "apres-l-sub", texto: g.subtitulo }));
  }

  function pintarSlide(animar) {
    var s = apres.slides[apres.i], palco = apres.palco;
    apres.passos = null;
    palco.innerHTML = "";
    palco.className = "apres-palco" + (animar && !SEM_MOVIMENTO ? " ap-entra" : "");
    apres.cartao = s.tipo === "grafico" ? s.cartao : null;
    if (s.tipo === "capa" && s.ftm) {
      // capa no padrão do FtM ("capaFtm": {titulo, data}): fundo de notas,
      // logo branco no alto, o título no meio e a data embaixo
      var lc = lamina("apres-capa apres-capa-ftm");
      if (logoSvg) {
        var lg = el("svg", { "class": "apres-capa-logo", viewBox: logoSvg.viewBox, "aria-label": "Follow the Money" });
        var gl = el("g", { fill: "#fff" });
        logoSvg.nos.forEach(function (n) { gl.appendChild(n.cloneNode(true)); });
        lg.appendChild(gl);
        lc.appendChild(lg);
      }
      lc.appendChild(html("h1", { texto: s.ftm.titulo || s.titulo }));
      if (s.ftm.data) lc.appendChild(html("p", { "class": "apres-capa-data", texto: s.ftm.data }));
      return;
    }
    if (s.tipo === "capa") {
      var l = lamina("apres-capa");
      if (s.img) l.appendChild(html("img", { src: s.img, alt: s.titulo }));
      else l.appendChild(html("h1", { texto: s.titulo }));
      if (s.assinatura) l.appendChild(html("p", { "class": "apres-capa-assinatura", texto: s.assinatura }));
      return;
    }
    if (s.tipo === "parte") {
      lamina("apres-parte").appendChild(html("span", { texto: s.titulo }));
      return;
    }
    if (s.tipo === "imagem") {
      // a imagem inteira na lâmina (sem cortar), e a fonte embaixo
      var li = lamina("apres-imagem");
      li.appendChild(html("img", { src: s.src, alt: s.alt }));
      if (s.fonte) li.appendChild(html("p", { "class": "apres-l-fonte", texto: "Fonte: " + s.fonte }));
      return;
    }
    if (s.cartoes && s.cartoes.length > 1) {
      // slide com vários gráficos: grade de 2 colunas; com 3, o terceiro ocupa
      // a coluna da direita inteira, desenhado em pé
      apres.cartao = null;
      var grade = html("div", { "class": "apres-grade apres-grade-" + s.cartoes.length });
      s.cartoes.forEach(function (cc, k) {
        var lay = s.cartoes.length === 3 && k === 2 ? LAYOUT_ALTO : LAYOUTS.wide;
        var dd = construir(cc, lay, tema());
        ligarHover(cc, dd);
        idsProprios(dd.svg);
        var cel = html("div", { "class": "apres-grade-cel" });
        cel.appendChild(dd.svg);
        grade.appendChild(cel);
        if (animar) animarGrafico(dd.svg, graficoDe(cc).tipo);
      });
      palco.appendChild(grade);
      return;
    }
    var c = s.cartao, g = graficoDe(c);
    if (g.tipo === "figura" && g.foto) {
      // foto de abertura de assunto: a lâmina inteira, sem cabeçalho
      var lfo = lamina("apres-foto"), imgFoto = html("img", { src: g.imagem, alt: g.titulo });
      lfo.appendChild(imgFoto);
      if (g.passos) montarPassos(lfo, imgFoto, g);
      return;
    }
    if (g.tipo === "figura") {
      var lf = lamina("apres-figura");
      cabecalhoLamina(lf, g);
      lf.appendChild(html("img", { src: g.imagem, alt: g.titulo }));
      if (g.fonte) lf.appendChild(html("p", { "class": "apres-l-fonte", texto: "Fonte: " + g.fonte }));
      return;
    }
    if (g.tipo === "tabela" || g.tipo === "comunicados") {
      var lt = lamina("apres-quadro");
      cabecalhoLamina(lt, g);
      var corpo = html("div", { "class": "apres-quadro-corpo" + (g.tipo === "comunicados" ? " apres-comunicados" : "") });
      corpo.appendChild(g.tipo === "tabela" ? montarTabela(g) : montarComparador(g));
      lt.appendChild(corpo);
      if (g.tipo === "tabela") caberTabela(corpo);
      if (g.fonte && g.tipo === "tabela") lt.appendChild(html("p", { "class": "apres-l-fonte", texto: "Fonte: " + g.fonte }));
      return;
    }
    var d = construir(c, LAYOUTS.wide, tema());
    ligarHover(c, d);
    idsProprios(d.svg);
    palco.appendChild(d.svg);
    // "revelar": → e ← andam as semanas antes de passar de lâmina
    if (g.revelar && c.irPasso) {
      apres.passos = { total: passosDe(g).length, n: c.passo || passosDe(g).length, piso: c.pisoPasso || 1, mostrar: function (n) {
        c.irPasso(n);
        var d2 = construir(c, LAYOUTS.wide, tema());
        ligarHover(c, d2);
        idsProprios(d2.svg);
        palco.innerHTML = "";
        palco.appendChild(d2.svg);
      } };
    }
    if (animar) {
      var antes = c.anteriores, novas = null;
      c.anteriores = null;
      if (antes && antes.length && g.series) {
        var agora = g.series.map(function (x) { return x.nome; });
        if (antes.every(function (n) { return agora.indexOf(n) >= 0; }) && agora.length > antes.length) {
          novas = agora.filter(function (n) { return antes.indexOf(n) < 0; });
        }
      }
      if (novas) animarNovas(d.svg, novas); else animarGrafico(d.svg, g.tipo);
    }
  }

  // Lâmina com passos (a dos carros): cada → acende uma linha numa caixa por cima da foto, e
  // a foto fica desfocada; com todas acesas, → passa de lâmina. ← apaga a última.
  function montarPassos(lam, img, g) {
    var camada = html("div", { "class": "apres-passos" }), caixas = {}, linhas = [];
    Object.keys(g.caixas).forEach(function (id) {
      var cx = html("div", { "class": "apres-caixa" }, [html("h3", { texto: g.caixas[id].nome || "" })]);
      cx.style.left = g.caixas[id].x + "px";
      caixas[id] = cx;
      camada.appendChild(cx);
    });
    g.passos.forEach(function (passo) {
      linhas.push(passo.map(function (l) {
        var li = html("div", { "class": "apres-linha" + (l.cenario ? " apres-linha-cen" : "") }, [
          html("span", { "class": "apres-linha-rot", texto: l.rot }),
          html("b", { texto: l.val })
        ]);
        if (l.sub) li.appendChild(html("span", { "class": "apres-linha-sub", texto: l.sub }));
        caixas[l.caixa].appendChild(li);
        return li;
      }));
    });
    lam.appendChild(camada);
    apres.passos = { linhas: linhas, img: img, caixas: caixas, n: 0 };
  }
  function mostrarPasso(n) {
    var p = apres.passos;
    if (p.mostrar) { p.n = Math.max(1, Math.min(p.total, n)); p.mostrar(p.n); return; }
    p.n = Math.max(0, Math.min(p.linhas.length, n));
    p.linhas.forEach(function (ls, i) { ls.forEach(function (li) { li.classList.toggle("on", i < p.n); }); });
    Object.keys(p.caixas).forEach(function (id) {
      p.caixas[id].classList.toggle("on", !!p.caixas[id].querySelector(".apres-linha.on"));
    });
    p.img.classList.toggle("desfocada", p.n > 0);
  }
  function passoOuLamina(dir) {
    var p = apres.passos, total = p ? (p.mostrar ? p.total : p.linhas.length) : 0, piso = p && p.mostrar ? (p.piso || 1) : 0;
    if (p && ((dir > 0 && p.n < total) || (dir < 0 && p.n > piso))) { mostrarPasso(p.n + dir); return; }
    irNaApresentacao(apres.i + dir);
    var q = apres.passos;
    // voltando para a lâmina dos passos, ela aparece completa, como no PowerPoint;
    // indo para a frente, o gráfico que se revela começa do primeiro passo
    if (dir < 0 && q) mostrarPasso(q.mostrar ? q.total : q.linhas.length);
    else if (dir > 0 && q && q.mostrar) mostrarPasso(q.piso || 1);
  }

  function irNaApresentacao(i, animar) {
    var n = apres.slides.length;
    i = Math.max(0, Math.min(n - 1, i));
    if (i === apres.i && animar !== "forcar") return;
    apres.i = i;
    var s = apres.slides[i];
    pintarSlide(animar !== false);
    apres.contador.textContent = (i + 1) + " / " + n;
    apres.onde.textContent = s.tipo === "grafico" || s.tipo === "imagem" ? s.onde : s.tipo === "parte" ? s.titulo : "";
    apres.progresso.style.width = (n > 1 ? i / (n - 1) * 100 : 100) + "%";
    apres.setaAnt.disabled = i === 0;
    apres.setaProx.disabled = i === n - 1;
    recortesDaApresentacao();
    // o texto da seção, embaixo, quando pedido
    apres.texto.innerHTML = "";
    (s.textos || []).forEach(function (p) { apres.texto.appendChild(p.cloneNode(true)); });
    apres.btnTexto.disabled = !(s.textos && s.textos.length);
    apres.texto.hidden = !apres.comTexto || apres.btnTexto.disabled;
  }

  function recortesDaApresentacao() {
    var box = apres.recortes, c = apres.cartao, vs = c && graficoDe(c) && c.grafico.variantes;
    box.innerHTML = "";
    box.hidden = !vs;
    if (!vs) return;
    var sel = html("select", { "class": "visor-btn visor-select", "aria-label": "Recorte do gráfico" });
    vs.forEach(function (v, k) {
      var o = html("option", { value: String(k), texto: v.rot });
      if (k === (c.variante || 0)) o.selected = true;
      sel.appendChild(o);
    });
    sel.addEventListener("change", function () { c.trocarVariante(+sel.value); sel.blur(); });
    box.appendChild(sel);
  }

  // chamado pelo cartão quando troca de recorte, de janela ou de tema
  function repintarApresentacao(cartao, animar) {
    if (!apres || apres.box.hidden || (cartao && apres.cartao !== cartao)) return;
    pintarSlide(animar);
    recortesDaApresentacao();
  }

  function montarApresentacao() {
    var box = html("div", { "class": "apres", role: "dialog", "aria-modal": "true", "aria-label": "Apresentação", hidden: "" });
    var palco = html("div", { "class": "apres-palco" });
    var barra = html("div", { "class": "apres-barra" });
    var contador = html("span", { "class": "apres-contador" });
    var onde = html("span", { "class": "apres-onde" });
    var recortes = html("div", { "class": "apres-recortes" });
    var btnTexto = html("button", { type: "button", "class": "visor-btn", texto: "Texto", "aria-pressed": "false",
                                    title: "Mostrar o texto desta seção (T)" });
    var btnFs = html("button", { type: "button", "class": "visor-btn", texto: "Tela cheia", title: "Tela cheia (F)" });
    btnFs.hidden = !fullscreenSuportado(box);
    var btnSair = html("button", { type: "button", "class": "visor-btn", texto: "Sair", title: "Sair da apresentação (Esc)" });
    var texto = html("div", { "class": "apres-texto", hidden: "" });
    var trilho = html("div", { "class": "apres-trilho" });
    var progresso = html("span");
    trilho.appendChild(progresso);
    [contador, onde, recortes].forEach(function (x) { barra.appendChild(x); });
    var direita = html("div", { "class": "apres-barra-dir" });
    [btnTexto, btnFs, btnSair].forEach(function (x) { direita.appendChild(x); });
    barra.appendChild(direita);

    function seta(dir) {
      var b = html("button", { type: "button", "class": "visor-btn apres-seta",
        "aria-label": dir < 0 ? "Slide anterior" : "Próximo slide", title: dir < 0 ? "Anterior (←)" : "Próximo (→)" });
      b.appendChild(el("svg", { viewBox: "0 0 24 24", width: "16", height: "16", "aria-hidden": "true" }, [
        el("path", { d: dir < 0 ? "M15 5l-7 7 7 7" : "M9 5l7 7-7 7", fill: "none", stroke: "currentColor",
          "stroke-width": "2.4", "stroke-linecap": "round", "stroke-linejoin": "round" })
      ]));
      b.addEventListener("click", function (ev) { ev.stopPropagation(); passoOuLamina(dir); });
      return b;
    }
    var setaAnt = seta(-1), setaProx = seta(1);
    barra.insertBefore(setaProx, barra.firstChild);
    barra.insertBefore(setaAnt, setaProx);
    [palco, texto, barra, trilho].forEach(function (x) { box.appendChild(x); });
    document.body.appendChild(box);

    function alternarTexto() {
      if (btnTexto.disabled) return;
      apres.comTexto = !apres.comTexto;
      btnTexto.setAttribute("aria-pressed", String(apres.comTexto));
      texto.hidden = !apres.comTexto;
    }
    btnTexto.addEventListener("click", alternarTexto);
    btnFs.addEventListener("click", function () { if (elFullscreen() === box) sairFullscreen(); else entrarFullscreen(box); });
    btnSair.addEventListener("click", fecharApresentacao);
    ["fullscreenchange", "webkitfullscreenchange"].forEach(function (t) {
      document.addEventListener(t, function () {
        btnFs.textContent = elFullscreen() === box ? "Sair da tela cheia" : "Tela cheia";
        requestAnimationFrame(escalarLamina);
      });
    });
    window.addEventListener("resize", escalarLamina);

    // os controles somem com o mouse parado, como num player
    var timer = null;
    function mostrarControles() {
      box.classList.remove("chrome-oculto");
      clearTimeout(timer);
      timer = setTimeout(function () {
        if (box.contains(document.activeElement) && document.activeElement.tagName === "SELECT") return;
        box.classList.add("chrome-oculto");
      }, 2200);
    }
    box.addEventListener("pointermove", mostrarControles);
    box.addEventListener("pointerdown", mostrarControles);

    document.addEventListener("keydown", function (ev) {
      if (box.hidden || ev.altKey || ev.ctrlKey || ev.metaKey) return;
      if (ev.target && ev.target.tagName === "SELECT") return;
      var k = ev.key, acao = null;
      if (k === "ArrowRight" || k === "PageDown" || k === " " || k === "Enter") acao = function () { passoOuLamina(1); };
      else if (k === "ArrowLeft" || k === "PageUp" || k === "Backspace") acao = function () { passoOuLamina(-1); };
      else if (k === "Home") acao = function () { irNaApresentacao(0); };
      else if (k === "End") acao = function () { irNaApresentacao(apres.slides.length - 1); };
      else if (k === "ArrowUp" || k === "ArrowDown") acao = function () {
        var c = apres.cartao, vs = c && c.grafico.variantes;
        if (!vs) return;
        var j = ((c.variante || 0) + (k === "ArrowDown" ? 1 : -1) + vs.length) % vs.length;
        c.trocarVariante(j);
      };
      else if (k === "t" || k === "T") acao = alternarTexto;
      else if ((k === "f" || k === "F") && !btnFs.hidden) acao = function () { btnFs.click(); };
      else if (k === "Escape") acao = fecharApresentacao;
      if (!acao) return;
      ev.preventDefault();
      ev.stopPropagation();
      acao();
    }, true);

    apres = { box: box, palco: palco, barra: barra, contador: contador, onde: onde, recortes: recortes,
              texto: texto, btnTexto: btnTexto, progresso: progresso, setaAnt: setaAnt, setaProx: setaProx,
              mostrarControles: mostrarControles, slides: [], i: -1, cartao: null, comTexto: false };
  }

  // "Apresentar daqui": no HTML avulso (<body data-so-apresentar>), o botão do
  // cartão no lugar de Zoom e Tela cheia, que abre a apresentação nele
  var SO_APRESENTAR = !!(document.body && document.body.hasAttribute("data-so-apresentar"));
  // <body data-apresentar-daqui>: o mesmo botão em cada cartão, mas mantendo
  // Zoom e Tela cheia (página da Argentina)
  var APRESENTAR_DAQUI = SO_APRESENTAR || !!(document.body && document.body.hasAttribute("data-apresentar-daqui"));
  function botaoApresentarDaqui(cartao) {
    var b = html("button", { type: "button", "class": "btn", title: "Apresentar em slides a partir deste gráfico" });
    b.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor" aria-hidden="true">' +
      '<path d="M7 4.5v15l12-7.5z"/></svg>';
    b.appendChild(html("span", { texto: "Apresentar daqui" }));
    b.addEventListener("click", function () {
      var ss = slidesDaPagina(), k = 0;
      for (var j = 0; j < ss.length; j++) {
        if (ss[j].cartao === cartao || (ss[j].cartoes && ss[j].cartoes.indexOf(cartao) >= 0)) { k = j; break; }
      }
      abrirApresentacao(k);
    });
    return b;
  }

  function abrirApresentacao(inicio) {
    if (!apres) montarApresentacao();
    apres.slides = slidesDaPagina();
    if (!apres.slides.length) return;
    apres.box.hidden = false;
    document.body.classList.add("apres-aberta");
    if (fullscreenSuportado(apres.box)) entrarFullscreen(apres.box);
    apres.i = -1;
    // depois do layout: a lâmina se escala pela largura do palco
    requestAnimationFrame(function () { irNaApresentacao(inicio || 0, "forcar"); apres.mostrarControles(); });
  }

  function fecharApresentacao() {
    if (!apres || apres.box.hidden) return;
    if (elFullscreen() === apres.box) sairFullscreen();
    apres.box.hidden = true;
    apres.palco.innerHTML = "";
    document.body.classList.remove("apres-aberta");
    var s = apres.slides[apres.i];
    apres.cartao = null;
    // volta à página no gráfico em que parou
    if (s && s.tipo === "grafico") setTimeout(function () { irPara(s.cartao.grafico.id); }, 150);
  }

  // ---------- cartão ----------
  function extensao(g) {
    var ini = Infinity, fim = -Infinity;
    g.series.forEach(function (s) {
      if (!s.dados.length) return;
      ini = Math.min(ini, idxDe(g, s.dados[0][0]));
      fim = Math.max(fim, idxDe(g, s.dados[s.dados.length - 1][0]));
    });
    return { ini: ini, fim: fim };
  }
  function periodosDisponiveis(g) {
    // tabela não tem eixo do tempo nem séries: não há janela a oferecer
    if (g.tipo === "tabela" || !g.series) return [];
    if (g.categorias || g.painel) return [];   // eixo de categorias não tem janela de tempo
    var e = extensao(g), lista = [{ id: "tudo", rot: "Tudo" }];
    if (g.intradiario) {           // no intradiário a janela se conta em dias
      var dias = (e.fim - e.ini + 1) / 96;
      [10, 5, 2, 1].forEach(function (d) {
        if (dias > d * 1.3) lista.push({ id: "d" + d, rot: d === 1 ? "1 dia" : d + " dias" });
      });
      return lista;
    }
    var anos = (e.fim - e.ini + 1) / passosPorAno(g);
    (g.diario ? [20, 10, 5, 2, 1] : [20, 10, 5]).forEach(function (a) {
      if (anos > a * 1.1) lista.push({ id: String(a), rot: a === 1 ? "1 ano" : a + " anos" });
    });
    return lista;
  }
  function inicioDoPeriodo(g, id) {
    if (id === "tudo") return null;
    if (id.charAt(0) === "d") return extensao(g).fim - (+id.slice(1)) * 96 + 1;
    return extensao(g).fim - Math.round((+id) * passosPorAno(g)) + 1;
  }

  function criarCartao(g) {
    var cartao = { grafico: g, variante: 0, periodo: "tudo", inicioIdx: null, fimIdx: null, chave: null };
    var raiz = html("details", { "class": "card", id: g.id });

    var cabecalho = html("summary", { "class": "card-cabecalho" });
    cabecalho.appendChild(seta());
    var titulos = html("div", {}, [html("h3", { "class": "card-titulo", texto: g.titulo })]);
    if (g.subtitulo) titulos.appendChild(html("p", { "class": "card-sub", texto: g.subtitulo }));
    cabecalho.appendChild(titulos);
    raiz.appendChild(cabecalho);

    var ferramentas = html("div", { "class": "card-tools" });
    var esquerda = html("div", { "class": "card-escolhas" });

    // variantes: o mesmo cartão mostrando um recorte por vez (dívida interna ou
    // externa, % ou R$, um título ou um detentor…)
    if (g.variantes) {
      var grupoVar = html("div", { "class": "periodos", role: "group", "aria-label": "Recorte de " + g.titulo });
      // também chamada pelo clique numa bolha do mapa (mar → campos)
      cartao.trocarVariante = function (k) {
        cartao.anteriores = (graficoDe(cartao).series || []).map(function (x) { return x.nome; });
        cartao.variante = k;
        Array.prototype.forEach.call(grupoVar.children, function (x, j) {
          x.setAttribute("aria-pressed", String(j === k));
        });
        if (cartao.atualizarAnos) cartao.atualizarAnos();
        if (cartao.atualizarRegioes) cartao.atualizarRegioes();
        montarPeriodos();
        desenhar(cartao, true);
        if (visor && visor.cartao === cartao && !visor.box.hidden) { montarRecortesDoVisor(); pintarVisor(); }
        repintarApresentacao(cartao, true);
      };
      g.variantes.forEach(function (v, k) {
        var b = html("button", { type: "button", texto: v.rot, "aria-pressed": String(k === 0) });
        b.addEventListener("click", function () { cartao.trocarVariante(k); });
        grupoVar.appendChild(b);
      });
      esquerda.appendChild(grupoVar);
    }
    // "revelar": ◀ ▶ andam um passo (semana ou mês), e o rótulo diz onde está
    if (g.revelar) {
      var passosC = passosDe(g), uniRev = g.revelar.unidade || "Passo";
      // "inicio" (data): o gráfico já abre desenhado até ali e anda dali em
      // diante; "animar" (ms por passo) põe o botão que anda sozinho
      var n0 = 1;
      if (g.revelar.inicio) {
        var iIni = idxDe(g, g.revelar.inicio);
        n0 = Math.max(1, passosC.filter(function (i) { return i <= iIni; }).length);
      }
      cartao.passo = cartao.pisoPasso = n0;
      var grupoRev = html("div", { "class": "periodos revelar", role: "group", "aria-label": "Passo a passo de " + g.titulo });
      var bAnt = html("button", { type: "button", texto: "◀", "aria-label": uniRev + " anterior" });
      var bProx = html("button", { type: "button", texto: "▶", "aria-label": uniRev + " seguinte" });
      var bTudo = html("button", { type: "button", texto: "Ver tudo" });
      var bAnim = g.revelar.animar ? html("button", { type: "button", texto: "▶ Animar" }) : null, timerRev = null;
      var rotRev = html("span", { "class": "revelar-rot", "aria-live": "polite" });
      function pararRev() {
        if (timerRev) { clearInterval(timerRev); timerRev = null; }
        if (bAnim) bAnim.textContent = "▶ Animar";
      }
      cartao.atualizarRevelar = function () {
        var n = cartao.passo, i = passosC[n - 1];
        rotRev.textContent = (n <= n0 ? "Início" : uniRev + " " + (n - n0) + " de " + (passosC.length - n0)) +
          " · " + rotuloX(g, i, true);
        bAnt.disabled = n <= n0;
        bProx.disabled = bTudo.disabled = n >= passosC.length;
      };
      cartao.irPasso = function (n) {
        cartao.passo = Math.max(n0, Math.min(passosC.length, n));
        cartao.atualizarRevelar();
        desenhar(cartao, true);
        if (visor && visor.cartao === cartao && !visor.box.hidden) pintarVisor();
      };
      bAnt.addEventListener("click", function () { pararRev(); cartao.irPasso(cartao.passo - 1); });
      bProx.addEventListener("click", function () { pararRev(); cartao.irPasso(cartao.passo + 1); });
      bTudo.addEventListener("click", function () { pararRev(); cartao.irPasso(passosC.length); });
      if (bAnim) {
        bAnim.addEventListener("click", function () {
          if (timerRev) { pararRev(); return; }
          if (cartao.passo >= passosC.length) cartao.irPasso(n0);
          bAnim.textContent = "❚❚ Pausar";
          timerRev = setInterval(function () {
            if (cartao.passo >= passosC.length) { pararRev(); return; }
            cartao.irPasso(cartao.passo + 1);
          }, +g.revelar.animar || 300);
        });
      }
      [bAnim, bAnt, bProx, bTudo, rotRev].forEach(function (x) { if (x) grupoRev.appendChild(x); });
      cartao.atualizarRevelar();
      esquerda.appendChild(grupoRev);
    }
    // "escolherSeries": um botão por conta, para ligar e desligar cada uma (vale em todos os recortes)
    if (g.escolherSeries) {
      var nomesSer = [];
      (g.variantes || [g]).forEach(function (v) {
        (v.series || g.series || []).forEach(function (x) { if (nomesSer.indexOf(x.nome) < 0) nomesSer.push(x.nome); });
      });
      var grupoSer = html("div", { "class": "periodos", role: "group", "aria-label": "Contas de " + g.titulo });
      // série com "oculta": true começa desligada (o leitor liga no botão)
      cartao.ocultas = {};
      (g.variantes || [g]).forEach(function (v) {
        (v.series || g.series || []).forEach(function (x) { if (x.oculta) cartao.ocultas[x.nome] = true; });
      });
      nomesSer.forEach(function (n) {
        var b = html("button", { type: "button", texto: n, "aria-pressed": String(!cartao.ocultas[n]) });
        b.addEventListener("click", function () {
          cartao.anteriores = (graficoDe(cartao).series || []).map(function (x) { return x.nome; });
          cartao.ocultas[n] = !cartao.ocultas[n];
          b.setAttribute("aria-pressed", String(!cartao.ocultas[n]));
          desenhar(cartao, true);
          if (visor && visor.cartao === cartao && !visor.box.hidden) pintarVisor();
          repintarApresentacao(cartao, true);
        });
        grupoSer.appendChild(b);
      });
      esquerda.appendChild(grupoSer);
    }

    // períodos: dependem da variante (a que tem eixo de categorias não tem)
    var grupo = html("div", { "class": "periodos", role: "group", "aria-label": "Período de " + g.titulo });
    function montarPeriodos() {
      var efetivo = graficoDe(cartao);
      var periodos = periodosDisponiveis(efetivo);
      grupo.innerHTML = "";
      // com mouse o controle vale em todo gráfico de tempo (o ranking não tem
      // eixo de tempo); sem mouse, só quando há mais de um recorte
      var deTempo = !!efetivo.series && !efetivo.categorias && !efetivo.painel && efetivo.tipo !== "ranking" &&
                    efetivo.tipo !== "piramide" && efetivo.tipo !== "mapa" && efetivo.tipo !== "tabela";
      grupo.hidden = mouseFino() ? !deTempo : periodos.length < 2;
      if (grupo.hidden) {
        cartao.periodo = "tudo";
        cartao.inicioIdx = cartao.fimIdx = null;
        return;
      }
      if (mouseFino()) {
        // a faixa de um recorte não vale para o outro: trocar de variante volta tudo
        if (cartao.periodo !== "faixa") { cartao.inicioIdx = cartao.fimIdx = null; }
        grupo.appendChild(html("span", { "class": "periodos-dica",
          texto: "Arraste no gráfico para escolher o período" }));
        var volta = html("button", { type: "button", texto: "Ver tudo",
          title: "Volta à série inteira (duplo clique no gráfico faz o mesmo)" });
        volta.addEventListener("click", function () { aplicarJanela(cartao, null, null); });
        grupo.appendChild(volta);
        atualizarDica();
        return;
      }
      if (!periodos.some(function (p) { return p.id === cartao.periodo; })) cartao.periodo = "tudo";
      cartao.inicioIdx = inicioDoPeriodo(efetivo, cartao.periodo);
      cartao.fimIdx = null;
      periodos.forEach(function (p) {
        var b = html("button", { type: "button", texto: p.rot, "data-p": p.id, "aria-pressed": String(p.id === cartao.periodo) });
        b.addEventListener("click", function () {
          cartao.periodo = p.id;
          cartao.inicioIdx = inicioDoPeriodo(graficoDe(cartao), p.id);
          cartao.fimIdx = null;
          Array.prototype.forEach.call(grupo.children, function (x) {
            x.setAttribute("aria-pressed", String(x.getAttribute("data-p") === p.id));
          });
          desenhar(cartao, true);
        });
        grupo.appendChild(b);
      });
    }
    // Com a faixa escolhida, a dica dá lugar ao recorte na tela, e o "Ver
    // tudo" só aparece quando tem o que desfazer.
    function atualizarDica() {
      var dica = grupo.querySelector(".periodos-dica");
      var botao = grupo.querySelector("button");
      if (!dica || !botao) return;
      var efetivo = graficoDe(cartao), zoom = cartao.periodo === "faixa";
      function minusculo(t) { return t.charAt(0).toLowerCase() + t.slice(1); }
      dica.textContent = zoom && cartao.inicioIdx !== null
        ? minusculo(rotuloX(efetivo, cartao.inicioIdx, true)) + " a "
          + minusculo(rotuloX(efetivo, cartao.fimIdx, true))
        : "Arraste no gráfico para escolher o período";
      dica.classList.toggle("escolhido", zoom);
      botao.hidden = !zoom;
    }
    cartao.atualizarPeriodos = atualizarDica;
    cartao.periodo = g.periodoPadrao || "tudo";
    montarPeriodos();
    esquerda.appendChild(grupo);
    ferramentas.appendChild(esquerda);

    var acoes = html("div", { "class": "card-acoes" });
    // "apresentarDaqui" no gráfico: o botão também no índice (a Argentina)
    if (APRESENTAR_DAQUI || g.apresentarDaqui) acoes.appendChild(botaoApresentarDaqui(cartao));
    if (g.tipo === "figura") {
      // imagem de terceiros (gráfico de outra fonte): o que dá é ir à origem
      if (g.link) {
        acoes.appendChild(html("a", { "class": "btn", href: g.link, target: "_blank", rel: "noopener noreferrer",
                                      texto: g.rotuloLink || "Ver a origem" }));
      }
      acoes.appendChild(html("a", { "class": "btn", href: g.imagem, target: "_blank", rel: "noopener noreferrer",
                                    texto: "Abrir a imagem" }));
    } else if (g.tipo === "comunicados" && SO_APRESENTAR) {
      // no avulso, o comparador se lê na apresentação
    } else if (g.tipo === "comunicados") {
      // nada a baixar: o texto é o do Fed, e o link de cada um fica no
      // comparador. Zoom e tela cheia levam o comparador (o mesmo, com as
      // escolhas feitas) para uma janela de leitura com letra maior.
      var btnZoomC = html("button", { type: "button", "class": "btn", title: "Ampliar o comparador na janela" });
      btnZoomC.appendChild(icone(ICO_ZOOM));
      btnZoomC.appendChild(html("span", { texto: "Zoom" }));
      btnZoomC.addEventListener("click", function () { abrirLeitor(cartao, false, btnZoomC); });
      var btnFsC = html("button", { type: "button", "class": "btn", title: "Ver o comparador em tela cheia" });
      btnFsC.appendChild(icone(ICO_ENTRAR));
      btnFsC.appendChild(html("span", { texto: "Tela cheia" }));
      btnFsC.addEventListener("click", function () { abrirLeitor(cartao, true, btnFsC); });
      if (!fullscreenSuportado(document.documentElement)) btnFsC.hidden = true;
      acoes.appendChild(btnZoomC);
      acoes.appendChild(btnFsC);
    } else if (g.tipo === "tabela") {
      // nada de tela cheia nem de PNG: não há desenho para ampliar nem para
      // rasterizar. E sem CSV, como os gráficos (05/11/2026): tabela só se lê.
    } else {
      // Zoom: o gráfico ampliado dentro da janela. Tela cheia: ocupa a tela
      // toda, e o Esc volta direto à página.
      var btnZoom = html("button", { type: "button", "class": "btn", title: "Ampliar este gráfico na janela, com anotação à mão" });
      btnZoom.appendChild(icone(ICO_ZOOM));
      btnZoom.appendChild(html("span", { texto: "Zoom" }));
      btnZoom.addEventListener("click", function () { cartao.botaoTelaCheia = btnZoom; abrirVisor(cartao, false); });
      var btnFs = html("button", { type: "button", "class": "btn", title: "Ver só este gráfico, em tela cheia, com anotação à mão" });
      btnFs.appendChild(icone(ICO_ENTRAR));
      btnFs.appendChild(html("span", { texto: "Tela cheia" }));
      btnFs.addEventListener("click", function () { cartao.botaoTelaCheia = btnFs; abrirVisor(cartao, true); });
      cartao.botaoTelaCheia = btnFs;
      // sem a API (o Safari do iPhone, por exemplo), fica só o Zoom
      if (!fullscreenSuportado(document.documentElement)) btnFs.hidden = true;
      if (!SO_APRESENTAR) {
        acoes.appendChild(btnZoom);
        acoes.appendChild(btnFs);
      }
      acoes.appendChild(menuBaixar(cartao));
    }
    ferramentas.appendChild(acoes);
    raiz.appendChild(ferramentas);
    if (g.tipo === "dispersao" && g.regioes) raiz.appendChild(controlesRegiao(cartao));

    cartao.frame = html("div", { "class": "frame" });
    if (g._comentarios && g.tipo !== "comunicados") {
      var corpo = html("div", { "class": "card-corpo" });
      var asideC = montarComentario(cartao);
      corpo.appendChild(cartao.frame);
      raiz.appendChild(corpo);
      // Tela larga: o comentário sai do cartão e fica na margem direita da
      // página, como no Word, e o gráfico mantém a largura toda. Tela
      // estreita: volta para dentro do cartão, ao lado do gráfico.
      cartao.posicionarComentario = function () {
        var naMargem = MARGEM_COMENTARIO.matches;
        raiz.classList.toggle("com-margem", naMargem);
        (naMargem ? raiz : corpo).appendChild(asideC);
      };
      cartao.posicionarComentario();
    } else {
      raiz.appendChild(cartao.frame);
    }
    if (g.tipo === "simulador") raiz.appendChild(controlesSimulador(cartao));
    if (g.tipo === "dispersao" && graficoDe(cartao).quadros) raiz.appendChild(controlesAno(cartao));
    paragrafos(g.nota, "nota").forEach(function (p) { raiz.appendChild(p); });
    // o gráfico leva o rótulo curto do acontecimento; a explicação inteira fica
    // aqui embaixo, em lista, na ordem em que aconteceu
    var comTexto = (g.eventos || []).filter(function (e) { return e.texto; });
    if (comTexto.length) {
      var lista = html("ul", { "class": "eventos" });
      comTexto.forEach(function (e) {
        var li = html("li", {});
        li.appendChild(html("b", { texto: e.quando || e.rot }));
        li.appendChild(document.createTextNode(" — " + e.texto));
        lista.appendChild(li);
      });
      raiz.appendChild(lista);
    }

    // fechado não tem largura: o desenho espera o cartão abrir
    raiz.addEventListener("toggle", function () {
      if (raiz.open) desenhar(cartao, true);
    });

    cartao.raiz = raiz;
    return cartao;
  }

  // Cartão de tabela: HTML, não SVG. Nem todo achado é uma linha ou uma barra —
  // um resumo de teste estatístico, com p-valor e contagem, se lê melhor numa
  // tabela, e forçá-lo num gráfico só esconderia o número.
  //
  // Formato: `colunas` é a lista de cabeçalhos ({rot, num} — "num" alinha à
  // direita e usa fonte tabular, para as casas decimais ficarem em coluna), e
  // `linhas` é uma lista de listas. Cada célula é texto ou {t, cor, forte}.
  // ---------- comparador de comunicados ----------
  // Dois comunicados lado a lado num texto só: o que saiu do anterior vem
  // riscado, o que entrou no novo vem marcado. A comparação é palavra a
  // palavra (a maior subsequência comum, que é o que um "diff" faz); com
  // comunicados de algumas centenas de palavras a tabela da conta tem uns
  // 300 mil números e sai na hora.
  function palavrasDe(c) {
    var t = [];
    c.paragrafos.forEach(function (p, i) {
      if (i) t.push("\n");
      p.split(/\s+/).forEach(function (w) { if (w) t.push(w); });
    });
    return t;
  }
  function diffPalavras(a, b) {
    var n = a.length, m = b.length, L = [], i, j;
    for (i = 0; i <= n; i++) L.push(new Uint16Array(m + 1));
    for (i = n - 1; i >= 0; i--) {
      for (j = m - 1; j >= 0; j--) {
        L[i][j] = a[i] === b[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
      }
    }
    var ops = [];
    i = 0; j = 0;
    while (i < n && j < m) {
      if (a[i] === b[j]) { ops.push(["=", a[i]]); i++; j++; }
      else if (L[i + 1][j] >= L[i][j + 1]) { ops.push(["-", a[i]]); i++; }
      else { ops.push(["+", b[j]]); j++; }
    }
    while (i < n) ops.push(["-", a[i++]]);
    while (j < m) ops.push(["+", b[j++]]);
    return ops;
  }
  function dataBR(iso) { var p = iso.split("-"); return p[2] + "/" + p[1] + "/" + p[0]; }

  // ---------- leitor: o comparador ampliado ----------
  // O visor dos gráficos pinta num canvas; o comparador é texto e tem
  // seletores, então o zoom dele é outro: o próprio nó sai do cartão para uma
  // janela por cima da página e volta ao fechar, com as escolhas intactas.
  var leitor = null;
  function abrirLeitor(cartao, comTelaCheia, origem) {
    if (!leitor) {
      var box = html("div", { "class": "leitor", role: "dialog", "aria-modal": "true", hidden: "" });
      var barra = html("div", { "class": "leitor-barra" });
      var titulo = html("h2", { "class": "leitor-titulo" });
      var btnSair = html("button", { type: "button", "class": "btn", texto: "Sair do Zoom" });
      btnSair.addEventListener("click", function () { fecharLeitor(); });
      var btnFs = html("button", { type: "button", "class": "btn", texto: "Tela cheia" });
      btnFs.hidden = !fullscreenSuportado(box);
      btnFs.addEventListener("click", function () {
        if (elFullscreen() === box) sairFullscreen(); else entrarFullscreen(box);
      });
      barra.appendChild(titulo);
      barra.appendChild(btnSair);
      barra.appendChild(btnFs);
      var corpo = html("div", { "class": "leitor-corpo" });
      box.appendChild(barra);
      box.appendChild(corpo);
      document.body.appendChild(box);
      document.addEventListener("keydown", function (ev) {
        if (ev.key === "Escape" && !box.hidden && elFullscreen() !== box) fecharLeitor();
      });
      // saiu da tela cheia (pelo Esc do navegador) tendo entrado direto nela:
      // volta à página, como no visor
      ["fullscreenchange", "webkitfullscreenchange"].forEach(function (t) {
        document.addEventListener(t, function () {
          var ativo = elFullscreen() === box;
          btnFs.textContent = ativo ? "Sair da tela cheia" : "Tela cheia";
          if (!ativo && leitor.soTelaCheia && !box.hidden) fecharLeitor();
          if (ativo) leitor.entrou = true;
          if (!box.hidden) setTimeout(ajustarLeitor, 60);
        });
      });
      // trocar o comunicado muda o tamanho do texto: reajusta a letra
      corpo.addEventListener("change", function () { setTimeout(ajustarLeitor, 0); });
      window.addEventListener("resize", function () { if (!box.hidden) ajustarLeitor(); });
      leitor = { box: box, titulo: titulo, corpo: corpo, sair: btnSair, barra: barra };
    }
    var no = cartao.frame.querySelector(".comparador");
    if (!no) return;
    leitor.cartao = cartao;
    leitor.origem = origem;
    leitor.soTelaCheia = comTelaCheia;
    leitor.sair.hidden = comTelaCheia;
    leitor.titulo.textContent = cartao.grafico.titulo;
    leitor.box.setAttribute("aria-label", cartao.grafico.titulo);
    leitor.corpo.appendChild(no);
    leitor.box.hidden = false;
    document.body.classList.add("visor-aberto");
    ajustarLeitor();
    if (comTelaCheia && fullscreenSuportado(leitor.box)) entrarFullscreen(leitor.box);
    (comTelaCheia ? no.querySelector("select") : leitor.sair).focus();
  }
  // Como o zoom dos gráficos: o texto cresce até encher a tela. Busca a maior
  // letra (entre 16 e 40px) com que o comparador inteiro cabe na altura livre;
  // se nem com 16 couber (comunicado longo), fica 16 e a janela rola.
  function ajustarLeitor() {
    if (!leitor || leitor.box.hidden) return;
    var corpo = leitor.corpo, box = leitor.box;
    var no = corpo.querySelector(".comparador");
    if (!no) return;
    var livre = box.clientHeight - leitor.barra.offsetHeight - 70;
    var lo = 16, hi = 40;
    corpo.style.setProperty("--fs", hi + "px");
    // mede o comparador, não o corpo: o corpo estica até a altura da janela
    if (no.offsetHeight > livre) {
      for (var k = 0; k < 8; k++) {
        var meio = (lo + hi) / 2;
        corpo.style.setProperty("--fs", meio + "px");
        if (no.offsetHeight <= livre) lo = meio; else hi = meio;
      }
      corpo.style.setProperty("--fs", lo.toFixed(1) + "px");
    }
  }
  function fecharLeitor() {
    if (!leitor || leitor.box.hidden) return;
    if (elFullscreen() === leitor.box) sairFullscreen();
    var no = leitor.corpo.querySelector(".comparador");
    if (no && leitor.cartao) leitor.cartao.frame.appendChild(no);
    leitor.box.hidden = true;
    document.body.classList.remove("visor-aberto");
    if (leitor.origem) leitor.origem.focus({ preventScroll: true });
    leitor.cartao = null;
  }

  // ---------- comentários do autor (análise de cenário) ----------
  // À direita do gráfico, como a margem do Word, e retrátil. Quem tem a chave
  // do GitHub escreve ali mesmo: o texto vai para o arquivo de comentários do
  // assunto (textos/comentarios/…md) pela API do GitHub, e a Action "Publica
  // o texto" o costura no JSON em cerca de um minuto. Até lá, o navegador de
  // quem escreveu mostra a versão nova (guardada em "pendentes").
  var REPO = "guivaraschinalves/ftm-analises", RAMO = "main";
  // a partir desta largura o comentário vai para a margem (o mesmo número do CSS)
  var MARGEM_COMENTARIO = window.matchMedia ? window.matchMedia("(min-width: 1340px)") : { matches: false };
  if (MARGEM_COMENTARIO.addEventListener) {
    MARGEM_COMENTARIO.addEventListener("change", function () {
      cartoes.forEach(function (c) {
        if (c.posicionarComentario) { c.posicionarComentario(); desenhar(c, true); }
      });
    });
  }
  var CHAVE_GH = "ftm_analises_github", CHAVE_PEND = "ftm_analises_comentarios_pendentes";
  function lerLocal(k, padrao) {
    try { var v = localStorage.getItem(k); return v === null ? padrao : JSON.parse(v); } catch (e) { return padrao; }
  }
  function gravarLocal(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }

  function textoDoComentario(g) {
    var pend = lerLocal(CHAVE_PEND, {})[g._comentarios + "|" + g.titulo];
    if (!pend) return g.comentario || "";
    // o JSON já trouxe a versão gravada, ou passou tempo demais: vale o JSON
    if ((g.comentario || "") === pend.texto || Date.now() - pend.em > 60 * 60 * 1000) {
      var todos = lerLocal(CHAVE_PEND, {});
      delete todos[g._comentarios + "|" + g.titulo];
      gravarLocal(CHAVE_PEND, todos);
      return g.comentario || "";
    }
    return pend.texto;
  }

  function b64ParaTexto(b) {
    var bin = atob(b.replace(/\s/g, "")), bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TextDecoder().decode(bytes);
  }
  function textoParaB64(t) {
    var bytes = new TextEncoder().encode(t), bin = "";
    for (var i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin);
  }
  // troca (ou cria, ou apaga, se vazio) o bloco "## título" do arquivo
  function trocarBloco(md, titulo, texto) {
    var linhas = md.replace(/\s+$/, "").split("\n"), ini = -1, fim = linhas.length;
    for (var i = 0; i < linhas.length; i++) {
      if (ini < 0 && linhas[i].trim() === "## " + titulo) { ini = i; continue; }
      if (ini >= 0 && /^##? /.test(linhas[i])) { fim = i; break; }
    }
    var bloco = texto ? ["## " + titulo].concat(texto.split("\n"), [""]) : [];
    if (ini >= 0) linhas.splice.apply(linhas, [ini, fim - ini].concat(bloco));
    else if (texto) linhas = linhas.concat([""], bloco);
    return linhas.join("\n").replace(/\n{3,}/g, "\n\n").replace(/\s*$/, "\n");
  }
  function chaveGitHub(pedirDeNovo) {
    var t = pedirDeNovo ? null : lerLocal(CHAVE_GH, null);
    if (t) return t;
    t = window.prompt("Para gravar, cole a chave do GitHub (token com permissão de escrita no " +
                      "repositório ftm-analises). Ela fica salva só neste navegador.");
    if (t) gravarLocal(CHAVE_GH, t.trim());
    return t ? t.trim() : null;
  }
  function gravarComentario(arquivo, titulo, texto, tentativa) {
    var token = chaveGitHub(tentativa === "nova-chave");
    if (!token) return Promise.reject(new Error("sem chave"));
    var url = "https://api.github.com/repos/" + REPO + "/contents/" + arquivo;
    var cab = { Authorization: "Bearer " + token, Accept: "application/vnd.github+json" };
    return fetch(url + "?ref=" + RAMO + "&t=" + Date.now(), { headers: cab, cache: "no-store" }).then(function (r) {
      if (r.status === 401 || r.status === 403) throw { chave: true };
      if (r.status === 404) return { sha: null, md: "" };
      if (!r.ok) throw new Error("GitHub respondeu " + r.status);
      return r.json().then(function (j) { return { sha: j.sha, md: b64ParaTexto(j.content) }; });
    }).then(function (atual) {
      var novo = trocarBloco(atual.md || "# Comentários\n", titulo, texto);
      var corpo = { message: (texto ? "Comentário: " : "Apaga comentário: ") + titulo,
                    content: textoParaB64(novo), branch: RAMO };
      if (atual.sha) corpo.sha = atual.sha;
      return fetch(url, { method: "PUT", headers: cab, body: JSON.stringify(corpo) });
    }).then(function (r) {
      if (r.status === 401 || r.status === 403) throw { chave: true };
      if ((r.status === 409 || r.status === 422) && !tentativa) return gravarComentario(arquivo, titulo, texto, "de-novo");
      if (!r.ok) throw new Error("GitHub respondeu " + r.status);
    }).catch(function (e) {
      if (e && e.chave && tentativa !== "nova-chave") {
        window.alert("A chave do GitHub não foi aceita. Cole outra.");
        return gravarComentario(arquivo, titulo, texto, "nova-chave");
      }
      throw e;
    });
  }

  function montarComentario(cartao) {
    var g = cartao.grafico;
    var aside = html("aside", { "class": "comentario" });
    var aba = html("button", { type: "button", "class": "comentario-aba" });
    aba.appendChild(icone(ICO_COMENTARIO));
    var rotAba = html("span", {});
    aba.appendChild(rotAba);
    var painel = html("div", { "class": "comentario-painel" });
    var topo = html("div", { "class": "comentario-topo" });
    topo.appendChild(html("span", { "class": "comentario-rot", texto: "Comentário" }));
    var fechar = html("button", { type: "button", "class": "comentario-fechar", title: "Recolher",
                                  "aria-label": "Recolher o comentário", texto: "›" });
    topo.appendChild(fechar);
    var leitura = html("div", { "class": "comentario-leitura" });
    var acoes = html("div", { "class": "comentario-acoes" });
    var btnEditar = html("button", { type: "button", "class": "btn" });
    acoes.appendChild(btnEditar);
    var edicao = html("div", { "class": "comentario-edicao", hidden: "" });
    var caixa = html("textarea", { rows: "8", placeholder: "Escreva o comentário. Linha em branco separa parágrafo; **assim** fica em negrito." });
    var botoes = html("div", { "class": "comentario-acoes" });
    var btnSalvar = html("button", { type: "button", "class": "btn btn-forte", texto: "Salvar" });
    var btnCancelar = html("button", { type: "button", "class": "btn", texto: "Cancelar" });
    var btnApagar = html("button", { type: "button", "class": "btn", texto: "Apagar" });
    botoes.appendChild(btnSalvar); botoes.appendChild(btnCancelar); botoes.appendChild(btnApagar);
    var aviso = html("p", { "class": "comentario-aviso" });
    edicao.appendChild(caixa); edicao.appendChild(botoes);
    painel.appendChild(topo); painel.appendChild(leitura); painel.appendChild(acoes);
    painel.appendChild(edicao); painel.appendChild(aviso);
    aside.appendChild(aba); aside.appendChild(painel);

    var atual = textoDoComentario(g);
    function mostrar() {
      leitura.innerHTML = "";
      paragrafos(atual, "comentario-texto").forEach(function (p) { leitura.appendChild(p); });
      leitura.hidden = !atual;
      btnEditar.textContent = atual ? "Editar" : "Escrever comentário";
      rotAba.textContent = atual ? "Comentário" : "Comentar";
      aba.title = atual ? "Mostrar o comentário" : "Escrever um comentário";
      aside.classList.toggle("vazio", !atual);
    }
    function abrir(sim) {
      aside.classList.toggle("aberto", sim);
      aba.setAttribute("aria-expanded", String(sim));
      desenhar(cartao, true);
    }
    function editar(sim) {
      edicao.hidden = !sim; acoes.hidden = sim; leitura.hidden = sim || !atual;
      if (sim) { caixa.value = atual; caixa.focus(); }
    }
    function salvar(texto) {
      texto = texto.replace(/\r/g, "").replace(/\n{3,}/g, "\n\n").trim();
      btnSalvar.disabled = btnApagar.disabled = true;
      aviso.textContent = "Gravando…";
      gravarComentario(g._comentarios, g.titulo, texto).then(function () {
        atual = texto;
        var todos = lerLocal(CHAVE_PEND, {});
        todos[g._comentarios + "|" + g.titulo] = { texto: texto, em: Date.now() };
        gravarLocal(CHAVE_PEND, todos);
        mostrar(); editar(false);
        aviso.textContent = "Gravado. Aparece para todos em cerca de um minuto.";
        if (!texto) abrir(false);
      }).catch(function (e) {
        aviso.textContent = e && e.message === "sem chave" ? "Sem a chave do GitHub, não dá para gravar."
          : "Não gravou: " + ((e && e.message) || "erro") + ". O texto continua na caixa.";
      }).then(function () { btnSalvar.disabled = btnApagar.disabled = false; });
    }
    aba.addEventListener("click", function () { abrir(true); if (!atual) editar(true); });
    fechar.addEventListener("click", function () { editar(false); aviso.textContent = ""; abrir(false); });
    btnEditar.addEventListener("click", function () { editar(true); });
    btnCancelar.addEventListener("click", function () { editar(false); aviso.textContent = ""; if (!atual) abrir(false); });
    btnSalvar.addEventListener("click", function () { salvar(caixa.value); });
    btnApagar.addEventListener("click", function () {
      if (atual && window.confirm("Apagar este comentário?")) salvar("");
      else if (!atual) { editar(false); abrir(false); }
    });
    mostrar();
    // nasce recolhido: fica só a aba (pedido dele); abre no clique
    var nasceAberto = false;
    aside.classList.toggle("aberto", nasceAberto);
    aba.setAttribute("aria-expanded", String(nasceAberto));
    return aside;
  }

  function montarComparador(g) {
    var lista = g.comunicados || [];
    var raiz = html("div", { "class": "comparador" });
    var escolhas = html("div", { "class": "comparador-escolhas" });
    function seletor(rotulo, padrao) {
      var sel = html("select", { "aria-label": rotulo });
      lista.slice().reverse().forEach(function (c) {
        var o = html("option", { value: c.data, texto: dataBR(c.data) });
        if (c.data === padrao) o.selected = true;
        sel.appendChild(o);
      });
      var rot = html("label", {});
      rot.appendChild(html("span", { texto: rotulo }));
      rot.appendChild(sel);
      escolhas.appendChild(rot);
      return sel;
    }
    var n = lista.length;
    // "padraoAnterior" (AAAA-MM-DD) abre o comparador num comunicado escolhido
    // pela análise; sem ele, no penúltimo
    var temPadrao = g.padraoAnterior && lista.some(function (c) { return c.data === g.padraoAnterior; });
    var selA = seletor("Comunicado anterior", temPadrao ? g.padraoAnterior
                       : n > 1 ? lista[n - 2].data : (lista[0] || {}).data);
    var selB = seletor("Comunicado novo", n ? lista[n - 1].data : null);
    var resumo = html("span", { "class": "comparador-resumo" });
    escolhas.appendChild(resumo);
    var texto = html("div", { "class": "comparador-texto" });
    var links = html("p", { "class": "comparador-links" });
    raiz.appendChild(escolhas);
    raiz.appendChild(texto);
    raiz.appendChild(links);

    function achar(d) { return lista.filter(function (c) { return c.data === d; })[0]; }
    function comparar() {
      var a = achar(selA.value), b = achar(selB.value);
      texto.innerHTML = "";
      links.innerHTML = "";
      if (!a || !b) return;
      var ops = diffPalavras(palavrasDe(a), palavrasDe(b));
      var p = html("p", {}), tirou = 0, pos = 0, atual = null, tipo = null;
      texto.appendChild(p);
      ops.forEach(function (op) {
        if (op[1] === "\n") {
          // fim de parágrafo do texto novo (ou dos dois); o fim de um
          // parágrafo que só existia no anterior não quebra a linha
          if (op[0] !== "-") { p = html("p", {}); texto.appendChild(p); atual = null; tipo = null; }
          return;
        }
        if (op[0] === "-") tirou++;
        if (op[0] === "+") pos++;
        if (op[0] !== tipo || !atual) {
          atual = op[0] === "=" ? html("span", {}) : html(op[0] === "-" ? "del" : "ins", {});
          p.appendChild(atual);
          tipo = op[0];
          if (atual.previousSibling) p.insertBefore(document.createTextNode(" "), atual);
        } else {
          atual.appendChild(document.createTextNode(" "));
        }
        atual.appendChild(document.createTextNode(op[1]));
      });
      [].slice.call(texto.querySelectorAll("p")).forEach(function (x) { if (!x.textContent) texto.removeChild(x); });
      resumo.textContent = a === b ? "É o mesmo comunicado"
        : tirou + (tirou === 1 ? " palavra saiu" : " palavras saíram") + ", " +
          pos + (pos === 1 ? " entrou" : " entraram");
      [[a, "anterior"], [b, "novo"]].forEach(function (x, k) {
        if (k) links.appendChild(document.createTextNode(" · "));
        links.appendChild(html("a", { href: x[0].url, target: "_blank", rel: "noopener noreferrer",
          texto: "Comunicado de " + dataBR(x[0].data) + " no site do " + (g.site || "Fed") }));
      });
    }
    selA.addEventListener("change", comparar);
    selB.addEventListener("change", comparar);
    comparar();
    return raiz;
  }

  function montarTabela(g) {
    var tab = html("table", { "class": "tabela" });
    var thead = html("thead", {});
    var tr = html("tr", {});
    (g.colunas || []).forEach(function (c) {
      tr.appendChild(html("th", { "class": c.num ? "num" : "", texto: c.rot }));
    });
    thead.appendChild(tr);
    tab.appendChild(thead);
    var tbody = html("tbody", {});
    (g.linhas || []).forEach(function (linha) {
      var l = html("tr", {});
      var corLinha = linha.length && linha.every(function (c) {
        return c && typeof c === "object" && c.cor && c.cor === linha[0].cor;
      }) ? linha[0].cor : null;
      if (corLinha) l.className = "linha-destaque";
      linha.forEach(function (cel, k) {
        var col = (g.colunas || [])[k] || {};
        var o = (cel && typeof cel === "object") ? cel : { t: cel };
        var td = html("td", { "class": (col.num ? "num " : "") + (o.forte ? "forte" : ""),
                              texto: o.t === null || o.t === undefined ? "—" : String(o.t) });
        if (o.cor) td.style.color = corNoTema(o.cor, PALETAS[tema()]);
        l.appendChild(td);
      });
      tbody.appendChild(l);
    });
    tab.appendChild(tbody);
    return tab;
  }

  function desenhar(cartao, forcar) {
    // cartão (ou seção) fechado mede zero: redesenha quando voltar a aparecer
    if (!cartao.frame.clientWidth) { cartao.chave = null; return; }
    var nomeLayout = cartao.frame.clientWidth < 700 || window.innerWidth < 700 ? "narrow" : "wide";
    var chave = nomeLayout + "|" + tema() + "|" + cartao.periodo + "|" + cartao.inicioIdx + "|" + cartao.fimIdx + "|" + cartao.variante +
                "|" + (cartao.ano || "") + "|" + (cartao.passo || "");
    if (!forcar && cartao.chave === chave) return;
    cartao.chave = chave;
    if (graficoDe(cartao).tipo === "comunicados") {
      // montado uma vez: as escolhas do leitor ficam no próprio DOM; com
      // variantes (um banco central por botão), remonta ao trocar de banco
      cartao.frame.style.aspectRatio = "";
      if (cartao.frame.firstChild && cartao.comparadorDe !== (cartao.variante || 0)) cartao.frame.innerHTML = "";
      cartao.comparadorDe = cartao.variante || 0;
      if (!cartao.frame.firstChild) cartao.frame.appendChild(montarComparador(graficoDe(cartao)));
      return;
    }
    if (graficoDe(cartao).tipo === "figura") {
      // Gráfico de outra fonte, como imagem: sem dado para redesenhar
      cartao.frame.style.aspectRatio = "";
      if (!cartao.frame.firstChild) {
        var gf = graficoDe(cartao);
        cartao.frame.appendChild(html("img", { "class": "figura-img", src: gf.imagem, alt: gf.titulo, loading: "lazy" }));
        if (gf.fonte) cartao.frame.appendChild(html("p", { "class": "cartao-figura-fonte", texto: "Fonte: " + gf.fonte }));
      }
      return;
    }
    if (graficoDe(cartao).tipo === "tabela") {
      // sem proporção fixa: a tabela tem a altura que o conteúdo pedir
      cartao.frame.style.aspectRatio = "";
      cartao.frame.innerHTML = "";
      cartao.frame.appendChild(montarTabela(graficoDe(cartao)));
      return;
    }
    var L = LAYOUTS[nomeLayout];
    var d = construir(cartao, L, tema());
    ligarHover(cartao, d);
    cartao.frame.style.aspectRatio = L.W + " / " + L.H;
    cartao.frame.innerHTML = "";
    cartao.frame.appendChild(d.svg);
  }

  // ---------- baixar ----------
  var FORMATOS = [
    { id: "png", nome: "PNG", nota: "sem perda, o mais nítido" },
    { id: "jpg", nome: "JPG", nota: "arquivo menor, para redes e WhatsApp" },
    { id: "pdf", nome: "PDF", nota: "para imprimir ou anexar" },
    { id: "svg", nome: "SVG", nota: "vetor editável (Illustrator/Figma)" }
  ];
  var tamanhoEscolhido = "slide";
  try { tamanhoEscolhido = localStorage.getItem("ftm_analises_tamanho") || "slide"; } catch (e) {}

  function tamanhoPorId(id) {
    return TAMANHOS.filter(function (t) { return t.id === id; })[0] || TAMANHOS[0];
  }
  function dimensoes(t) { return (t.layout.W * t.escala) + "×" + (t.layout.H * t.escala); }

  function menuBaixar(cartao) {
    var caixa = html("div", { "class": "baixar" });
    var botao = html("button", { type: "button", "class": "btn", "aria-haspopup": "menu", "aria-expanded": "false" });
    botao.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12M7 10l5 5 5-5M4 20h16"/></svg><span>Baixar</span>';
    var menu = html("div", { "class": "menu", role: "menu", hidden: "" });

    var rotTam = html("label", { "class": "menu-rotulo", texto: "Tamanho" });
    var sel = html("select", { "class": "menu-tamanho", "aria-label": "Tamanho da imagem" });
    TAMANHOS.forEach(function (t) {
      var o = html("option", { value: t.id, texto: t.nome + " · " + dimensoes(t) });
      if (t.id === tamanhoPorId(tamanhoEscolhido).id) o.selected = true;
      sel.appendChild(o);
    });
    sel.addEventListener("change", function () {
      tamanhoEscolhido = sel.value;
      try { localStorage.setItem("ftm_analises_tamanho", sel.value); } catch (e) {}
      document.querySelectorAll(".menu-tamanho").forEach(function (x) { x.value = sel.value; });
    });
    rotTam.appendChild(sel);
    menu.appendChild(rotTam);

    FORMATOS.forEach(function (f) {
      var b = html("button", { type: "button", role: "menuitem" });
      b.innerHTML = "Imagem (" + f.nome + ")<small>" + f.nota + ", no tema atual</small>";
      b.addEventListener("click", function () { fechar(); exportar(cartao, tamanhoPorId(sel.value), f.id); });
      menu.appendChild(b);
    });
    // Sem CSV: o dado fica para o assinante ver, não para baixar (pedido de 05/11/2026).

    function fechar() { menu.hidden = true; botao.setAttribute("aria-expanded", "false"); }
    botao.addEventListener("click", function (e) {
      e.stopPropagation();
      var abrir = menu.hidden;
      document.querySelectorAll(".menu").forEach(function (m) { m.hidden = true; });
      menu.hidden = !abrir;
      botao.setAttribute("aria-expanded", String(abrir));
    });
    document.addEventListener("click", function (e) { if (!caixa.contains(e.target)) fechar(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") fechar(); });
    caixa.appendChild(botao);
    caixa.appendChild(menu);
    return caixa;
  }

  function salvar(blob, nome) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url; a.download = nome;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
  }
  function nomeArquivo(cartao, ext, t) {
    var g = cartao.grafico;
    var recorte = g.variantes ? "-" + slug(g.variantes[cartao.variante || 0].rot) : "";
    return "ftm-" + g.id + recorte + (t && t.id !== "slide" ? "-" + t.id : "") + "." + ext;
  }
  function carregarImagem(src) {
    return new Promise(function (ok, erro) {
      var im = new Image();
      im.onload = function () { ok(im); };
      im.onerror = function () { erro(new Error("não carregou " + src.slice(0, 60))); };
      im.src = src;
    });
  }
  function serializar(svg) { return new XMLSerializer().serializeToString(svg); }

  // pintar: função opcional que desenha as anotações do visor por cima (ctx, escala)
  function exportar(cartao, t, formato, pintar) {
    if (formato === "svg") return baixarSVG(cartao, t);
    var nomeTema = tema(), L = t.layout, d = construir(cartao, L, nomeTema);
    var W = L.W * t.escala, H = L.H * t.escala;
    // o SVG é rasterizado já no tamanho final: texto e linhas saem nítidos
    d.svg.setAttribute("width", W); d.svg.setAttribute("height", H);
    Promise.all([
      carregarImagem("data:image/svg+xml;charset=utf-8," + encodeURIComponent(serializar(d.svg))),
      d.pal.fundo ? carregarImagem(d.pal.fundo) : Promise.resolve(null)
    ]).then(function (r) {
      var c = document.createElement("canvas");
      c.width = W; c.height = H;
      var x = c.getContext("2d");
      x.imageSmoothingEnabled = true; x.imageSmoothingQuality = "high";
      x.fillStyle = d.pal.bg; x.fillRect(0, 0, W, H);
      if (r[1]) {
        // fundo em "cover": preenche o quadro sem distorcer (recorta o excesso)
        var f = r[1], k = Math.max(W / f.naturalWidth, H / f.naturalHeight);
        var fw = f.naturalWidth * k, fh = f.naturalHeight * k;
        x.drawImage(f, (W - fw) / 2, (H - fh) / 2, fw, fh);
      }
      x.drawImage(r[0], 0, 0, W, H);
      if (pintar) pintar(x, t.escala);
      if (formato === "png") {
        c.toBlob(function (b) { salvar(b, nomeArquivo(cartao, "png", t)); }, "image/png");
      } else if (formato === "jpg") {
        c.toBlob(function (b) { salvar(b, nomeArquivo(cartao, "jpg", t)); }, "image/jpeg", 0.95);
      } else {
        c.toBlob(function (b) {
          b.arrayBuffer().then(function (buf) {
            salvar(pdfComJpeg(new Uint8Array(buf), W, H, L.W * 0.75, L.H * 0.75), nomeArquivo(cartao, "pdf", t));
          });
        }, "image/jpeg", 0.97);
      }
    }).catch(function (e) { alert("Não consegui gerar a imagem: " + e.message); });
  }

  // PDF de uma página com a imagem (JPEG) ocupando a página toda.
  // pw/ph em pontos: 1 px do layout = 0,75 pt (96 dpi), então 16:9 vira 1440×810 pt.
  function pdfComJpeg(jpeg, iw, ih, pw, ph) {
    var enc = new TextEncoder(), partes = [], tam = 0, offs = [];
    function add(x) { var b = typeof x === "string" ? enc.encode(x) : x; partes.push(b); tam += b.length; }
    function obj(n, corpo) { offs[n] = tam; add(n + " 0 obj\n" + corpo + "\nendobj\n"); }
    var conteudo = "q " + pw + " 0 0 " + ph + " 0 0 cm /Im0 Do Q";
    add("%PDF-1.4\n%\xE2\xE3\xCF\xD3\n");
    obj(1, "<< /Type /Catalog /Pages 2 0 R >>");
    obj(2, "<< /Type /Pages /Kids [3 0 R] /Count 1 >>");
    obj(3, "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 " + pw + " " + ph + "] " +
      "/Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>");
    offs[4] = tam;
    add("4 0 obj\n<< /Type /XObject /Subtype /Image /Width " + iw + " /Height " + ih +
      " /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length " + jpeg.length + " >>\nstream\n");
    add(jpeg);
    add("\nendstream\nendobj\n");
    obj(5, "<< /Length " + conteudo.length + " >>\nstream\n" + conteudo + "\nendstream");
    var xref = tam, linhas = "xref\n0 6\n0000000000 65535 f \n";
    for (var i = 1; i <= 5; i++) linhas += String(offs[i]).padStart(10, "0") + " 00000 n \n";
    add(linhas + "trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n" + xref + "\n%%EOF\n");
    return new Blob(partes, { type: "application/pdf" });
  }

  function baixarSVG(cartao, t) {
    var L = t.layout, d = construir(cartao, L, tema());
    d.svg.insertBefore(el("rect", { x: 0, y: 0, width: L.W, height: L.H, fill: d.pal.bg }), d.svg.firstChild);
    salvar(new Blob([serializar(d.svg)], { type: "image/svg+xml" }), nomeArquivo(cartao, "svg", t));
  }

  function baixarCSV(cartao) {
    // toda série desenhada entra, inclusive a que não aparece na legenda: sem
    // legenda é decisão de leitura do gráfico, não de exportação do dado
    // (linha única num cartão de uma série só). Nome repetido vira "nome (2)".
    var g = graficoDe(cartao);
    if (g.tipo === "mapa") {
      return salvar(new Blob(["\ufeff" + ["item;pct_do_pais;mil_barris_dia"].concat((g.bolhas || []).map(function (b) {
        return b.nome.replace(/;/g, ",") + ";" + String(b.pct).replace(".", ",") + ";" + b.kbd;
      })).join("\r\n")], { type: "text/csv;charset=utf-8" }), nomeArquivo(cartao, "csv"));
    }
    if (g.tipo === "estados") {
      return salvar(new Blob(["\ufeff" + ["uf;rotulo;descricao"].concat((g.estados || []).map(function (e) {
        return [e.uf, e.rot || "", e.dica || ""].map(function (x) { return String(x).replace(/;/g, ","); }).join(";");
      })).join("\r\n")], { type: "text/csv;charset=utf-8" }), nomeArquivo(cartao, "csv"));
    }
    if (g.tipo === "dispersao") {
      var gd = quadroDispersao(cartao);
      return salvar(new Blob(["\ufeff" + ["item;x;y;y_ate"].concat((gd.pontos || []).map(function (q) {
        return [q.n || q.rot || "", q.x, q.y, q.ate === undefined ? "" : q.ate].map(function (v) {
          return String(v).replace(".", ",").replace(/;/g, ","); }).join(";");
      })).join("\r\n")], { type: "text/csv;charset=utf-8" }), nomeArquivo(cartao, "csv"));
    }
    if (g.tipo === "hemiciclo") {
      return salvar(new Blob(["\ufeff" + ["grupo;cadeiras"].concat((g.grupos || []).map(function (gr) {
        return gr.nome.replace(/;/g, ",") + ";" + gr.n;
      })).join("\r\n")], { type: "text/csv;charset=utf-8" }), nomeArquivo(cartao, "csv"));
    }
    if (g.tipo === "distritos") {
      var letras = Object.keys(g.partidos), lin = [["mapa", "distrito"].concat(letras.map(function (a) {
        return g.partidos[a].nome; })).concat(["vencedor"]).join(";")];
      g.paineis.forEach(function (pn) {
        var r = contarDistritos(g, pn);
        Object.keys(r.cont).sort().forEach(function (d, n) {
          lin.push([pn.rot, n + 1].concat(letras.map(function (a) { return r.cont[d][a] || 0; }))
                   .concat([g.partidos[r.venc[d]].nome]).join(";"));
        });
      });
      return salvar(new Blob(["\ufeff" + lin.join("\r\n")], { type: "text/csv;charset=utf-8" }), nomeArquivo(cartao, "csv"));
    }
    if (g.painel) {
      var cabP = g.painel === "colunas" || g.painel === "pontos" ? [] : [["item"].concat(g.painel === "pares" ? g.colunas : ["valor"])];
      var lsP = cabP.concat(linhasDoPainel(g)).map(function (l) {
        return l.map(function (x) { return String(x).replace(/;/g, ",").replace(/^(-?\d+)\.(\d+)$/, "$1,$2"); }).join(";");
      });
      return salvar(new Blob(["\ufeff" + lsP.join("\r\n")], { type: "text/csv;charset=utf-8" }), nomeArquivo(cartao, "csv"));
    }
    if (g.tipo === "ranking") {
      return salvar(new Blob(["\ufeff" + ["item;valor"].concat((g.itens || []).map(function (it) {
        return it[0].replace(/;/g, ",") + ";" + String(it[1]).replace(".", ",");
      })).join("\r\n")], { type: "text/csv;charset=utf-8" }), nomeArquivo(cartao, "csv"));
    }
    if (g.tipo === "tabela") {
      var cab = (g.colunas || []).map(function (c) { return c.rot.replace(/;/g, ","); });
      var corpo = (g.linhas || []).map(function (l) {
        return l.map(function (cel) {
          var o = (cel && typeof cel === "object") ? cel : { t: cel };
          return String(o.t === null || o.t === undefined ? "" : o.t).replace(/;/g, ",");
        }).join(";");
      });
      return salvar(new Blob(["\ufeff" + [cab.join(";")].concat(corpo).join("\r\n")],
                             { type: "text/csv;charset=utf-8" }), nomeArquivo(cartao, "csv"));
    }
    // a faixa vira duas colunas, mínimo e máximo
    var cols = [];
    g.series.forEach(function (s) {
      if (s.tipo !== "faixa") return cols.push(s);
      cols.push({ nome: s.nome + " (mínimo)", dados: s.dados.map(function (d) { return [d[0], d[1]]; }) });
      cols.push({ nome: s.nome + " (máximo)", dados: s.dados.map(function (d) { return [d[0], d[2]]; }) });
    });
    var meses = {};
    cols.forEach(function (s) { s.dados.forEach(function (d) { meses[d[0]] = true; }); });
    var mapas = cols.map(function (s) { return s.dados.reduce(function (o, d) { o[d[0]] = d[1]; return o; }, {}); });
    var nomes = cols.map(function (s, k) {
      var n = s.nome.replace(/;/g, ",");
      return cols.filter(function (t, j) { return j < k && t.nome === s.nome; }).length ? n + " (2)" : n;
    });
    var linhas = [(g.categorias ? "faixa" : g.intradiario ? "hora" : g.diario ? "data" : "mes") + ";" + nomes.join(";")];
    Object.keys(meses).sort().forEach(function (m) {
      linhas.push((g.categorias ? g.categorias[+m] : m) + ";" + mapas.map(function (mp) {
        return mp[m] === undefined ? "" : String(mp[m]).replace(".", ",");
      }).join(";"));
    });
    salvar(new Blob(["﻿" + linhas.join("\r\n")], { type: "text/csv;charset=utf-8" }), nomeArquivo(cartao, "csv"));
  }

  // ---------- tema ----------
  function alternarTema() {
    var novo = tema() === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", novo);
    try { localStorage.setItem("ftm_analises_tema", novo); } catch (e) {}
    cartoes.forEach(function (c) { desenhar(c, true); });
    if (visor && !visor.box.hidden) pintarVisor();
    repintarApresentacao(null, false);
  }

  // ---------- carga ----------
  function carregarLogo() {
    return fetch("assets/logo-ftm.svg").then(function (r) { return r.text(); }).then(function (txt) {
      var raiz = new DOMParser().parseFromString(txt, "image/svg+xml").documentElement;
      var vb = raiz.getAttribute("viewBox").split(/\s+/).map(Number);
      var nos = [];
      Array.prototype.forEach.call(raiz.childNodes, function (n) {
        if (n.nodeType !== 1 || n.nodeName === "style") return;
        var c = document.importNode(n, true);
        c.querySelectorAll ? c.querySelectorAll("[class]").forEach(function (x) { x.removeAttribute("class"); }) : null;
        nos.push(c);
      });
      logoSvg = { viewBox: vb.join(" "), razao: vb[3] / vb[2], nos: nos };
      ["logo-topo", "logo-gate"].forEach(function (id) {
        var alvo = document.getElementById(id);
        if (!alvo || alvo.firstChild) return;
        var s = el("svg", { viewBox: logoSvg.viewBox, "aria-hidden": "true" });
        var gg = el("g", { fill: "currentColor" });
        nos.forEach(function (n) { gg.appendChild(n.cloneNode(true)); });
        s.appendChild(gg);
        alvo.appendChild(s);
      });
    }).catch(function () {});
  }

  function rotuloNav(sec, g) {
    // o menu inteiro já está dentro de "IPCA": repetir o prefixo em cada linha
    // só faz o texto quebrar em três linhas na barra lateral
    var t = g.titulo.replace(/^IPCA: /, "");
    // dois gráficos com o mesmo título na mesma seção (contribuição em 12 e em
    // 3 meses) só se distinguem pelo fim do subtítulo ("... em 12 meses")
    var repetido = sec.graficos.filter(function (o) { return o.titulo === g.titulo; }).length > 1;
    if (!repetido || !g.subtitulo) return t;
    return t + " (" + g.subtitulo.split(";")[0].trim().split(" ").slice(-2).join(" ") + ")";
  }

  // O índice é uma lista, não um acordeão: assuntos, e sob o que está na tela
  // as seções dele. Nada retrátil — num relatório, abrir aba para descobrir o
  // que tem dentro é atrito. Clicar em outro assunto TROCA a página: um por
  // vez, porque empilhar três análises numa rolagem só perde o leitor.
  function montarNav(lista, host, atual) {
    host.innerHTML = "";
    if (COM_INICIO) {
      var ini = html("a", { "class": "nav-assunto nav-inicio" + (atual === -1 ? " atual" : ""), href: "#" });
      ini.appendChild(html("span", { texto: "Início" }));
      ini.appendChild(html("span", { "class": "nav-conta", texto: lista.length + " análises" }));
      ini.addEventListener("click", function (ev) { ev.preventDefault(); fecharIndice(); irInicio(); });
      host.appendChild(ini);
    }
    lista.forEach(function (dados, i) {
      // "grupo" junta assuntos da mesma família (as análises de cenário, uma
      // por data) sob um cabeçalho no índice
      if (dados.grupo && (i === 0 || lista[i - 1].grupo !== dados.grupo)) {
        host.appendChild(html("p", { "class": "nav-grupo" + (dados.emProducao ? " em-producao" : ""),
                                     texto: dados.grupo }));
      }
      var total = dados.secoes.reduce(function (n, sec) { return n + sec.graficos.length; }, 0);
      var linha = html("a", {
        "class": "nav-assunto" + (i === atual ? " atual" : "") + (dados.emProducao ? " em-producao" : "") +
                 (dados.ultimoFeito ? " ultimo-feito" : ""),
        href: "#" + idAssunto(dados)
      });
      linha.appendChild(html("span", { texto: dados.assunto }));
      if (dados.ultimoFeito) linha.appendChild(html("span", { "class": "selo-producao selo-ultimo", texto: "Mais recente" }));
      linha.appendChild(html("span", { "class": "nav-conta", texto: total + " gráficos" }));
      linha.addEventListener("click", function (ev) {
        ev.preventDefault();
        if (i === atual) { fecharIndice(); irPara(idAssunto(dados)); }
        else mostrar(i);
      });
      host.appendChild(linha);

      if (i !== atual) return;
      dados.secoes.forEach(function (sec, k) {
        if (!sec.titulo) return;          // seção sem título não vira linha do índice
        var destino = "secao-" + slug(dados.assunto) + "-" + k;
        var a = html("a", { "class": "nav-secao", href: "#" + destino, texto: sec.titulo });
        a.addEventListener("click", function (ev) {
          ev.preventDefault();
          fecharIndice();
          irPara(destino);
        });
        host.appendChild(a);
      });
    });
  }

  // ---------- notas de margem ----------
  //
  // Cada nota vai para a altura do trecho que a cita. Isso não dá para fazer
  // em CSS: depende de onde a palavra caiu depois de quebrar a linha, o que
  // só se sabe com o layout pronto. Daí ser recalculado aqui, e de novo a
  // cada redimensionamento.
  //
  // Abaixo de 1500px as notas voltam ao fluxo (o CSS cuida disso) e esta
  // função não mexe em nada: na coluna estreita não há margem para ocupar.
  var secoesComNotas = [];
  function posicionarNotas(secoes) {
    if (!window.matchMedia || !window.matchMedia("(min-width: 1500px)").matches) {
      (secoes || []).forEach(function (secao) {
        [].forEach.call(secao.querySelectorAll(".nota-margem"), function (n) {
          n.style.top = "";
        });
      });
      return;
    }
    (secoes || []).forEach(function (secao) {
      var base = secao.getBoundingClientRect().top;
      // A ordem na margem é a da CITAÇÃO, não a da declaração no arquivo de
      // texto. Sem isto, declarar as fontes numa ordem e citá-las em outra
      // empurrava cada nota para longe do trecho dela.
      var fila = [].map.call(secao.querySelectorAll(".nota-margem"), function (nota) {
        var id = nota.getAttribute("data-fonte");
        var alvo = id && secao.querySelector('.cita[data-fonte="' + id + '"]');
        return {
          nota: nota,
          // sem citação no texto, a nota vai para o fim da fila
          alvo: alvo ? alvo.getBoundingClientRect().top - base : Infinity
        };
      });
      fila.sort(function (a, b) { return a.alvo - b.alvo; });
      var piso = 0;                       // onde a nota anterior terminou
      fila.forEach(function (item) {
        var topo = Math.max(item.alvo === Infinity ? piso : item.alvo, piso);
        item.nota.style.top = topo + "px";
        piso = topo + item.nota.offsetHeight + 12;
      });
    });
  }

  // Passar o mouse num dos dois acende o outro: é o que confirma ao leitor
  // qual fonte pertence a qual trecho quando há várias por perto.
  function ligarRealce(raiz) {
    raiz.addEventListener("mouseover", function (ev) {
      var alvo = ev.target.closest && ev.target.closest(".cita, .nota-margem");
      if (!alvo) return;
      var id = alvo.getAttribute("data-fonte");
      if (!id) return;
      [].forEach.call(raiz.querySelectorAll('[data-fonte="' + id + '"]'),
        function (n) { n.classList.add("aceso"); });
    });
    raiz.addEventListener("mouseout", function () {
      [].forEach.call(raiz.querySelectorAll(".aceso"),
        function (n) { n.classList.remove("aceso"); });
    });
  }

  function fecharIndice() {
    var d = document.querySelector(".indice");
    if (d) d.open = false;
  }

  // Link do menu para um gráfico dentro de categoria, seção ou cartão fechado:
  // abre tudo que estiver no caminho antes de rolar até lá.
  function irPara(id) {
    var alvo = document.getElementById(id);
    if (!alvo) return;
    for (var n = alvo; n; n = n.parentElement) if (n.tagName === "DETAILS") n.open = true;
    cartoes.forEach(function (c) { desenhar(c, false); });
    alvo.scrollIntoView({ block: "start" });
    try { history.replaceState(null, "", "#" + id); } catch (e) {}
  }

  function idAssunto(dados) { return "assunto-" + slug(dados.assunto); }
  function slug(t) {
    return t.toLowerCase().replace(/%/g, "pct").normalize("NFD").replace(/[̀-ͯ]/g, "")
      .replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "");
  }

  // "2026-09-25" vira "25/09/2026"; "2026-09", "setembro de 2026" — quem manda
  // é a precisão do dado (o FRED é diário, o IPCA é mensal).
  function rotuloRef(ref) {
    var p = ref.split("-");
    return p.length > 2 ? p[2] + "/" + p[1] + "/" + p[0] : rotuloMesLongo(idxMes(ref)).toLowerCase();
  }
  function montarRodape(lista) {
    var rodape = document.getElementById("rodape");
    rodape.innerHTML = "";
    lista.forEach(function (dados) {
      if (dados.marca === "missao" && dados.assinatura) {
        var faixa = html("div", { "class": "missao-rodape" });
        faixa.appendChild(html("span", { texto: dados.assinatura }));
        faixa.appendChild(html("img", { src: "assets/missao/logo-missao.png", alt: "Missão Global" }));
        rodape.appendChild(faixa);
      }
      var at = dados.atualizado.split("-");
      rodape.appendChild(html("p", { style: "margin:0 0 6px",
        texto: dados.assunto + " até " + rotuloRef(dados.referencia) +
               ", atualizado em " + at[2] + "/" + at[1] + "/" + at[0] + ". Fonte: " + dados.fonte + "." }));
    });
  }

  // Dois formatos, e a escolha é do arquivo de dados.
  //
  // O padrão é o índice retrátil: assunto > seções > gráficos, tudo fechado, a
  // tela inicial é o sumário. Serve a um painel, onde o leitor sabe o que
  // procura e não quer ler nada.
  //
  // `"formato": "artigo"` monta a mesma árvore aberta e sem setas, como um
  // texto: título, lede, e cada seção com a sua prosa e os gráficos dela no
  // meio. Serve a uma análise, onde o leitor precisa ser levado na ordem e
  // obrigá-lo a abrir capítulo é atrito. Os cartões continuam retráteis, mas
  // nascem abertos.
  // ---------- mudar os gráficos de lugar ----------
  // Só nos assuntos com "reordenar" no JSON (hoje, o Missão Global Miami). A
  // ordem é uma lista de ids de gráfico num arquivo do repositório, gravado
  // pela mesma chave do GitHub dos comentários, e vale para todos. Cada seção
  // anda inteira (título e gráfico); a divisória de "parte" fica no alto. Os
  // gráficos que o arquivo não cita (novos) ficam no fim, na ordem do JSON.
  var CHAVE_ORDEM = "ftm_analises_ordem_pendente";

  function gravarArquivo(arquivo, conteudo, mensagem, tentativa) {
    var token = chaveGitHub(tentativa === "nova-chave");
    if (!token) return Promise.reject(new Error("sem chave"));
    var url = "https://api.github.com/repos/" + REPO + "/contents/" + arquivo;
    var cab = { Authorization: "Bearer " + token, Accept: "application/vnd.github+json" };
    return fetch(url + "?ref=" + RAMO + "&t=" + Date.now(), { headers: cab, cache: "no-store" }).then(function (r) {
      if (r.status === 401 || r.status === 403) throw { chave: true };
      if (r.status === 404) return null;
      if (!r.ok) throw new Error("GitHub respondeu " + r.status);
      return r.json().then(function (j) { return j.sha; });
    }).then(function (sha) {
      var corpo = { message: mensagem, content: textoParaB64(conteudo), branch: RAMO };
      if (sha) corpo.sha = sha;
      return fetch(url, { method: "PUT", headers: cab, body: JSON.stringify(corpo) });
    }).then(function (r) {
      if (r.status === 401 || r.status === 403) throw { chave: true };
      if ((r.status === 409 || r.status === 422) && !tentativa) return gravarArquivo(arquivo, conteudo, mensagem, "de-novo");
      if (!r.ok) throw new Error("GitHub respondeu " + r.status);
    }).catch(function (e) {
      if (e && e.chave && tentativa !== "nova-chave") {
        window.alert("A chave do GitHub não foi aceita. Cole outra.");
        return gravarArquivo(arquivo, conteudo, mensagem, "nova-chave");
      }
      throw e;
    });
  }

  function ligarReordenar(art, arquivo, assunto) {
    function idDe(sec) { var c = sec.querySelector(".card"); return c ? c.id : null; }
    var secoes = [].slice.call(art.children).filter(function (el) {
      return el.classList.contains("artigo-secao") && idDe(el);
    });
    if (secoes.length < 2) return;
    var porId = {}, original = secoes.map(idDe);
    secoes.forEach(function (sec) { porId[idDe(sec)] = sec; });
    // uma marca invisível no lugar de cada seção: as vagas não mudam, só quem as ocupa
    var vagas = secoes.map(function (sec) {
      var m = document.createComment("vaga");
      art.insertBefore(m, sec);
      return m;
    });
    var gravada = original.slice(), atual = original.slice();

    var barra = html("div", { "class": "ordem-barra", hidden: "" });
    var aviso = html("span", { "class": "ordem-aviso", texto: "A ordem dos gráficos mudou." });
    var btnGravar = html("button", { type: "button", "class": "btn btn-forte", texto: "Gravar ordem" });
    var btnDesfazer = html("button", { type: "button", "class": "btn", texto: "Desfazer" });
    barra.appendChild(aviso); barra.appendChild(btnGravar); barra.appendChild(btnDesfazer);
    art.insertBefore(barra, vagas[0]);

    function completar(lista) {
      var fora = (lista || []).filter(function (id, i, l) { return porId[id] && l.indexOf(id) === i; });
      // gráfico que a ordem gravada não conhece (entrou depois) fica logo
      // depois do vizinho que o precede na ordem do arquivo, e não no fim
      original.forEach(function (id, k) {
        if (fora.indexOf(id) >= 0) return;
        var j = k - 1;
        while (j >= 0 && fora.indexOf(original[j]) < 0) j--;
        fora.splice(j < 0 ? 0 : fora.indexOf(original[j]) + 1, 0, id);
      });
      return fora;
    }
    function igual(a, b) { return a.join("|") === b.join("|"); }
    function atualizarBarra(msg) {
      var mudou = !igual(atual, gravada);
      barra.hidden = !mudou && !msg;
      btnGravar.hidden = btnDesfazer.hidden = !mudou;
      aviso.textContent = msg || "A ordem dos gráficos mudou.";
    }
    function aplicar(lista) {
      atual = completar(lista);
      atual.forEach(function (id, i) { art.insertBefore(porId[id], vagas[i].nextSibling); });
      // a primeira vaga leva o título da seção que chegou nela; o espaçamento
      // de "sem título" vale para onde a seção estiver
      atualizarBarra();
    }
    function mover(id, destino) {
      var lista = atual.slice(), de = lista.indexOf(id);
      if (de < 0 || destino < 0 || destino >= lista.length || destino === de) return;
      lista.splice(de, 1);
      lista.splice(destino, 0, id);
      aplicar(lista);
      porId[id].scrollIntoView({ block: "nearest" });
    }

    // os controles de cada seção: subir, descer e a alça de arrastar
    var arrastado = null;
    secoes.forEach(function (sec) {
      var id = idDe(sec);
      var ctl = html("div", { "class": "ordem-controles" });
      var alca = html("span", { "class": "ordem-alca", title: "Arraste para mudar o gráfico de lugar",
                                 texto: "\u2807 Mover" });
      var sobe = html("button", { type: "button", "class": "btn", title: "Subir este gráfico", texto: "\u2191 Subir" });
      var desce = html("button", { type: "button", "class": "btn", title: "Descer este gráfico", texto: "\u2193 Descer" });
      sobe.addEventListener("click", function () { mover(id, atual.indexOf(id) - 1); });
      desce.addEventListener("click", function () { mover(id, atual.indexOf(id) + 1); });
      ctl.appendChild(alca); ctl.appendChild(sobe); ctl.appendChild(desce);
      sec.insertBefore(ctl, sec.firstChild);

      // arrastar com eventos de ponteiro (mouse, caneta e dedo), sem o
      // arrastar nativo do navegador, que não existe no toque
      alca.addEventListener("pointerdown", function (e) {
        if (e.button !== undefined && e.button !== 0) return;
        e.preventDefault();
        arrastado = { id: id, alvo: null, lado: null };
        sec.classList.add("arrastando");
        try { alca.setPointerCapture(e.pointerId); } catch (x) {}
      });
      alca.addEventListener("pointermove", function (e) {
        if (!arrastado) return;
        secoes.forEach(function (s2) { s2.classList.remove("alvo-antes", "alvo-depois"); });
        var sob = document.elementFromPoint(e.clientX, e.clientY);
        var alvo = sob && sob.closest ? sob.closest(".artigo-secao") : null;
        if (!alvo || secoes.indexOf(alvo) < 0 || alvo === sec) { arrastado.alvo = null; return; }
        var r = alvo.getBoundingClientRect();
        arrastado.alvo = idDe(alvo);
        arrastado.lado = e.clientY < r.top + r.height / 2 ? "antes" : "depois";
        alvo.classList.add(arrastado.lado === "antes" ? "alvo-antes" : "alvo-depois");
        // perto da borda da janela, a página rola sozinha
        if (e.clientY < 60) window.scrollBy(0, -24);
        else if (e.clientY > window.innerHeight - 60) window.scrollBy(0, 24);
      });
      function soltar() {
        if (!arrastado) return;
        var a = arrastado;
        arrastado = null;
        secoes.forEach(function (s2) { s2.classList.remove("arrastando", "alvo-antes", "alvo-depois"); });
        if (!a.alvo) return;
        var lista = atual.filter(function (x) { return x !== a.id; });
        lista.splice(lista.indexOf(a.alvo) + (a.lado === "depois" ? 1 : 0), 0, a.id);
        aplicar(lista);
      }
      alca.addEventListener("pointerup", soltar);
      alca.addEventListener("pointercancel", function () { arrastado = null; soltar(); });
    });

    btnDesfazer.addEventListener("click", function () { aplicar(gravada); });
    btnGravar.addEventListener("click", function () {
      var lista = atual.slice();
      btnGravar.disabled = btnDesfazer.disabled = true;
      aviso.textContent = "Gravando…";
      gravarArquivo(arquivo, JSON.stringify({ assunto: assunto, ordem: lista }, null, 2) + "\n",
                    "Ordem dos gráficos: " + assunto).then(function () {
        gravada = lista;
        var todas = lerLocal(CHAVE_ORDEM, {});
        todas[arquivo] = { ordem: lista, em: Date.now() };
        gravarLocal(CHAVE_ORDEM, todas);
        atualizarBarra("Ordem gravada. Aparece para todos em cerca de um minuto.");
      }).catch(function (e) {
        atualizarBarra(e && e.message === "sem chave" ? "Sem a chave do GitHub, não dá para gravar."
          : "Não gravou: " + ((e && e.message) || "erro") + ".");
      }).then(function () { btnGravar.disabled = btnDesfazer.disabled = false; });
    });

    // a ordem gravada; logo depois de gravar, o arquivo no ar ainda pode ser o
    // antigo (o Pages leva um minuto): vale a gravada aqui por até uma hora
    fetch(arquivo + "?t=" + Date.now(), { cache: "no-store" }).then(function (r) {
      return r.ok ? r.json() : null;
    }).catch(function () { return null; }).then(function (j) {
      var lista = j && j.ordem, pend = lerLocal(CHAVE_ORDEM, {})[arquivo];
      if (pend && Date.now() - pend.em < 60 * 60 * 1000 && !(lista && igual(lista, pend.ordem))) lista = pend.ordem;
      if (lista) { gravada = completar(lista); aplicar(gravada); }
    });
  }

  function montarArtigo(dados, host) {
    var art = html("article", { "class": "artigo", id: idAssunto(dados) });
    ligarRealce(art);
    // a capa do evento (a arte dos slides) antes de tudo
    if (dados.marca === "missao" && dados.capa) {
      var capa = html("figure", { "class": "missao-capa" });
      capa.appendChild(html("img", { src: dados.capa, alt: dados.assunto }));
      art.appendChild(capa);
    }
    if (dados.emProducao) {
      // a faixa deixa claro, já no topo, que a análise ainda não foi liberada
      var faixa = html("p", { "class": "artigo-producao" });
      faixa.appendChild(html("span", { "class": "selo-producao", texto: "Em produção" }));
      faixa.appendChild(html("span", { texto: "Ainda não liberada aos assinantes. Só os administradores veem esta análise." }));
      art.appendChild(faixa);
    } else if (dados.grupo) art.appendChild(html("p", { "class": "artigo-grupo", texto: dados.grupo }));
    art.appendChild(html("h2", { "class": "artigo-titulo", texto: dados.assunto }));
    paragrafos(dados.apresentacao, "artigo-lede").forEach(function (p) {
      art.appendChild(p);
    });

    var aDesenhar = [], comNotas = [];
    dados.secoes.forEach(function (sec, k) {
      // Seção sem título é legítima: a primeira costuma continuar o título
      // do assunto, e repetir um cabeçalho ali só empurra o texto para baixo.
      // "parte": divisória grande (EUA e mundo, Brasil) antes da seção
      if (sec.parte) {
        var parte = html("div", { "class": "artigo-parte", id: "parte-" + slug(dados.assunto) + "-" + k });
        parte.appendChild(html("span", { texto: sec.parte }));
        art.appendChild(parte);
      }
      var secao = html("section", {
        "class": "artigo-secao" + (sec.titulo ? "" : " sem-titulo"),
        id: "secao-" + slug(dados.assunto) + "-" + k
      });
      if (sec.titulo) {
        secao.appendChild(html("h3", { "class": "artigo-secao-titulo", texto: sec.titulo }));
      }
      // As fontes da seção vão para a margem esquerda em tela larga e viram
      // uma linha discreta embaixo do título em tela estreita. Ficam fora do
      // texto de propósito: quem lê não tropeça nelas, e quem quer conferir
      // acha sem caçar.
      var notas = (sec.fontes || []).map(function (f) {
        var nota = html("aside", { "class": "nota-margem", "data-fonte": f.id || "" });
        var item = f.url
          ? html("a", { href: f.url, target: "_blank", rel: "noopener noreferrer", texto: f.rot })
          : html("span", { texto: f.rot });
        nota.appendChild(item);
        return nota;
      });
      blocos(sec.texto, "artigo-texto", sec.figuras).forEach(function (p) {
        secao.appendChild(p);
      });
      sec.graficos.forEach(function (g) {
        if (!g.foto) g.fonte = g.fonte || dados.fonte;      // foto não tem fonte
        if (dados.marca === "missao") clarearLinhasAzuis(g);
        // o mapa dos estados vem uma vez só, no topo do arquivo
        if (g.tipo === "estados" && !g.formas) g.formas = dados.formas;
        g._comentarios = dados.comentarios || null;
        var c = criarCartao(g);
        c.raiz.open = true;
        cartoes.push(c);
        aDesenhar.push(c);
        secao.appendChild(c.raiz);
      });
      // as notas entram por último para ficarem por cima na pilha
      notas.forEach(function (n) { secao.appendChild(n); });
      if (notas.length) comNotas.push(secao);
      art.appendChild(secao);
    });

    host.appendChild(art);
    if (dados.reordenar) ligarReordenar(art, dados.reordenar, dados.assunto);
    // No quadro seguinte, não agora: desenhar() desiste se o frame ainda tem
    // largura zero (veja o clientWidth lá embaixo), e logo depois do
    // appendChild o navegador pode não ter feito o layout. Com o rAF o
    // desenho acontece depois dele. As notas de margem vêm depois dos
    // gráficos pelo mesmo motivo, e porque o gráfico muda a altura da seção.
    // Um gráfico que falha não pode levar junto os outros nem as notas: sem o
    // posicionarNotas, as notas de uma seção ficam todas no mesmo ponto da
    // margem, uma por cima da outra.
    var pintar = function () {
      aDesenhar.forEach(function (c) {
        try { desenhar(c, true); } catch (e) { if (window.console) console.error("gráfico " + (c.grafico && c.grafico.id), e); }
      });
      posicionarNotas(comNotas);
    };
    if (window.requestAnimationFrame) window.requestAnimationFrame(pintar);
    else setTimeout(pintar, 0);
    secoesComNotas = comNotas;
    // A altura do texto muda depois do primeiro desenho (a fonte da web chega,
    // um gráfico termina de montar) sem que a janela mude de tamanho; as notas
    // seguem o trecho citado mesmo assim.
    if (comNotas.length) {
      var reposicionar = function () {
        if (secoesComNotas === comNotas) posicionarNotas(comNotas);
      };
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(reposicionar);
      if (window.ResizeObserver) {
        var quadro = 0;
        new ResizeObserver(function (_, obs) {
          if (!art.isConnected) { obs.disconnect(); return; }
          cancelAnimationFrame(quadro);
          quadro = requestAnimationFrame(reposicionar);
        }).observe(art);
      }
    }
  }

  // Monta um assunto inteiro na página: assunto > seções > gráficos, tudo
  // fechado — a página inicial é o índice.
  // Com um assunto por página, nada nasce fechado: a antiga tela de sumário
  // existia porque os três dividiam a mesma rolagem, e agora quem faz esse
  // papel é o índice da barra de cima. O <details> fica, porque o leitor pode
  // querer recolher uma seção, mas o padrão é aberto.
  function montarAssunto(dados, host) {
    if (dados.formato === "artigo") return montarArtigo(dados, host);
    var cat = html("details", { "class": "categoria", id: idAssunto(dados), open: "" });
    var rotulo = html("summary", { "class": "categoria-rotulo" });
    rotulo.appendChild(seta());
    rotulo.appendChild(html("span", { texto: dados.assunto }));
    cat.appendChild(rotulo);
    var aDesenhar = [];
    paragrafos(dados.apresentacao, "apresentacao").forEach(function (p) {
      cat.appendChild(p);
    });

    dados.secoes.forEach(function (sec, k) {
      var secao = html("details", {
        "class": "secao", id: "secao-" + slug(dados.assunto) + "-" + k, open: ""
      });
      var rotuloSecao = html("summary", { "class": "secao-rotulo" });
      rotuloSecao.appendChild(seta());
      rotuloSecao.appendChild(html("span", { texto: sec.titulo }));
      secao.appendChild(rotuloSecao);
      // O texto da seção é onde mora a análise: fica entre o título e os
      // gráficos, e some junto com eles quando a seção está fechada.
      paragrafos(sec.texto, "secao-texto").forEach(function (p) {
        secao.appendChild(p);
      });

      var listaGraficos = html("div", { "class": "secao-graficos" });
      var daSecao = [];
      sec.graficos.forEach(function (g) {
        if (!g.foto) g.fonte = g.fonte || dados.fonte;      // foto não tem fonte
        if (dados.marca === "missao") clarearLinhasAzuis(g);
        // o mapa dos estados vem uma vez só, no topo do arquivo
        if (g.tipo === "estados" && !g.formas) g.formas = dados.formas;
        g._comentarios = dados.comentarios || null;
        var c = criarCartao(g);
        c.raiz.open = true;
        cartoes.push(c);
        daSecao.push(c);
        aDesenhar.push(c);
        listaGraficos.appendChild(c.raiz);
      });
      secao.appendChild(listaGraficos);
      secao.addEventListener("toggle", function () {
        if (secao.open) daSecao.forEach(function (c) { desenhar(c, true); });
      });
      cat.appendChild(secao);
    });
    host.appendChild(cat);
    // Como no artigo: no quadro seguinte, quando o layout já aconteceu.
    var pintar = function () { aDesenhar.forEach(function (c) { desenhar(c, true); }); };
    if (window.requestAnimationFrame) window.requestAnimationFrame(pintar);
    else setTimeout(pintar, 0);
  }

  // ---------- índice lateral ----------
  // O "painel de navegação" do Word: em tela larga, uma coluna fixa à
  // esquerda com os títulos das seções do assunto aberto. Os gráficos de uma
  // seção (e das seções sem título que vêm depois dela) aparecem só embaixo
  // da seção em que o leitor está; o item da vez fica aceso enquanto a página
  // rola. Em tela estreita some, e o índice da barra de cima continua.
  var indiceLateral = null, indiceItens = [], indiceRolagem = null;
  function montarIndiceLateral(dados) {
    if (!indiceLateral) {
      indiceLateral = html("nav", { "class": "indice-lateral", "aria-label": "Índice do assunto" });
      document.body.appendChild(indiceLateral);
      window.addEventListener("scroll", function () {
        if (indiceRolagem) return;
        indiceRolagem = (window.requestAnimationFrame || setTimeout)(function () {
          indiceRolagem = null;
          marcarIndiceLateral();
        });
      }, { passive: true });
    }
    indiceLateral.innerHTML = "";
    indiceItens = [];
    var grupos = [], grupo = null;
    dados.secoes.forEach(function (sec, k) {
      if (sec.parte) grupos.push({ parte: sec.parte, id: "parte-" + slug(dados.assunto) + "-" + k });
      if (sec.titulo || !grupo || grupo.parte) {
        grupo = { titulo: sec.titulo, id: "secao-" + slug(dados.assunto) + "-" + k, graficos: [] };
        grupos.push(grupo);
      }
      sec.graficos.forEach(function (g) { if (g.titulo) grupo.graficos.push(g); });
    });
    var topo = html("a", { "class": "il-assunto", href: "#" + idAssunto(dados), texto: dados.assunto });
    topo.addEventListener("click", function (e) { e.preventDefault(); irPara(idAssunto(dados)); });
    indiceLateral.appendChild(topo);
    var lista = html("ol", { "class": "il-lista" });
    grupos.forEach(function (gr) {
      if (gr.parte) {
        var lp = html("li", { "class": "il-parte" });
        var ap = html("a", { href: "#" + gr.id, texto: gr.parte });
        ap.addEventListener("click", function (e) { e.preventDefault(); irPara(gr.id); });
        lp.appendChild(ap);
        lista.appendChild(lp);
        return;
      }
      var li = html("li", { "class": "il-grupo" + (gr.titulo ? "" : " sem-titulo") });
      if (gr.titulo) {
        var a = html("a", { "class": "il-secao", href: "#" + gr.id, texto: gr.titulo });
        a.addEventListener("click", function (e) { e.preventDefault(); irPara(gr.id); });
        li.appendChild(a);
        indiceItens.push({ id: gr.id, a: a, li: li });
      }
      if (gr.graficos.length) {
        var sub = html("ol", { "class": "il-sub" });
        gr.graficos.forEach(function (g) {
          var item = html("li", {});
          var b = html("a", { "class": "il-grafico", href: "#" + g.id, texto: g.titulo });
          b.addEventListener("click", function (e) { e.preventDefault(); irPara(g.id); });
          item.appendChild(b);
          sub.appendChild(item);
          indiceItens.push({ id: g.id, a: b, li: li });
        });
        li.appendChild(sub);
      }
      lista.appendChild(li);
    });
    indiceLateral.appendChild(lista);
    // índice só faz sentido com mais de um lugar para ir
    document.body.classList.toggle("com-indice-lateral", indiceItens.length > 1);
    marcarIndiceLateral();
  }
  function marcarIndiceLateral() {
    // (fixed não tem offsetParent: escondido é quem não tem caixa nenhuma)
    if (!indiceLateral || !indiceItens.length || !indiceLateral.getClientRects().length) return;
    // o da vez é o último cujo topo já passou da faixa logo abaixo da barra
    var limite = 140, vez = null;
    indiceItens.forEach(function (it) {
      var alvo = document.getElementById(it.id);
      if (alvo && alvo.getBoundingClientRect().top <= limite) vez = it;
    });
    if (!vez) vez = indiceItens[0];
    indiceItens.forEach(function (it) {
      it.a.classList.toggle("aceso", it === vez);
      it.li.classList.toggle("ativo", it.li === vez.li);
    });
    // mantém o item aceso à vista dentro da coluna, sem mexer na página
    var r = vez.a.getBoundingClientRect(), c = indiceLateral.getBoundingClientRect();
    if (r.top < c.top + 8 || r.bottom > c.bottom - 8) {
      indiceLateral.scrollTop += (r.top - c.top) - c.height / 3;
    }
  }

  // A Missão Global tem identidade própria: a letra dos títulos (Bebas Neue,
  // carregada só quando ela abre) e o fundo azul do slide nos gráficos, na
  // tela (CSS) e no arquivo baixado (aqui, pela paleta escura).
  var PALETA_ESCURA = Object.assign({}, PALETAS.dark);
  function marcaNosGraficos(marca) {
    if (marca === "missao") {
      if (!document.getElementById("fonte-missao")) {
        document.head.appendChild(html("link", { id: "fonte-missao", rel: "stylesheet",
          href: "https://fonts.googleapis.com/css2?family=Bebas+Neue&display=swap" }));
      }
      PALETAS.dark.bg = "#061630";
      PALETAS.dark.tipBg = "rgba(6,22,48,.94)";
      PALETAS.dark.fundo = "assets/missao/fundo-grafico.jpg";
    } else {
      Object.assign(PALETAS.dark, PALETA_ESCURA);
    }
  }

  // Um assunto por vez. Trocar desmonta o anterior inteiro, inclusive a lista
  // de cartões — ela é quem o resize e o irPara percorrem, e deixar nela
  // cartão que saiu do DOM faria os dois desenharem no vazio.
  function mostrar(i, ancora) {
    var host = document.getElementById("graficos");
    atual = i;
    cartoes.length = 0;
    host.innerHTML = "";
    document.body.classList.remove("no-inicio");
    // o assunto com comentários abre a coluna da margem direita (ver CSS)
    document.body.classList.toggle("com-comentarios", !!docs[i].comentarios);
    // a marca do assunto (hoje só "wealth") troca o acento e põe o logo do parceiro no topo
    if (docs[i].marca) document.documentElement.setAttribute("data-marca", docs[i].marca);
    else document.documentElement.removeAttribute("data-marca");
    marcaNosGraficos(docs[i].marca);
    montarAssunto(docs[i], host);
    var btnAp = document.getElementById("apresentar");
    if (btnAp) btnAp.hidden = docs[i].formato !== "artigo";
    montarIndiceLateral(docs[i]);
    montarNav(docs, document.getElementById("nav"), i);
    montarRodape([docs[i]]);
    fecharIndice();
    if (ancora) irPara(ancora);
    else window.scrollTo({ top: 0, behavior: "auto" });
    try { history.replaceState(null, "", "#" + (ancora || idAssunto(docs[i]))); } catch (e) {}
  }

  // ---------- página inicial ----------
  // Com data-inicio no <body> (o index.html do github.io e o do ftm.app.br),
  // a página abre num catálogo das análises, agrupadas como no índice, com
  // uma busca por análise, grupo, data e título de gráfico; cada cartão abre
  // a sua. As páginas avulsas (argentina.html etc.) não trazem o atributo e
  // abrem direto na análise delas.
  var COM_INICIO = !!(document.body && document.body.hasAttribute("data-inicio"));
  var buscaInicio = "";   // o termo volta preenchido quando se volta à inicial
  // minúsculas e sem acento: "previdencia" acha "Previdência"
  function normalizarBusca(t) {
    return String(t || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }
  function irInicio() {
    try { history.pushState(null, "", location.pathname + location.search); } catch (e) {}
    mostrarInicio();
  }
  function mostrarInicio() {
    var host = document.getElementById("graficos");
    atual = -1;
    cartoes.length = 0;
    host.innerHTML = "";
    document.body.classList.remove("com-comentarios");
    document.documentElement.removeAttribute("data-marca");
    marcaNosGraficos(null);
    var btnAp = document.getElementById("apresentar");
    if (btnAp) btnAp.hidden = true;
    if (indiceLateral) indiceLateral.innerHTML = "";
    indiceItens = [];
    document.body.classList.remove("com-indice-lateral");
    document.body.classList.add("no-inicio");
    var cat = html("div", { "class": "inicio" }), grade = null, grupo = null, blocos = [], itens = [];
    var totalGraficos = 0;
    docs.forEach(function (dados, i) {
      var g = dados.grupo || "";
      if (!grade || g !== grupo) {
        grupo = g;
        var bloco = html("section", { "class": "inicio-bloco" + (dados.emProducao ? " em-producao" : "") });
        if (dados.emProducao) {
          var cab = html("h2", { "class": "inicio-grupo" });
          cab.appendChild(html("span", { "class": "selo-producao", texto: g }));
          cab.appendChild(html("span", { "class": "inicio-grupo-nota",
            texto: "Ainda não liberadas aos assinantes · só os administradores veem" }));
          bloco.appendChild(cab);
        } else if (g) bloco.appendChild(html("h2", { "class": "inicio-grupo", texto: g }));
        grade = html("div", { "class": "inicio-grade" });
        bloco.appendChild(grade);
        cat.appendChild(bloco);
        blocos.push({ el: bloco, itens: [] });
      }
      var total = dados.secoes.reduce(function (n, sec) { return n + sec.graficos.length; }, 0);
      totalGraficos += total;
      var at = dados.atualizado.split("-");
      var data = at[2] + "/" + at[1] + "/" + at[0];
      var item = html("div", { "class": "inicio-item" + (dados.ultimoFeito ? " ultimo-feito" : "") });
      var a = html("a", { "class": "inicio-cartao", href: "#" + idAssunto(dados) });
      // "Em produção" só no título do grupo (pedido de 10/12/2026); no cartão, só o "Mais recente".
      if (dados.emProducao && dados.ultimoFeito) {
        var selos = html("span", { "class": "inicio-selos" });
        selos.appendChild(html("span", { "class": "selo-producao selo-ultimo", texto: "Mais recente" }));
        a.appendChild(selos);
      }
      a.appendChild(html("span", { "class": "inicio-titulo", texto: dados.assunto }));
      a.appendChild(html("span", { "class": "inicio-meta",
        texto: "Atualizada em " + data + " · " + total + " gráficos" }));
      a.addEventListener("click", function (ev) {
        ev.preventDefault();
        try { history.pushState(null, "", "#" + idAssunto(dados)); } catch (e) {}
        mostrar(i);
      });
      item.appendChild(a);
      var achados = html("ul", { "class": "inicio-achados" });
      achados.hidden = true;
      item.appendChild(achados);
      grade.appendChild(item);
      // o que a busca olha: o assunto inteiro (nome, grupo, data) e cada gráfico
      // (título, subtítulo e a seção em que está)
      var graficos = [];
      dados.secoes.forEach(function (sec) {
        sec.graficos.forEach(function (gr) {
          if (!gr.id || !gr.titulo) return;
          graficos.push({ id: gr.id, titulo: gr.titulo,
                          chave: normalizarBusca([gr.titulo, gr.subtitulo, sec.titulo].join(" ")) });
        });
      });
      var it = { el: item, achados: achados, i: i, graficos: graficos,
                 chave: normalizarBusca([dados.assunto, g, data, at[1] + "/" + at[0]].join(" ")) };
      itens.push(it);
      blocos[blocos.length - 1].itens.push(it);
    });
    var busca = html("input", { "class": "inicio-busca", type: "search", autocomplete: "off", spellcheck: "false",
      placeholder: "Buscar análise ou gráfico: Selic, petróleo, dívida, 11/2026…",
      "aria-label": "Buscar análise ou gráfico" });
    var resumo = html("p", { "class": "inicio-resumo",
      texto: docs.length + " análises · " + totalGraficos + " gráficos" });
    var vazio = html("p", { "class": "estado inicio-vazio", texto: "Nada encontrado com esse termo." });
    vazio.hidden = true;
    function filtrar() {
      buscaInicio = busca.value;
      var termos = normalizarBusca(busca.value).split(/\s+/).filter(Boolean);
      var visiveis = 0, nGraf = 0;
      itens.forEach(function (it) {
        var bate = function (chave) { return termos.every(function (t) { return chave.indexOf(t) >= 0; }); };
        var peloAssunto = !termos.length || bate(it.chave);
        var achou = termos.length ? it.graficos.filter(function (gr) { return bate(gr.chave); }) : [];
        it.el.hidden = !peloAssunto && !achou.length;
        if (!it.el.hidden) visiveis++;
        nGraf += achou.length;
        it.achados.innerHTML = "";
        it.achados.hidden = !achou.length;
        achou.slice(0, 5).forEach(function (gr) {
          var li = html("li");
          var l = html("a", { href: "#" + gr.id, texto: gr.titulo });
          l.addEventListener("click", function (ev) {
            ev.preventDefault();
            try { history.pushState(null, "", "#" + gr.id); } catch (e) {}
            mostrar(it.i, gr.id);
          });
          li.appendChild(l);
          it.achados.appendChild(li);
        });
        if (achou.length > 5) it.achados.appendChild(html("li", { "class": "inicio-mais",
          texto: "e mais " + (achou.length - 5) + " gráfico" + (achou.length - 5 > 1 ? "s" : "") + " nesta análise" }));
      });
      blocos.forEach(function (b) { b.el.hidden = b.itens.every(function (it) { return it.el.hidden; }); });
      vazio.hidden = visiveis > 0;
      resumo.textContent = termos.length
        ? visiveis + (visiveis === 1 ? " análise" : " análises") + " e " + nGraf + (nGraf === 1 ? " gráfico" : " gráficos") + " com esse termo"
        : docs.length + " análises · " + totalGraficos + " gráficos";
    }
    busca.addEventListener("input", filtrar);
    busca.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") { busca.value = ""; filtrar(); }
    });
    var topoBusca = html("div", { "class": "inicio-topo" }, [busca, resumo]);
    cat.insertBefore(vazio, cat.firstChild);
    cat.insertBefore(topoBusca, cat.firstChild);
    if (buscaInicio) { busca.value = buscaInicio; filtrar(); }
    host.appendChild(cat);
    montarNav(docs, document.getElementById("nav"), -1);
    document.getElementById("rodape").innerHTML = "";
    fecharIndice();
    window.scrollTo({ top: 0, behavior: "auto" });
  }

  // De qual assunto é esta âncora? Serve para um link direto a um gráfico
  // abrir a análise certa, e não a primeira da lista.
  function assuntoDoHash(h) {
    for (var i = 0; i < docs.length; i++) {
      if (idAssunto(docs[i]) === h) return [i, null];
      for (var k = 0; k < docs[i].secoes.length; k++) {
        if ("secao-" + slug(docs[i].assunto) + "-" + k === h) return [i, h];
        var achou = docs[i].secoes[k].graficos.some(function (g) { return g.id === h; });
        if (achou) return [i, h];
      }
    }
    return null;
  }

  // A porta de assinante é a mesa do Follow the News (T-k do AUD14-A6, 08/12/2026). O e-mail não
  // é mais pedido aqui: a mesa confirma o e-mail com um código de 6 dígitos, grava o token em
  // ftn_access (mesma origem) e devolve a pessoa a esta página, com a âncora do gráfico, se houver.
  // Chamada na abertura sem token e quando o servidor recusa o token (401).
  function mostrarGate() {
    var gate = document.getElementById("gate"), app = document.getElementById("app");
    var form = document.getElementById("gate-form"), entrar = document.getElementById("gate-entrar");
    if (!gate || (!form && !entrar)) return carregar();       // index.html sem portão: não trava
    gate.hidden = false;
    if (app) app.hidden = true;
    carregarLogo();
    var texto = gate.querySelector(".gate-texto");
    if (texto) texto.textContent = "Para liberar, confirme o e-mail da sua assinatura Follow the Money com um código de 6 dígitos. Depois você volta direto para esta página.";
    if (!entrar) {
      entrar = document.createElement("a");
      entrar.id = "gate-entrar";
      entrar.className = "gate-botao";
      entrar.textContent = "Entrar com código por e-mail";
      // o estilo do .gate-botao foi feito para <button>; no link faltam estes
      entrar.style.display = "block";
      entrar.style.boxSizing = "border-box";
      entrar.style.textAlign = "center";
      entrar.style.textDecoration = "none";
      form.parentNode.replaceChild(entrar, form);
    }
    entrar.href = GATE.mesa + (/^#[A-Za-z0-9_.-]{1,120}$/.test(location.hash) ? location.hash : "");
    entrar.focus();
  }

  function carregar() {
    document.documentElement.removeAttribute("data-portao");
    var host = document.getElementById("graficos");
    var token = GATE.ligado ? tokenSalvo() : null;
    var opcoes = token ? { headers: { "Authorization": "Bearer " + token } } : undefined;
    // 401 é o servidor dizendo que o token venceu: apaga e volta à porta
    var expirou = false;
    function pegar(url) {
      return fetch(url, opcoes).then(function (r) {
        if (r.status === 401) { expirou = true; return null; }
        return r.ok ? r.json() : null;
      }).catch(function () { return null; });
    }
    // no ftm.app.br a lista das análises vem do manifesto, ao lado dos dados
    var lista = MANIFESTO
      ? pegar(MANIFESTO).then(function (m) {
          var pasta = MANIFESTO.replace(/[^/]*$/, "");
          return m && m.fontes ? m.fontes.map(function (f) { return pasta + f; }) : [];
        })
      : Promise.resolve(FONTES);
    // os rascunhos pedem à parte: um 401 ou 403 aqui não é token vencido
    function rascunhos() {
      if (!RASCUNHOS || !token) return Promise.resolve([]);
      function so200(url) {
        return fetch(url, opcoes).then(function (r) { return r.ok ? r.json() : null; })
          .catch(function () { return null; });
      }
      var pasta = RASCUNHOS.replace(/[^/]*$/, "");
      return so200(RASCUNHOS).then(function (m) {
        if (!m || !m.fontes || !m.fontes.length) return [];
        return Promise.all(m.fontes.map(function (f) { return so200(pasta + f); }));
      }).then(function (lista) { return (lista || []).filter(Boolean); });
    }
    lista.then(function (fontes) {
      FONTES = fontes;
      return Promise.all(fontes.map(pegar).concat([carregarLogo(), rascunhos()]));
    }).then(function (r) {
      if (expirou) { esquecerToken(); return mostrarGate(); }
      docs = r.slice(0, FONTES.length).filter(Boolean);
      // por último, num grupo só deles ("Em produção"), a mais recente
      // primeiro e em destaque (empate de data fica na ordem da FONTES)
      var producao = (r[FONTES.length + 1] || []).filter(function (d) { return d && d.secoes; });
      producao.sort(function (a, b) {
        var x = a.atualizado || "", y = b.atualizado || "";
        return x === y ? 0 : (x < y ? 1 : -1);
      });
      producao.forEach(function (d, k) {
        d.grupo = GRUPO_PRODUCAO;
        d.emProducao = true;
        d.ultimoFeito = k === 0;
        docs.push(d);
      });
      if (!docs.length) throw new Error("nenhum arquivo de dados foi carregado");
      var alvo = location.hash.length > 1 ? assuntoDoHash(location.hash.slice(1)) : null;
      if (!alvo && COM_INICIO) mostrarInicio();
      else mostrar(alvo ? alvo[0] : 0, alvo ? alvo[1] : null);
      // as imagens das séries vêm depois do primeiro desenho: o gráfico aparece
      // na hora, com a área lisa, e ganha a nota quando ela chega
      carregarImagens(docs).then(function () {
        if (Object.keys(IMAGENS).length) cartoes.forEach(function (c) { desenhar(c, true); });
      });
    }).catch(function (e) {
      host.innerHTML = "";
      host.appendChild(html("p", { "class": "estado erro", texto: "Não foi possível carregar os dados. " + e.message }));
    });
  }

  function carregarImagens(lista) {
    var caminhos = {};
    lista.forEach(function (d) {
      (d.secoes || []).forEach(function (sec) {
        (sec.graficos || []).forEach(function (g) {
          (g.variantes || [{ series: g.series }]).concat([{ series: g.series }]).forEach(function (v) {
            (v.series || []).forEach(function (s) { if (s.imagem) caminhos[s.imagem] = 1; });
          });
          (g.ministros || []).forEach(function (m) { if (m.foto) caminhos[m.foto] = 1; });
        });
      });
    });
    return Promise.all(Object.keys(caminhos).map(function (url) {
      // no HTML avulso a imagem já vem como data URI; o fetch dela é barrado
      // pelo CSP do visualizador do claude.ai, e a nota sumia
      if (url.indexOf("data:") === 0) { IMAGENS[url] = url; return Promise.resolve(); }
      return fetch(url).then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.blob();
      }).then(function (b) {
        return new Promise(function (ok, erro) {
          var fr = new FileReader();
          fr.onload = function () { IMAGENS[url] = fr.result; ok(); };
          fr.onerror = erro;
          fr.readAsDataURL(b);
        });
      }).catch(function () {});
    }));
  }

  function iniciar() {
    // a fiação fica aqui e não no carregar, que roda de novo quando o leitor
    // libera o acesso (ligar duas vezes faria o tema piscar)
    document.getElementById("tema").addEventListener("click", alternarTema);
    telaCheiaDaPagina();
    // "Apresentar": a análise em slides (só nas de formato artigo, ver mostrar)
    var btnAp = html("button", { type: "button", "class": "icon-btn apres-botao", id: "apresentar", hidden: "",
                                 title: "Apresentar esta análise em slides", "aria-label": "Apresentar em slides" });
    btnAp.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor" aria-hidden="true">' +
      '<path d="M7 4.5v15l12-7.5z"/></svg><span>Apresentar</span>';
    btnAp.addEventListener("click", function () { abrirApresentacao(0); });
    var tema0 = document.getElementById("tema");
    tema0.parentNode.insertBefore(btnAp, tema0);
    var espera;
    window.addEventListener("resize", function () {
      clearTimeout(espera);
      espera = setTimeout(function () {
        cartoes.forEach(function (c) {
          try { desenhar(c, false); } catch (e) { if (window.console) console.error("gráfico " + (c.grafico && c.grafico.id), e); }
        });
        posicionarNotas(secoesComNotas);
        marcarIndiceLateral();
      }, 120);
    });
    if (COM_INICIO) {
      var marcaLogo = document.querySelector(".marca-logo");
      if (marcaLogo) marcaLogo.addEventListener("click", function (ev) {
        if (!docs.length) return;
        ev.preventDefault();
        irInicio();
      });
      // voltar do navegador: da análise para a inicial, e de novo para a análise
      window.addEventListener("popstate", function () {
        if (!docs.length) return;
        var alvo = location.hash.length > 1 ? assuntoDoHash(location.hash.slice(1)) : null;
        if (!alvo) mostrarInicio();
        else if (alvo[0] !== atual) mostrar(alvo[0], alvo[1]);
      });
    }
    if (GATE.ligado && !tokenSalvo()) return mostrarGate();
    carregar();
  }

  iniciar();
})();
