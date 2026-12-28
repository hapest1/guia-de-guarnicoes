# -*- coding: utf-8 -*-
"""Pedido 5 do Bizu da Tropa (aprovado pelo dono em 10/12/2026): tela inicial em ícones, Menu enxuto,
"Independente · não oficial" no rodapé e, só no site, a barra de baixo nova do celular.

Roda no fim de gerar_bizu.gerar(), depois de tudo (tema, avisos e cartão da planilha):
  * todas as páginas com o topo: sai o selo do alto e do fim do Menu; o Menu fica com 4 itens
    (Início, Salvos, Contato, Contribua com o guia), com ícone no celular e em linha no computador;
  * rodapé: "Independente · não oficial" só no site, em Avisos e na Política de privacidade (no app não aparece);
  * página inicial: título "Ferramentas" e grade de 12 ícones (no site, logo abaixo do cartão da planilha;
    no app, no alto da tela, sem o cartão da planilha);
  * só no site, abas.js: na página inicial a barra de baixo vira a busca "Onde você vai servir?";
    nas fichas das cidades, 5 atalhos da cidade (Hotéis, Rota, Transferência, Comparar, Descontos).
    O app do iPhone tem a barra de abas nativa e ela não muda.
A página /planilha/ fica de fora (é isolada, sem topo nem rodapé do site)."""
import os
import re


def svg(d, tam=28):
    return ('<svg viewBox="0 0 24 24" width="%d" height="%d" fill="none" stroke="currentColor" stroke-width="1.9" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>' % (tam, tam, d))


IC = {
    "viagens": '<rect x="4" y="8" width="16" height="12" rx="2"/><path d="M9 8V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v3M9 8v12M15 8v12"/>',
    "tropa": '<path d="M4.5 10.5a7.5 6.5 0 0 1 15 0zM3 10.5h18M7 10.5v2.7a5 5 0 0 0 10 0v-2.7M4 21.5c1-2.4 4-3.4 8-3.4s7 1 8 3.4"/>',
    "guarnicoes": '<path d="M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z"/><path d="M9 3v15M15 6v15"/>',
    "hoteis": '<path d="M2 20V8M2 16h20v4M22 16v-4a3 3 0 0 0-3-3h-8v7"/><circle cx="7" cy="12" r="2"/>',
    "rota": '<circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="5" r="2.5"/><path d="M8.5 19H17a3.5 3.5 0 0 0 0-7H7a3.5 3.5 0 0 1 0-7h8.5"/>',
    "transferencia": '<path d="M1 4h13v12H1zM14 9h4l4 4v3h-8z"/><circle cx="5.5" cy="18.5" r="2"/><circle cx="17.5" cy="18.5" r="2"/>',
    "ajuda": '<rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><path d="M6 12h.01M18 12h.01"/>',
    "comparar": '<path d="M12 3v18M5 7l-3 6a3 3 0 0 0 6 0zM19 7l-3 6a3 3 0 0 0 6 0zM5 7h14M8 21h8"/>',
    "checklist": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V2h6v2M9 13l2 2 4-4"/>',
    "locais": '<path d="M12 22s7-6.5 7-12a7 7 0 0 0-14 0c0 5.5 7 12 7 12z"/><path d="M12 6l1.2 2.4 2.6.4-1.9 1.8.5 2.6-2.4-1.3-2.4 1.3.5-2.6-1.9-1.8 2.6-.4z"/>',
    "descontos": '<path d="M20.6 13.4l-7.2 7.2a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
    "guias": '<path d="M2 4h7a3 3 0 0 1 3 3v14a2 2 0 0 0-2-2H2zM22 4h-7a3 3 0 0 0-3 3v14a2 2 0 0 1 2-2h8z"/>',
    "soldado": '<path d="M4 10l8-5 8 5M4 15l8-5 8 5M4 20l8-5 8 5"/>',
    "idiomas": '<circle cx="12" cy="12" r="7.5"/><path d="M12 1.5v3M12 19.5v3M1.5 12h3M19.5 12h3"/><path d="M9 10h6v3.5h-3l-2 1.5v-1.5H9z"/>',
    "soldo": '<path d="M4 3v17h17"/><path d="M7.5 8l4 4 3-2.5 5 5.5"/><path d="M19.5 11v4h-4"/>',
    "liquido": '<path d="M19 8V5a1 1 0 0 0-1-1H5.5a2.5 2.5 0 0 0 0 5H20a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H5.5A2.5 2.5 0 0 1 3 17.5V6.5"/><circle cx="16.5" cy="14.5" r="1"/>',
    "reserva": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4M9 15l2 2 4-4"/>',
    "diarias": '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 13h18"/>',
    "compensacao": '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6"/>',
    "representacao": '<circle cx="12" cy="9" r="6"/><path d="M8.5 14 7 22l5-3 5 3-1.5-8"/>',
    "inatividade": '<path d="M14 3h5a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-5M10 17l5-5-5-5M15 12H3"/>',
    "fisico": '<circle cx="12" cy="14" r="7.5"/><path d="M12 14v-3.5M10 2.5h4M12 2.5v4M18.5 7.5 20 6"/>',
    "casa": '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
    "salvo": '<path d="M6 3h12v18l-6-4-6 4z"/>',
    "msg": '<path d="M4 5h16v11H8l-4 4z"/>',
    "coracao": '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',
}

