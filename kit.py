#!/usr/bin/env python3
"""Kit da Movimentação (produto digital vendido pela Kiwify) — só no site (nov/2026).

Gera, de forma idempotente:
- /kit-da-movimentacao  (página de venda; texto do Leonardo, preço R$ 29 PROVISÓRIO)
- /termos-do-kit        (termos de venda e reembolso de 7 dias)
- chamada curta ao Kit no fim do Checklist da chegada e do guia "Como funciona a movimentação"
- parágrafos sobre o Kit em /privacidade e em /sobre
- as duas páginas no sitemap.xml

REGRA DA APPLE (3.1.1): o app não pode ter link, botão nem chamada que leve à compra de produto
digital fora da compra no app. Por isso TUDO do Kit fica entre <!--kit--> e <!--/kit--> (ou nas duas
páginas novas) e o build do app (app/scripts/build-www.mjs) remove os trechos e exclui as páginas.
Nada do Kit aparece no app, na ficha da loja nem nas notas da revisão.

PLACEHOLDER (preencher antes de publicar; o verificar_monetizacao.py --merge falha enquanto houver):
- KIWIFY: link de checkout do produto (o usuário cria a conta e o produto na Kiwify)
- VENDEDOR: nome ou razão social, CPF/CNPJ, endereço e e-mail de quem vende
- PRECO: R$ 29 é provisório (sugestão do Leonardo, sem teste de mercado)

Uso:  python3 kit.py      (depois: python3 otimizar.py, se mexer no style.css)
"""
import html as H
import json
import pathlib
import re

from paginas_extras import pagina, SITE

RAIZ = pathlib.Path(__file__).resolve().parent
HOJE = "2026-11-28"
E = H.escape

PRECO = "R$ 29"            # PROVISÓRIO
PRECO_NUM = "29.00"
KIWIFY = "https://pay.kiwify.com.br/PLACEHOLDER-KIT"      # PLACEHOLDER: link de checkout da Kiwify
VENDEDOR = "[PLACEHOLDER: nome ou razão social, CPF ou CNPJ, endereço e e-mail de quem vende o Kit]"
EMAIL = "guiadeguarnicoes@gmail.com"


