#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Página de destino do grupo de ofertas "No Precinho" no WhatsApp (/grupo-de-ofertas/), destino do anúncio da Meta.

23/12/2026: página própria, com visual de Natal e marca No Precinho (sem o topo, o menu e o tema do Bizu). O modelo, a
arte, a fonte e as fotos ficam em bizu/no-precinho/ e vão para img/no-precinho/. O bloco de medição (Pixel e GA4) e o
meta robots são copiados da página de privacidade já pronta, então este módulo roda por último no gerador.
O botão abre o grupo sem redirecionamento automático (a Meta não aceita o link do WhatsApp como destino).
"""
import html
import os
import re
import shutil

import icones

e = html.escape
AQUI = os.path.dirname(os.path.abspath(__file__))
PASTA = os.path.join(AQUI, "no-precinho")
CAMINHO = "/grupo-de-ofertas/"
TITULO = "No Precinho | Ofertas todo dia no WhatsApp"
DESCRICAO = "Ofertas de Natal todo dia no seu WhatsApp, só com 25% de desconto ou mais. Entrar no grupo é grátis e você sai quando quiser."
AFILIADO = "Os links do grupo são de afiliado: ganhamos uma pequena comissão quando você compra, sem custo a mais para você."
# Ofertas enviadas ao grupo em 22/12/2026, das 12:17 às 12:22, com o preço e o desconto anotados no envio.
DATA = "22/12/2026"
# (foto, nome, de, por, desconto)
ITENS = [
    ("chinelo-havaianas.webp", "Chinelo Havaianas Brasil Twist, preto", "94,99", "45,12", 52),
    ("relogio-casio.webp", "Relógio digital Casio W-800HG-9AVD", "199,00", "143,45", 27),
    ("portugues-mico.webp", "Livro Português para não pagar mico", "59,90", "29,83", 50),
    ("cueca-mash.webp", "Kit 4 cuecas boxer Mash em algodão", "79,90", "53,80", 32),
]
ARQUIVOS = [i[0] for i in ITENS] + ["archivo-black.woff2", "icone.svg", "icone-180.png", "og-natal.jpg"]
WHATS = ("M12 2.2a9.8 9.8 0 0 0-8.4 14.8L2.2 21.8l4.9-1.3A9.8 9.8 0 1 0 12 2.2zm0 17.8a8 8 0 0 1-4.1-1.1l-.3-.2-2.9.8.8-2.8-.2-.3"
         "A8 8 0 1 1 12 20zm4.4-6c-.2-.1-1.4-.7-1.7-.8-.2-.1-.4-.1-.5.1l-.8 1c-.1.2-.3.2-.5.1a6.6 6.6 0 0 1-3.3-2.9c-.2-.4.2-.4.7-1.3"
         ".1-.2 0-.3 0-.4l-.8-1.8c-.2-.5-.4-.4-.5-.4h-.5a.9.9 0 0 0-.7.3 2.8 2.8 0 0 0-.9 2.1 4.9 4.9 0 0 0 1 2.6 11.2 11.2 0 0 0 4.3 3.8"
         "c1.6.7 2.2.7 3 .6a2.5 2.5 0 0 0 1.7-1.2 2 2 0 0 0 .1-1.2c0-.1-.2-.2-.4-.3z")

# Conta o toque (contador abacus + GA + Pixel Lead) e só então abre o convite na mesma aba; Pixel e GA carregam no load.
# 23/12/2026: vale para os dois botões da página.
LEAD = "<script>(function(){var w=window,d=document,bs=d.querySelectorAll('.go-bt');w.addEventListener('load',function(){if(w.bzEspera)w.bzEspera(function(){})});var ult=0;[].forEach.call(bs,function(b){b.addEventListener('click',function(e){if(e.defaultPrevented||e.button||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();var h=b.href,ido=0;function vai(){if(ido)return;ido=1;location.href=h}if(Date.now()-ult>2000){ult=Date.now();try{fetch('https://abacus.jasoncameron.dev/hit/bizudatropa-com/grupo-ofertas-entrar',{keepalive:true}).catch(function(){})}catch(x){}try{gtag('event','grupo_ofertas_entrar',{transport_type:'beacon'})}catch(x){}try{fbq('track','Lead',{content_name:'Grupo de ofertas WhatsApp'})}catch(x){}}if(w.bzEspera)w.bzEspera(function(){setTimeout(vai,300)});else setTimeout(vai,300);setTimeout(vai,1500)})})})();</script>\n"
BOTAO = ('<a class="go-bt" href="%s" rel="sponsored"><svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor"><path d="%s"/></svg>'
         '<span><b>Entrar no</b> <b>grupo grátis</b></span></a>' % (icones.GRUPO_URL, WHATS))


def achar(padrao, s):
    achados = re.findall(padrao, s, re.S)
    if len(achados) != 1:
        raise SystemExit("grupo de ofertas: esperava 1 trecho %s em privacidade.html, achei %d" % (padrao, len(achados)))
    return achados[0]


def gerar(g, destino):
    img = os.path.join(destino, "img", "no-precinho")
    os.makedirs(img, exist_ok=True)
    for nome in ARQUIVOS:
        shutil.copyfile(os.path.join(PASTA, nome), os.path.join(img, nome))
    cartoes = "\n".join(
        '<li><img src="/img/no-precinho/%s" alt="" width="400" height="400" loading="lazy" decoding="async"><i>%d%% OFF</i>'
        '<div><h3>%s</h3><s>De R$ %s</s><b>R$ %s</b></div></li>' % (foto, pct, e(nome), de, por)
        for foto, nome, de, por, pct in ITENS)
    base = g.ler(os.path.join(destino, "privacidade.html"))
    s = g.ler(os.path.join(PASTA, "modelo.html"))
    for chave, valor in (
            ("TITULO", e(TITULO)), ("DESCRICAO", e(DESCRICAO)), ("URL", g.NOVO + CAMINHO), ("BASE", g.NOVO),
            ("ADSENSE", achar(r'<meta name="google-adsense-account" content="([^"]*)">', base)),
            ("TERCEIROS", achar(r'<script id="terceiros">.*?</script>', base)),
            ("BOTAO", BOTAO), ("PRESENTES", g.ler(os.path.join(PASTA, "presentes.svg")).strip()), ("DATA", DATA),
            ("CARTOES", cartoes), ("AFILIADO", e(AFILIADO)), ("LEAD", LEAD)):
        s = g.trocar(s, "{{%s}}" % chave, valor, "no-precinho/modelo.html")
    if "{{" in s:
        raise SystemExit("grupo de ofertas: sobrou marcador no modelo")
    g.gravar(os.path.join(destino, CAMINHO.strip("/"), "index.html"), s)
