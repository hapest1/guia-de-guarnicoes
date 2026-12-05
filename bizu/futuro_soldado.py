#!/usr/bin/env python3
"""Página "Bizu do futuro Soldado" (/bizu-do-futuro-soldado). Chamado por: gerar_bizu.py [site|app] --futuro-soldado

No site e no app. Sem a opção, nada desta página entra: nem a página, nem o item do menu, nem o cartão
da tela inicial. Textos: bizu/futuro_soldado.json, gravado por futuro_soldado_importar.py a partir do Markdown do Leonardo.

Se houver texto marcado como provisório, a página sai com o aviso TEXTO PROVISÓRIO, com "noindex", fora do sitemap e
sem o bloco de perguntas (FAQPage) para o Google. Seção final exige fonte e data de conferência.
"""
import datetime
import io
import json
import os
import re

AQUI = os.path.dirname(os.path.abspath(__file__))
CAMINHO = "/bizu-do-futuro-soldado"
# desenhos simples (traço), sem brasões nem símbolos oficiais
ICONES = {
    "alistamento": '<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4M9 12h7M9 16h7"/>',
    "selecao": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V2.5h6V4M8.5 13l2.5 2.5 4.5-5"/>',
    "incorporacao": '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    "dinheiro-e-direitos": '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.8"/><path d="M6 9.5v5M18 9.5v5"/>',
    "preparacao-fisica": '<path d="M3 9v6M6.5 6.5v11M17.5 6.5v11M21 9v6M6.5 12h11"/>',
    "hierarquia-e-conduta": '<path d="M3 20h5v-5h5v-5h5V5h3"/>',
    "depois-do-servico": '<path d="M4 12h15M13 6l6 6-6 6"/>',
    "perguntas-da-familia": '<path d="M3 11l9-7 9 7"/><path d="M5.5 9.5V20h13V9.5"/><path d="M10 20v-5h4v5"/>',
}
ICONE_INICIO = '<circle cx="12" cy="7" r="3.5"/><path d="M5 21c0-4 3-7 7-7s7 3 7 7"/>'
SELO = '<span class="fs-prov">Texto provisório</span>'
ESTILO = """<style id="css-futuro-soldado">#futuro-soldado{padding-bottom:28px}.bz-hero .crumbs-g{color:var(--brand-muted);margin:0 0 6px -6px}
.bz-hero .fs-aviso{max-width:54ch;margin-top:16px;padding-left:12px;border-left:3px solid var(--gold);font-size:.9375rem;line-height:1.45}
.fs-prov{display:inline-block;background:var(--mark-soft);color:var(--warn);font:700 .8125rem/1.3 var(--body);text-transform:uppercase;letter-spacing:.04em;border-radius:6px;padding:3px 8px}.bz-hero .fs-prov{margin-top:14px}.bz-ac-c>.fs-prov{margin:0 0 10px}
.fs-c h3{font:600 1.2rem/1.2 var(--display);margin:18px 0 6px}.fs-c>p,.fs-c>ul{max-width:70ch}.fs-c>p{margin:0 0 10px}.fs-c ul{margin:0 0 12px;padding-left:1.2em}.fs-c li{margin-bottom:8px}
.fs-c .tbl-wrap{max-width:70ch;margin:0 0 12px}.fs-c table{min-width:0}.fs-c td,.fs-c th{padding-right:8px}
.fs-c .fs-bizu{background:var(--mark-soft);border-radius:var(--r);padding:12px 14px;margin:14px 0 0}
.fs-fontes{max-width:70ch;margin-top:16px;padding-top:12px;border-top:1px solid var(--line);font-size:.9375rem;color:var(--muted);overflow-wrap:anywhere}.fs-fontes b{color:var(--ink)}.fs-fontes p{margin:0 0 6px;line-height:2}.fs-fontes a{padding:5px 0}
.fs-faq{padding-block:12px 0}.fs-faq .bz-ac-card{padding:18px 16px 8px}.fs-faq h2{font:700 1.45rem/1.1 var(--display);margin:0 0 4px}.fs-faq h3{margin-top:16px}
.fs-fim{margin-top:16px;color:var(--muted)}.fs-fim p{margin:0 0 8px}</style>
"""


