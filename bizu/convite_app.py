# -*- coding: utf-8 -*-
"""Convite do app em tela cheia para quem abre o site no iPhone (pedido do dono, 12/12/2026). Só no site, com --convite-app.

Textos, número de ferramentas, dias sem repetir e páginas sem convite ficam em bizu/convite-app.json.
"paginas_sem_convite": endereço terminado em "/" vale para a pasta toda (ex.: "/planilha/"); sem "/" vale só para a página.

Como funciona:
  * um script curto no <head> decide antes de a página aparecer (por isso o site não pisca) e outro, logo depois do
    <body>, monta o convite. Quem não é iPhone não recebe nada na tela;
  * não aparece em iPad, Android, computador, robôs, dentro de outra página (iframe) nem dentro do app (o app não usa
    páginas do site e este módulo só roda no modo site; mesmo assim o script confere);
  * qualquer um dos dois botões grava a data em localStorage "bz-convite" e o convite some por N dias. Se o aparelho não
    deixa gravar, o convite não aparece e o site abre normalmente;
  * os anúncios do AdSense só carregam depois que o convite fecha; para quem não vê o convite, carregam na hora;
  * na visita em que o convite apareceu, o selo da App Store da página fica escondido (sessionStorage "bz-convite-v");
  * não aparece na página que define window.MOSTRAR_CONVITE_APP=false (a inicial, desde 21/12/2026: ver MOSTRAR_CONVITE_APP em icones.py);
  * GA4: convite_app_exibido, convite_app_baixar e convite_app_continuar, com {pagina}. Usam o gtag que já existe e
    seguem a mesma regra dele: o código do Google só carrega no primeiro toque ou 4 s depois de a página abrir."""
import html
import io
import json
import os
import re
import shutil

AQUI = os.path.dirname(os.path.abspath(__file__))

CABECA = """<script id="bz-convite-js">(function(w,d,r){try{var n=navigator,u=n.userAgent;
if(w.MOSTRAR_CONVITE_APP===false||!/iPhone/.test(u)||/bot|crawl|spider|slurp|facebookexternalhit|mediapartners|lighthouse|headless|inspectiontool|google-read/i.test(u)||w.top!==w.self||w.Capacitor||w.GG_APP||w.GG_NATIVO||!/^http/.test(location.protocol))return;
var L=localStorage,S=sessionStorage,K='bz-convite';if(S.getItem(K+'-v'))r.classList.add('bz-cv-visto');
var t=+L.getItem(K)||0,a=Date.now();if(t&&a>=t&&a-t<%(dias)d*864e5)return;
L.setItem(K+'-t','1');if(L.getItem(K+'-t')!=='1')return;L.removeItem(K+'-t');
r.classList.add('bz-cv');
w.bzConvite=function(){try{var b=d.body,x=d.createElement('div');x.id='bz-cv';x.setAttribute('role','dialog');x.setAttribute('aria-modal','true');x.setAttribute('aria-labelledby','bz-cv-t');x.setAttribute('aria-describedby','bz-cv-f');
x.innerHTML=%(corpo)s;
b.insertBefore(x,b.firstChild);
function ev(e){try{gtag('event',e,{pagina:location.pathname,transport_type:'beacon'})}catch(z){}}
function sai(e){ev(e);try{L.setItem(K,String(Date.now()))}catch(z){}}
function fecha(){r.classList.remove('bz-cv');if(x.parentNode)x.parentNode.removeChild(x);d.removeEventListener('keydown',tecla);var m=d.querySelector('main');if(m){if(!m.hasAttribute('tabindex'))m.setAttribute('tabindex','-1');m.style.outline='none';m.focus({preventScroll:true})}anuncios()}
function anuncios(){var f=w.bzAnuncios;w.bzAnuncios=null;if(f)f()}
function segue(){sai('convite_app_continuar');fecha()}
function tecla(e){if(e.key==='Escape')segue();else if(e.key==='Tab'){var f=[x.querySelector('.cv-b'),x.querySelector('.cv-c')],i=f.indexOf(d.activeElement);e.preventDefault();f[i===0?1:0].focus()}}
x.querySelector('.cv-b').addEventListener('click',function(){sai('convite_app_baixar');setTimeout(fecha,600)});
x.querySelector('.cv-c').addEventListener('click',segue);d.addEventListener('keydown',tecla);
x.querySelector('h2').focus({preventScroll:true});
try{S.setItem(K+'-v','1')}catch(z){}r.classList.add('bz-cv-visto');ev('convite_app_exibido')}catch(z){r.classList.remove('bz-cv');var f=w.bzAnuncios;w.bzAnuncios=null;if(f)f()}}
}catch(z){r.classList.remove('bz-cv')}})(window,document,document.documentElement)</script>
"""