# (título, endereço no site, endereço no app, ícone). No app a página inicial já é o guia: "Guarnições" abre a seção dele.
ICONES = [
    ("Guarnições", "/guia-de-guarnicoes", "#bz-guia", "guarnicoes"),
    ("Hotéis de Trânsito", "/hoteis-de-transito", None, "hoteis"),
    ("Planejamento de Rota", "/planejamento-de-rota", None, "rota"),
    ("Calculadora de Transferência", "/calculadora-de-transferencia", None, "transferencia"),
    ("Ajuda de Custo", "/calculadora-de-ajuda-de-custo", None, "ajuda"),
    ("Comparar Guarnições", "/comparar", None, "comparar"),
    ("Checklist da chegada", "/checklist-da-chegada", None, "checklist"),
    ("Locais de servir", "/locais-de-servir", None, "locais"),
    ("Descontos para Militares", "/descontos/", None, "descontos"),
    ("Guias do Milico", "/guias/", None, "guias"),
    ("Bizu para o Futuro Soldado", "/bizu-do-futuro-soldado", None, "soldado"),
    # no app, o build troca este endereço pelo do Missão Idiomas na App Store (app/scripts/build-www.mjs)
    ("Missão Idiomas", "https://missaoidiomas.com/", None, "idiomas"),
]

MENU = [("/", "Início", "casa", ("index.html",)), ("/salvos", "Salvos", "salvo", ("salvos.html",)),
        ("/sobre#contato", "Contato", "msg", ()), ("/contribuir", "Contribua com o guia", "coracao", ("contribuir.html",))]

# 16/12/2026 (pedido do dono, via Júlia): "Grupo de Descontos" no WhatsApp (no app, a partir da 1.2). Item com ícone de etiqueta
# no Menu de todas as páginas com topo e um cartão na página inicial, logo depois da grade. Abre em nova aba.
GRUPO_URL = "https://chat.whatsapp.com/CTZpjU8yaYk1C16O4dhZnE"
GRUPO_LINK = 'href="%s" target="_blank" rel="noopener sponsored"' % GRUPO_URL
GRUPO_MENU = '    <a class="bz-row bz-grupo" %s>%s<span>Grupo de Descontos</span></a>'
GRUPO_CARTAO = ('<section class="bz-grupo-c" aria-labelledby="bz-grupo-t"><div class="bz-grupo-in">'
                '<span class="bz-grupo-ic">%s</span>'
                '<div class="bz-grupo-tx"><h2 id="bz-grupo-t">Grupo de Descontos</h2>'
                '<p>Ofertas selecionadas para militares e concurseiros. Entrar é grátis.</p></div>'
                '<a class="bz-grupo-bt" %s>Entrar no grupo</a></div></section>\n')
CSS_GRUPO = """<style id="css-grupo">
.menu a.bz-grupo svg{color:#11261A;background:#DDB05A;border-radius:7px;padding:3px;box-sizing:border-box}
@media (min-width:860px){.menu>a.bz-grupo{gap:6px;margin-left:4px;padding:5px 11px 5px 7px;border:1px solid #DDB05A;border-radius:999px;color:#DDB05A;white-space:nowrap;align-self:center}
  .menu>a.bz-grupo:hover{background:#DDB05A;color:#11261A;text-decoration:none}
  .menu a.bz-grupo svg{display:block;width:20px;height:20px;padding:2px;border-radius:6px}}
</style>
"""
CSS_GRUPO_INICIO = """<style id="css-grupo-inicio">
.bz-grupo-c{max-width:1100px;margin:22px auto 0;padding:0 16px}
.bz-grupo-in{display:flex;align-items:center;gap:14px;flex-wrap:wrap;background:linear-gradient(160deg,#1E4129,#11261A);border:1px solid #DDB05A;border-radius:16px;padding:16px 18px;color:#F4F6EF}
.bz-grupo-ic{flex:none;width:52px;height:52px;border-radius:14px;display:grid;place-items:center;background:#DDB05A;color:#11261A}
.bz-grupo-tx{flex:1 1 220px;min-width:0}
.bz-grupo-c h2{font:700 1.2rem/1.15 var(--display);color:#DDB05A;margin:0 0 4px}
.bz-grupo-c p{margin:0;font:400 .95rem/1.4 var(--body);color:#F4F6EF}
.bz-grupo-bt{flex:none;display:inline-flex;align-items:center;justify-content:center;min-height:46px;padding:0 22px;border-radius:10px;background:#DDB05A;color:#11261A;font:600 15px var(--body);text-decoration:none}
.bz-grupo-bt:hover{background:#E9C477;text-decoration:none}.bz-grupo-bt:focus-visible{outline:3px solid #DDB05A;outline-offset:2px}
@media (max-width:520px){.bz-grupo-bt{width:100%}}
@media print{.bz-grupo-c{display:none}}
</style>
"""

