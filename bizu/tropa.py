# -*- coding: utf-8 -*-
"""Página /tropa/ (Tropa do Bizu, pedido do dono em 21/12/2026): a pessoa procura o próprio @ da série e vê patente,
número de alistamento, cidade e quem está com ela. No site e no app (1.2); ligada por --tropa.
Desde 21/12/2026 a tropa é separada por ESTADO (um exército em cada estado, sem regiões): placar geral entre os estados e,
dentro do estado, placar das cidades e militares (@, cidade, patente). A soma é feita na página, a partir da UF de cada cidade
de dados.json; quem está "Aguardando cidade" com estado conhecido aparece no exército do estado, com o rótulo, sem contar.

A página é isolada (sem topo, rodapé nem anúncio do site), com noindex e fora do sitemap. Os dados vêm de
/tropa/dados.json, que NÃO sai daqui nem entra no repositório (é público): quem gera é bizu/tropa_atualiza.py.
GA4: evento tropa_busca {resultado: achou | nao_achou}, sem o @. O toque no ícone já sai em ferramenta_clique."""
import base64
import json
import os
import re
import shutil

AQUI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tropa")
# regras.js, avatar.js, defesa-motor.js e frente-motor.js não vão soltos para o site: entram colados dentro das páginas (uma fonte só para a página e para o jogo)
# av-<pose>.png (máscaras do avatar) também entram coladas: o servidor do site troca PNG por WebP com perda, e a máscara precisa chegar exata
# conta.js (etapa B) entra colado também. cidades.json vai solto: a tela de cadastro baixa a lista de municípios e o api.php confere por ela
FORA = ("modelo.html", "defesa.html", "frente.html", "ranking.html", "chat.html", "guerra.html", "pelotao.html", "cla.html", "parceria.html", "alianca.html", "quartel.html", "mural.html", "regras.js", "conta.js", "avatar.js", "defesa-motor.js", "frente-motor.js", "mapa.json", "efeitos.js", "cena.js", "visual.css",
        "av-frente.png", "av-parado.png", "av-arremesso.png")
# api.php é o servidor das contas (etapa B): só existe no site; o app fala com https://bizudatropa.com/tropa/api.php
# admin.html e admin.php (painel de admin, só leitura, 22/12/2026): só no site, nunca dentro do app
SO_SITE = ("api.php", "ranking.php", "chat.php", "guerra.php", "pelotao.php", "cla.php", "parceria.php", "quartel.php", "mural.php", "admin.php", "admin.html")
GA = """<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','%s');
(function(){var f=0,E=['scroll','pointerdown','keydown','touchstart'];function c(){if(f)return;f=1;var g=document.createElement('script');g.async=1;g.src='https://www.googletagmanager.com/gtag/js?id=%s';document.head.appendChild(g)}
E.forEach(function(e){addEventListener(e,c,{passive:true,once:true})});addEventListener('load',function(){setTimeout(c,3000)})})();</script>"""


def _js(g, nome):
    return "<script>\n" + g.ler(os.path.join(AQUI, nome)).strip() + "\n</script>"


def _avatar(g, poses):
    """avatar.js e as máscaras das poses pedidas, dentro da página (TROPA_MASC = {pose: imagem em data:})."""
    masc = []
    for pose in poses:
        with open(os.path.join(AQUI, "av-%s.png" % pose), "rb") as f:
            masc.append("%s:'data:image/png;base64,%s'" % (pose, base64.b64encode(f.read()).decode("ascii")))
    return _js(g, "avatar.js") + "\n<script>var TROPA_MASC={" + ",".join(masc) + "};</script>"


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
    visual = g.ler(os.path.join(AQUI, "visual.css")).strip()
    regras = _js(g, "regras.js")
    conta = _js(g, "conta.js")
    pasta = os.path.join(destino, "tropa")
    os.makedirs(pasta, exist_ok=True)
    # /tropa/ (a página) e /tropa/defesa (minijogo "Defesa do Quartel", etapa A2 de 22/12/2026); o avatar (etapa A3) entra nas duas
    g.gravar(os.path.join(pasta, "index.html"), _monta(g, "modelo.html", (("{{GA}}", ga), ("{{VISUAL}}", visual), ("{{EFEITOS}}", _js(g, "efeitos.js")), ("{{CENA}}", _js(g, "cena.js")), ("{{MAPA}}", mapa), ("{{REGRAS}}", regras), ("{{CONTA}}", conta), ("{{AVATAR}}", _avatar(g, ("frente",))))))
    g.gravar(os.path.join(pasta, "defesa.html"), _monta(g, "defesa.html", (("{{GA}}", ga), ("{{VISUAL}}", visual), ("{{EFEITOS}}", _js(g, "efeitos.js")), ("{{REGRAS}}", regras), ("{{CONTA}}", conta), ("{{AVATAR}}", _avatar(g, ("parado", "arremesso", "frente"))), ("{{MOTOR}}", _js(g, "defesa-motor.js")))))
    # /tropa/frente (minijogo "Linha de Frente", de 22/12/2026): os seus pelotões de costas e os do rival de frente
    g.gravar(os.path.join(pasta, "frente.html"), _monta(g, "frente.html", (("{{GA}}", ga), ("{{VISUAL}}", visual), ("{{EFEITOS}}", _js(g, "efeitos.js")), ("{{REGRAS}}", regras), ("{{CONTA}}", conta), ("{{AVATAR}}", _avatar(g, ("parado", "frente"))), ("{{MOTOR}}", _js(g, "frente-motor.js")))))
    # /tropa/ranking, /tropa/chat, /tropa/guerra e /tropa/pelotao (22/12/2026): páginas próprias; a parte do servidor fica em ranking.php, chat.php, guerra.php e pelotao.php
    # /tropa/cla (clãs, 23/12/2026): a parte do servidor fica em cla.php
    # /tropa/parceria (parcerias entre pelotões, 23/12/2026): a parte do servidor fica em parceria.php
    # /tropa/alianca (alianças entre estados, 23/12/2026): a parte do servidor também fica em parceria.php
    # /tropa/quartel (quartéis das cidades, 23/12/2026): a parte do servidor fica em quartel.php
    # /tropa/mural (frases prontas, reações e grito de guerra, 23/12/2026): a parte do servidor fica em mural.php
    for nome in ("ranking.html", "chat.html", "guerra.html", "pelotao.html", "cla.html", "parceria.html", "alianca.html", "quartel.html", "mural.html"):
        if os.path.exists(os.path.join(AQUI, nome)):
            g.gravar(os.path.join(pasta, nome), _monta(g, nome, (("{{GA}}", ga), ("{{VISUAL}}", visual), ("{{REGRAS}}", regras), ("{{CONTA}}", conta))))
    for nome in os.listdir(AQUI):
        if nome not in FORA and (modo == "site" or nome not in SO_SITE):
            shutil.copyfile(os.path.join(AQUI, nome), os.path.join(pasta, nome))