def e(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def rico(t):
    """Texto com **negrito** e [link](https://...)."""
    t = e(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', t)


def simples(t):
    """O mesmo texto sem marcas, para os dados estruturados."""
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t).replace("**", "")


def data_br(iso):
    a, m, d = iso.split("-")
    return "%s/%s/%s" % (d, m, a)


def carregar():
    d = json.load(io.open(os.path.join(AQUI, "futuro_soldado.json"), encoding="utf-8"))
    for campo in ("menu", "h1", "titulo", "descricao", "intro", "aviso", "inicio_resumo", "inicio_botao"):
        if not d.get(campo):
            raise SystemExit("futuro soldado: falta %s" % campo)
    vistos = set()
    for s in d["secoes"]:
        if not re.fullmatch(r"[a-z][a-z0-9-]*", s.get("id", "")) or s["id"] in vistos or s["id"] not in ICONES:
            raise SystemExit("futuro soldado: id de seção inválido, repetido ou sem ícone: %s" % s.get("id"))
        vistos.add(s["id"])
        for campo in ("titulo", "resumo", "texto"):
            if not s.get(campo):
                raise SystemExit("futuro soldado: seção %s sem %s" % (s["id"], campo))
        for f in s.get("fontes", []):
            if not f.get("nome") or not re.match(r"https?://", f.get("url", "")):
                raise SystemExit("futuro soldado: fonte sem nome ou sem endereço na seção %s" % s["id"])
        if s.get("conferido"):
            datetime.date.fromisoformat(s["conferido"])
        if not s.get("provisorio") and not (s.get("fontes") and s.get("conferido")):
            raise SystemExit("futuro soldado: a seção %s está como final, mas falta fonte ou data de conferência" % s["id"])
    d["tem_provisorio"] = bool(d.get("provisorio")) or any(s.get("provisorio") for s in d["secoes"])
    return d


def rel(url):
    """Sites do governo (gov.br, mil.br, jus.br, leg.br): só noopener. Os outros (blogs, lojas, jornais, cópias): nofollow também."""
    host = re.match(r"https?://([^/:]+)", url).group(1).lower()
    return "noopener" if re.search(r"(^|[.])(gov|mil|jus|leg)[.]br$", host) else "nofollow noopener"


def tabela(t):
    cabeca = "".join('<th scope="col">%s</th>' % e(c) for c in t["cabeca"])
    linhas = "".join("<tr>%s</tr>" % "".join('<td%s>%s</td>' % (' class="k"' if i == 0 else "", rico(c)) for i, c in enumerate(l)) for l in t["linhas"])
    return '<div class="tbl-wrap"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (cabeca, linhas)


def corpo_secao(s):
    partes = [SELO] if s.get("provisorio") else []
    for b in s["texto"]:
        if isinstance(b, str):
            partes.append("<p>%s</p>" % rico(b))
        elif "sub" in b:
            partes.append("<h3>%s</h3>" % e(b["sub"]))
        elif "lista" in b:
            partes.append("<ul>%s</ul>" % "".join("<li>%s</li>" % rico(i) for i in b["lista"]))
        elif "tabela" in b:
            partes.append(tabela(b["tabela"]))
        else:
            raise SystemExit("futuro soldado: bloco desconhecido na seção %s: %s" % (s["id"], b))
    if s.get("bizu"):
        partes.append('<p class="fs-bizu"><b>Bizu de ouro:</b> %s</p>' % rico(s["bizu"]))
    fontes = " · ".join('<a href="%s" target="_blank" rel="%s">%s</a>%s' % (e(f["url"]), rel(f["url"]), e(f["nome"]), " (%s)" % e(f["nota"]) if f.get("nota") else "")
                        for f in s.get("fontes", []))
    partes.append('<div class="fs-fontes"><p><b>Fontes:</b> %s</p><p>Conferido em %s.</p></div>'
                  % (fontes or "a incluir.", data_br(s["conferido"]) if s.get("conferido") else "(a preencher)"))
    return "".join(partes)


def pagina(g, base, d):
    """Usa a página de privacidade gerada como moldura (topo, estilo, rodapé, Analytics e AdSense)."""
    url = g.NOVO + CAMINHO
    titulo = "%s · %s" % (d["titulo"], g.MARCA)
    s = base
    s = re.sub(r"<title>.*?</title>", lambda m: "<title>%s</title>" % e(titulo), s, count=1)
    for attr, valor in (('name="description"', d["descricao"]), ('property="og:description"', d["descricao"]), ('property="og:title"', titulo)):
        s = re.sub(r'<meta %s content="[^"]*">' % attr, lambda m: '<meta %s content="%s">' % (attr, e(valor)), s, count=1)
    s = g.trocar(s, '<link rel="canonical" href="%s/privacidade">' % g.NOVO, '<link rel="canonical" href="%s">' % url, "privacidade.html")
    s = g.trocar(s, '<meta property="og:url" content="%s/privacidade">' % g.NOVO, '<meta property="og:url" content="%s">' % url, "privacidade.html")
    if d["tem_provisorio"]:
        s = g.trocar(s, '<meta name="robots" content="index,follow,max-image-preview:large">', '<meta name="robots" content="noindex,follow">', "privacidade.html")
    s = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", s, flags=re.S)

    datas = [x["conferido"] for x in d["secoes"] if x.get("conferido")]
    ld = [{"@context": "https://schema.org", "@type": "WebPage", "name": d["h1"], "headline": d["titulo"], "description": d["descricao"],
           "url": url, "inLanguage": "pt-BR", "dateModified": max(datas) if datas else g.HOJE,
           "isPartOf": {"@type": "WebSite", "name": g.MARCA, "url": g.NOVO + "/"},
           "publisher": {"@type": "Organization", "name": g.MARCA, "url": g.NOVO + "/"}},
          {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": g.MARCA, "item": g.NOVO + "/"},
              {"@type": "ListItem", "position": 2, "name": d["h1"], "item": url}]}]
    faq = d.get("faq", [])
    if faq and not d["tem_provisorio"]:
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": simples(p["pergunta"]), "acceptedAnswer": {"@type": "Answer", "text": simples(p["resposta"])}} for p in faq]})
    blocos = "".join('<script type="application/ld+json">%s</script>\n' % json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in ld)
    s = g.trocar(s, "</head>", blocos + g.SANFONA_CABECA + ESTILO + "</head>", "privacidade.html")

    secoes = "".join(g.sanfona(x["id"], "", e(x["titulo"]), corpo_secao(x)).replace('class="bz-ac-c"', 'class="bz-ac-c fs-c"', 1) for x in d["secoes"])
    secoes = g.cartoes_com_icone(secoes, {x["id"]: (ICONES[x["id"]], e(x["resumo"])) for x in d["secoes"]})
    perguntas = ""
    if faq:
        perguntas = ('<section class="wrap fs-faq" aria-labelledby="perguntas"><div class="bz-ac-card fs-c"><h2 id="perguntas">Perguntas frequentes</h2>%s%s</div></section>\n'
                     % ('<p style="margin:6px 0 0">%s</p>' % SELO if d["tem_provisorio"] else "",
                        "".join("<h3>%s</h3><p>%s</p>" % (rico(p["pergunta"]), rico(p["resposta"])) for p in faq)))
    main = ('<main id="futuro-soldado">\n<section class="wrap bz-hero">'
            '<nav class="crumbs-g" aria-label="Caminho"><a href="/">Início</a> › %s</nav>' % e(d["h1"])
            + "<h1>%s</h1><p>%s</p>" % (e(d["h1"]), e(d["intro"]))
            + '<p class="fs-aviso">%s</p>' % e(d["aviso"])
            + ('<p style="margin:0">%s</p>' % SELO if d["tem_provisorio"] else "") + "</section>\n"
            + secoes + perguntas
            + '<section class="wrap fs-fim"><p><a href="/contribuir?tipo=correcao#sugestao">Informar erro ou sugerir um tema</a></p></section>\n'
            + g.SANFONA_SCRIPT + "</main>")
    s, n = re.subn(r"<main\b.*?</main>", lambda m: main, s, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("futuro soldado: a moldura mudou (privacidade.html)")
    return s


def menu(s, rotulo, atual):
    """Item "Futuro Soldado" no menu, depois de Descontos (sem Descontos, antes de Comparar)."""
    link = '<a href="%s"%s>%s</a>' % (CAMINHO, ' aria-current="page"' if atual else "", e(rotulo))
    s, n = re.subn(r'(\r?\n[ \t]*)(<a href="/descontos/"[^>]*>Descontos</a>)', lambda m: m.group(0) + m.group(1) + link, s, count=1)
    if not n:
        s = re.sub(r'(\r?\n[ \t]*)(<a href="/comparar")', lambda m: m.group(1) + link + m.group(0), s, count=1)
    return s


def gerar(g, destino, modo="site"):
    d = carregar()
    g.gravar(os.path.join(destino, CAMINHO.strip("/") + ".html"), pagina(g, g.ler(os.path.join(destino, "privacidade.html")), d))

    # menu de todas as páginas; "Hotéis de Trânsito" passa para dentro de "Ferramentas" para o menu continuar numa linha
    if "/hoteis-de-transito" not in g.MENU_FERRAMENTAS:
        g.MENU_FERRAMENTAS.append("/hoteis-de-transito")
    com_menu = 0
    for pasta, _, nomes in os.walk(destino):
        for nome in nomes:
            if not nome.endswith(".html"):
                continue
            p = os.path.join(pasta, nome)
            s = antes = g.ler(p)
            s = menu(s, d["menu"], os.path.relpath(p, destino).replace("\\", "/") == CAMINHO.strip("/") + ".html")
            if s != antes:
                com_menu += 1
                g.gravar(p, s)

    # cartão na tela inicial: no site, antes do cartão do app; no app, depois dos descontos
    ancora = '<section class="wrap bz-ac" id="bz-app-sec">' if modo == "site" else '<section class="wrap soon" id="sobre">'
    inicio = os.path.join(destino, "index.html")
    grade = "".join('<a href="%s#%s"><b>%s</b><span>%s</span></a>' % (CAMINHO, x["id"], e(x["titulo"]), e(x["resumo"])) for x in d["secoes"])
    cartao = g.sanfona("bz-soldado", "", e(d["h1"]),
                       ('<p style="margin:0">%s</p>' % SELO if d["tem_provisorio"] else "")
                       + '<div class="bz-grid" style="margin-top:4px">%s</div>' % grade
                       + '<p class="bz-acoes"><a class="bz-btn" href="%s">%s</a></p>' % (CAMINHO, e(d["inicio_botao"])))
    cartao = g.cartoes_com_icone(cartao, {"bz-soldado": (ICONE_INICIO, e(d["inicio_resumo"]))})
    g.gravar(inicio, g.trocar(g.ler(inicio), ancora, cartao + ancora, "index.html"))

    if modo == "site" and not d["tem_provisorio"]:
        mapa = os.path.join(destino, "sitemap.xml")
        s = g.ler(mapa)
        nl = "\r\n" if "\r\n" in s else "\n"
        linha = "  <url><loc>%s%s</loc><lastmod>%s</lastmod><changefreq>monthly</changefreq><priority>0.8</priority></url>%s" % (g.NOVO, CAMINHO, g.HOJE, nl)
        g.gravar(mapa, g.trocar(s, "</urlset>", linha + "</urlset>", "sitemap.xml"))
    print("futuro soldado: %d seções, menu em %d páginas, %s" % (len(d["secoes"]), com_menu,
          "PROVISÓRIO (noindex, fora do sitemap, sem FAQ)" if d["tem_provisorio"] else "final (no sitemap, %d perguntas no FAQ)" % len(d.get("faq", []))))
