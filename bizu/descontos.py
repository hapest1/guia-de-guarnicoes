#!/usr/bin/env python3
"""Páginas de descontos para militares por cidade (e a página de atrações turísticas). Chamado por: gerar_bizu.py --descontos

Dados: bizu/descontos.json. Regras aprovadas pelo usuário (04/12/2026): item "a confirmar" aparece com o
aviso "confirme no local", quem tem direito, link da fonte e data de conferência; vencido não entra.
Idade (proposta): mais de 90 dias sem conferir mostra aviso; mais de 180 dias sai.
Não há cadastro, login nem pedido de foto de identidade militar.
Tela: grade de ícones por categoria (5 por linha) e o detalhe abre ao tocar. Sem JavaScript, os detalhes
ficam todos abaixo da grade e o ícone leva até eles.
"""
import datetime
import hashlib
import io
import json
import os
import re

AQUI = os.path.dirname(os.path.abspath(__file__))
CONFERIDO = "2026-12-04"  # data da pesquisa; um item pode ter a sua em "conferido"
DIAS_AVISO, DIAS_SAI = 90, 180
FORCAS = [("EB", "Exército"), ("MB", "Marinha"), ("FAB", "Aeronáutica"), ("PM", "Polícia Militar"), ("BM", "Bombeiro Militar")]
ATRACOES = "Atrações turísticas"
CATEGORIAS = [ATRACOES, "Educação", "Idiomas", "Saúde", "Lazer", "Transporte", "Hospedagem", "Comércio e serviços"]
# Ícones próprios, simples (traço branco sobre cor), sem brasões ou logos das Forças: (cor, desenho em 24x24)
ICONES = {
    "Atrações turísticas": ("#8a4b0f", '<circle cx="12" cy="10" r="7"/><path d="M12 3v14M5 10h14M7 5l10 10M17 5L7 15M9 16l-3 6M15 16l3 6M5 22h14"/>'),
    "Educação": ("#1f4e79", '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11.5V17c3.5 3 8.5 3 12 0v-5.5M22 9v6"/>'),
    "Idiomas": ("#5b3a8e", '<path d="M4 4h16v12H10l-5 4v-4H4z"/><path d="M8 9h8M8 12h5"/>'),
    "Saúde": ("#9b2c2c", '<path d="M9 3h6v6h6v6h-6v6H9v-6H3V9h6z"/>'),
    "Lazer": ("#1f6b45", '<path d="M12 3v13M12 4l7 11h-7M12 7l-6 8h6M3 19h18l-3 3H6z"/>'),
    "Transporte": ("#0f6168", '<rect x="4" y="3" width="16" height="15" rx="3"/><path d="M4 11h16M8 18v3M16 18v3M8 14.5h.01M16 14.5h.01"/>'),
    "Hospedagem": ("#6d4c2f", '<path d="M3 5v15M3 15h18v5M21 15v-3a3 3 0 0 0-3-3h-7v6"/><circle cx="7" cy="11" r="2"/>'),
    "Comércio e serviços": ("#44503a", '<path d="M5 8h14l-1 13H6z"/><path d="M9 10V6a3 3 0 0 1 6 0v4"/>'),
}
AVISO = ("<b>Confirme no local antes de usar.</b> Informação de fontes públicas, sem validade garantida e sem parceria "
         "com os locais citados. O Bizu da Tropa não pede foto de identidade militar: quem comprova o direito é o local.")