ESTILO = """<style id="css-convite">
html.bz-cv{overflow:hidden}html.bz-cv body>*:not(#bz-cv){visibility:hidden!important}html.bz-cv-visto #bz-ios{display:none}
#bz-cv{--f:#F4F6EF;--t:#11261A;--s:#4A5544;--l:#CCD3C3;--i:#E1E8D9;--v:#2C5A37;--bt:#1E4F2C;--bi:#fff;position:fixed;inset:0;z-index:2147483000;overflow-y:auto;overscroll-behavior:contain;-webkit-overflow-scrolling:touch;background:var(--f);color:var(--t);font-family:var(--body,system-ui)}
#bz-cv .cv{min-height:100%;max-width:440px;margin:0 auto;display:flex;flex-direction:column;justify-content:center;padding:calc(20px + env(safe-area-inset-top,0px)) 24px calc(20px + env(safe-area-inset-bottom,0px));text-align:center}
#bz-cv img{width:92px;height:92px;border-radius:21px;margin:0 auto 18px;box-shadow:0 6px 18px rgba(17,38,26,.28);border:var(--b,0);box-sizing:border-box}
#bz-cv h2{font:700 2.1rem/1.08 var(--display,system-ui);margin:0 0 10px;outline:none;text-wrap:balance}
#bz-cv p{font-size:1.0625rem;line-height:1.45;color:var(--s);margin:0 auto;max-width:32ch;text-wrap:balance}
#bz-cv ul{list-style:none;margin:22px 0 24px;padding:0;text-align:left;border-top:1px solid var(--l)}
#bz-cv li{display:flex;align-items:center;gap:14px;margin:0;padding:11px 2px;border-bottom:1px solid var(--l);font-size:1rem;font-weight:500;line-height:1.3}
#bz-cv li svg{flex:none;box-sizing:border-box;width:42px;height:42px;padding:9px;border-radius:12px;background:var(--i);color:var(--v)}
#bz-cv .cv-b,#bz-cv .cv-c{box-sizing:border-box;display:flex;align-items:center;justify-content:center;width:100%;margin:0;border-radius:14px;font-family:inherit;text-align:center;cursor:pointer;-webkit-tap-highlight-color:transparent}
#bz-cv .cv-b{min-height:56px;padding:10px 16px;background:var(--bt);color:var(--bi);font-size:1.125rem;font-weight:600;text-decoration:none}
#bz-cv .cv-c{min-height:52px;margin-top:10px;padding:8px 16px;background:transparent;border:1.5px solid var(--v);color:var(--t);font-size:1.0625rem;font-weight:600}
#bz-cv a:active,#bz-cv button:active{opacity:.8}#bz-cv a:focus-visible,#bz-cv button:focus-visible{outline:3px solid #B8862A;outline-offset:3px}
@media (max-height:620px){#bz-cv img{width:68px;height:68px;border-radius:16px;margin-bottom:12px}#bz-cv h2{font-size:1.75rem}#bz-cv ul{margin:14px 0}#bz-cv li{padding:7px 2px}#bz-cv li svg{width:36px;height:36px;padding:8px}}
@media (orientation:landscape) and (max-height:480px){#bz-cv .cv{max-width:640px;display:grid;grid-template-columns:1fr 1fr;gap:10px 14px;align-content:center;align-items:stretch}#bz-cv img,#bz-cv h2,#bz-cv p{grid-column:1/-1;margin:0 auto}#bz-cv p{max-width:none;margin-bottom:8px}#bz-cv ul{display:none}#bz-cv .cv-b,#bz-cv .cv-c{margin:0;font-size:1.0625rem;min-height:54px}}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) #bz-cv{ESCURO}}:root[data-theme="dark"] #bz-cv{ESCURO}
</style>
""".replace("ESCURO", "--f:#11261A;--t:#F4F6EF;--s:#B9C7B4;--l:#2C4A36;--i:#1E4129;--v:#DDB05A;--bt:#DDB05A;--bi:#11261A;--b:1px solid #3C5C46")
# AdSense: com o convite aberto o código do Google espera (window.bzAnuncios) e só carrega quando a pessoa fecha o convite.
# Para quem não vê o convite, carrega na hora, como o <script async> que ele substitui.
ANUNCIO = re.compile(r'<script async src="(https://pagead2\.googlesyndication\.com/pagead/js/adsbygoogle\.js\?client=[\w-]+)" crossorigin="anonymous"></script>\r?\n?')
ANUNCIO_ESPERA = """<script id="bz-anuncios">(function(w,d){function f(){var a=d.createElement('script');a.async=true;a.crossOrigin='anonymous';a.src='%s';d.head.appendChild(a)}
if(d.documentElement.classList.contains('bz-cv'))w.bzAnuncios=f;else f()})(window,document)</script>
"""
GANCHO = "<script>window.bzConvite&&bzConvite()</script>"
CORPO = re.compile(r"<body[^>]*>")