CSS = """<style id="css-icones">
.brand b{transform:none}
.menu a.bz-row{display:flex;align-items:center;gap:12px;padding:11px 4px;font-weight:500}
.menu a.bz-row svg{flex:none;width:22px;height:22px;color:#2C5A37}
.bz-indep{margin:4px 0 0;font:500 .8125rem/1.4 var(--body);color:var(--muted);text-align:center}
.bz-apps{max-width:1100px;margin:16px auto 8px;padding:0 16px}
.bz-apps h2{font:600 13px/1.2 var(--body);letter-spacing:.08em;text-transform:uppercase;color:#58624F;margin:0 0 12px 2px}
.bz-apps ul{display:grid;grid-template-columns:repeat(4,1fr);gap:16px 8px;list-style:none;margin:0;padding:0}
.bz-apps li{margin:0;padding:0}
.bz-apps ul li>a{display:flex;flex-direction:column;align-items:center;gap:6px;text-decoration:none;color:#172015}
.bz-apps .ic{width:60px;height:60px;border-radius:16px;display:grid;place-items:center;background:linear-gradient(160deg,#2C5A37,#11261A);color:#DDB05A;box-shadow:0 3px 8px rgba(17,38,26,.25);transition:transform .15s}
.bz-apps a:hover .ic{transform:translateY(-2px)}.bz-apps a:active .ic{transform:scale(.95)}
.bz-apps a:focus-visible{outline:3px solid var(--accent);outline-offset:3px;border-radius:12px}
.bz-apps .t{font:500 11.5px/1.2 var(--body);text-align:center;max-width:82px}
html.bz-busca{--tabs-h:84px}
.gg-tabs.bz-qbar{display:none;padding:8px max(12px,env(safe-area-inset-right,0px)) calc(10px + env(safe-area-inset-bottom,0px)) max(12px,env(safe-area-inset-left,0px));align-content:start}
html.abas .gg-tabs.bz-qbar{display:block}
.bz-qbar label{display:block;font:700 15px/1.1 var(--display);color:#DDB05A;margin:0 0 6px 2px}
.bz-qbar div{display:flex;gap:8px}
.bz-qbar input{flex:1;min-width:0;height:44px;font:400 16px var(--body);padding:0 12px;border:1px solid #3E6B49;border-radius:10px;background:#F4F6EF;color:#11261A}
.bz-qbar button{flex:none;height:44px;font:600 14px var(--body);padding:0 16px;border:0;border-radius:10px;background:#DDB05A;color:#11261A;cursor:pointer}
.gg-tabs.bz-cid a{color:#DDB05A;font-size:.75rem;font-weight:600;letter-spacing:0;white-space:nowrap}
@media (min-width:860px){.menu>a.bz-row{display:inline-flex}.menu a.bz-row svg{display:none}}
@media (min-width:900px){.bz-apps ul{grid-template-columns:repeat(6,1fr);gap:22px 12px}.bz-apps .ic{width:72px;height:72px;border-radius:20px}
  .bz-apps .ic svg{width:32px;height:32px}.bz-apps .t{font-size:13px;max-width:120px}}
@media print{.bz-apps,.bz-qbar{display:none}}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .bz-apps ul li>a,:root:not([data-theme="light"]) .menu a.bz-row svg{color:#DDB05A}
  :root:not([data-theme="light"]) .bz-apps h2{color:var(--muted)}}
:root[data-theme="dark"] .bz-apps ul li>a,:root[data-theme="dark"] .menu a.bz-row svg{color:#DDB05A}
:root[data-theme="dark"] .bz-apps h2{color:var(--muted)}
</style>
"""

