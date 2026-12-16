#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Moldura comum às páginas das ferramentas de cálculo (Comparador de Soldo, Soldo Líquido, Teste Físico).

pagina(...) usa a página de privacidade gerada como moldura, como o Bizu do futuro Soldado: troca título, descrição,
endereço e miolo, grava a página na raiz do site e inclui a linha no sitemap.
"""
import html
import json
import os
import re

import posto

e = html.escape


def moeda(v):
    return "{:,.2f}".format(v).replace(",", "_").replace(".", ",").replace("_", ".")


def link(url, nome):
    return '<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(url), e(nome))


def pagina(g, destino, caminho, nome, resumo, descricao, data, estilo, miolo, dados_id, dados, js, com_posto=True):
    """resumo: o que vem depois do nome no título da aba. dados: vai em JSON na página, no elemento dados_id.
    com_posto=False: a página não usa a escolha do posto (posto.js não entra)."""
    url, titulo, onde = g.NOVO + caminho, "%s: %s · %s" % (nome, resumo, g.MARCA), "privacidade.html"
    s = g.ler(os.path.join(destino, onde))
    s = re.sub(r"<title>.*?</title>", lambda m: "<title>%s</title>" % e(titulo), s, count=1)
    for attr, valor in (('name="description"', descricao), ('property="og:description"', descricao), ('property="og:title"', titulo)):
        s, n = re.subn(r'<meta %s content="[^"]*">' % attr, lambda m: '<meta %s content="%s">' % (attr, e(valor)), s, count=1)
        if n != 1:
            raise SystemExit("ferramenta: não achei %s em %s" % (attr, onde))
    s = g.trocar(s, '<link rel="canonical" href="%s/privacidade">' % g.NOVO, '<link rel="canonical" href="%s">' % url, onde)
    s = g.trocar(s, '<meta property="og:url" content="%s/privacidade">' % g.NOVO, '<meta property="og:url" content="%s">' % url, onde)
    s = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", s, flags=re.S)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "name": nome, "description": descricao, "url": url, "inLanguage": "pt-BR", "dateModified": data,
         "isPartOf": {"@type": "WebSite", "name": g.MARCA, "url": g.NOVO + "/"}},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Início", "item": g.NOVO + "/"},
                                                        {"@type": "ListItem", "position": 2, "name": nome, "item": url}]}]}
    s = g.trocar(s, "</head>", '<script type="application/ld+json">%s</script>\n%s</head>' % (json.dumps(ld, ensure_ascii=False), estilo), onde)
    s = re.sub(r'<p class="bz-indep">[^<]*</p>\s*', "", s)  # a moldura é a privacidade, que mantém essa linha no rodapé
    s, n = re.subn(r"<main\b.*?</main>", lambda m: miolo, s, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("ferramenta: a moldura mudou (privacidade.html)")
    embutido = '<script type="application/json" id="%s">%s</script>\n' % (dados_id, json.dumps(dados, ensure_ascii=False, separators=(",", ":")))
    s = g.trocar(s, "</body>", embutido + (posto.script(g, destino) if com_posto else "") + "".join(posto.arquivo(g, destino, j) for j in ([js] if isinstance(js, str) else js)) + "</body>", onde)
    g.gravar(os.path.join(destino, caminho.strip("/") + ".html"), s)
    mapa = os.path.join(destino, "sitemap.xml")
    linha = "  <url><loc>%s</loc><lastmod>%s</lastmod><changefreq>monthly</changefreq><priority>0.8</priority></url>\n" % (url, data)
    g.gravar(mapa, g.trocar(g.ler(mapa), "</urlset>", linha + "</urlset>", "sitemap.xml"))