def carregar():
    return json.load(io.open(os.path.join(AQUI, "convite-app.json"), encoding="utf-8"))


def fora(rel, lista):
    """rel: caminho do arquivo no site, com / (ex.: planilha/index.html, manaus-am.html)."""
    url = "/" + re.sub(r"(^|/)index\.html$", r"\1", rel)
    url = re.sub(r"\.html$", "", url)
    return any(url.startswith(p) if p.endswith("/") and p != "/" else url == p for p in lista)


def gerar(g, destino, modo):
    c = carregar()
    if modo != "site" or not c["ligado"]:
        return
    import icones
    e = html.escape
    corpo = ('<div class="cv"><img src="/convite-icone.png" width="92" height="92" alt=""><h2 id="bz-cv-t" tabindex="-1">%s</h2><p id="bz-cv-f">%s</p><ul>%s</ul>'
             '<a class="cv-b" href="%s?ct=%s" rel="noopener">%s</a><button class="cv-c" type="button">%s</button></div>'
             % (e(c["titulo"]), e(c["frase"].replace("{ferramentas}", str(c["ferramentas"]))),
                "".join("<li>%s<span>%s</span></li>" % (icones.svg(icones.IC[ic], 42), e(t)) for ic, t in c["linhas"]),
                g.LOJA, c["campanha"], e(c["botao"]), e(c["continuar"])))
    cabeca = CABECA % {"dias": c["dias_sem_repetir"], "corpo": json.dumps(corpo, ensure_ascii=False).replace("</", "<\\/")} + ESTILO
    shutil.copyfile(os.path.join(AQUI, "convite-icone.png"), os.path.join(destino, "convite-icone.png"))
    n, sem = 0, []
    for pasta, _, nomes in os.walk(destino):
        for nome in sorted(nomes):
            if not nome.endswith(".html"):
                continue
            arq = os.path.join(pasta, nome)
            rel = os.path.relpath(arq, destino).replace("\\", "/")
            s = g.ler(arq)
            if 'http-equiv="refresh"' in s:      # página que só leva para outra: o convite aparece na de destino
                continue
            if fora(rel, c["paginas_sem_convite"]):
                sem.append(rel)
                continue
            if len(CORPO.findall(s)) != 1 or s.count("</head>") != 1:
                raise SystemExit("convite_app: <body> ou </head> fora do esperado em %s" % rel)
            ads = ANUNCIO.findall(s)
            if len(ads) != s.count("googlesyndication.com/pagead") or len(ads) > 1:
                raise SystemExit("convite_app: código do AdSense fora do esperado em %s" % rel)
            s = ANUNCIO.sub("", s)
            s = s.replace("</head>", cabeca + (ANUNCIO_ESPERA % ads[0] if ads else "") + "</head>", 1)
            g.gravar(arq, CORPO.sub(lambda m: m.group(0) + GANCHO, s, count=1))
            n += 1
    print("convite_app: convite do iPhone em %d páginas; sem convite: %s" % (n, ", ".join(sem) or "nenhuma"))