# 10/12/2026 (pedido do dono): página inicial do site só com topo, planilha, grade e rodapé. Sai o bloco escuro
# "O bizu que acompanha a tropa e a família." (com a busca "Para onde você vai?") e os 4 cartões que abrem.
# O h1 fica, escondido na tela, para leitores de tela e para o Google. No computador a barra fixa de busca
# não aparece, então a mesma busca entra logo depois da grade; no celular ela some quando a barra fixa está na tela.
CSS_INICIO = """<style id="css-inicio-enxuto">
.bz-vh{position:absolute!important;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
#inicio{padding-bottom:8px}
.bz-qpc{max-width:1100px;margin:22px auto 30px;padding:0 16px}
.bz-qpc form{background:linear-gradient(160deg,#1E4129,#11261A);border:1px solid #2C5A37;border-radius:16px;padding:16px 18px}
.bz-qpc label{display:block;font:700 1.15rem/1.1 var(--display);color:#DDB05A;margin:0 0 8px 2px}
.bz-qpc div{display:flex;gap:8px;max-width:640px}
.bz-qpc input{flex:1;min-width:0;height:46px;font:400 16px var(--body);padding:0 12px;border:1px solid #3E6B49;border-radius:10px;background:#F4F6EF;color:#11261A}
.bz-qpc button{flex:none;height:46px;font:600 15px var(--body);padding:0 20px;border:0;border-radius:10px;background:#DDB05A;color:#11261A;cursor:pointer}
.bz-qpc input:focus-visible,.bz-qpc button:focus-visible{outline:3px solid #DDB05A;outline-offset:2px}
html.abas.bz-busca .bz-qpc{display:none}
#bz-ios{display:none;max-width:1100px;margin:20px auto 6px;padding:0 16px;justify-content:center;text-align:center}
html.bz-ios #bz-ios{display:flex}
html.app #bz-ios{display:none}
@media print{.bz-qpc,#bz-ios{display:none}}
</style>
"""
# 11/12/2026: ao enxugar a página inicial saiu o cartão "Leve o Bizu da Tropa no bolso", que era o único lugar dela
# com o selo da App Store (o do rodapé já tinha ido para /avisos/). O selo volta logo abaixo da grade, só para quem
# abre no iPhone ou iPad; em Android e computador a página fica como estava.
# 21/12/2026 (pedido do usuário, corrigido no mesmo dia): a janela-convite do app (tela cheia antes do site,
# convite_app.py) fica desligada SÓ na página inicial até o jogo aparecer no app, sem apagar o código. O selo abaixo
# (bloco "Baixe o app") continua. 28/12/2026 (pedido do usuário): convite religado na inicial. Para desligar: False.
MOSTRAR_CONVITE_APP = True
FLAG_CONVITE = ('<script id="bz-mostrar-convite">/* MOSTRAR_CONVITE_APP=false: janela-convite do app (tela cheia antes do site) '
                'desligada na página inicial até o jogo estar no app (pedido de 21/12/2026). O bloco "Baixe o app" continua. '
                'Para religar, troque para true. */window.MOSTRAR_CONVITE_APP=false</script>\n')
SELO_IOS = ('<div class="app-baixar" id="bz-ios">%s<span>%s</span></div>'
            "<script>(function(){var n=navigator;if(/iPhone|iPad|iPod/.test(n.userAgent)||(n.platform==='MacIntel'&&n.maxTouchPoints>1))"
            "document.documentElement.classList.add('bz-ios');})();</script>\n")
BUSCA_PC = ('<section class="bz-qpc" aria-label="Buscar guarnição"><form action="/guia-de-guarnicoes" method="get" role="search">'
            '<label for="bz-qp">Onde você vai servir?</label><div><input id="bz-qp" name="q" type="search" placeholder="Cidade, OM ou estado" '
            'autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search" required><button type="submit">Buscar</button></div>'
            '</form></section>\n')
# os quatro cartões que abriam e fechavam: se algum sumir ou mudar de nome, o gerador para
CARTOES_FORA = ("bz-guia-sec", "bz-desc-sec", "bz-soldado-sec", "bz-app-sec")