def e(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def data_br(iso):
    a, m, d = iso.split("-")
    return "%s/%s/%s" % (d, m, a)


def carregar(hoje=None):
    d = json.load(io.open(os.path.join(AQUI, "descontos.json"), encoding="utf-8"))
    hoje = hoje or datetime.date.today()
    por_cidade = {}
    for n, i in enumerate(d["itens"]):
        for campo in ("cidade", "local", "categoria", "oferta", "quem", "fonte"):
            if not str(i.get(campo, "")).strip():
                raise SystemExit("descontos: item %d (%s) sem %s" % (n, i.get("local"), campo))
        if i["cidade"] != "nacional" and i["cidade"] not in d["cidades"]:
            raise SystemExit("descontos: cidade desconhecida %s" % i["cidade"])
        if i["categoria"] not in CATEGORIAS or i["fonte"] not in d["fontes"] or set(i.get("forcas", [])) - {f for f, _ in FORCAS}:
            raise SystemExit("descontos: categoria, fonte ou Força inválida em %s" % i["local"])
        if "venc" in (i.get("oferta", "") + i.get("situacao", "")).lower():
            raise SystemExit("descontos: item vencido não entra: %s" % i["local"])
        conferido = i.get("conferido", CONFERIDO)
        idade = (hoje - datetime.date.fromisoformat(conferido)).days
        vencido = i.get("validade") and datetime.date.fromisoformat(i["validade"]) < hoje
        if not i.get("publicar", True) or idade > DIAS_SAI or vencido:
            continue
        por_cidade.setdefault(i["cidade"], []).append(dict(i, conferido=conferido, antigo=idade > DIAS_AVISO))
    return d, por_cidade


def icone(categoria):
    cor, desenho = ICONES[categoria]
    return ('<span class="dc-q" style="background:%s" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" '
            'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">%s</svg></span>' % (cor, desenho))


def cartao(i, fontes, ident):
    nome_fonte, url = fontes[i["fonte"]]
    forcas = i.get("forcas", [])
    chips = "".join('<span class="tag">%s</span>' % e(n) for f, n in FORCAS if f in forcas) or '<span class="tag">Força não informada</span>'
    linhas = [("Como comprovar", i.get("comprovacao") or "A fonte não informa.")]
    if i.get("requisito"):
        linhas.insert(0, ("Atenção", i["requisito"] + "."))
    if i.get("onde"):
        linhas.insert(0, ("Onde", i["onde"]))
    situacao = ("Válido até %s, segundo a fonte" % data_br(i["validade"])) if i.get("validade") else "A confirmar"
    pagina = " · página de %s" % e(i["data_pagina"]) if i.get("data_pagina") else ""
    return ('<article class="dc" id="%s" data-forcas="%s" data-conferido="%s">' % (ident, " ".join(forcas), i["conferido"])
            + '<div class="tags"><span class="tag hot">%s</span>%s</div>' % (e(i["categoria"]), chips)
            + "<h3>%s</h3><p class=\"dc-of\">%s</p>" % (e(i["local"]), e(i["oferta"]))
            + '<div class="dc-quem"><b>Quem tem direito</b>%s</div>' % e(i["quem"])
            + ('<p class="dc-alerta">%s</p>' % e(i["alerta"]) if i.get("alerta") else "")
            + "<dl>%s</dl>" % "".join("<dt>%s</dt><dd>%s</dd>" % (a, e(b)) for a, b in linhas)
            + '<p class="dc-conf">Confirme no local antes de usar.</p>'
            + '<p class="dc-fonte">%s · conferido em %s · Fonte: <a href="%s" target="_blank" rel="noopener nofollow">%s</a>%s</p>' % (situacao, data_br(i["conferido"]), e(url), e(nome_fonte), pagina)
            + '<p class="dc-velho"%s>Conferência antiga: pode ter mudado.</p>' % ("" if i["antigo"] else " hidden")
            + "</article>")


def selo(i):
    """Rótulo curto na grade quando o desconto é só de parte do público."""
    if i.get("selo"):
        return i["selo"]
    f = set(i.get("forcas", []))
    if not f:
        return ""
    if f <= {"PM", "BM"}:
        return "só %s" % "/".join(x for x in ("PM", "BM") if x in f)
    return {"MB": "só Marinha", "EB": "só Exército", "FAB": "só FAB"}.get(next(iter(f)), "") if len(f) == 1 else ""


def grade(itens, fontes):
    """Grade de ícones + os detalhes (que o script mostra ao tocar)."""
    itens = sorted(itens, key=lambda i: (CATEGORIAS.index(i["categoria"]), i["local"]))
    icones, cartoes = [], []
    for n, i in enumerate(itens, 1):
        ident = "d%d" % n
        curto = i.get("curto") or i["local"]
        so = selo(i)
        icones.append('<li data-forcas="%s"><a class="dc-ico" href="#%s" aria-label="%s (%s%s)">%s<span class="dc-nome">%s</span>%s</a></li>'
                      % (" ".join(i.get("forcas", [])), ident, e(i["local"]), e(i["categoria"]), ", " + e(so) if so else "",
                         icone(i["categoria"]), e(curto), '<span class="dc-so">%s</span>' % e(so) if so else ""))
        cartoes.append(cartao(i, fontes, ident))
    usadas = [c for c in CATEGORIAS if any(i["categoria"] == c for i in itens)]
    legenda = '<ul class="dc-legenda" aria-label="Categorias">%s</ul>' % "".join("<li>%s%s</li>" % (icone(c), e(c)) for c in usadas)
    return ('<ul class="dc-grade">%s</ul>' % "".join(icones)
            + '<p id="dc-vazio" hidden>Nenhum item para essa Força aqui.</p>' + legenda
            + '<div class="dc-cartoes">%s</div>' % "".join(cartoes)
            + '<dialog class="dc-dlg" aria-label="Detalhe do desconto"><button type="button" class="dc-x">Fechar</button><div class="dc-corpo"></div></dialog>')


ESTILO = """<style id="css-descontos">.dc-aviso{background:var(--mark-soft);border-radius:8px;padding:12px 16px;margin:16px 0}.dc-filtro{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:0 0 16px}.dc-filtro select{font:inherit;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:10px 12px;min-height:44px}
.dc-chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 16px;padding:0;list-style:none}.dc-chips a{display:inline-flex;align-items:center;gap:6px;min-height:44px;padding:0 14px;background:var(--surface);border:1px solid var(--line);border-radius:22px;text-decoration:none}@media(max-width:599px){.dc-chips{position:relative;flex-wrap:nowrap;overflow-x:auto;padding-bottom:6px}.dc-chips a{white-space:nowrap}}.dc-chips a[aria-current]{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.dc-grade{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:16px 6px;margin:0 0 20px;padding:0;list-style:none}.dc-grade li[hidden]{display:none}
.dc-ico{display:flex;flex-direction:column;align-items:center;gap:6px;color:var(--ink);text-decoration:none;text-align:center}.dc-q{display:grid;place-items:center;flex:none;width:52px;height:52px;border-radius:14px}.dc-q svg{width:28px;height:28px}.dc-ico:active .dc-q{opacity:.75}
.dc-nome{font-size:.75rem;line-height:1.2;hyphens:auto;overflow-wrap:anywhere;max-width:100%}.dc-so{font-size:.625rem;line-height:1.15;color:var(--warn);font-weight:600;max-width:100%}.dc-quem{background:var(--mark-soft);border-radius:6px;padding:8px 12px;margin:0 0 8px;font-weight:600}.dc-quem b{display:block;font:400 .875rem var(--mono);text-transform:uppercase}@media(min-width:600px){.dc-q{width:60px;height:60px;border-radius:16px}.dc-nome{font-size:.875rem}}
.dc-legenda{display:flex;flex-wrap:wrap;gap:8px 16px;margin:0 0 20px;padding:12px 0 0;border-top:1px solid var(--line);list-style:none;font-size:.875rem;color:var(--muted)}.dc-legenda li{display:flex;align-items:center;gap:6px}.dc-legenda .dc-q{width:22px;height:22px;border-radius:6px}.dc-legenda svg{width:15px;height:15px}
.dc{background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:16px;margin:0 0 12px;overflow-wrap:anywhere;scroll-margin-top:90px}.dc .tags{display:flex;flex-wrap:wrap;gap:6px}.dc .tag{border:1px solid var(--line);border-radius:4px;padding:2px 8px;font:400 .875rem var(--mono)}.dc .tag.hot{background:var(--mark-soft);border-color:transparent}
.dc h3{font-size:1.4rem;margin:10px 0 4px}.dc-of{margin:0 0 8px;font-weight:600}.dc-alerta{margin:0 0 8px;color:var(--warn);font-weight:600}.dc dl{margin:0}.dc dt{font:400 .875rem var(--mono);text-transform:uppercase;color:var(--muted);margin-top:8px}.dc dd{margin:0}.dc-conf{background:var(--mark-soft);border-radius:6px;padding:8px 12px;margin:12px 0 0;font-weight:600}.dc-fonte{font-size:.9375rem;color:var(--muted);margin:10px 0 0}.dc-velho{color:var(--warn);margin:4px 0 0}
html.dc-js .dc-cartoes{display:none}
.dc-dlg{width:min(560px,calc(100vw - 24px));max-height:calc(100dvh - 24px);padding:12px;border:1px solid var(--line);border-radius:14px;background:var(--surface);color:var(--ink);overflow:auto}.dc-dlg::backdrop{background:rgba(0,0,0,.6)}.dc-dlg .dc{border:0;padding:4px;margin:0}.dc-x{display:block;margin:0 0 8px auto;min-height:44px;padding:0 16px;font:600 1rem var(--body);color:var(--ink);background:none;border:1px solid var(--line);border-radius:8px;cursor:pointer}
.dc-pag h1{font-size:2.2rem;text-transform:uppercase;margin:8px 0}.dc-pag h2{font-size:1.4rem;text-transform:uppercase;margin:24px 0 12px}</style>"""

SCRIPT = """/* Descontos: grade de ícones, detalhe ao tocar, filtro por Força. Nada é enviado; a escolha fica na página. */
(function(){
  var sel=document.getElementById('dc-forca'), dlg=document.querySelector('.dc-dlg');
  var cartoes=[].slice.call(document.querySelectorAll('.dc')), icones=[].slice.call(document.querySelectorAll('.dc-grade li'));
  var vazio=document.getElementById('dc-vazio');
  var atual=document.querySelector('.dc-chips [aria-current]'); /* no celular a fileira de cidades rola: mostra a escolhida */
  if(atual) atual.parentNode.parentNode.scrollLeft=atual.parentNode.offsetLeft-60;
  cartoes.forEach(function(el){
    var dias=(Date.now()-Date.parse(el.getAttribute('data-conferido')))/864e5;
    if(dias>%d){ var v=el.querySelector('.dc-velho'); if(v) v.hidden=false; }
  });
  function filtrar(){
    var f=sel.value, n=0;
    icones.forEach(function(el){
      var fs=el.getAttribute('data-forcas');
      /* sem Força informada na fonte, o item continua visível */
      var ok=!f||!fs||(' '+fs+' ').indexOf(' '+f+' ')>-1;
      el.hidden=!ok; if(ok)n++;
    });
    if(vazio) vazio.hidden=n>0;
  }
  if(sel){ sel.addEventListener('change',filtrar); filtrar(); }
  if(!dlg||!dlg.showModal) return; /* aparelho sem <dialog>: os detalhes ficam na própria página */
  document.documentElement.classList.add('dc-js');
  var corpo=dlg.querySelector('.dc-corpo');
  function abrir(id){
    var c=document.getElementById(id); if(!c||!c.classList.contains('dc')) return false;
    var copia=c.cloneNode(true); copia.removeAttribute('id');
    corpo.textContent=''; corpo.appendChild(copia);
    if(!dlg.open) dlg.showModal();
    dlg.scrollTop=0; return true;
  }
  icones.forEach(function(li){
    var a=li.querySelector('a');
    a.addEventListener('click',function(ev){ if(abrir(a.getAttribute('href').slice(1))) ev.preventDefault(); });
  });
  dlg.querySelector('.dc-x').addEventListener('click',function(){dlg.close();});
  dlg.addEventListener('click',function(ev){ if(ev.target===dlg) dlg.close(); });
  if(location.hash) abrir(location.hash.slice(1));
})();
""" % DIAS_AVISO


def moldura(base, novo, caminho, titulo, descricao, corpo, secao_crumb):
    """Usa a página de privacidade gerada como moldura (topo, estilo, rodapé, AdSense)."""
    s = base
    s = re.sub(r"<title>.*?</title>", lambda m: "<title>%s</title>" % e(titulo), s, count=1)
    for attr, valor in (('name="description"', descricao), ('property="og:description"', descricao), ('property="og:title"', titulo)):
        s = re.sub(r'<meta %s content="[^"]*">' % attr, lambda m: '<meta %s content="%s">' % (attr, e(valor)), s, count=1)
    s = s.replace('<link rel="canonical" href="%s/privacidade">' % novo, '<link rel="canonical" href="%s%s">' % (novo, caminho))
    s = s.replace('<meta property="og:url" content="%s/privacidade">' % novo, '<meta property="og:url" content="%s%s">' % (novo, caminho))
    s = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", s, flags=re.S)
    s = s.replace("</head>", ESTILO + "\n</head>", 1)
    main = '<main class="wrap dc-pag" style="max-width:720px;padding-block:20px 48px">\n%s\n%s\n</main>' % (secao_crumb, corpo)
    s, n = re.subn(r"<main\b.*?</main>", lambda m: main, s, count=1, flags=re.S)
    if n != 1 or "%s%s" % (novo, caminho) not in s:
        raise SystemExit("descontos: a moldura mudou (privacidade.html)")
    return s.replace("</body>", '<script src="/descontos.js?v=%s" defer></script>\n</body>' % hashlib.sha1(SCRIPT.encode()).hexdigest()[:8], 1)


def gerar(g, destino, modo):
    d, por_cidade = carregar()
    base = g.ler(os.path.join(destino, "privacidade.html"))
    nac = por_cidade.get("nacional", [])
    cidades = [(slug, nome) for slug, nome in d["cidades"].items() if por_cidade.get(slug)]
    filtro = ('<p class="dc-filtro"><label for="dc-forca">Minha Força</label><select id="dc-forca"><option value="">Todas</option>%s</select></p>'
              % "".join('<option value="%s">%s</option>' % f for f in FORCAS))
    aviso = '<p class="dc-aviso">%s</p>' % AVISO

    tem_ficha = {slug for slug, _ in cidades if os.path.isfile(os.path.join(destino, slug + ".html"))}
    atracoes = [dict(i, onde=i.get("onde") or d["cidades"].get(slug, "")) for slug, _ in [("nacional", "")] + cidades
                for i in por_cidade.get(slug, []) if i["categoria"] == ATRACOES]

    def chips(atual):
        opcoes = ([("", "Nacionais", len(nac))] + ([("atracoes-turisticas", ATRACOES, len(atracoes))] if atracoes else [])
                  + [(s, n, len(por_cidade[s])) for s, n in cidades])
        return '<nav aria-label="Cidade"><ul class="dc-chips">%s</ul></nav>' % "".join(
            '<li><a href="/descontos/%s"%s>%s<span class="num">%d</span></a></li>' % (s, ' aria-current="page"' if s == atual else "", e(n), q)
            for s, n, q in opcoes)

    def pagina(slug, titulo, h1, descricao, corpo_grade, fim):
        corpo = '<p class="eyebrow">Descontos para militares</p><h1>%s</h1>' % e(h1) + aviso + chips(slug) + filtro + corpo_grade + fim
        crumb = '<nav class="crumbs-g"><a href="/">Início</a> › <a href="/descontos/">Descontos</a> › %s</nav>' % e(h1)
        g.gravar(os.path.join(destino, "descontos", slug + ".html"),
                 moldura(base, g.NOVO, "/descontos/" + slug, "%s · %s" % (titulo, g.MARCA), descricao, corpo, crumb))

    erro = '<p><a href="/contribuir?tipo=correcao%s#sugestao">Informar erro ou desconto novo</a></p>'
    for slug, nome in cidades:
        titulo = "Descontos para militares em %s" % ("outros destinos" if slug == "outros-destinos" else nome)
        ficha = '<p><a href="/%s">Ficha da guarnição: como é morar em %s</a></p>' % (slug, e(nome)) if slug in tem_ficha else ""
        pagina(slug, titulo, nome, "%s, com quem tem direito, fonte e data de conferência." % titulo,
               grade(por_cidade[slug], d["fontes"]), ficha + erro % ("&amp;g=" + slug if slug in tem_ficha else ""))
    if atracoes:
        pagina("atracoes-turisticas", "Atrações turísticas com desconto para militares", ATRACOES,
               "Parques, aquários e museus com desconto ou gratuidade para militares, com quem tem direito, fonte e data.",
               grade(atracoes, d["fontes"]), erro % "")

    corpo = ('<h1>Descontos para militares</h1><p>Escolha a cidade e toque no ícone para ver quem tem direito, a fonte e a data de conferência.</p>' + aviso
             + chips("") + filtro + ("<h2>Nacionais</h2>" + grade(nac, d["fontes"]) if nac else "") + erro % "")
    crumb = '<nav class="crumbs-g"><a href="/">Início</a> › Descontos</nav>'
    g.gravar(os.path.join(destino, "descontos", "index.html"),
             moldura(base, g.NOVO, "/descontos/", "Descontos para militares por cidade · %s" % g.MARCA,
                     "Descontos para militares por cidade, com quem tem direito, fonte e data de conferência.", corpo, crumb))
    g.gravar(os.path.join(destino, "descontos.js"), SCRIPT)

    # entradas: menu de todas as páginas e atalho nas fichas das cidades com itens
    for pasta, _, nomes in os.walk(destino):
        for nome in nomes:
            if not nome.endswith(".html"):
                continue
            p = os.path.join(pasta, nome)
            s = antes = g.ler(p)
            s = re.sub(r'(\r?\n\s*)<a href="/comparar">Comparar</a>', lambda m: m.group(1) + '<a href="/descontos/">Descontos</a>' + m.group(0), s, count=1)
            slug = nome[:-5]
            if pasta == destino and slug in tem_ficha:
                s = g.trocar(s, '<div class="atalhos">', '<div class="atalhos"><a href="/descontos/%s">Descontos para militares</a>' % slug, nome)
            if s != antes:
                g.gravar(p, s)

    inicio = os.path.join(destino, "index.html")
    bloco = g.sanfona("bz-desc", "No dia a dia", "Descontos para militares",
                      '<p>Por cidade, com quem tem direito, fonte e data de conferência. Confirme no local.</p>'
                      '<p class="bz-acoes"><a class="bz-btn" href="/descontos/">Ver os descontos</a></p>')
    g.gravar(inicio, g.trocar(g.ler(inicio), g.MARCA_DESCONTOS, bloco, "index.html"))

    if modo == "site":
        mapa = os.path.join(destino, "sitemap.xml")
        s = g.ler(mapa)
        nl = "\r\n" if "\r\n" in s else "\n"
        urls = ["/descontos/"] + (["/descontos/atracoes-turisticas"] if atracoes else []) + ["/descontos/" + slug for slug, _ in cidades]
        linhas = "".join("  <url><loc>%s%s</loc><lastmod>%s</lastmod><changefreq>monthly</changefreq><priority>0.6</priority></url>%s" % (g.NOVO, u, g.HOJE, nl) for u in urls)
        g.gravar(mapa, g.trocar(s, "</urlset>", linhas + "</urlset>", "sitemap.xml"))
    print("descontos (%s): %d itens, %d cidades" % (modo, sum(map(len, por_cidade.values())), len(cidades)))
