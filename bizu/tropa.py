# -*- coding: utf-8 -*-
"""Página /tropa/ (Tropa do Bizu, pedido do dono em 21/12/2026): a pessoa procura o próprio @ da série e vê patente,
número de alistamento, cidade e quem está com ela. No site e no app (1.2); ligada por --tropa.
Desde 21/12/2026 a tropa é separada por ESTADO (um exército em cada estado, sem regiões): placar geral entre os estados e,
dentro do estado, placar das cidades e militares (@, cidade, patente). A soma é feita na página, a partir da UF de cada cidade
de dados.json; quem está "Aguardando cidade" com estado conhecido aparece no exército do estado, com o rótulo, sem contar.

A página é isolada (sem topo, rodapé nem anúncio do site), com noindex e fora do sitemap. Os dados vêm de
/tropa/dados.json, que NÃO sai daqui nem entra no repositório (é público): quem gera é bizu/tropa_atualiza.py.
GA4: evento tropa_busca {resultado: achou | nao_achou}, sem o @. O toque no ícone já sai em ferramenta_clique."""
import json
import os
import re
import shutil

AQUI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tropa")
FORA = ("modelo.html", "mapa.json", "cidades.json")
GA = """<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','%s');
(function(){var f=0,E=['scroll','pointerdown','keydown','touchstart'];function c(){if(f)return;f=1;var g=document.createElement('script');g.async=1;g.src='https://www.googletagmanager.com/gtag/js?id=%s';document.head.appendChild(g)}
E.forEach(function(e){addEventListener(e,c,{passive:true,once:true})});addEventListener('load',function(){setTimeout(c,3000)})})();</script>"""


def gerar(g, destino, modo="site"):
    # No app não há GA4 (o app não mede com o Google Analytics); a página funciona igual, só sem os eventos.
    ga = None
    if modo == "site":
        ga = set(re.findall(r"gtag\('config','(G-[A-Z0-9]+)'\)", g.ler(os.path.join(destino, "index.html"))))
        if len(ga) != 1:
            raise SystemExit("tropa: código do GA4 não encontrado na página inicial")
        ga = ga.pop()
    pagina = g.ler(os.path.join(AQUI, "modelo.html"))
    with open(os.path.join(AQUI, "mapa.json"), encoding="utf-8") as f:
        mapa = "".join('<path class="uf" data-uf="%s" d="%s"/>' % x for x in json.load(f).items())
    for chave, valor in (("{{GA}}", GA % (ga, ga) if ga else ""), ("{{MAPA}}", mapa)):
        if pagina.count(chave) != 1:
            raise SystemExit("tropa: marca %s não encontrada no modelo" % chave)
        pagina = pagina.replace(chave, valor)
    pasta = os.path.join(destino, "tropa")
    os.makedirs(pasta, exist_ok=True)
    g.gravar(os.path.join(pasta, "index.html"), pagina)
    for nome in os.listdir(AQUI):
        if nome not in FORA:
            shutil.copyfile(os.path.join(AQUI, nome), os.path.join(pasta, nome))