def inicio_enxuto(g, s):
    a = s.find('  <section class="wrap hero">')
    b = s.find("</main>", a)
    if a < 0 or b < 0 or s.count('<section class="wrap hero">') != 1:
        raise SystemExit("icones: bloco de abertura da página inicial não encontrado")
    fora = s[a:b]
    for ident in CARTOES_FORA:
        if 'id="%s"' % ident not in fora:
            raise SystemExit("icones: cartão %s não está onde devia na página inicial" % ident)
    selo = re.search(r'<a class="app-selo".*?</a>', fora, re.S)
    if not selo or g.NOTA_APP not in fora:
        raise SystemExit("icones: selo da App Store não encontrado na página inicial")
    selo = re.sub(r"ct=[a-z0-9-]+", "ct=site-inicio", selo.group(0)).replace(' loading="lazy"', "")
    h1 = re.search(r"<h1>([^<]+)</h1>", fora)
    if not h1 or s.count("<h1") != 1:
        raise SystemExit("icones: h1 da página inicial não encontrado")
    s = s[:a] + s[b:]
    s = g.trocar(s, '<main id="inicio">\n', '<main id="inicio">\n<h1 class="bz-vh">%s</h1>\n' % h1.group(1), "index.html")
    c = s.find('<section class="bz-apps"')
    d = s.find("</section>\n", c)
    if c < 0 or d < 0:
        raise SystemExit("icones: grade de ferramentas não encontrada na página inicial")
    d += len("</section>\n")
    cartao = GRUPO_CARTAO % (svg(IC["descontos"], 28), GRUPO_LINK)
    s = s[:d] + cartao + SELO_IOS % (selo, g.NOTA_APP) + BUSCA_PC + s[d:]
    return g.trocar(s, "</head>", CSS_INICIO + CSS_GRUPO_INICIO + ("" if MOSTRAR_CONVITE_APP else FLAG_CONVITE) + "</head>", "index.html")


# 10/12/2026 (pedido do dono, depois do print do TestFlight): a tela inicial do APP igual à do site, em ícones.
# No app a lista das guarnições mora na própria tela inicial (não há /guia-de-guarnicoes): ela fica escondida e
# abre pelo ícone Guarnições (#bz-guia) ou pela busca. Saem o título grande (fica escondido na tela, para leitores
# de tela), os cartões Descontos e Futuro Soldado (já estão na grade), os textos "Todas as guarnições" e o
# "Leve o Bizu da Tropa no bolso". A busca fica logo depois da grade, no mesmo painel verde do site.
CSS_INICIO_APP = """<style id="css-inicio-enxuto-app">
.bz-vh{position:absolute!important;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
#home .bz-hero-app{max-width:1100px;margin:22px auto 30px;padding:0 16px;background:none}
#home .bz-hero-app .bz-onde{margin:0;max-width:none;background:linear-gradient(160deg,#1E4129,#11261A);border:1px solid #2C5A37;border-radius:16px;padding:16px 18px}
#home .bz-hero-app .bz-onde label{font:700 1.15rem/1.1 var(--display);color:#DDB05A;margin:0 0 8px 2px}
#home .bz-hero-app .bz-onde .bg{max-width:640px}
#home .bz-hero-app .bz-onde input{height:46px;min-height:46px;font-size:16px;padding:0 12px;border:1px solid #3E6B49;border-radius:10px;background:#F4F6EF;color:#11261A}
#home .bz-hero-app .bz-onde .bz-btn{height:46px;min-height:46px;padding:0 20px;border:0;border-radius:10px;background:#DDB05A;color:#11261A}
#home .bz-hero-app .bz-onde input:focus-visible,#home .bz-hero-app .bz-onde .bz-btn:focus-visible{outline:3px solid #DDB05A;outline-offset:2px}
html.js #bz-guia-sec:not(.aberta){display:none}
#bz-guia-sec{margin-top:0}
</style>
"""
H1_APP = '<h1 style="font:700 1.9rem/1.1 var(--display);margin:0">'


def inicio_enxuto_app(g, s):
    a = s.find('<section class="wrap bz-ac" id="bz-desc-sec">')
    b = s.find("</main>", a)
    if a < 0 or b < 0:
        raise SystemExit("icones: cartões da tela inicial do app não encontrados")
    for ident in ("bz-desc-sec", "bz-soldado-sec"):
        if 'id="%s"' % ident not in s[a:b]:
            raise SystemExit("icones: cartão %s não está onde devia na tela inicial do app" % ident)
    if 'id="bz-guia-sec"' in s[a:b]:
        raise SystemExit("icones: a lista das guarnições do app ficou dentro do trecho que sai")
    s = s[:a] + s[b:]
    if s.count(H1_APP) != 1:
        raise SystemExit("icones: título da tela inicial do app não encontrado")
    s = s.replace(H1_APP, '<h1 class="bz-vh">', 1)
    s = g.trocar(s, '<label for="bz-q">Para onde você vai?</label>', '<label for="bz-q">Onde você vai servir?</label>', "index.html")
    if not com_grupo(g, "app"):
        return g.trocar(s, "</head>", CSS_INICIO_APP + "</head>", "index.html")
    c = s.find('<section class="bz-apps"')
    d = s.find("</section>\n", c)
    if c < 0 or d < 0:
        raise SystemExit("icones: grade de ferramentas não encontrada na tela inicial do app")
    d += len("</section>\n")
    s = s[:d] + GRUPO_CARTAO % (svg(IC["descontos"], 28), GRUPO_LINK) + s[d:]
    return g.trocar(s, "</head>", CSS_INICIO_APP + CSS_GRUPO_INICIO + "</head>", "index.html")


