"""Medição do site (pedido 7, 10/12/2026, aprovado pelo usuário): Pixel da Meta e eventos do GA4. Só no site.

O app do iPhone não recebe nada daqui: nem pixel, nem link de pagamento (gerar() sai cedo fora do site).

O que entra em todas as páginas que já têm o Google Analytics (bloco <script id="terceiros">):
  - Pixel da Meta 1151928914252289 com PageView. O código do pixel (fbevents.js) carrega junto com o do Google:
    no primeiro toque, rolagem ou tecla, ou 4 s depois de a página abrir (para o site continuar rápido).
  - Na /planilha/: ViewContent com o nome do produto, o preço e a moeda.
  - Cliques medidos (GA4 com transport_type "beacon"; o pixel quando indicado):
      cartão da planilha (link para /planilha/ com utm_medium=banner) -> GA4 planilha_banner {local}
                                                                        + pixel CliqueBannerPlanilha {local}
      botão de compra (link pay.kiwify.com.br)                        -> pixel CliqueComprarPlanilha {local}
                                                                        (o GA4 planilha_botao já existe, em planilha.py).
                                                                        Não é InitiateCheckout: a Kiwify já manda esse.
      12 ícones de ferramenta da página inicial                         -> GA4 ferramenta_clique {ferramenta}
      barra de baixo das páginas de cidade                              -> GA4 barra_cidade_clique {item}
      busca "Onde você vai servir?" (barra do celular e a do computador) -> GA4 busca_cidade {termo, local}
    Se o clique troca de página antes de os códigos do Google e da Meta terem carregado, a navegação espera
    eles carregarem (no máximo 1,5 s), para o evento não se perder. Com o pixel no clique, espera 0,3 s depois.
    Se 1,5 s passam sem os códigos carregarem (internet lenta), o evento fica guardado na aba (sessionStorage
    "bz-pend") e é enviado pela página seguinte do site (ex.: o clique no cartão é enviado já na /planilha/).
  - Origem (UTMs): quem chega com utm_* de fora (utm_source diferente de "site") fica com a origem guardada no
    aparelho por 7 dias (localStorage "bz-utm": só os utm_*, nada pessoal). O link da Kiwify leva essa origem;
    sem origem guardada, leva as utm_* da própria página (o que planilha.py já fazia).
    A Kiwify aceita no link do checkout: src, sck, utm_source, utm_medium, utm_campaign, utm_term, utm_content, s1-s3
    (central de ajuda da Kiwify, "Como preencher os campos do checkout pela URL").
  - /privacidade ganha uma frase sobre o Google Analytics e o Pixel da Meta (FRASE_PRIVACIDADE).
"""
import json
import os
import re

PIXEL = "1151928914252289"
GA = "G-WCQ28WPS5S"
PRODUTO_PIXEL = "Planilha Virada Financeira"
UTM_DIAS = 7

GA_ANTES = ("var g=document.createElement('script');g.async=1;g.src='https://www.googletagmanager.com/gtag/js?id=%s';"
            "document.head.appendChild(g);" % GA)

FRASE_PRIVACIDADE = ("O site usa o Google Analytics e o Pixel da Meta (Facebook e Instagram) para medir as visitas e o resultado "
                     "dos anúncios; os dois usam cookies, e não vendemos os seus dados a ninguém.")
PRIVACIDADE_DEPOIS_DE = "O Google Analytics usa cookies e identificadores do navegador para isso.</p>"

# Pixel: a fila do fbq começa já (PageView e o resto ficam guardados) e o arquivo da Meta carrega com o do Google.
FILA_PIXEL = ("(function(w){if(w.fbq)return;var n=w.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};"
              "if(!w._fbq)w._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];})(window);"
              "fbq('init','%s');fbq('track','PageView');" % PIXEL)