def ler(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def gravar(p, s):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def grava(rel, html):
    p = RAIZ / rel
    if not p.exists() or ler(p) != html:
        gravar(p, html)
        return 1
    return 0


def checkout(origem):
    sep = "&" if "?" in KIWIFY else "?"
    return f"{KIWIFY}{sep}utm_source=guiadeguarnicoes&utm_medium=site&utm_campaign=kit&utm_content={origem}"


# GA4 mantido; AdSense fora das páginas de venda (compra não combina com anúncio)
GA_SO = ("<script id=\"terceiros\">window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
         "gtag('js',new Date());gtag('config','G-WCQ28WPS5S');</script>")

CSS_KIT = """<style>
.kit-sub{font-size:1.15rem;font-style:italic;color:var(--muted);margin:0 0 14px}
.kit-compra{margin:28px 0;padding:20px;border:2px solid var(--accent);border-radius:10px;background:var(--surface);display:grid;gap:12px}
.kit-preco{font-family:var(--display);font-size:2.4rem;line-height:1}
.kit-preco small{font-family:var(--body);font-size:.9rem;color:var(--muted);margin-left:8px}
.kit-compra p{margin:0;font-size:.92rem;color:var(--muted)}
.kit-faq h3{margin:18px 0 4px}
.kit-faq p{margin:0}
</style>"""

JS_CLIQUE = ("<script>document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[data-kit]');"
             "if(a&&window.gtag)gtag('event','kit_clique',{origem:a.dataset.kit,pagina:location.pathname});});</script>")


def monta(caminho, titulo, desc, corpo, ld=None):
    h = pagina(caminho, titulo, desc, corpo, ld)
    h = re.sub(r'<script id="terceiros">.*?</script>', lambda m: GA_SO, h, count=1, flags=re.S)
    h = h.replace("</head>", CSS_KIT + "\n</head>", 1)
    return h


# ---------------------------------------------------------------- página de venda
def corpo_kit():
    return f"""<nav class="crumbs-g"><a href="/">Início</a> › Kit da Movimentação</nav>
<h1>Kit da Movimentação</h1>
<p class="kit-sub">Do aviso à primeira semana: tudo organizado para você imprimir e preencher.</p>
<p class="resumo">Saiu a movimentação. Agora são dezenas de decisões, documentos e prazos, e muita coisa para anotar. O Kit da Movimentação reúne ferramentas prontas para você planejar, acompanhar e acertar a sua mudança sem perder nenhum papel.</p>
<p class="afil-rotulo">Produto pago, à parte do conteúdo gratuito do Guia</p>

<h2>O que vem no kit</h2>
<ul>
<li><b>Checklist completo em 7 fases:</b> do aviso à primeira semana e ao primeiro mês, com prazo relativo, responsável e campo de data para cada tarefa.</li>
<li><b>Planilha de custos da mudança:</b> previsto x real, com comprovantes e comparativos (PNR x aluguel, cegonha x estrada).</li>
<li><b>Linha do tempo da transferência:</b> com campos para as datas da sua movimentação.</li>
<li><b>Modelos de documentos e requerimentos:</b> rascunhos para adaptar ao padrão da sua OM.</li>
<li><b>Roteiro de PNR:</b> perguntas para a OM, ficha de vistoria e comparativo.</li>
<li><b>Roteiro de aluguel à distância:</b> checklist anti-golpe, visita por vídeo e proteção do contrato.</li>
<li><b>Guia de uso e pasta "Movimentação":</b> o que guardar e como organizar.</li>
</ul>

<h2>Para quem é</h2>
<ul>
<li>Militares do Exército que receberam a transferência e querem organizar a mudança.</li>
<li>Cônjuges e familiares que cuidam da escola, da casa e dos documentos.</li>
<li>Quem já foi transferido e quer começar a próxima mudança mais leve.</li>
</ul>

<h2>Em que o kit é diferente do conteúdo grátis</h2>
<p>O Guia de Guarnições explica o que decidir. O kit é a ferramenta para <b>executar</b>: você preenche, imprime e acompanha. Os guias, as fichas e as calculadoras do site continuam grátis. Quer ver antes? O <a href="/checklist-da-chegada">Checklist da chegada</a> gratuito mostra o estilo.</p>

<h2>O que o kit não faz</h2>
<ul>
<li>Não calcula nem promete valor de indenização ou ajuda de custo.</li>
<li>Não substitui a orientação da seção de pessoal: prazos, direitos e documentos seguem as normas em vigor. <b>Confirme sempre com a sua OM.</b></li>
<li>É um guia independente, feito por militares e para militares. Sem vínculo oficial com o Exército Brasileiro.</li>
</ul>

<div class="kit-compra" id="comprar">
<div class="kit-preco">{PRECO}<small>pagamento único · PDF imprimível + planilha</small></div>
<a class="btn" href="{E(checkout('pagina-kit'))}" rel="noopener" target="_blank" data-kit="pagina-kit">Quero o Kit da Movimentação</a>
<p>A compra é feita na Kiwify, em ambiente seguro, fora do Guia. <b>Garantia de 7 dias:</b> se não gostar, você pede o dinheiro de volta, sem dar motivo. <a href="/termos-do-kit#reembolso">Veja os termos e o reembolso</a>.</p>
</div>

<h2>Perguntas frequentes</h2>
<div class="kit-faq">
<h3>É oficial?</h3><p>Não. É um guia independente, sem vínculo com o Exército Brasileiro.</p>
<h3>Serve para qualquer guarnição?</h3><p>Sim. Os modelos são genéricos; o que depende da OM vem como campo para você preencher com a informação da sua OM.</p>
<h3>Como eu recebo?</h3><p>Depois da confirmação do pagamento, a Kiwify envia o acesso ao PDF e à planilha para o e-mail informado na compra.</p>
<h3>E se eu não gostar?</h3><p>Você tem 7 dias corridos, a partir da compra, para pedir a devolução integral. Veja <a href="/termos-do-kit#reembolso">como pedir</a>.</p>
</div>
<p class="meta">Página atualizada em novembro de 2026 · <a href="/termos-do-kit">Termos de venda e reembolso</a> · <a href="/privacidade">Privacidade</a></p>
{JS_CLIQUE}"""


def ld_kit():
    return {"@context": "https://schema.org", "@type": "Product", "name": "Kit da Movimentação",
            "description": "Checklist em 7 fases, planilha de custos, linha do tempo, modelos de documentos e roteiros de PNR e de "
                           "aluguel à distância para organizar a mudança de guarnição. PDF imprimível e planilha.",
            "url": SITE + "/kit-da-movimentacao", "inLanguage": "pt-BR",
            "offers": {"@type": "Offer", "price": PRECO_NUM, "priceCurrency": "BRL",
                       "availability": "https://schema.org/InStock", "url": SITE + "/kit-da-movimentacao"}}


# ---------------------------------------------------------------- termos e reembolso
def corpo_termos():
    return f"""<nav class="crumbs-g"><a href="/">Início</a> › <a href="/kit-da-movimentacao">Kit da Movimentação</a> › Termos de venda e reembolso</nav>
<h1>Termos de venda e reembolso do Kit</h1>
<p class="resumo">As regras da compra do Kit da Movimentação, em linguagem simples. O resumo: pagamento único, entrega digital e <b>7 dias para pedir o dinheiro de volta</b>.</p>

<h2>Quem vende</h2>
<p>{VENDEDOR}. Contato: <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>

<h2>O que você compra</h2>
<p>Um conjunto digital em PDF imprimível e planilha: checklist em 7 fases, planilha de custos, linha do tempo, modelos de documentos, roteiros de PNR e de aluguel à distância e guia de uso. O que cada item traz está descrito na <a href="/kit-da-movimentacao">página do Kit</a>.</p>
<ul>
<li>O uso é pessoal e familiar. Não é permitido revender, redistribuir nem publicar o conteúdo.</li>
<li>Os modelos de documentos são rascunhos para adaptar ao padrão da sua OM; não são formulários oficiais.</li>
<li>O Kit não é publicação oficial do Exército Brasileiro, não é consultoria e não promete valor de indenização, ajuda de custo nem prazo. Prazos, direitos e documentos seguem as normas em vigor e a orientação da sua OM.</li>
</ul>

<h2>Como é a compra e a entrega</h2>
<p>A compra é feita na Kiwify, com as formas de pagamento que ela mostrar na tela de compra. Depois da confirmação do pagamento, a Kiwify envia o acesso ao PDF e à planilha para o e-mail informado. Não recebeu? Veja a pasta de spam e, se precisar, escreva para <a href="mailto:{EMAIL}">{EMAIL}</a> com o e-mail usado na compra.</p>

<h2 id="reembolso">Reembolso: 7 dias, devolução integral</h2>
<ul>
<li>Você pode pedir o reembolso em até <b>7 dias corridos</b> a partir da data da compra, sem precisar dar motivo.</li>
<li>A devolução é do valor total pago, pelo mesmo meio de pagamento usado na compra.</li>
<li><b>Como pedir:</b> pela área do comprador na Kiwify ou por e-mail para <a href="mailto:{EMAIL}">{EMAIL}</a>, informando o e-mail da compra.</li>
<li>O prazo para o dinheiro aparecer depende do meio de pagamento e do banco ou da operadora do cartão.</li>
<li>Esta garantia está em linha com o direito de arrependimento do Código de Defesa do Consumidor (art. 49).</li>
</ul>

<h2>Seus dados</h2>
<p>O pagamento é tratado pela Kiwify. O Guia usa o nome e o e-mail da compra só para entregar o Kit, dar suporte e atender pedido de reembolso. Detalhes na <a href="/privacidade">política de privacidade</a>.</p>

<p class="meta">Termos atualizados em novembro de 2026 · <a href="/kit-da-movimentacao">Voltar ao Kit</a></p>"""


# ---------------------------------------------------------------- chamadas e parágrafos
def cta(origem):
    return ('<!--kit-->\n<aside class="cta-prod" aria-label="Kit da Movimentação"><b>Quer o checklist completo para imprimir e preencher?</b>'
            '<span>O Kit da Movimentação reúne checklist em 7 fases, planilha de custos e modelos de documentos. É um produto pago, '
            'à parte do conteúdo gratuito do Guia.</span>'
            f'<a href="/kit-da-movimentacao" data-kit="{origem}">Conheça o Kit →</a></aside>\n{JS_CLIQUE}\n<!--/kit-->')


RE_KIT = re.compile(r"\n*<!--kit-->.*?<!--/kit-->\n*", re.S)


def aplica_cta(rel, origem, ancoras):
    p = RAIZ / rel
    h = ler(p)
    h = RE_KIT.sub("\n", h)
    for a in ancoras:
        i = h.find(a)
        if i >= 0:
            novo = h[:i].rstrip("\n") + "\n" + cta(origem) + "\n" + h[i:]
            if novo != ler(p):
                gravar(p, novo)
                return 1
            return 0
    print("sem âncora em", rel)
    return 0


def aplica_privacidade():
    p = RAIZ / "privacidade.html"
    h = ler(p)
    # forma canônica: o bloco começa na coluna 0 e termina com uma quebra de linha
    h = re.sub(r"[ \t]*<!--kit-->.*?<!--/kit-->\n", "", h, flags=re.S)
    m = re.search(r"<h2[^>]*>Seus direitos</h2>", h)
    if not m:
        print("privacidade: sem âncora")
        return 0
    estilo = re.search(r'style="([^"]*)"', m.group(0))
    st = f' style="{estilo.group(1)}"' if estilo else ""
    bloco = (
        "<!--kit-->\n"
        f'<h2 id="kit"{st}>Compra do Kit da Movimentação</h2>\n'
        "<p>A compra do Kit é feita na Kiwify, que trata os dados de pagamento. O Guia recebe o nome e o e-mail da compra e os usa só para "
        "entregar o Kit, dar suporte e atender pedido de reembolso, sem enviar a terceiros. Para pedir a exclusão desses dados, escreva para "
        f'<a href="mailto:{EMAIL}">{EMAIL}</a>. As regras da venda estão em <a href="/termos-do-kit">Termos de venda e reembolso</a>.</p>\n'
        "<!--/kit-->\n")
    i = h.rfind("\n", 0, m.start()) + 1
    novo = h[:i] + bloco + h[i:]
    if novo != ler(p):
        gravar(p, novo)
        return 1
    return 0


def aplica_sobre():
    p = RAIZ / "sobre.html"
    h = ler(p)
    h = re.sub(r"\n*<!--kit-->.*?<!--/kit-->", "", h, flags=re.S)   # só a quebra de antes: o que vem depois fica
    # depois do bloco de afiliados (se houver) ou, senão, depois do parágrafo "Como o guia se mantém"
    fim = h.find("<!--/afil-->")
    if fim >= 0:
        pos = fim + len("<!--/afil-->")
    else:
        m = re.search(r"<h2>Como o guia se mantém</h2>\s*<p>.*?</p>", h, re.S)
        if not m:
            print("sobre: sem âncora")
            return 0
        pos = m.end()
    bloco = (
        "\n<!--kit-->\n"
        '<p>O <a href="/kit-da-movimentacao">Kit da Movimentação</a> é um produto pago, vendido só no site, à parte do conteúdo gratuito. '
        "Os guias, as fichas e as calculadoras continuam grátis.</p>\n"
        "<!--/kit-->")
    novo = h[:pos] + bloco + h[pos:]
    if novo != ler(p):
        gravar(p, novo)
        return 1
    return 0


def aplica_sitemap():
    p = RAIZ / "sitemap.xml"
    x = ler(p)
    add = ""
    for loc, pr in (("/kit-da-movimentacao", "0.6"), ("/termos-do-kit", "0.2")):
        if f"<loc>{SITE}{loc}</loc>" not in x:
            add += (f"  <url><loc>{SITE}{loc}</loc><lastmod>{HOJE}</lastmod>"
                    f"<changefreq>monthly</changefreq><priority>{pr}</priority></url>\n")
    if add:
        gravar(p, x.replace("</urlset>", add + "</urlset>"))
        return 1
    return 0


def main():
    n = 0
    n += aplica_privacidade()
    n += aplica_sobre()
    n += grava("kit-da-movimentacao.html",
               monta("/kit-da-movimentacao", "Kit da Movimentação: checklist, planilha e modelos para a mudança",
                     "Checklist em 7 fases, planilha de custos, linha do tempo e modelos de documentos para organizar a mudança de "
                     "guarnição. Produto pago, com garantia de 7 dias.", corpo_kit(), ld_kit()))
    n += grava("termos-do-kit.html",
               monta("/termos-do-kit", "Termos de venda e reembolso do Kit da Movimentação",
                     "Regras da compra do Kit da Movimentação: entrega digital, uso, reembolso de 7 dias com devolução integral e dados.",
                     corpo_termos()))
    n += aplica_cta("checklist-da-chegada.html", "checklist", ['<section class="rel-guias"'])
    n += aplica_cta("guias/como-funciona-a-movimentacao.html", "guia-movimentacao", ["<!--afil-->", "<h2>Outros guias</h2>"])
    n += aplica_sitemap()
    print(n, "arquivos gerados/alterados")


if __name__ == "__main__":
    main()
