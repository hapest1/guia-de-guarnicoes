#!/usr/bin/env python3
"""Gera o redirecionamento 301 de guiadeguarnicoes.com para bizudatropa.com.

Saída: bizu/saida/redirecionamento/.htaccess (vai para a public_html do domínio ANTIGO)
       bizu/saida/redirecionamento/mapa-301.csv (página por página)
NÃO liga nada: só gera os arquivos. Rodar depois de gerar_bizu.py.
"""
import csv
import io
import os
import re

import gerar_bizu as g

SAIDA = os.path.join(g.SAIDA, "redirecionamento")

HTACCESS = r"""# guiadeguarnicoes.com -> bizudatropa.com (301, página por página)
# Manter no ar enquanto o domínio antigo existir (mínimo do Google: 180 dias; recomendado: 1 ano ou mais).
# Voltar atrás: repor o .htaccess anterior (navegadores podem guardar o 301 por um tempo).
Options -Indexes -MultiViews
DirectoryIndex index.html
ErrorDocument 404 /404.html

<IfModule mod_rewrite.c>
  RewriteEngine On

  # Só o domínio principal antigo. apps.guiadeguarnicoes.com (pasta apps/) não passa daqui.
  RewriteCond %{HTTP_HOST} !^(www\.)?guiadeguarnicoes\.com\.?(:[0-9]+)?$ [NC]
  RewriteRule ^ - [L]

  # Continuam respondendo no endereço antigo:
  # certificado, anúncios (AdSense/AdMob), arquivos do Google para acompanhar a mudança,
  # a pasta dos apps e o site separado do Oba Food Park.
  RewriteRule ^(\.well-known|apps|oba-food-park|videos)(/|$) - [L]
  RewriteRule ^(ads\.txt|app-ads\.txt|robots\.txt|sitemap\.xml)$ - [L]

  RewriteRule ^missao-idiomas(/.*)?$ https://missaoidiomas.com/ [R=301,L]

  # Um salto só: endereços antigos já caem no endereço final
  RewriteRule ^index(\.html)?/?$ https://bizudatropa.com/ [R=301,L]
  RewriteRule ^guias(/index(\.html)?)?$ https://bizudatropa.com/guias/ [R=301,L]
%ESPECIAIS%  RewriteRule ^(.+)\.html$ https://bizudatropa.com/$1 [R=301,L]

  # Todo o resto: mesmo caminho e mesmos parâmetros (UTM preservado)
  RewriteRule ^(.*)$ https://bizudatropa.com/$1 [R=301,L]
</IfModule>
"""


def limpo(rel):
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    return "/" + rel[:-5]


def montar():
    paginas = sorted(f for f in g.arquivos_do_site() if f.endswith(".html"))
    # páginas que só apontam para outra (mudaram de nome no passado)
    mudaram = {}
    for rel in paginas:
        s = g.ler(os.path.join(g.RAIZ, rel))
        m = len(s) < 2000 and re.search(r'http-equiv="refresh" content="0; url=([^"]+)"', s)
        if m:
            mudaram[limpo(rel)] = m.group(1).split("?")[0]
    # regra antiga do .htaccess atual
    mudaram["/postos-na-rota"] = "/planejamento-de-rota"

    especiais = "".join(
        "  RewriteRule ^%s(\\.html)?/?$ https://bizudatropa.com%s [R=301,L]\n" % (re.escape(o[1:]).replace("\\-", "-"), n)
        for o, n in sorted(mudaram.items()))

    sm = g.ler(os.path.join(g.RAIZ, "sitemap.xml"))
    no_sitemap = set(re.findall(r"<loc>%s([^<]*)</loc>" % g.ANTIGO, sm))

    linhas = []
    for rel in paginas:
        velho = limpo(rel)
        if rel == "404.html":
            continue
        novo = mudaram.get(velho, velho)
        tipo = "mudou de nome" if velho in mudaram else ("página inicial" if velho == "/" else "mesmo caminho")
        linhas.append((g.ANTIGO + velho, g.NOVO + novo, 301, tipo, "sim" if velho in no_sitemap else "não"))
    if "/postos-na-rota" not in {limpo(r) for r in paginas}:
        linhas.append((g.ANTIGO + "/postos-na-rota", g.NOVO + "/planejamento-de-rota", 301, "mudou de nome", "não"))
    faltam = no_sitemap - {l[0][len(g.ANTIGO):] for l in linhas}
    if faltam:
        raise SystemExit("redirecionar: endereços do sitemap sem linha no mapa: %s" % sorted(faltam))

    os.makedirs(SAIDA, exist_ok=True)
    g.gravar(os.path.join(SAIDA, ".htaccess"), HTACCESS.replace("%ESPECIAIS%", especiais))
    with io.open(os.path.join(SAIDA, "mapa-301.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["endereço antigo", "endereço novo", "código", "tipo", "estava no sitemap"])
        w.writerows(linhas)
    print("mapa: %d páginas (%d no sitemap antigo), %d que mudaram de nome" % (len(linhas), len(no_sitemap), len(mudaram)))


if __name__ == "__main__":
    montar()