# 10/12/2026 (pedido do dono): botão de modo claro/escuro ao lado da marca, em todas as páginas do site.
# Primeira visita: segue o aparelho. Depois do toque, a escolha fica guardada (localStorage "bz-tema") e o script do
# <head> aplica antes de a página aparecer. As cores do site já respondem a data-theme="light|dark" na raiz.
TEMA_CABECA = """<script>try{var bzT=localStorage.getItem('bz-tema');if(bzT==='dark'||bzT==='light')document.documentElement.setAttribute('data-theme',bzT)}catch(e){}</script>
"""
SOL = '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'
LUA = '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>'
TEMA_BOTAO = ('\n  <button class="bz-tema" id="bz-tema" type="button" aria-label="Trocar para modo escuro">'
              '<svg class="sol" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>'
              '<svg class="lua" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg></button>'
              """<script>(function(){var b=document.getElementById('bz-tema'),r=document.documentElement,m=window.matchMedia?matchMedia('(prefers-color-scheme: dark)'):null;if(!b)return;
  function escuro(){var t=r.getAttribute('data-theme');return t?t==='dark':!!(m&&m.matches);}
  function rotulo(){var x='Trocar para modo '+(escuro()?'claro':'escuro');b.setAttribute('aria-label',x);b.title=x;}
  b.addEventListener('click',function(){var n=escuro()?'light':'dark';r.setAttribute('data-theme',n);try{localStorage.setItem('bz-tema',n);}catch(e){}rotulo();});
  if(m){if(m.addEventListener)m.addEventListener('change',rotulo);else if(m.addListener)m.addListener(rotulo);}rotulo();})();</script>""") % (SOL, LUA)
CSS_TEMA = """<style id="css-bz-tema">
.bz-tema{flex:none;display:inline-grid;place-items:center;width:40px;height:40px;margin:0 auto 0 2px;padding:0;background:transparent;color:var(--brand-ink,#F4F6EF);border:1px solid rgba(244,246,239,.35);border-radius:var(--r,10px);cursor:pointer}
.bz-tema:hover{border-color:#DDB05A;color:#DDB05A}.bz-tema:focus-visible{outline:3px solid #DDB05A;outline-offset:2px}
.bz-tema .sol{display:none}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .bz-tema .sol{display:block}:root:not([data-theme="light"]) .bz-tema .lua{display:none}}
:root[data-theme="dark"] .bz-tema .sol{display:block}:root[data-theme="dark"] .bz-tema .lua{display:none}
@media print{.bz-tema{display:none}}
</style>
"""
BRAND = re.compile(r'(<a class="brand" href="/">.*?</a>)')


def botao_tema(g, s, rel):
    s, n = BRAND.subn(lambda m: m.group(1) + TEMA_BOTAO, s, count=1)
    if n != 1:
        raise SystemExit("icones: marca do topo não encontrada em %s" % rel)
    s = g.trocar(s, '<meta charset="utf-8">', '<meta charset="utf-8">\n' + TEMA_CABECA.rstrip("\n"), rel)
    return g.trocar(s, "</head>", CSS_TEMA + "</head>", rel)


# ferramentas novas, só no site e só quando a opção do gerador está ligada; entram depois de "Ajuda de Custo"
COMPARADOR = ("Comparador de Soldo", "/comparador-de-soldo", None, "soldo")
LIQUIDO = ("Soldo Líquido", "/soldo-liquido", None, "liquido")
FISICO = ("Teste Físico", "/teste-fisico", None, "fisico")
CALCULADORAS = [("Previsão de Reserva", "/previsao-de-reserva", None, "reserva"), ("Diárias", "/diarias", None, "diarias"),
                ("Compensação do Temporário", "/compensacao-do-temporario", None, "compensacao"),
                ("Gratificação de Representação", "/gratificacao-de-representacao", None, "representacao"),
                ("Verbas da Inatividade", "/verbas-da-inatividade", None, "inatividade")]
