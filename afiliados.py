#!/usr/bin/env python3
"""Blocos de afiliados (publicidade) do Guia de Guarnições (nov/2026).

O que faz (tudo idempotente; os links vêm de dados/afiliados.json):
- nas 171 fichas: bloco curto "Hospedagem e carro em <cidade>" (Booking.com e DiscoverCars) logo
  depois de "Antes de ir";
- em /hoteis-de-transito: bloco "Sem vaga nas datas?" com escolha da cidade, ABAIXO da lista
  oficial da DAP (a lista oficial não se mistura com publicidade);
- no guia "Como funciona a movimentação": link de indicação do QuintoAndar (Indica Aí).

Regras: selo "Publicidade", rel="sponsored noopener", UTM em todo link, nada de promessa de
desconto. Tudo fica entre <!--afil--> e <!--/afil-->: é assim que o build do app
(app/scripts/build-www.mjs) tira os blocos, e que --remover os apaga do site.

Uso:
  python3 afiliados.py              insere/atualiza os blocos
  python3 afiliados.py --remover    apaga todos os blocos do site
Depois de editar style.css rode também:  python3 otimizar.py
Antes de publicar:  python3 verificar_monetizacao.py --merge
"""
import html as H
import json
import pathlib
import re
import sys
import unicodedata
from urllib.parse import quote

RAIZ = pathlib.Path(__file__).resolve().parent
CFG = json.loads((RAIZ / "dados" / "afiliados.json").read_text(encoding="utf-8"))
PARC = CFG["parceiros"]
UTM = CFG["utm"]
E = H.escape

# bloco inteiro, com a quebra de linha e o recuo que vêm antes (para não acumular espaço)
RE_BLOCO = re.compile(r"\n[ \t]*<!--afil-->.*?<!--/afil-->", re.S)

AVISO = ('Publicidade: o Guia pode receber uma comissão por reservas feitas por estes links, sem custo extra para você. '
         '<a href="/sobre#publicidade">Saiba mais</a>.')

JS_CLIQUE = ("<script>document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[data-afil]');"
             "if(a&&window.gtag)gtag('event','afiliado_clique',{parceiro:a.dataset.afil,pagina:location.pathname});});</script>")


