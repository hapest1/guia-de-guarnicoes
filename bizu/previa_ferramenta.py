#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Separa a página inicial e páginas novas de bizu/saida/site para abrir num subdomínio de prévia (saída: bizu/saida/previa).

Uso: python bizu/previa_ferramenta.py <subdominio completo> comparador-de-soldo [outra ...]
A prévia sai com noindex e sem contador, Analytics, Pixel, AdSense e faixa do app. O que não está nela abre no site no ar.
"""
import io
import os
import re
import shutil
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
SITE, PREVIA = os.path.join(AQUI, "saida", "site"), os.path.join(AQUI, "saida", "previa")
FORA = (r'<script id="terceiros">.*?</script>', r'<script async src="https://pagead2[^>]*></script>', r'<script id="bz-anuncios">.*?</script>', r'<meta name="google-adsense-account"[^>]*>',
        r'<meta name="apple-itunes-app"[^>]*>', r'<script src="/contador\.js"[^>]*></script>')
host, paginas = sys.argv[1], ["index"] + sys.argv[2:]
shutil.rmtree(PREVIA, ignore_errors=True)  # servidor local aberto nesta pasta trava a limpeza no Windows
os.makedirs(PREVIA, exist_ok=True)


def grava(nome, s):
    os.makedirs(os.path.dirname(os.path.join(PREVIA, nome)), exist_ok=True)  # páginas em subpasta (guias/..., descontos/...)
    io.open(os.path.join(PREVIA, nome), "w", encoding="utf-8", newline="").write(s)


for nome in paginas:
    s = io.open(os.path.join(SITE, nome + ".html"), encoding="utf-8", newline="").read()
    for p in FORA:
        s = re.sub(p, "", s, flags=re.S)
    if re.search(r"googletagmanager|fbevents|pagead2|contador\.js", s):
        raise SystemExit("prévia: sobrou código de medição em %s" % nome)
    s, n = re.subn(r'<meta name="robots"[^>]*>', '<meta name="robots" content="noindex,nofollow">', s)
    if n != 1:
        raise SystemExit("prévia: etiqueta robots não encontrada em %s" % nome)
    grava(nome + ".html", s)
    for arq in set(re.findall(r'(?:href|src)=\\?"/([\w.-]+\.(?:css|js|svg|png|webp|ico|webmanifest))(?:\?[^"]*)?\\?"', s)):
        shutil.copyfile(os.path.join(SITE, arq), os.path.join(PREVIA, arq))
grava("robots.txt", "User-agent: *\nDisallow: /\n")
grava(".htaccess", """Options -Indexes
RewriteEngine On
RewriteCond %%{HTTP_HOST} !^%s$ [NC]
RewriteRule ^ - [R=404,L]
RewriteRule ^(%s)/?$ $1.html [L]
RewriteCond %%{REQUEST_FILENAME} !-f
RewriteCond %%{REQUEST_FILENAME} !-d
RewriteRule ^(.*)$ https://bizudatropa.com/$1 [R=302,L]
<IfModule mod_headers.c>
Header set X-Robots-Tag "noindex, nofollow"
</IfModule>
""" % (re.escape(host), "|".join(sys.argv[2:])))
print("prévia:", sorted(os.listdir(PREVIA)))
