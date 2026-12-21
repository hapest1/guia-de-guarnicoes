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
# regras.js e defesa-motor.js não vão soltos para o site: entram colados dentro das páginas (uma fonte só para a página e para o jogo)
FORA = ("modelo.html", "defesa.html", "regras.js", "defesa-motor.js", "mapa.json", "cidades.json")
GA = """<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','%s');
(function(){var f=0,E=['scroll','pointerdown','keydown','touchstart'];function c(){if(f)return;f=1;var g=document.createElement('script');g.async=1;g.src='https://www.googletagmanager.com/gtag/js?id=%s';document.head.appendChild(g)}
E.forEach(function(e){addEventListener(e,c,{passive:true,once:true})});addEventListener('load',function(){setTimeout(c,3000)})})();</script>"""


def _js(g, nome):
    return "<script>\n" + g.ler(os.path.join(AQUI, nome)).strip() + "\n</script>"


def _monta(g, nome, trocas):
    pagina = g.ler(os.path.join(AQUI, nome))
    for chave, valor in trocas:
        if pagina.count(chave) != 1:
            raise SystemExit("tropa: marca %s não encontrada em %s" % (chave, nome))
        pagina = pagina.replace(chave, valor)
    return pagina


def gerar(g, destino, modo="site"):
    # No app não há GA4 (o app não mede com o Google Analytics); a página funciona igual, só sem os eventos.
    ga = None
    if modo == "site":
        ga = set(re.findall(r"gtag\('config','(G-[A-Z0-9]+)'\)", g.ler(os.path.join(destino, "index.html"))))
        if len(ga) != 1:
            raise SystemExit("tropa: código do GA4 não encontrado na página inicial")
        ga = ga.pop()
    with open(os.path.join(AQUI, "mapa.json"), encoding="utf-8") as f:
        mapa = "".join('<path class="uf" data-uf="%s" d="%s"/>' % x for x in json.load(f).items())
    ga = GA % (ga, ga) if ga else ""
    regras = _js(g, "regras.js")
    pasta = os.path.join(destino, "tropa")
    os.makedirs(pasta, exist_ok=True)
    # /tropa/ (a página) e /tropa/defesa (minijogo "Defesa do Quartel", etapa A2 de 22/12/2026)
    g.gravar(os.path.join(pasta, "index.html"), _monta(g, "modelo.html", (("{{GA}}", ga), ("{{MAPA}}", mapa), ("{{REGRAS}}", regras))))
    g.gravar(os.path.join(pasta, "defesa.html"), _monta(g, "defesa.html", (("{{GA}}", ga), ("{{REGRAS}}", regras), ("{{MOTOR}}", _js(g, "defesa-motor.js")))))
    for nome in os.listdir(AQUI):
        if nome not in FORA:
            shutil.copyfile(os.path.join(AQUI, nome), os.path.join(pasta, nome))