# 21/12/2026: abre a grade, para aparecer no celular sem rolar; o selo fica fora de .t (o GA4 mede pelo texto de .t)
# 22/12/2026: o jogo se chama "Avante, Tropa!" (beta); a série de vídeos continua "Tropa do Bizu"
TROPA = ("Avante, Tropa!", "/tropa/", None, "tropa")
# 23/12/2026 (pedido do dono, via Júlia): "Bizu Viagens" logo depois de Missão Idiomas. No app abre a página do site, porque as viagens não vão no pacote
VIAGENS_GRADE = ("Bizu Viagens", "/viagens/", "https://bizudatropa.com/viagens/", "viagens")
SELO_NOVO = '<span class="novo">Beta</span>'
CSS_NOVO = """<style id="css-icone-novo">
.bz-apps .ic{position:relative}.bz-apps .novo{position:absolute;top:-7px;right:-9px;background:#FFCD46;color:#14160F;border-radius:9px;padding:3px 7px;font:700 11px/1.1 var(--body)}
</style>
"""


def lista(g, modo):
    i = [x[0] for x in ICONES].index("Ajuda de Custo") + 1
    novas = [x for x, ligada in ((COMPARADOR, g.COM_COMPARADOR), (LIQUIDO, g.COM_LIQUIDO), (FISICO, g.COM_FISICO)) if ligada]
    if g.COM_CALCULADORAS:
        novas += CALCULADORAS
    return ([TROPA] if g.COM_TROPA else []) + ICONES[:i] + novas + ICONES[i:] + ([VIAGENS_GRADE] if g.COM_VIAGENS else [])


def grade(g, modo):
    itens = []
    for titulo, site, app, ic in lista(g, modo):
        href = (app or site) if modo == "app" else site
        fora = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
        itens.append('<li><a href="%s"%s><span class="ic">%s%s</span><span class="t">%s</span></a></li>' % (href, fora, svg(IC[ic]), SELO_NOVO if ic == "tropa" else "", titulo))
    return ('<section class="bz-apps" aria-labelledby="bz-apps-t"><h2 id="bz-apps-t">Ferramentas</h2><ul>%s</ul></section>\n'
            % "".join(itens))


def com_grupo(g, modo):
    """No site o Grupo de Descontos aparece sempre; no app, só quando o gerador roda com --grupo-ofertas (versão 1.2)."""
    return modo == "site" or g.COM_GRUPO_OFERTAS


VIAGENS = ("/viagens/", "Bizu Viagens", "viagens", ("viagens/",))  # 23/12/2026: logo depois de Início, só no site


def menu(rel, grupo=True, viagens=False):
    linhas = []
    for href, titulo, ic, paginas in MENU[:1] + ([VIAGENS] if viagens else []) + MENU[1:]:
        aqui = rel.replace("\\", "/")
        atual = ' aria-current="page"' if aqui in paginas or (ic == "viagens" and aqui.startswith(paginas)) else ""
        linhas.append('    <a class="bz-row" href="%s"%s>%s%s</a>' % (href, atual, svg(IC[ic], 22), titulo))
    if grupo:
        linhas.append(GRUPO_MENU % (GRUPO_LINK, svg(IC["descontos"], 22)))
    return "\n".join(linhas)


NAV = re.compile(r'(<nav class="menu" id="menu" aria-label="Menu principal">)\r?\n.*?\r?\n(  </nav>)', re.S)


def pagina(g, s, rel, modo="site"):
    if '<header class="top"' not in s:
        return s
    if modo == "site":
        s = botao_tema(g, s, rel)
    s, n = re.subn(r'\r?\n  <span class="eyebrow">%s</span>' % re.escape(g.T["selo_topo"]), "", s, count=1)
    if n != 1:
        raise SystemExit("icones: não achei o selo do topo em %s" % rel)
    s, n = NAV.subn(lambda m: m.group(1) + "\n" + menu(rel, com_grupo(g, modo), modo == "site" and g.COM_VIAGENS) + "\n" + m.group(2), s, count=1)
    if n != 1:
        raise SystemExit("icones: não achei o Menu em %s" % rel)
    # pedido de 15/12/2026: no site, a linha sai do rodapé, menos em Avisos e na Política de privacidade
    # decisão do usuário de 18/12/2026: no app, sai do rodapé de todas as páginas
    fica = modo == "site" and rel.replace("\\", "/") in ("avisos/index.html", "privacidade.html")
    if fica and '<p class="rodape-min">' in s:
        s = g.trocar(s, '<p class="rodape-min">', '<p class="bz-indep">%s</p>\n  <p class="rodape-min">' % g.T["selo_topo"], rel)
    return g.trocar(s, "</head>", CSS + (CSS_GRUPO if com_grupo(g, modo) else "") + "</head>", rel)