def ler(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def gravar(p, s):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def sem_acento(s):
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


def url_parceiro(chave, cidade="", uf="", slug="geral", geral=False):
    p = PARC[chave]
    if geral and p.get("url_generico"):
        return p["url_generico"]
    utm = (f"utm_source={UTM['source']}&utm_medium={UTM['medium']}"
           f"&utm_campaign={p.get('campanha', chave)}&utm_content={slug}")
    cidade_q = quote(f"{cidade}, {uf}, Brasil") if cidade else ""
    destino = p.get("destino", "").replace("{cidade_q}", cidade_q)
    tokens = {"{cidade}": quote(cidade), "{uf}": uf, "{slug}": slug, "{cidade_q}": cidade_q,
              "{label}": "gg-" + slug, "{destino_q}": quote(destino, safe=""), "{utm}": utm}
    u = p["url"]
    for k, v in tokens.items():
        u = u.replace(k, v)
    return u


def link(chave, texto, url):
    nome = E(PARC[chave]["nome"])
    return (f'<li><a href="{E(url)}" rel="sponsored noopener" target="_blank" data-afil="{chave}">'
            f'{E(texto)}<span>{nome} ↗</span></a></li>')


def ativos(*chaves):
    return [c for c in chaves if PARC.get(c, {}).get("ativo")]


# ---------------------------------------------------------------- fichas
def bloco_ficha(slug, cidade, uf):
    itens = []
    for c in ativos("booking", "discovercars"):
        texto = PARC[c]["texto_ficha"].replace("{cidade}", cidade).replace("{uf}", uf)
        itens.append(link(c, texto, url_parceiro(c, cidade, uf, slug)))
    if not itens:
        return ""
    return (f'<!--afil-->\n    <section class="sec afil" id="sec-hospedagem" aria-label="Publicidade">\n'
            f'      <div><h2>Hospedagem e carro em {E(cidade)}</h2><div class="eyebrow">Publicidade</div></div>\n'
            f'      <div class="body"><ul class="afil-lista">{"".join(itens)}</ul>'
            f'<p class="afil-aviso">{AVISO}</p>{JS_CLIQUE}</div>\n    </section>\n    <!--/afil-->')


def aplica_ficha(h, slug, cidade, uf):
    h = RE_BLOCO.sub("", h)
    bloco = bloco_ficha(slug, cidade, uf)
    if not bloco:
        return h
    m = re.search(r'<section class="sec" id="sec-chegada">.*?</section>', h, re.S)
    if not m:
        return h
    return h[:m.end()] + "\n    " + bloco + h[m.end():]


def fichas():
    out = []
    for p in sorted(RAIZ.glob("*-??.html")):
        h = ler(p)
        m = re.search(r"<h1>(.*?) <span>([A-Z]{2})</span>", h)
        if m and 'class="atalhos"' in h:
            out.append((p, p.stem, m.group(1), m.group(2)))
    return out


# ---------------------------------------------------------------- hotéis de trânsito
def bloco_hoteis():
    dados = json.loads((RAIZ / "dados" / "hoteis-transito.json").read_text(encoding="utf-8"))
    cid = {}
    for it in dados["itens"]:
        cid[(it["cidade"], it["uf"])] = it["slug"] or (sem_acento(it["cidade"]).replace(" ", "-") + "-" + it["uf"].lower())
    cidades = sorted(cid, key=lambda k: (sem_acento(k[0]), k[1]))
    opts = "".join(f'<option value="{E(c)}|{uf}|{cid[(c, uf)]}">{E(c)}-{uf}</option>' for c, uf in cidades)
    ch = ativos("booking", "discovercars")
    if not ch:
        return ""
    tpl, lis = {}, []
    for c in ch:
        # cidade fictícia só de letras: o JS troca XCIDADEX/XUFX/XSLUGX pelos valores da cidade escolhida
        tpl[c] = url_parceiro(c, "XCIDADEX", "XUFX", "XSLUGX")
        lis.append(link(c, PARC[c]["texto_hoteis"], url_parceiro(c, geral=True)).replace("<li>", f'<li id="afil-{c}">', 1))
    js = ("<script>(function(){var T=" + json.dumps(tpl).replace("</", "<\\/") + ",s=document.getElementById('afil-cid');"
          "if(!s)return;function R(u,c,uf,sl){var cq=encodeURIComponent(c+', '+uf+', Brasil');"
          "return u.split('XCIDADEX%252C%2520XUFX%252C%2520Brasil').join(encodeURIComponent(cq))"
          ".split('XCIDADEX%2C%20XUFX%2C%20Brasil').join(cq).split('XCIDADEX').join(encodeURIComponent(c))"
          ".split('XUFX').join(uf).split('XSLUGX').join(sl);}"
          "function ap(){var v=s.value.split('|');if(v.length<3)return;"
          "for(var k in T){var a=document.querySelector('#afil-'+k+' a');if(a)a.href=R(T[k],v[0],v[1],v[2]);}}"
          "s.addEventListener('change',ap);var c=new URLSearchParams(location.search).get('c');"
          "if(c){for(var i=0;i<s.options.length;i++){if(s.options[i].value.split('|')[2]===c){s.selectedIndex=i;break;}}ap();}"
          "})();</script>")
    return ('<!--afil-->\n<section class="afil afil-ht" aria-labelledby="afil-ht-t">\n'
            '<h2 id="afil-ht-t">Sem vaga nas datas? Hospedagem e carro na cidade</h2>\n'
            '<p class="afil-rotulo">Publicidade · links de afiliado</p>\n'
            '<p>Escolha a cidade para abrir a busca nos parceiros. A lista oficial do Exército está acima e vem primeiro.</p>\n'
            '<div class="afil-form"><label for="afil-cid">Cidade</label>'
            f'<select id="afil-cid"><option value="">Escolha a cidade…</option>{opts}</select></div>\n'
            f'<ul class="afil-lista">{"".join(lis)}</ul>\n'
            f'<p class="afil-aviso">{AVISO}</p>\n{JS_CLIQUE}\n{js}\n</section>\n<!--/afil-->')


def aplica_hoteis(h):
    # forma canônica: "...</p>\n\n<bloco>\n\n<h2>Como usar</h2>"; tirar o bloco devolve "...</p>\n\n<h2>"
    h = re.sub(r"\n*<!--afil-->.*?<!--/afil-->\n*", "\n\n", h, flags=re.S)
    bloco = bloco_hoteis()
    if not bloco:
        return h
    i = h.find("<h2>Como usar</h2>")
    if i < 0:
        return h
    return h[:i].rstrip("\n") + "\n\n" + bloco + "\n\n" + h[i:]


# ---------------------------------------------------------------- guia da movimentação (QuintoAndar)
def bloco_guia():
    if not ativos("quintoandar"):
        return ""
    p = PARC["quintoandar"]
    li = link("quintoandar", p["texto_guia"], url_parceiro("quintoandar", slug="guia-movimentacao"))
    return ('<!--afil-->\n<section class="afil" aria-labelledby="afil-qa-t">\n'
            '<h2 id="afil-qa-t">Vai alugar o imóvel que você deixa para trás?</h2>\n'
            '<p class="afil-rotulo">Publicidade · link de afiliado</p>\n'
            '<p>Quem é transferido costuma manter um imóvel na cidade de origem. O QuintoAndar tem um programa de indicação '
            'de imóveis para anunciar. As condições e as cidades atendidas estão na página do programa.</p>\n'
            f'<ul class="afil-lista">{li}</ul>\n<p class="afil-aviso">{AVISO}</p>\n{JS_CLIQUE}\n</section>\n<!--/afil-->')


def aplica_guia(h):
    h = re.sub(r"\n?<!--afil-->.*?<!--/afil-->\n?", "\n", h, flags=re.S)
    bloco = bloco_guia()
    if not bloco:
        return h
    ancora = "<h2>Outros guias</h2>"
    i = h.find(ancora)
    if i < 0:
        i = h.find("</main>")
    return h[:i] + bloco + "\n" + h[i:]


# ---------------------------------------------------------------- Sobre e Privacidade
RE_AFIL = re.compile(r"\n*<!--afil-->.*?<!--/afil-->\n*", re.S)


def aplica_sobre(h, remover=False):
    h = re.sub(r"\n*<!--afil-->.*?<!--/afil-->", "", h, flags=re.S)   # só a quebra de antes: o que vem depois fica
    if remover:
        return h
    bloco = ("\n<!--afil-->\n"
             '<h2 id="publicidade">Publicidade e links de afiliado</h2>\n'
             "<p>Em algumas páginas, o Guia indica hospedagem e aluguel de carro por links de afiliado, sempre marcados como "
             "publicidade. Se você reservar por eles, o Guia pode receber uma comissão, sem custo extra para você. Os parceiros não "
             "escrevem nem alteram o conteúdo das fichas e não há vínculo com o Exército Brasileiro.</p>\n"
             "<!--/afil-->")
    m = re.search(r"<h2>Como o guia se mantém</h2>\s*<p>.*?</p>", h, re.S)
    if not m:
        print("sobre: sem âncora")
        return h
    return h[:m.end()] + bloco + h[m.end():]


def inicio_da_linha(h, pos):
    return h.rfind("\n", 0, pos) + 1


def aplica_privacidade(h, remover=False):
    # forma canônica: o bloco começa na coluna 0 e termina com uma quebra de linha
    h = re.sub(r"[ \t]*<!--afil-->.*?<!--/afil-->\n", "", h, flags=re.S)
    if remover:
        return h
    direitos = re.search(r"<h2[^>]*>Seus direitos</h2>", h)
    m = re.search(r"<!--kit-->", h) or direitos
    if not m:
        print("privacidade: sem âncora")
        return h
    estilo = re.search(r'style="([^"]*)"', direitos.group(0)) if direitos else None
    st = f' style="{estilo.group(1)}"' if estilo else ""
    bloco = ("<!--afil-->\n"
             f'<h2 id="afiliados"{st}>Links de afiliado</h2>\n'
             "<p>Algumas páginas têm links de parceiros (hospedagem e aluguel de carro), sempre identificados como publicidade. "
             "Ao abrir um deles, o site do parceiro pode gravar cookies para registrar a indicação e aplica a própria política de "
             "privacidade. O Guia não envia dados pessoais a esses parceiros. Se você reservar por um desses links, o Guia pode "
             "receber uma comissão, sem custo extra para você.</p>\n"
             "<!--/afil-->\n")
    i = inicio_da_linha(h, m.start())
    return h[:i] + bloco + h[i:]


# ---------------------------------------------------------------- execução
def main(remover=False):
    n = 0

    def salva(p, novo, antigo):
        nonlocal n
        if novo != antigo:
            gravar(p, novo)
            n += 1

    for p, slug, cidade, uf in fichas():
        h = ler(p)
        novo = RE_BLOCO.sub("", h) if remover else aplica_ficha(h, slug, cidade, uf)
        salva(p, novo, h)
    for nome, fn, sub in (("hoteis-de-transito.html", aplica_hoteis, "\n\n"),
                          ("guias/como-funciona-a-movimentacao.html", aplica_guia, "\n")):
        p = RAIZ / nome
        h = ler(p)
        novo = re.sub(r"\n*<!--afil-->.*?<!--/afil-->\n*", sub, h, flags=re.S) if remover else fn(h)
        salva(p, novo, h)
    for nome, fn in (("sobre.html", aplica_sobre), ("privacidade.html", aplica_privacidade)):
        p = RAIZ / nome
        h = ler(p)
        salva(p, fn(h, remover), h)
    print(f"{n} arquivos {'limpos' if remover else 'gerados/alterados'}")


if __name__ == "__main__":
    main(remover="--remover" in sys.argv)
