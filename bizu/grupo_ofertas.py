#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Página de destino do grupo de ofertas no WhatsApp (/grupo-de-ofertas/), pedido de 16/12/2026.

Feita para o anúncio da Meta, que não aceita o link do WhatsApp como destino: a página só tem um botão que abre o
grupo (sem redirecionamento automático). Usa a página de privacidade gerada como moldura (topo, estilo, rodapé),
como descontos.py. As fotos vêm de bizu/ofertas/ e vão para img/ofertas/ em WebP.
"""
import html
import os
import re

from PIL import Image

import icones

e = html.escape
AQUI = os.path.dirname(os.path.abspath(__file__))
FOTOS = os.path.join(AQUI, "ofertas")
CAMINHO = "/grupo-de-ofertas/"
TITULO = "Descontos pra tropa no seu WhatsApp"
SUB = ("Grupo Bizu da Tropa - Ofertas: achados de coturno, mochila, cantil, lanterna e mais. "
       "Entrar é grátis e só os admins postam.")
DESCRICAO = "Grupo de ofertas do Bizu da Tropa no WhatsApp: achados de coturno, mochila, cantil, lanterna e mais. Entrar é grátis."
NOTA = "Descontos de ofertas postadas no grupo em 16/12/2026. Preços mudam."
AFILIADO = "Os links do grupo são de afiliado: ganhamos uma pequena comissão quando você compra, sem custo a mais para você."
# (arquivo em bizu/ofertas, nome, desconto)
ITENS = [
    ("02-coturno-adventure.jpg", "Coturno de couro Adventure", 56),
    ("05-mochila.jpg", "Mochila tática 50 L", 51),
    ("08-cantil.jpg", "Cantil 900 ml", 42),
    ("11-lanterna.jpg", "Lanterna tática T9", 38),
    ("14-meia.jpg", "Meia esportiva cano longo", 32),
    ("13-necessaire.jpg", "Necessaire dobrável", 32),
]
WHATS = ("M12 2.2a9.8 9.8 0 0 0-8.4 14.8L2.2 21.8l4.9-1.3A9.8 9.8 0 1 0 12 2.2zm0 17.8a8 8 0 0 1-4.1-1.1l-.3-.2-2.9.8.8-2.8-.2-.3"
         "A8 8 0 1 1 12 20zm4.4-6c-.2-.1-1.4-.7-1.7-.8-.2-.1-.4-.1-.5.1l-.8 1c-.1.2-.3.2-.5.1a6.6 6.6 0 0 1-3.3-2.9c-.2-.4.2-.4.7-1.3"
         ".1-.2 0-.3 0-.4l-.8-1.8c-.2-.5-.4-.4-.5-.4h-.5a.9.9 0 0 0-.7.3 2.8 2.8 0 0 0-.9 2.1 4.9 4.9 0 0 0 1 2.6 11.2 11.2 0 0 0 4.3 3.8"
         "c1.6.7 2.2.7 3 .6a2.5 2.5 0 0 0 1.7-1.2 2 2 0 0 0 .1-1.2c0-.1-.2-.2-.4-.3z")

ESTILO = """<style id="css-grupo-ofertas">
.go{max-width:760px;margin:0 auto;padding:16px 16px 40px}
.go-hero{background:linear-gradient(160deg,#1E4129,#11261A);border:1px solid #DDB05A;border-radius:18px;padding:20px 18px 18px;color:#F4F6EF}
.go-hero .go-eb{margin:0 0 8px;font:600 12px/1.2 var(--body);letter-spacing:.08em;text-transform:uppercase;color:#DDB05A}
.go-hero h1{margin:0 0 10px;font:700 2rem/1.05 var(--display);color:#F4F6EF;text-transform:uppercase}
.go-hero p.go-sub{margin:0 0 16px;font:400 1.02rem/1.45 var(--body);color:#F4F6EF}
.go-bt{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;min-height:58px;padding:0 22px;border-radius:12px;background:#DDB05A;color:#11261A;font:700 1.15rem var(--body);text-decoration:none;box-shadow:0 4px 14px rgba(0,0,0,.25);box-sizing:border-box}
.go-bt:hover{background:#E9C477;text-decoration:none;color:#11261A}.go-bt:focus-visible{outline:3px solid #F4F6EF;outline-offset:3px}
.go-bt svg{width:26px;height:26px;flex:none}
.go-hero .go-mini{margin:10px 0 0;text-align:center;font:400 .85rem/1.3 var(--body);color:#C9D3C4}
.go-ja{margin-top:26px}.go-ja h2{margin:0 0 12px;font:700 1.35rem/1.1 var(--display);text-transform:uppercase;color:var(--ink)}
.go-grade{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:0;padding:0;list-style:none}
.go-grade li{position:relative;background:var(--surface);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.go-grade .go-ft{display:block;aspect-ratio:1;background:#fff;padding:8px;box-sizing:border-box}
.go-grade img{display:block;width:100%;height:100%;object-fit:contain}
.go-grade b{display:block;padding:8px 10px 10px;font:600 .92rem/1.25 var(--body);color:var(--ink)}
.go-selo{position:absolute;top:8px;left:8px;padding:3px 8px;border-radius:999px;background:#B3261E;color:#fff;font:700 .9rem/1.2 var(--body)}
.go-nota{margin:10px 0 0;font:400 .85rem/1.35 var(--body);color:var(--muted)}
.go-af{margin:26px 0 0;padding-top:14px;border-top:1px solid var(--line);font:400 .85rem/1.45 var(--body);color:var(--muted)}
@media (min-width:700px){.go{padding-top:28px}.go-hero{padding:30px 32px 26px}.go-hero h1{font-size:2.6rem}.go-bt{width:auto;min-width:300px}.go-hero .go-mini{text-align:left}
  .go-grade{grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}}
</style>
"""


# 17/12/2026: conta o toque (Pixel Lead + GA + contador abacus) e só então abre o convite na mesma aba;
# Pixel e GA carregam no load (página de anúncio).
LEAD = "<script>(function(){var w=window,d=document,b=d.querySelector('.go-bt');w.addEventListener('load',function(){if(w.bzEspera)w.bzEspera(function(){})});if(!b)return;var ult=0;b.addEventListener('click',function(e){if(e.defaultPrevented||e.button||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();var h=b.href,ido=0;function vai(){if(ido)return;ido=1;location.href=h}if(Date.now()-ult>2000){ult=Date.now();try{fetch('https://abacus.jasoncameron.dev/hit/bizudatropa-com/grupo-ofertas-entrar',{keepalive:true}).catch(function(){})}catch(x){}try{gtag('event','grupo_ofertas_entrar',{transport_type:'beacon'})}catch(x){}try{fbq('track','Lead',{content_name:'Grupo de ofertas WhatsApp'})}catch(x){}}if(w.bzEspera)w.bzEspera(function(){setTimeout(vai,300)});else setTimeout(vai,300);setTimeout(vai,1500)})})();</script>\n"
ADSENSE = re.compile(r'<script async src="https://pagead2\.googlesyndication\.com/[^"]*"[^>]*></script>\n?')
BOTAO_LINK = 'href="%s" rel="sponsored"' % icones.GRUPO_URL


def fotos(destino):
    pasta = os.path.join(destino, "img", "ofertas")
    os.makedirs(pasta, exist_ok=True)
    nomes = []
    for arq, _, _ in ITENS:
        nome = os.path.splitext(arq)[0] + "-v2.webp"  # nome novo: cache de 30 dias
        im = Image.open(os.path.join(FOTOS, arq)).convert("RGB")
        im.thumbnail((360, 360))  # 17/12/2026: fotos menores (cabem 2x no celular)
        im.save(os.path.join(pasta, nome), "WEBP", quality=72, method=6)
        nomes.append(nome)
    return nomes


def gerar(g, destino):
    nomes = fotos(destino)
    cartoes = "".join(
        '<li><span class="go-ft"><img src="/img/ofertas/%s" alt="%s" width="480" height="480" loading="lazy"></span>'
        '<span class="go-selo">&minus;%d%%</span><b>%s</b></li>' % (n, e(nome), pct, e(nome))
        for n, (_, nome, pct) in zip(nomes, ITENS))
    whats = '<svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor"><path d="%s"/></svg>' % WHATS
    miolo = ('<main id="grupo-de-ofertas" class="go">\n'
             '<section class="go-hero"><p class="go-eb">Grupo de ofertas no WhatsApp</p><h1>%s</h1><p class="go-sub">%s</p>'
             '<a class="go-bt" %s>%s<span>Entrar no grupo</span></a><p class="go-mini">Abre o WhatsApp. Grátis.</p></section>\n'
             '<section class="go-ja" aria-labelledby="go-ja-t"><h2 id="go-ja-t">Já passou no grupo</h2><ul class="go-grade">%s</ul>'
             '<p class="go-nota">%s</p></section>\n'
             '<p class="go-af">%s <a href="/privacidade">Política de privacidade</a></p>\n</main>'
             % (e(TITULO), e(SUB), BOTAO_LINK, whats, cartoes, e(NOTA), e(AFILIADO)))
    onde = "privacidade.html"
    s = g.ler(os.path.join(destino, onde))
    titulo = "Grupo de ofertas no WhatsApp · %s" % g.MARCA
    s = re.sub(r"<title>.*?</title>", lambda m: "<title>%s</title>" % e(titulo), s, count=1)
    for attr, valor in (('name="description"', DESCRICAO), ('property="og:description"', DESCRICAO), ('property="og:title"', titulo)):
        s, n = re.subn(r'<meta %s content="[^"]*">' % attr, lambda m: '<meta %s content="%s">' % (attr, e(valor)), s, count=1)
        if n != 1:
            raise SystemExit("grupo de ofertas: não achei %s em %s" % (attr, onde))
    url = g.NOVO + CAMINHO
    s = g.trocar(s, '<link rel="canonical" href="%s/privacidade">' % g.NOVO, '<link rel="canonical" href="%s">' % url, onde)
    s = g.trocar(s, '<meta property="og:url" content="%s/privacidade">' % g.NOVO, '<meta property="og:url" content="%s">' % url, onde)
    s = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", s, flags=re.S)
    s = re.sub(r'<p class="bz-indep">[^<]*</p>\s*', "", s)
    s, n = ADSENSE.subn("", s)  # 17/12/2026: sem AdSense nesta página de anúncio (211 KB)
    if n != 1:
        raise SystemExit("grupo de ofertas: não achei o AdSense em %s" % onde)
    s = g.trocar(s, '<link rel="canonical" href="%s">' % url, '<link rel="canonical" href="%s">\n<link rel="preconnect" href="https://chat.whatsapp.com">' % url, onde)
    s = g.trocar(s, "</head>", ESTILO + "</head>", onde)
    s, n = re.subn(r"<main\b.*?</main>", lambda m: miolo, s, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("grupo de ofertas: a moldura mudou (privacidade.html)")
    # 16/12/2026: evento Lead do Pixel da Meta no clique do botão (só nesta página; o fbq vem de medicao.py)
    s = g.trocar(s, "</body>", LEAD + "</body>", onde)
    g.gravar(os.path.join(destino, CAMINHO.strip("/"), "index.html"), s)