CARREGA = ("var pr={ga:0,fb:0},esp=[];function pronto(k){pr[k]=1;if(pr.ga&&pr.fb){var l=esp;esp=[];l.forEach(function(x){x()})}}"
           "function js(u,k){var g=document.createElement('script');g.async=1;g.src=u;g.onload=g.onerror=function(){pronto(k)};"
           "document.head.appendChild(g);}"
           "window.bzPronto=function(){return pr.ga&&pr.fb};window.bzPr=function(k){return pr[k]};window.bzEspera=function(x){c();if(pr.ga&&pr.fb)x();else esp.push(x)};")
CARREGA_GA_FB = ("js('https://www.googletagmanager.com/gtag/js?id=%s','ga');js('https://connect.facebook.net/en_US/fbevents.js','fb');" % GA)

# Cliques e busca. Delegado no documento: vale também para o que o abas.js cria depois (barra de baixo e busca do celular).
CLIQUES = r"""(function(){var w=window,d=document,CH='bz-utm',DIAS=%(dias)d;
function txt(el){return ((el&&el.textContent)||'').replace(/\s+/g,' ').trim().slice(0,60)}
function local(){var p=location.pathname.replace(/\.html$/,'');return p==='/'||p==='/index'?'inicio':p.replace(/^\/|\/$/g,'')||'inicio'}
var q=null;try{q=new URLSearchParams(location.search)}catch(e){}
var K=['utm_source','utm_medium','utm_campaign','utm_content','utm_term'],daqui=[];
if(q)K.forEach(function(k){var v=(q.get(k)||'').slice(0,80);if(v)daqui.push([k,v])});
if(daqui.length&&q.get('utm_source')!=='site'){try{localStorage.setItem(CH,JSON.stringify({t:Date.now(),p:daqui}))}catch(e){}}
function origem(){try{var o=JSON.parse(localStorage.getItem(CH)||'null');if(o&&o.p&&Date.now()-o.t<DIAS*864e5)return o.p}catch(e){}return null}
function kiwify(a){var o=origem();if(!o)return;try{var u=new URL(a.href);K.forEach(function(k){u.searchParams.delete(k)});
o.forEach(function(p){u.searchParams.set(p[0],p[1])});a.href=u.href}catch(e){}}
var KW='a[href^="https://pay.kiwify.com.br/"]';
d.addEventListener('DOMContentLoaded',function(){[].forEach.call(d.querySelectorAll(KW),kiwify)});
var PD='bz-pend',ult=[];
try{var pend=JSON.parse(sessionStorage.getItem(PD)||'null');sessionStorage.removeItem(PD);
if(pend&&pend.length){pend.forEach(function(x){if(x[0]==='g')gtag('event',x[1],x[2]);else fbq('trackCustom',x[1],x[2])});w.bzEspera(function(){})}}catch(e){}
function ev(n,p){p=p||{};p.transport_type='beacon';gtag('event',n,p);ult.push(['g',n,p])}
function fbc(n,p){fbq('trackCustom',n,p);ult.push(['f',n,p])}
function guarda(){try{var l=ult.filter(function(x){return !w.bzPr(x[0]==='g'?'ga':'fb')});
if(l.length)sessionStorage.setItem(PD,JSON.stringify(JSON.parse(sessionStorage.getItem(PD)||'[]').concat(l)))}catch(e){}}
function segura(e,a,fb,ir){if(e.defaultPrevented||e.button||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
if(a&&a.target&&a.target!=='_self')return;if(!fb&&w.bzPronto())return;
e.preventDefault();var foi=0;function vai(){if(foi)return;foi=1;guarda();ir()}
w.bzEspera(function(){setTimeout(vai,fb?300:120)});setTimeout(vai,1500)}
d.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href]');if(!a)return;
function ir(){location.href=a.href}
var h=a.getAttribute('href')||'';ult=[];
if(h.indexOf('https://pay.kiwify.com.br/')===0){kiwify(a);fbc('CliqueComprarPlanilha',{content_name:'%(produto)s',local:a.getAttribute('data-compra')||local()});segura(e,a,1,ir);return}
if(/^\/planilha\/?\?/.test(h)&&/utm_medium=banner/.test(h)){var l=local();ev('planilha_banner',{local:l});
fbc('CliqueBannerPlanilha',{content_name:'%(produto)s',local:l});segura(e,a,1,ir);return}
if(a.closest('.bz-apps')){ev('ferramenta_clique',{ferramenta:txt(a.querySelector('.t')||a)});segura(e,a,0,ir);return}
if(a.closest('.bz-cid')){ev('barra_cidade_clique',{item:txt(a),cidade:local()});segura(e,a,0,ir);return}
});
d.addEventListener('submit',function(e){var f=e.target,i=f&&f.querySelector&&f.querySelector('#bz-qb,#bz-qp');if(!i||e.defaultPrevented)return;
ult=[];ev('busca_cidade',{termo:(i.value||'').trim().toLowerCase().slice(0,60),local:i.id==='bz-qp'?'computador':'barra-celular',pagina:local()});
if(w.bzPronto())return;e.preventDefault();var foi=0;function vai(){if(foi)return;foi=1;guarda();f.submit()}
w.bzEspera(function(){setTimeout(vai,120)});setTimeout(vai,1500)});
})();""" % {"dias": UTM_DIAS, "produto": PRODUTO_PIXEL}