# ---------------------------------------------------------------- barra de baixo do site (abas.js)
ABAS_ICONES = ("hoteis", "rota", "transferencia", "comparar", "descontos")
ABAS_CODIGO = r"""
  /* Pedido 5 (10/12/2026): na página inicial, a barra vira a busca; nas fichas das cidades, 5 atalhos da cidade. */
  var BZ_DESC = %s;
  function montarBarraBizu() {
    if (/^\/(index\.html)?$/.test(caminho)) {
      var f = document.createElement('form');
      f.className = 'gg-tabs bz-qbar'; f.action = '/guia-de-guarnicoes'; f.method = 'get'; f.setAttribute('role', 'search');
      f.innerHTML = '<label for="bz-qb">Onde você vai servir?</label><div><input id="bz-qb" name="q" type="search" placeholder="Cidade, OM ou estado" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search" required><button type="submit">Buscar</button></div>';
      root.classList.add('bz-busca');
      document.body.appendChild(f);
      return true;
    }
    if (ehFicha() && slug && slug.indexOf('/') < 0) {
      var c = encodeURIComponent(slug);
      var L = [['/hoteis-de-transito?c=' + c, 'Hotéis', 'hoteis'], ['/planejamento-de-rota', 'Rota', 'rota'],
        ['/calculadora-de-transferencia', 'Transferência', 'transferencia'], ['/comparar?a=' + c, 'Comparar', 'comparar'],
        [BZ_DESC.indexOf(slug) >= 0 ? '/descontos/' + slug : '/descontos/', 'Descontos', 'descontos']];
      var nav = document.createElement('nav');
      nav.className = 'gg-tabs bz-cid'; nav.setAttribute('aria-label', 'Atalhos desta cidade');
      nav.innerHTML = L.map(function (a) { return '<a href="' + a[0] + '"><svg viewBox="0 0 24 24" aria-hidden="true">' + ICON['bz_' + a[2]] + '</svg>' + a[1] + '</a>'; }).join('');
      document.body.appendChild(nav);
      return true;
    }
    return false;
  }
"""


def barra_do_site(g, destino):
    """Cidades com página própria de descontos (as outras levam para /descontos/)."""
    pasta = os.path.join(destino, "descontos")
    cidades = sorted(n[:-5] for n in os.listdir(pasta) if re.match(r"^[a-z-]+-[a-z]{2}\.html$", n)) if os.path.isdir(pasta) else []
    arq = os.path.join(destino, "abas.js")
    s = g.ler(arq).replace("\r\n", "\n")
    icones = "".join("    bz_%s: '%s',\n" % (k, IC[k]) for k in ABAS_ICONES)
    s = g.trocar(s, "  var ICON = {\n", "  var ICON = {\n" + icones, "abas.js")
    s = g.trocar(s, "  function montarAbas() {\n", ABAS_CODIGO % ("[" + ",".join("'%s'" % c for c in cidades) + "]") +
                 "  function montarAbas() {\n    if (montarBarraBizu()) return;\n", "abas.js")
    g.gravar(arq, s)
    return len(cidades)


def gerar(g, destino, modo):
    n = 0
    for pasta, _, nomes in os.walk(destino):
        for nome in nomes:
            if not nome.endswith(".html"):
                continue
            arq = os.path.join(pasta, nome)
            rel = os.path.relpath(arq, destino).replace("\\", "/")
            if rel.startswith("planilha/"):
                continue
            s = g.ler(arq)
            novo = pagina(g, s, rel, modo)
            if novo != s:
                g.gravar(arq, novo)
                n += 1
    arq = os.path.join(destino, "index.html")
    s = g.ler(arq)
    if modo == "site":
        s = g.trocar(s, '\n  <section class="wrap hero">', "\n" + grade(g, modo) + '  <section class="wrap hero">', "index.html")
        s = inicio_enxuto(g, s)
        if g.COM_TROPA:
            s = g.trocar(s, "</head>", CSS_NOVO + "</head>", "index.html")
    else:
        s = g.trocar(s, '<main id="home">\n', '<main id="home">\n' + grade(g, modo), "index.html")
        s = inicio_enxuto_app(g, s)
        if g.COM_TROPA:
            s = g.trocar(s, "</head>", CSS_NOVO + "</head>", "index.html")
    g.gravar(arq, s)
    print("icones: %d páginas com Menu enxuto e aviso no rodapé; %d ícones na página inicial" % (n, len(lista(g, modo))))
    if modo == "site":
        print("icones: barra de baixo nova no site (%d cidades com página de descontos)" % barra_do_site(g, destino))