TERCEIROS = re.compile(r'<script id="terceiros">(.*?)</script>', re.S)


def preco_numero(preco):
    m = re.match(r"R\$ (\d{1,3}(?:\.\d{3})*),(\d{2})$", preco or "")
    if not m:
        raise SystemExit("medicao: preço da planilha fora do formato R$ 00,00 (bizu/planilha.json)")
    v = float(m.group(1).replace(".", "") + "." + m.group(2))
    return int(v) if v == int(v) else v


def bloco(antigo, rel, extra=""):
    """Reescreve o bloco do Google Analytics com o pixel, o carregamento dos dois e os cliques."""
    s = antigo
    if s.count(GA_ANTES) != 1 or "function c(){if(f)return;f=1;" not in s:
        raise SystemExit("medicao: o bloco do Google Analytics mudou em %s (ajuste bizu/medicao.py)" % rel)
    s = s.replace(GA_ANTES, CARREGA_GA_FB)
    s = s.replace("(function(){var f=0;function c(){", "(function(){var f=0;" + CARREGA + "function c(){", 1)
    gtag_config = "gtag('config','%s');" % GA
    if s.count(gtag_config) != 1:
        raise SystemExit("medicao: config do GA diferente em %s" % rel)
    s = s.replace(gtag_config, gtag_config + "\n" + FILA_PIXEL + extra, 1)
    return s + "\n" + CLIQUES


def gerar(g, destino, modo):
    if modo != "site":
        print("medicao: fora do app (pixel e eventos só no site)")
        return
    import planilha
    c = planilha.carregar()
    view = ("fbq('track','ViewContent',%s);" % json.dumps(
        {"content_name": PRODUTO_PIXEL, "value": preco_numero(c["preco"]), "currency": "BRL"}, ensure_ascii=False))
    n = 0
    for pasta, _, nomes in os.walk(destino):
        for nome in nomes:
            if not nome.endswith(".html"):
                continue
            arq = os.path.join(pasta, nome)
            rel = os.path.relpath(arq, destino).replace("\\", "/")
            s = g.ler(arq)
            achados = TERCEIROS.findall(s)
            if not achados:
                continue
            if len(achados) != 1:
                raise SystemExit("medicao: %d blocos do Google Analytics em %s" % (len(achados), rel))
            extra = view if rel == planilha.CAMINHO.strip("/") + "/index.html" else ""
            novo = bloco(achados[0], rel, extra)
            s = s.replace('<script id="terceiros">%s</script>' % achados[0], '<script id="terceiros">%s</script>' % novo, 1)
            if rel == "privacidade.html":
                nl = "\r\n" if "\r\n" in s else "\n"
                s = g.trocar(s, PRIVACIDADE_DEPOIS_DE, PRIVACIDADE_DEPOIS_DE + nl + "  <p>%s</p>" % FRASE_PRIVACIDADE, rel)
            g.gravar(arq, s)
            n += 1
    print("medicao: pixel da Meta e eventos em %d páginas (ViewContent na %s)" % (n, planilha.CAMINHO))
