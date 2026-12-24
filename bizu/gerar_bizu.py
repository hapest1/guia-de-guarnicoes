#!/usr/bin/env python3
"""Gera o Bizu da Tropa a partir do conteúdo do Guia de Guarnições (raiz do repositório).

Não altera o site atual. Saídas (fora do Git):
  bizu/saida/site  -> raiz de bizudatropa.com (página inicial nova + seção Guia de Guarnições)
  bizu/saida/app   -> fonte do app do iPhone com a marca nova (a página inicial segue sendo o guia)
  bizu/saida/redirecionamento -> .htaccess e mapa 301 de guiadeguarnicoes.com (ver redirecionar.py)

Os endereços das páginas não mudam (/alegrete-rs continua /alegrete-rs). Só a antiga página
inicial passa a existir em /guia-de-guarnicoes.

Uso: python bizu/gerar_bizu.py            (os dois alvos)
     python bizu/gerar_bizu.py site | app
     python bizu/gerar_bizu.py --descontos   (inclui as páginas de descontos; desligado por padrão)
     python bizu/gerar_bizu.py --futuro-soldado   (inclui a página "Bizu do futuro Soldado"; desligado por padrão)
     python bizu/gerar_bizu.py site --tropa   (inclui a página da Tropa do Bizu, /tropa/, e o ícone dela; só no site; a lista de @ sai à parte, de tropa_atualiza.py)
     python bizu/gerar_bizu.py site --planilha   (inclui a página de vendas da planilha, /planilha/; só no site; desligado por padrão)
     python bizu/gerar_bizu.py --comparador-soldo   (inclui o Comparador de Soldo e o ícone dele na grade; site e app; desligado por padrão)
     python bizu/gerar_bizu.py --soldo-liquido   (inclui o Soldo Líquido e o ícone dele na grade; site e app; desligado por padrão)
     python bizu/gerar_bizu.py --teste-fisico   (inclui o Teste Físico do Exército e o ícone dele na grade; site e app; desligado por padrão)
     python bizu/gerar_bizu.py --calculadoras   (inclui as 5 calculadoras de carreira de calculadoras.py e os ícones; site e app; desligado por padrão)
     python bizu/gerar_bizu.py site --convite-app   (convite do app em tela cheia no iPhone; textos e páginas sem convite em bizu/convite-app.json)
Textos: bizu/textos.json. Logo e ícones: bizu/marca/ (ver LEIAME.md lá).
"""
import datetime
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
SAIDA = os.path.join(AQUI, "saida")
MARCA_DIR = os.path.join(AQUI, "marca")
T = json.load(io.open(os.path.join(AQUI, "textos.json"), encoding="utf-8"))

ANTIGO = "https://guiadeguarnicoes.com"
NOVO = "https://bizudatropa.com"
SECAO = "/guia-de-guarnicoes"
GUIA = "Guia de Guarnições"
MARCA = T["marca"]
HOJE = datetime.date.today().isoformat()

# Não vão para o site novo
FORA_PASTAS = ("app/", ".github/", "bizu/", "oba-food-park/", "videos/")
COM_DESCONTOS = "--descontos" in sys.argv
COM_FUTURO_SOLDADO = "--futuro-soldado" in sys.argv
COM_PLANILHA = "--planilha" in sys.argv
COM_COMPARADOR = "--comparador-soldo" in sys.argv
COM_LIQUIDO = "--soldo-liquido" in sys.argv
COM_FISICO = "--teste-fisico" in sys.argv
COM_CALCULADORAS = "--calculadoras" in sys.argv
COM_CONVITE = "--convite-app" in sys.argv
COM_GRUPO_OFERTAS = "--grupo-ofertas" in sys.argv
COM_TROPA = "--tropa" in sys.argv
COM_VIAGENS = "--viagens" in sys.argv  # Bizu de Viagens, só no site (ver bizu/viagens.py)
FORA_ARQ = re.compile(r"\.(py|md|tsv|yaml|yml)$|^(CNAME|\.gitignore)$|^dados/")
TEXTO = re.compile(r"\.(html|js|css|xml|txt|webmanifest|svg|json)$|^\.htaccess$")


def ler(p):
    with io.open(p, encoding="utf-8", newline="") as f:
        return f.read()


def gravar(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with io.open(p, "w", encoding="utf-8", newline="") as f:
        f.write(s)


def trocar(s, de, para, onde, minimo=1):
    """Troca obrigatória: se o texto original mudou no site, o gerador para em vez de errar calado."""
    n = s.count(de)
    if n < minimo:
        raise SystemExit("gerar_bizu: não achei %r em %s (o site mudou? ajuste o gerador)" % (de[:90], onde))
    return s.replace(de, para)


def arquivos_do_site():
    lista = subprocess.check_output(["git", "-C", RAIZ, "ls-files", "-z"]).decode("utf-8").split("\0")
    return [f for f in lista if f and not f.startswith(FORA_PASTAS) and not FORA_ARQ.search(f)]


# ---------------------------------------------------------------- trocas comuns
def dominio(s):
    s = s.replace(ANTIGO, NOVO).replace("https://www.guiadeguarnicoes.com", NOVO)
    # domínio solto (texto, regex do .htaccess, utm_source); nunca e-mail nem apps.
    s = re.sub(r"(?<![\w.@/-])guiadeguarnicoes\.com", "bizudatropa.com", s)
    s = s.replace("utm_source=guiadeguarnicoes.com", "utm_source=bizudatropa.com")
    return s.replace("guiadeguarnicoes\\.com", "bizudatropa\\.com")


def logo_topo():
    for nome in ("logo-bizu.svg", "logo-bizu.png"):
        if os.path.exists(os.path.join(MARCA_DIR, nome)):
            return '<img src="/%s" width="30" height="28" alt="">' % nome
    return None  # provisório: mantém a bússola


def datas_do_sitemap():
    """Data de cada página no sitemap da raiz (a mesma que o Google lê em <lastmod>)."""
    s = ler(os.path.join(RAIZ, "sitemap.xml"))
    return {u.strip("/"): d for u, d in re.findall(r"<loc>%s/([^<]*)</loc><lastmod>(\d{4}-\d\d-\d\d)</lastmod>" % re.escape(ANTIGO), s)}


LASTMOD = None


def jsonld(m, modo, rel=""):
    global LASTMOD
    if LASTMOD is None:
        LASTMOD = datas_do_sitemap()
    dados = json.loads(m.group(2))
    org = lambda o: o.update(name=MARCA) if isinstance(o, dict) and o.get("name") == GUIA else None
    for o in dados if isinstance(dados, list) else [dados]:
        tipo = o.get("@type")
        for chave in ("author", "publisher", "isPartOf"):
            org(o.get(chave))
        # a data de atualização é uma só: a do sitemap, que acompanha o "Ficha atualizada em" da página
        no_sitemap = LASTMOD.get(re.sub(r"\.html$", "", rel))
        if "dateModified" in o and no_sitemap and no_sitemap > o["dateModified"]:
            o["dateModified"] = no_sitemap
        if tipo == "Organization":
            org(o)
            o["alternateName"] = GUIA
            o["sameAs"] = T["redes"]
        if tipo == "BreadcrumbList" and modo == "site":
            itens = o["itemListElement"]
            for it in itens:
                url = it.get("item", "")
                if url.startswith(NOVO + "/#"):
                    it["item"] = NOVO + SECAO + url[len(NOVO) + 1:]
            if itens and itens[0].get("name") == GUIA:
                itens[0]["name"] = MARCA
                if not (len(itens) > 1 and itens[1].get("item") == NOVO + SECAO):
                    itens.insert(1, {"@type": "ListItem", "position": 2, "name": GUIA, "item": NOVO + SECAO})
            for i, it in enumerate(itens):
                it["position"] = i + 1
    return m.group(1) + json.dumps(dados, ensure_ascii=False, separators=(",", ":")) + m.group(3)


# imagem de compartilhamento da marca (bizu/marca/og-bizu.png); subir o ?v= ao mudar o desenho
OG_MARCA = "og-bizu.png?v=2"
VERSAO_OG = 5  # subir ao mudar o desenho das imagens de compartilhamento das cidades
# O nome antigo usado como marca vira "Bizu da Tropa". "Guia de Guarnições" continua como nome da seção das fichas.
NOME_ANTIGO = (
    (">Leve o Guia no bolso<", ">Leve o %s no bolso<" % MARCA),
    (">Sobre o Guia<", ">Sobre o %s<" % MARCA),
    ("<title>Sobre o Guia · ", "<title>Sobre · "),
    ('<meta property="og:title" content="Sobre o Guia · ', '<meta property="og:title" content="Sobre · '),
    ("<h1>Sobre o %s</h1>" % GUIA, "<h1>Sobre o %s</h1>" % MARCA),
    ("Quem faz o %s, para quem ele é" % GUIA, "Quem faz o %s, para quem ele é" % MARCA),
    (">Contribua com o Guia<", ">Contribua<"),
    ('"name":"Contribua com o Guia"', '"name":"Contribua"'),
    ("Contribua com o Guia: conte sua vivência", "Contribua: conte sua vivência"),
    ("<h1>Contribua com o %s</h1>" % GUIA, "<h1>Contribua com o %s</h1>" % MARCA),
    ('content="Contribua com o %s"' % GUIA, 'content="Contribua com o %s"' % MARCA),
    (">Conte para o guia<", ">Conte para o %s<" % MARCA),
    (">Avise o guia<", ">Avise o %s<" % MARCA),
    ("com ficha no Guia.", "com ficha no %s." % GUIA),
    ("com ficha no guia.", "com ficha no %s." % GUIA),
)
# Regra do usuário (16/12/2026): nada de "independente", "não oficial" ou "exemplo" no texto do site.
# Troca só a frase em que a palavra aparece. Avisos e Política de privacidade ficam como estão (SEM_SELO_FORA).
# Ficam nomes próprios ("Estado Independente do Acre", "Posto Independente") e "independentemente" (outra palavra).
SEM_SELO_FORA = ("avisos/index.html", "privacidade.html")
SEM_SELO = (
    ("Guia independente · atualizado em", "Guia atualizado em"),
    ("Este guia é independente e ", "Este guia "),
    ("Este guia é independente.", "Este guia não fala em nome do Exército."),
    ("Um guia independente e gratuito para quem", "Um guia gratuito para quem"),
    ("<h2>Independente e não oficial</h2>", "<h2>Sem ligação com o Exército</h2>"),
    ("regra, prática e exemplos de cidades", "regra, prática e casos de cidades"),
    ("Exemplos típicos são", "Casos típicos são"),
    ("Exemplos práticos:", "Na prática:"),
    ("O motivo muda os direitos financeiros: a movimentação por interesse próprio, por exemplo, não dá direito",
     "O motivo muda os direitos financeiros: um caso é a movimentação por interesse próprio, que não dá direito"),
    ("em Santa Maria, por exemplo, há normas", "em Santa Maria há normas"),
    (">Exemplos de guarnições<", ">Algumas guarnições<"),
    ("Exemplo de redação:", "Modelo de redação:"),
    ("concentra os exemplos mais conhecidos.", "concentra os mais conhecidos."),
    ("(Resende → Brasília → Porto Velho → Santarém, por exemplo)", "(como Resende → Brasília → Porto Velho → Santarém)"),
    ('placeholder="voce@exemplo.com"', 'placeholder="voce@email.com"'),
    (">Exemplos: ", ">Entre eles: "),
    ("<b>Estimativa não oficial.</b>", "<b>É uma estimativa.</b>"),
    ("<b>Estimativa, não é publicação oficial.</b>", "<b>É uma estimativa.</b>"),  # ok da Júlia em 16/12/2026
)


def pagina_html(s, rel, modo):
    s = dominio(s)
    s = re.sub(r'(<script type="application/ld\+json">)(.*?)(</script>)', lambda m: jsonld(m, modo, rel), s, flags=re.S)

    # imagem de compartilhamento da marca nas páginas gerais (as das cidades ficam)
    geral = "%s/og/guia-de-guarnicoes.jpg" % NOVO
    if modo == "site" and geral in s and os.path.exists(os.path.join(MARCA_DIR, "og-bizu.png")):
        s = s.replace(geral, "%s/%s" % (NOVO, OG_MARCA))
        s = re.sub(r'<meta property="og:image:alt" content="[^"]*">', '<meta property="og:image:alt" content="%s: %s">' % (MARCA, T["inicio_frase"]), s)

    # imagens das cidades (og/<cidade>.jpg, feitas por bizu/og_cidades.cjs): o endereço leva a versão do desenho,
    # porque o WhatsApp e o Facebook guardam a imagem antiga pelo endereço
    s = re.sub(r'(<meta (?:property|name)="(?:og|twitter):image" content="%s/og/[a-z0-9-]+\.jpg)(?:\?v=\d+)?"' % re.escape(NOVO),
               r'\g<1>?v=%d"' % VERSAO_OG, s)

    # marca no topo
    logo = logo_topo()

    def marca(m):
        simbolo = logo or m.group(1)
        return '<a class="brand" href="/">%s<b>%s</b></a>' % (simbolo, MARCA)

    s = re.sub(r'<a class="brand" href="/">(<svg.*?</svg>)<b>%s</b></a>' % GUIA, marca, s, flags=re.S)
    s = s.replace('<span class="eyebrow">Guia independente · não oficial</span>', '<span class="eyebrow">%s</span>' % T["selo_topo"])
    s = s.replace('<p class="aviso">Guia independente · não oficial</p>', '<p class="aviso">%s</p>' % T["selo_topo"])
    s = s.replace('<meta property="og:site_name" content="%s">' % GUIA, '<meta property="og:site_name" content="%s">' % MARCA)

    # sufixo do título: "Página · Guia de Guarnições" -> "Página · Bizu da Tropa"
    s = re.sub(r"( [·|] )%s(</title>)" % GUIA, r"\g<1>%s\g<2>" % MARCA, s)
    s = re.sub(r'(<meta (?:property|name)="(?:og|twitter):title" content="[^"]*? [·|] )%s(")' % GUIA, r"\g<1>%s\g<2>" % MARCA, s)

    # frases sobre a marca e o app
    s = s.replace("Baixar o %s na App Store" % GUIA, "Baixar o %s na App Store" % MARCA)
    s = s.replace("O app do %s para iPhone" % GUIA, "O app %s para iPhone" % MARCA)
    s = s.replace("canal no YouTube, o %s" % GUIA, "canal no YouTube, o %s" % MARCA)
    s = s.replace("Guia independente, feito por e para militares e suas famílias. Não é publicação oficial do Exército Brasileiro. Confirme prazos e procedimentos com a sua OM.", T["rodape"])
    s = s.replace("encodeURIComponent('%s: '" % GUIA, "encodeURIComponent('%s: '" % MARCA)
    for de, para in NOME_ANTIGO:
        s = s.replace(de, para)
    if rel not in SEM_SELO_FORA and not rel.startswith("planilha/"):
        for de, para in SEM_SELO:
            s = s.replace(de, para)

    if rel == "privacidade.html":
        s = privacidade(s, rel)

    if modo == "site":
        s = adsense_no_head(s, rel)
        s = s.replace('src="/abas.js?v=1"', 'src="/abas.js?v=%d"' % VERSAO_ABAS)
        # a lista de guarnições mudou de "/" para a seção
        s = re.sub(r'href="/#(cm[a-z]*|todas|comandos)"', r'href="%s#\1"' % SECAO, s)
        s = s.replace('<div class="cmds-list"><a href="%s#cma">' % SECAO,
                      '<div class="cmds-list"><a href="%s">Todas · %s</a><a href="%s#cma">' % (SECAO, GUIA, SECAO))
        s = s.replace('main a[href="/"]', 'main a[href="%s"]' % SECAO)
        s = s.replace('<a href="/">← Ver todas as guarnições</a>', '<a href="%s">← Ver todas as guarnições</a>' % SECAO)
        s = s.replace('<a href="/">Ver todas as guarnições</a>', '<a href="%s">Ver todas as guarnições</a>' % SECAO)
        s = s.replace('<nav class="crumbs" aria-label="Caminho"><a href="/">Início</a>',
                      '<nav class="crumbs" aria-label="Caminho"><a href="%s">Guarnições</a>' % SECAO)
        s = s.replace('<nav class="crumbs-g"><a href="/">Início</a> › ',
                      '<nav class="crumbs-g"><a href="/">Início</a> › <a href="%s">%s</a> › ' % (SECAO, GUIA))
        if rel == "checklist-da-chegada.html":
            s = trocar(s, '<a href="/">página inicial</a>', '<a href="%s">lista de guarnições</a>' % SECAO, rel)
        if rel == "guias/index.html":
            s = trocar(s, 'Veja as <a href="/">', 'Veja as <a href="%s">' % SECAO, rel)
    return s


# frase aprovada pelo usuário em 21/12/2026; não mudar sem novo ok
PRIVACIDADE_TROPA = ("Tropa do Bizu: a página /tropa/ mostra o nome de usuário do Instagram de quem segue o @bizudatropa ou comentou "
                     "nos episódios, e a cidade escolhida por quem comentou. Quem quiser sair da lista pode mandar SAIR no direct do @bizudatropa.")


# Conta da Tropa do Bizu (etapa B do jogo): texto v4 (apelido temporário) aprovado pelo usuário em 22/12/2026; não mudar sem novo ok
PRIVACIDADE_CONTA = (
    ("h2", "Conta da Tropa do Bizu"),
    ("p", "Para ver a Tropa do Bizu você não precisa de conta: a busca do @, as cidades e o placar ficam abertos. Para jogar (chamada do dia, "
          "missões, seu soldado e minijogo) você precisa criar uma conta. Qualquer pessoa pode criar; não é preciso ter Instagram."),
    ("p", "Se você criar uma conta, guardamos:"),
    ("ul", ("o seu apelido de jogador e a cidade onde você quer servir; se você quiser jogar com o seu @ do Instagram, guardamos também esse @;",
            "o seu e-mail;",
            "a sua senha, protegida (embaralhada), de um jeito que nem a nossa equipe consegue ler;",
            "seus pontos, medalhas, dias seguidos, as missões feitas e o visual do seu soldado.")),
    ("p", "Para que serve: guardar o seu progresso e mostrar o seu apelido (ou o seu @, depois de confirmado), a sua patente e a sua cidade no jogo."),
    ("p", "Seu e-mail: usamos só para confirmar a conta (mandamos um código), para você recuperar a senha e para avisos da própria conta "
          "(por exemplo, quando a senha é trocada). Ele não aparece na página, não recebe propaganda e não é passado para ninguém."),
    ("p", "Se você quiser jogar com o seu @ do Instagram, pedimos que você confirme que o perfil é seu, mandando um código por direct ao "
          "@bizudatropa. Até a confirmação, você joga com o seu apelido."),
    ("p", "Chat da Tropa: o que você escreve aparece para os outros jogadores com o seu apelido ou @. Guardamos só as últimas 200 mensagens de cada sala; as mais antigas são apagadas sozinhas. Mensagens denunciadas ficam guardadas por até 30 dias para a moderação. Conversas individuais ficam visíveis para as duas pessoas e, em caso de denúncia, para a moderação. Não escreva dados pessoais no chat."),
    ("p", "Não vendemos nem passamos esses dados para ninguém. Não pedimos telefone, foto nem documento."),
    ("p", "Onde fica: no servidor do Bizu da Tropa, com conexão protegida (https)."),
    ("p", "Apagar minha conta: no site e no app, em \"Minha conta\", o botão \"Apagar minha conta\" apaga na hora a conta, o e-mail, a senha e o "
          "progresso guardado nela (pontos, medalhas e visual do soldado). Se o seu @ entrou na lista pelos comentários ou por seguir o @bizudatropa, ele "
          "continua lá enquanto estiver nos comentários dos episódios; para sair da lista também, mande SAIR no direct do @bizudatropa. "
          "Se você entrou só pelo jogo, o seu @ sai da lista junto com a conta."),
    ("p", "Dúvidas: pelo contato da página Sobre."),
)


def _privacidade_conta(nl):
    b = []
    for tipo, t in PRIVACIDADE_CONTA:
        if tipo == "h2":
            b.append('  <h2 id="conta" style="font-size:1.4rem;text-transform:uppercase;margin:24px 0 8px">%s</h2>' % t)
        elif tipo == "ul":
            b.append("  <ul>" + "".join("<li>%s</li>" % html.escape(x, quote=False) for x in t) + "</ul>")
        else:
            b.append("  <p>%s</p>" % html.escape(t, quote=False))
    return nl.join(b) + nl


def privacidade(s, rel):
    """Mudança de texto legal aprovada pelo usuário em 04/12/2026: o nome passa a ser "Bizu da Tropa (antes Guia de Guarnições)"."""
    novo = "%s (antes %s)" % (MARCA, GUIA)
    s = trocar(s, "O %s é um site informativo" % GUIA, "O %s é um site informativo" % novo, rel)
    s = trocar(s, "Como o %s usa" % GUIA, "Como o %s usa" % novo, rel)
    s = trocar(s, "O app %s traz" % GUIA, "O app %s traz" % MARCA, rel)
    if COM_TROPA:
        # abertura aprovada pelo usuário em 21/12/2026: o jogo da Tropa pede conta; ler o site, não
        s = trocar(s, "independente. Não pedimos cadastro. Só recebemos",
                   "independente. Para ler o site não pedimos cadastro. Só o jogo da Tropa pede conta, explicada abaixo. Só recebemos", rel)
        fim = "pelo formulário de contribuições, descrito abaixo.</p>"
        nl = "\r\n" if "\r\n" in s else "\n"
        s = trocar(s, fim, fim + nl + "  <p>" + PRIVACIDADE_TROPA + "</p>", rel)
        # a seção da conta entra logo antes de "Seus direitos"
        direitos = '  <h2 style="font-size:1.4rem;text-transform:uppercase;margin:24px 0 8px">Seus direitos</h2>'
        s = trocar(s, direitos, _privacidade_conta(nl) + direitos, rel)
    return trocar(s, "Atualizada em novembro de 2026", "Atualizada em dezembro de 2026", rel)


ADS_ID = "ca-pub-9825265249384205"
ADS_HEAD = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=%s" crossorigin="anonymous"></script>' % ADS_ID


def adsense_no_head(s, rel):
    """Site novo: código do AdSense direto no <head> (para a revisão do Google), sem carregar duas vezes."""
    if "adsbygoogle" not in s:
        return s
    s, n = re.subn(r"var a=document\.createElement\('script'\);[^}]*?adsbygoogle[^}]*?document\.head\.appendChild\(a\);", "", s)
    if n != 1:
        raise SystemExit("gerar_bizu: carregador do AdSense diferente do esperado em %s" % rel)
    return trocar(s, "</head>", ADS_HEAD + "\n</head>", rel)


def script_js(s, rel, modo):
    s = dominio(s)
    s = s.replace("('%s: ' + titulo())" % GUIA, "('%s: ' + titulo())" % MARCA)
    s = s.replace("encodeURIComponent('%s: '" % GUIA, "encodeURIComponent('%s: '" % MARCA)
    s = s.replace("'Minha simulação no %s'" % GUIA, "'Minha simulação no %s'" % MARCA)
    s = s.replace('Formulário "Contribua com o Guia"', 'Formulário "Contribua"')
    if rel == "locais.js":
        s = trocar(s, "'com ficha no Guia'", "'com ficha no %s'" % GUIA, rel)
        s = trocar(s, "ainda não tem ficha no Guia.", "ainda não tem ficha no %s." % GUIA, rel)
    if modo == "site" and rel == "menu.js":
        s = trocar(s, """e.target.closest('a[href^="/#cm"]')""", """e.target.closest('a[href^="%s#cm"]')""" % SECAO, rel)
        s = trocar(s, "a.getAttribute('href').slice(1)", "'#'+a.getAttribute('href').split('#')[1]", rel)
    if modo == "site" and rel == "abas.js":
        s = abas_do_site(s, rel)
    return s


# ao mudar a barra de abas do site, subir este número: as páginas pedem /abas.js?v=N e o navegador guarda o arquivo por 7 dias
VERSAO_ABAS = 3
ICONE_GUIA = '<path d="M12 6.5C10.5 5 8 4.5 4 4.5v14c4 0 6.5.5 8 2 1.5-1.5 4-2 8-2v-14c-4 0-6.5.5-8 2z"/><path d="M12 6.5v14"/>'


def abas_do_site(s, rel):
    """Barra de abas do celular, só no site: Início, Guia, Mapa, Calcular, Salvos (a Rota fica no menu "Ferramentas").
    "Guia" fica marcada na lista de guarnições e nas fichas das cidades. O app do iPhone tem a barra dele e não muda."""
    inicio = r"""{ href: end('/'), t: 'Início', i: 'inicio', m: /^\/(index\.html)?$/ },"""
    s = trocar(s, inicio, inicio + r""" { href: end('%s'), t: 'Guia', i: 'guia', ficha: true, m: /^\/guia-de-guarnicoes/ },""" % SECAO, rel)
    s = trocar(s, r"""    { href: end('/planejamento-de-rota'), t: 'Rota', i: 'rota', m: /^\/(planejamento-de-rota|postos-na-rota)/ },""", "", rel)
    s = trocar(s, "    inicio: '", "    guia: '%s', inicio: '" % ICONE_GUIA, rel)
    return trocar(s, "(a.m.test(caminho) ? ' aria-current=\"page\"' : '')", "((a.m.test(caminho) || (a.ficha && ehFicha())) ? ' aria-current=\"page\"' : '')", rel)


# ---------------------------------------------------------------- seções que abrem e fecham (telas iniciais)
MARCA_DESCONTOS = "<!--bz-desc-->"
VERSAO_BUSCA = 6  # ao mudar busca-guarnicao.js ou comparar-dados.js, subir este número aqui e nas páginas da raiz
BUSCA_NA_LISTA = '<script src="/busca-guarnicao.js?v=%d"></script>' % VERSAO_BUSCA
# "Para onde você vai?": o campo fica na faixa do alto, com sugestões ao digitar; escolher abre a ficha.
ONDE = """<form class="bz-onde" id="bz-onde" action="%s" method="get" role="search">
      <label for="bz-q">Para onde você vai?</label>
      <div class="bg"><input id="bz-q" name="q" type="search" data-busca-ir placeholder="Cidade, OM ou estado" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search"><button class="bz-btn" type="submit">Buscar</button></div>
    </form>"""
# No site, a lista das 171 cidades só é baixada quando a pessoa toca no campo (a primeira tela não fica mais pesada).
ONDE_SITE = """<script>/* Para onde você vai? As sugestões carregam no primeiro toque no campo. */
(function(){var i=document.getElementById('bz-q'),ok=0;if(!i)return;
  function por(src,depois){var s=document.createElement('script');s.src=src;s.onload=depois;document.head.appendChild(s);}
  function carregar(){if(ok)return;ok=1;por('/comparar-dados.js?v=%d',function(){por('/busca-guarnicao.js?v=%d');});}
  ['focus','input','pointerdown'].forEach(function(e){i.addEventListener(e,carregar);});
  if(document.activeElement===i||i.value)carregar();
})();</script>
""" % (VERSAO_BUSCA, VERSAO_BUSCA)
# No app a lista está na própria tela: sem escolher uma sugestão, "Buscar" filtra a lista e abre a seção.
ONDE_APP = """<script>(function(){var f=document.getElementById('bz-onde'),i=document.getElementById('bz-q');if(!f)return;
  f.addEventListener('submit',function(e){e.preventDefault();var q=document.getElementById('q'),s=document.getElementById('bz-guia-sec');if(!q||!s)return;
    q.value=i.value;q.dispatchEvent(new Event('input'));if(!s.classList.contains('aberta'))s.querySelector('.bz-ac-t').click();i.blur();s.scrollIntoView();});
})();</script>
"""
# Sem JavaScript tudo fica aberto; com JavaScript as seções começam fechadas.
SANFONA_CABECA = """<script>document.documentElement.classList.add('js')</script>
<style id="css-sanfona">.bz-ac{padding-block:0 12px}.bz-ac-card{background:var(--surface);border:1px solid var(--line);border-radius:12px}.bz-ac h2{margin:0;scroll-margin-top:90px}
.bz-ac-t{display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;min-height:76px;padding:12px 16px;background:none;border:0;border-radius:12px;color:var(--ink);font:700 1.5rem/1.12 var(--display);text-transform:uppercase;text-align:left;cursor:pointer}
.bz-ac-t .eyebrow{display:block;margin:0 0 2px}.bz-ac-t svg{flex:none;width:28px;height:28px;transition:transform .2s}.bz-ac-t[aria-expanded="true"] svg{transform:rotate(180deg)}
.bz-ac-c{padding:2px 16px 18px}.bz-ac-c>p{max-width:62ch;margin:0 0 8px}.bz-ac-c .bz-grid a,.bz-ac-c .bz-cms a{background:var(--bg,transparent)}.bz-ac-solta .bz-ac-c{padding:2px 0 12px}.bz-ac-solta .bz-ac-c>p{padding-inline:16px}
.bz-acoes{margin-top:14px}.bz-btn{display:inline-flex;align-items:center;justify-content:center;min-height:48px;padding:10px 18px;border-radius:6px;border:1px solid var(--accent);background:var(--accent);color:var(--accent-ink);font:600 1rem var(--body);text-decoration:none;cursor:pointer}
html.js .bz-ac:not(.aberta) .bz-ac-c{display:none}</style>
"""
SANFONA_SCRIPT = """<script>/* Seções fechadas: abrem no título; endereço com #âncora abre a seção certa; ao voltar, ficam como estavam. */
(function(){
  var secs=[].slice.call(document.querySelectorAll('.bz-ac')), K='bz-abertas:'+location.pathname, guardado='';
  function por(s,v){ s.classList.toggle('aberta',v); s.querySelector('.bz-ac-t').setAttribute('aria-expanded',v?'true':'false'); }
  function salvar(){ try{ sessionStorage.setItem(K,secs.filter(function(s){return s.classList.contains('aberta');}).map(function(s){return s.id;}).join(' ')); }catch(e){} }
  try{ if(performance.getEntriesByType('navigation')[0].type==='back_forward') guardado=sessionStorage.getItem(K)||''; }catch(e){}
  secs.forEach(function(s){
    por(s,(' '+guardado+' ').indexOf(' '+s.id+' ')>-1);
    s.querySelector('.bz-ac-t').addEventListener('click',function(){ por(s,!s.classList.contains('aberta')); salvar(); });
  });
  function abrirAncora(hash){
    var el=hash&&document.getElementById(hash), s=el&&el.closest('.bz-ac');
    if(!s) return;
    por(s,true); salvar(); el.scrollIntoView();
  }
  addEventListener('hashchange',function(){ abrirAncora(location.hash.slice(1)); });
  document.addEventListener('click',function(ev){
    var a=ev.target.closest&&ev.target.closest('a[href*="#"]'); if(!a) return;
    var h=a.getAttribute('href').split('#')[1]; setTimeout(function(){ abrirAncora(h); },0);
  });
  if(/[?&]q=/.test(location.search)){ var g=document.getElementById('bz-guia-sec'); if(g) por(g,true); }
  abrirAncora(location.hash.slice(1));
})();</script>
"""


def sanfona(ident, olho, titulo, conteudo, classe="", cartao=True):
    olho = '<span class="eyebrow">%s</span>' % olho if olho else ""
    return ('<section class="wrap bz-ac%s" id="%s-sec"><div%s><h2 id="%s"><button type="button" class="bz-ac-t" aria-expanded="true" aria-controls="%s-c">'
            '<span>%s%s</span><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 9l7 7 7-7"/></svg></button></h2>'
            '<div class="bz-ac-c" id="%s-c">%s</div></div></section>\n'
            % (classe, ident, ' class="bz-ac-card"' if cartao else "", ident, ident, olho, titulo, ident, conteudo))


def app_inicio(s):
    """Tela inicial do app: o guia (busca, Comandos e fichas) vira uma seção fechada, como no site."""
    a = s.index('<main id="home">') + len('<main id="home">')
    b = s.index('<section class="wrap soon"')
    guia = s[a:b]
    guia, n = re.subn(r'<p class="eyebrow">[^<]*Recebeu a movimentação\?</p>\s*<h1>Conheça a guarnição antes de chegar</h1>',
                      '<p>Recebeu a movimentação? Conheça a guarnição antes de chegar.</p>', guia, count=1)
    if n != 1:
        raise SystemExit("gerar_bizu: abertura da lista do app não encontrada")
    corpo = ('\n  <section class="wrap hero bz-hero-app"><h1 style="font:700 1.9rem/1.1 var(--display);margin:0">%s</h1>\n    %s\n  </section>\n'
             % (T["inicio_frase"], ONDE % "/index.html")
             + sanfona("bz-guia", "Transferência", T["secao_nome"], guia, classe=" bz-ac-solta", cartao=False)
             + MARCA_DESCONTOS + "\n  ")
    s = s[:a] + corpo + s[b:]
    s = trocar(s, BUSCA_NA_LISTA, '<script src="/comparar-dados.js?v=%d"></script>\n%s' % (VERSAO_BUSCA, BUSCA_NA_LISTA), "index.html")
    s = trocar(s, "</head>", SANFONA_CABECA + "</head>", "index.html")
    return trocar(s, "</body>", SANFONA_SCRIPT + ONDE_APP + "</body>", "index.html")


# ---------------------------------------------------------------- páginas novas
def secao_do_guia(base):
    """A antiga página inicial, agora /guia-de-guarnicoes (título e conteúdo iguais, para o Google)."""
    s = base
    s = trocar(s, '<link rel="canonical" href="%s/">' % NOVO, '<link rel="canonical" href="%s%s">' % (NOVO, SECAO), "index.html")
    s = trocar(s, '<meta property="og:url" content="%s/">' % NOVO, '<meta property="og:url" content="%s%s">' % (NOVO, SECAO), "index.html")
    s, n = re.subn(r'<script type="application/ld\+json">\{"@context":"https://schema.org","@type":"(?:WebSite|Organization)".*?</script>\s*', "", s, flags=re.S)
    if n != 2:
        raise SystemExit("gerar_bizu: esperava 2 blocos WebSite/Organization na página inicial, achei %d" % n)
    s = trocar(s, '<p class="eyebrow">Recebeu a movimentação?</p>', '<p class="eyebrow">%s · Recebeu a movimentação?</p>' % GUIA, "index.html")
    # busca vinda da página inicial nova (?q=)
    s = trocar(s, "lerHash(false); run();",
               "var pq=new URLSearchParams(location.search).get('q'); if(pq){q.value=pq;}\n  lerHash(false); run();", "index.html")
    return s


def pagina_inicial(base):
    """Nova página inicial do Bizu da Tropa, com a moldura (topo, estilo, rodapé) da página atual."""
    s = base
    e = lambda t: t.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
    titulo, desc = e(T["inicio_titulo"]), e(T["inicio_descricao"])
    s = re.sub(r"<title>.*?</title>", "<title>%s</title>" % titulo, s, count=1)
    for attr in ('name="description"', 'property="og:description"'):
        s = re.sub(r'<meta %s content="[^"]*">' % attr, '<meta %s content="%s">' % (attr, desc), s, count=1)
    s = re.sub(r'<meta property="og:title" content="[^"]*">', '<meta property="og:title" content="%s">' % titulo, s, count=1)

    ids = re.search(r"Links antigos \(#id\)", s)
    if not ids:
        raise SystemExit("gerar_bizu: script de links antigos não encontrado")
    # blocos estruturados e scripts próprios da lista saem; o da marca entra
    s = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", s, flags=re.S)
    ld = [
        {"@context": "https://schema.org", "@type": "WebSite", "name": MARCA, "alternateName": GUIA,
         "url": NOVO + "/", "inLanguage": "pt-BR", "description": T["inicio_descricao"]},
        {"@context": "https://schema.org", "@type": "Organization", "name": MARCA, "alternateName": GUIA,
         "url": NOVO + "/", "sameAs": T["redes"]},
    ]
    blocos = "".join('<script type="application/ld+json">%s</script>\r\n' % json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in ld)
    # links antigos (#cms, #manaus...) que chegarem em "/" seguem para a seção
    blocos += "<script>(function(){var h=location.hash;if(h&&h!=='#topo'&&!/^#bz-/.test(h))location.replace('%s'+location.search+h);})();</script>\r\n" % SECAO
    blocos += """<style id="css-bizu">#inicio .hero h1{font:700 2.1rem/1.08 var(--display);letter-spacing:.01em;margin:0;max-width:22ch}
#inicio{padding-bottom:20px}
.bz-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px;margin-top:20px}.bz-grid a{display:block;background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:14px 16px;text-decoration:none;color:var(--ink)}
.bz-grid b{display:block;font:700 1.25rem/1.15 var(--display);text-transform:uppercase}.bz-grid span{display:block;color:var(--muted);font-size:1rem;margin-top:4px}.bz-cms{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px;padding:0;list-style:none}.bz-cms a{display:inline-flex;align-items:center;min-height:44px;padding:0 14px;border:1px solid var(--line);border-radius:6px;text-decoration:none;font-family:var(--mono)}</style>\r\n"""
    s = trocar(s, "</head>", blocos + SANFONA_CABECA + "</head>", "index.html")

    cartoes = [
        ("/calculadora-de-transferencia", "Calculadora de Transferência", "Ajuda de custo, bagagem, veículos e passagens."),
        ("/calculadora-de-ajuda-de-custo", "Calculadora de Ajuda de Custo", "Quanto a ajuda de custo rende na sua situação."),
        ("/comparar", "Comparar guarnições", "Duas cidades lado a lado."),
        ("/locais-de-servir", "Locais de servir", "Mapa das guarnições por arma."),
        ("/planejamento-de-rota", "Planejamento de Rota", "O caminho de carro até a nova cidade."),
        ("/checklist-da-chegada", "Checklist da chegada", "O que resolver ao chegar."),
        ("/hoteis-de-transito", "Hotéis de Trânsito", "Onde ficar nos primeiros dias."),
        ("/guias/", "Guias da mudança", "PNR, escola, FuSEx, pet, carro e mais."),
    ]
    cms = ["CMA", "CMAO", "CMNE", "CMP", "CML", "CMSE", "CMO", "CMS"]
    guia = """<p>%s</p>
    <ul class="bz-cms" aria-label="Guarnições por Comando Militar de Área">%s</ul>
    <p class="bz-acoes"><a class="bz-btn" href="%s">Ver todas as guarnições</a></p>
    <div class="bz-grid">%s</div>""" % (e(T["secao_texto"]),
       "".join('<li><a href="%s#%s">%s</a></li>' % (SECAO, c.lower(), c) for c in cms), SECAO,
       "".join('<a href="%s"><b>%s</b><span>%s</span></a>' % c for c in cartoes))
    banner = re.search(r'<h2 id="app-bolso-t">.*?</h2>(.*?)</div>(<a class="app-selo".*?</a>)</section>', s, re.S)
    if not banner:
        raise SystemExit("gerar_bizu: banner do app não encontrado")
    corpo = ("""<main id="inicio">
  <section class="wrap hero">
    <h1>%s</h1>
    <p>%s</p>
    %s
  </section>
""" % (e(T["inicio_frase"]), e(T["inicio_intro"]), ONDE % SECAO)
             + sanfona("bz-guia", "Transferência", e(T["secao_nome"]), guia)
             + MARCA_DESCONTOS + "\n"
             + sanfona("bz-app", "No iPhone", "Leve o %s no bolso" % MARCA, banner.group(1) + banner.group(2))
             + SANFONA_SCRIPT + ONDE_SITE + "</main>")
    s, n = re.subn(r'<main id="home">.*?</main>', lambda m: corpo, s, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("gerar_bizu: <main id=home> não encontrado")
    # tira os scripts da lista (mapa de links antigos e filtro), mantém contador, menu e abas
    s, n = re.subn(r'<script>\s*/\* Links antigos \(#id\).*?(?=<script src="/menu\.js)', "", s, flags=re.S)
    if n != 1:
        raise SystemExit("gerar_bizu: scripts da lista não encontrados")
    return trocar(s, BUSCA_NA_LISTA, "", "index.html")


def sitemap(s):
    s = dominio(s)
    nl = "\r\n" if "\r\n" in s else "\n"
    s, n = re.subn(r"(<url><loc>%s/</loc><lastmod>)[^<]*(</lastmod>)" % NOVO, r"\g<1>%s\g<2>" % HOJE, s)
    if n != 1:
        raise SystemExit("gerar_bizu: página inicial não está no sitemap")
    linha = "  <url><loc>%s%s</loc><lastmod>%s</lastmod><changefreq>weekly</changefreq><priority>0.9</priority></url>" % (NOVO, SECAO, HOJE)
    return trocar(s, "</urlset>", linha + nl + "</urlset>", "sitemap.xml")


# ---------------------------------------------------------------- geração
def copiar_marca(destino, modo):
    for pasta, _, nomes in os.walk(MARCA_DIR):
        for nome in nomes:
            rel = os.path.relpath(os.path.join(pasta, nome), MARCA_DIR).replace("\\", "/")
            if rel == "LEIAME.md" or (modo == "app" and rel == "og-bizu.png"):
                continue
            os.makedirs(os.path.dirname(os.path.join(destino, rel)), exist_ok=True)
            shutil.copyfile(os.path.join(pasta, nome), os.path.join(destino, rel))


def gerar(modo):
    destino = os.path.join(SAIDA, modo)
    shutil.rmtree(destino, ignore_errors=True)
    os.makedirs(destino)
    lista = arquivos_do_site()
    for rel in lista:
        de, para = os.path.join(RAIZ, rel), os.path.join(destino, rel)
        if not TEXTO.search(rel):
            os.makedirs(os.path.dirname(para), exist_ok=True)
            shutil.copyfile(de, para)
            continue
        s = ler(de)
        if rel.endswith(".html"):
            s = pagina_html(s, rel, modo)
        elif rel.endswith(".js"):
            s = script_js(s, rel, modo)
        elif rel == "site.webmanifest":
            m = json.loads(s)
            m.update(name=MARCA, short_name="Bizu")
            s = json.dumps(m, ensure_ascii=False, separators=(",", ":"))
        elif rel == "sitemap.xml" and modo == "site":
            s = sitemap(s)
        else:
            s = dominio(s)
        gravar(para, s)

    index = ler(os.path.join(destino, "index.html"))
    if modo == "site":
        gravar(os.path.join(destino, SECAO.strip("/") + ".html"), secao_do_guia(index))
        gravar(os.path.join(destino, "index.html"), pagina_inicial(index))
    else:
        # no app a página inicial continua sendo o guia; só ganha o nome da seção
        index = trocar(index, '<p class="eyebrow">Recebeu a movimentação?</p>', '<p class="eyebrow">%s · Recebeu a movimentação?</p>' % GUIA, "index.html")
        gravar(os.path.join(destino, "index.html"), app_inicio(index))
    copiar_marca(destino, modo)
    if COM_DESCONTOS:
        import descontos
        descontos.gerar(sys.modules[__name__], destino, modo)
    if COM_FUTURO_SOLDADO:
        import futuro_soldado
        futuro_soldado.gerar(sys.modules[__name__], destino, modo)
    if COM_PLANILHA:
        import planilha
        planilha.gerar(sys.modules[__name__], destino, modo)
    if COM_COMPARADOR:
        import comparador_soldo
        comparador_soldo.gerar(sys.modules[__name__], destino)
    if COM_LIQUIDO:
        import soldo_liquido
        soldo_liquido.gerar(sys.modules[__name__], destino)
    if COM_FISICO:
        import teste_fisico
        teste_fisico.gerar(sys.modules[__name__], destino)
    if COM_CALCULADORAS:
        import calculadoras
        calculadoras.gerar(sys.modules[__name__], destino)
    if COM_VIAGENS and modo == "site":
        import viagens
        viagens.gerar(sys.modules[__name__], destino, modo)
    # relatos de quem já serviu: só os aprovados em bizu/relatos.json; sem nenhum, as fichas não mudam
    import relatos
    relatos.gerar(sys.modules[__name__], destino, modo)
    if modo == "site":
        loja_app(destino)
    tema(destino, modo)
    avisos(destino, modo)
    if COM_PLANILHA and modo == "site":
        planilha.isolar(sys.modules[__name__], destino)
        planilha.faixa_inicio(sys.modules[__name__], destino)
    # pedido 5 (10/12/2026): tela inicial em ícones, Menu enxuto, aviso no rodapé e barra de baixo nova (site)
    import icones
    icones.gerar(sys.modules[__name__], destino, modo)
    # pedido 7 (10/12/2026): Pixel da Meta e eventos do GA4 (só no site; ver bizu/medicao.py)
    import medicao
    medicao.gerar(sys.modules[__name__], destino, modo)
    # 12/12/2026: convite do app em tela cheia no iPhone (só no site; ver bizu/convite_app.py e bizu/convite-app.json)
    if COM_CONVITE:
        import convite_app
        convite_app.gerar(sys.modules[__name__], destino, modo)
    # 20/12/2026: revisão do AdSense (páginas curtas sem anúncio e fora do Google, texto da página inicial)
    import qualidade_adsense
    qualidade_adsense.gerar(sys.modules[__name__], destino, modo)
    # 21/12/2026: página da Tropa do Bizu, isolada (ver bizu/tropa.py); 22/12/2026: também no app 1.2, sem GA4
    if COM_TROPA:
        import tropa
        tropa.gerar(sys.modules[__name__], destino, modo)
    # a página do grupo é destino de anúncio, só no site; no app entram o item do Menu e o cartão da tela inicial (icones.py).
    # 23/12/2026: roda por último, porque tem visual próprio (No Precinho) e copia a medição já pronta de privacidade.html
    if COM_GRUPO_OFERTAS and modo == "site":
        import grupo_ofertas
        grupo_ofertas.gerar(sys.modules[__name__], destino)
    return destino


NOTA_APP = "Disponível para iPhone"
# 13/12/2026: a versão 1.1 está na App Store como "Bizu da Tropa"; as páginas do guia ainda trazem o endereço antigo da loja
LOJA_ANTIGA = "https://apps.apple.com/br/app/guia-de-guarni%C3%A7%C3%B5es/id6838861486"
LOJA = "https://apps.apple.com/br/app/bizu-da-tropa/id6838861486"


def loja_app(destino):
    """Troca o endereço antigo da loja pelo atual em todas as páginas (o ct= de cada lugar continua)."""
    total = 0
    for pasta, _, nomes in os.walk(destino):
        for nome in nomes:
            if nome.endswith((".html", ".js")):
                p = os.path.join(pasta, nome)
                s = ler(p)
                if LOJA_ANTIGA in s:
                    total += 1
                    gravar(p, s.replace(LOJA_ANTIGA, LOJA))
    if not total:
        raise SystemExit("gerar_bizu: não achei o link do app (o site mudou? ajuste o gerador)")


# ---------------------------------------------------------------- tema visual (só no site)
ICONES_INICIO = {
    "bz-guia": '<circle cx="12" cy="12" r="9"/><path d="M12 6l2.5 6h-5z" fill="currentColor"/><path d="M12 18l-2.5-6h5z"/>',
    "bz-desc": '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1.4"/>',
    "bz-app": '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
}
FONTE_MONO = "&family=IBM+Plex+Mono:wght@400;500"
# links que saem da barra e entram em "Ferramentas"
MENU_FERRAMENTAS = ["/comparar", "/planejamento-de-rota", "/checklist-da-chegada"]


def menu_ferramentas(s, rel):
    """Menu mais curto: Comparar, Planejamento de Rota e Checklist vão para dentro de "Ferramentas" (mesmos links)."""
    m = re.search(r'<nav class="menu" id="menu".*?</nav>', s, re.S)
    if not m:
        return s
    menu, movidos = m.group(0), []
    for href in MENU_FERRAMENTAS:
        achado = re.search(r'\r?\n[ \t]*(<a href="%s"[^>]*>[^<]*</a>)' % href, menu)
        if not achado:
            raise SystemExit("gerar_bizu: link %s não está no menu de %s" % (href, rel))
        movidos.append(achado.group(1))
        menu = menu[:achado.start()] + menu[achado.end():]
    bloco = re.search(r'\r?\n[ \t]*<details class="cmds menu-calcs">.*?</details>', menu, re.S)
    if not bloco:
        raise SystemExit("gerar_bizu: bloco de calculadoras não encontrado no menu de %s" % rel)
    novo, n = re.subn(r'(<summary class="menu-calc">)Calculadoras(</summary><div class="cmds-list">.*?)(</div></details>)',
                      lambda g: g.group(1) + "Ferramentas" + g.group(2) + "".join(movidos) + g.group(3), bloco.group(0), count=1, flags=re.S)
    if n != 1:
        raise SystemExit("gerar_bizu: lista de calculadoras diferente do esperado em %s" % rel)
    # "Ferramentas" fica depois dos links diretos, antes do Missão Idiomas
    menu = menu[:bloco.start()] + menu[bloco.end():]
    onde = re.search(r'\r?\n[ \t]*<a class="menu-idi"', menu)
    if not onde:
        raise SystemExit("gerar_bizu: Missão Idiomas não encontrado no menu de %s" % rel)
    menu = menu[:onde.start()] + novo + menu[onde.start():]
    return s[:m.start()] + menu + s[m.end():]


def inicio_cartoes(s, modo="site"):
    """Os três blocos da tela inicial ganham ícone e uma linha que diz o que há dentro."""
    guarnicoes = re.search(r"nas (\d+) cidades", s)
    subs = {
        "bz-guia": "%s cidades, calculadoras e guias da mudança" % guarnicoes.group(1) if guarnicoes else "Cidades, calculadoras e guias da mudança",
        "bz-desc": "Benefícios por cidade, com a fonte de cada um",
        "bz-app": "Fichas sem internet no seu iPhone",
    }
    if COM_DESCONTOS:
        import descontos
        subs["bz-desc"] = "%d benefícios por cidade, com a fonte de cada um" % sum(map(len, descontos.carregar()[1].values()))
        if modo == "site":
            # 10/12/2026 (Júlia/Matheus): o total dava a entender 80 em cada cidade; no app a troca entra na próxima versão
            subs["bz-desc"] = "Benefícios em várias cidades, com a fonte de cada um"
    return cartoes_com_icone(s, {i: (desenho, subs[i]) for i, desenho in ICONES_INICIO.items() if 'id="%s-sec"' % i in s})


def cartoes_com_icone(s, itens):
    """Põe ícone e linha de resumo no título de cada seção que abre e fecha. itens: {id: (desenho, resumo)}"""
    for ident, (desenho, sub) in itens.items():
        s, n = re.subn(r'(aria-controls="%s-c">)<span>(?:<span class="eyebrow">[^<]*</span>)?([^<]*)</span>' % ident,
                       lambda g: '%s<span class="bz-ic" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
                                 'stroke-linecap="round" stroke-linejoin="round">%s</svg></span><span class="bz-tx">%s<span class="bz-sub">%s</span></span>'
                                 % (g.group(1), desenho, g.group(2), sub), s, count=1)
        if n != 1:
            raise SystemExit("gerar_bizu: título da seção %s não encontrado" % ident)
    return s


# Só no app do iPhone: a faixa do relógio (acima do cabeçalho) fica da cor do cabeçalho; e a grade de atalhos dos
# cartões da tela inicial ganha a base que, no site, vem do estilo da página inicial (css-bizu).
TEMA_APP = ("\nbody::before{background:var(--brand)}"
            "\n.bz-grid{display:grid}.bz-grid a{display:block;border:1px solid var(--line);text-decoration:none;color:var(--ink)}"
            ".bz-grid b{display:block;font:700 1.15rem/1.15 var(--display)}.bz-grid span{display:block;color:var(--muted)}")


def tema(destino, modo="site"):
    """Aplica o visual da marca (bizu/tema.css) por cima das páginas já prontas. Não muda endereço, título, texto das
    páginas, anúncio nem script. Entram também as regras de TEMA_APP (app) ou TEMA_SITE (site)."""
    css = re.sub(r"/\*.*?\*/", "", ler(os.path.join(AQUI, "tema.css")), flags=re.S)
    css = re.sub(r"\n\s*\n+", "\n", css.replace("\r", "")).strip()
    css += TEMA_APP if modo == "app" else TEMA_SITE
    estilo = '<style id="css-tema">%s</style>\n</head>' % css
    for pasta, _, nomes in os.walk(destino):
        for nome in nomes:
            if not nome.endswith(".html"):
                continue
            p = os.path.join(pasta, nome)
            rel = os.path.relpath(p, destino).replace("\\", "/")
            s = ler(p)
            if "</head>" not in s:
                continue
            s = menu_ferramentas(s, rel)
            if rel == "index.html":
                s = inicio_cartoes(s, modo)
            s = s.replace('<meta name="theme-color" content="#2C5A37">', '<meta name="theme-color" content="#11261A">')
            s = s.replace(FONTE_MONO, "")  # o tema não usa a fonte monoespaçada: uma família a menos para baixar
            gravar(p, trocar(s, "</head>", estilo, rel))


# ---------------------------------------------------------------- avisos (só no site)
AVISO_INDEPENDENTE = ("Bizu da Tropa é independente, feito por e para militares e suas famílias. Não é publicação oficial do "
                      "Exército Brasileiro nem de nenhuma Força. Confirme prazos e procedimentos com a sua OM.")
AVISO_GOOGLE = "Este site usa o Google Analytics para contar visitas e exibe anúncios do Google AdSense."
AVISOS_TITULO = "Avisos · %s" % MARCA
AVISOS_DESCRICAO = ("Avisos do %s: site independente e não oficial, uso do Google Analytics e do Google AdSense, como "
                    "contribuir ou anunciar e o app para iPhone." % MARCA)
RODAPE_LINKS = '<p class="rodape-min"><a href="/avisos/">Avisos</a> · <a href="/privacidade">Política de privacidade</a></p>'
# no app não há contador de visitas; o contato fica à mão no rodapé
RODAPE_LINKS_APP = ('<p class="rodape-min"><a href="/avisos/">Avisos</a> · <a href="/privacidade">Política de privacidade</a>'
                    ' · <a href="/sobre#contato">Contato</a></p>')
# "Sobre" e "Contribua" saíram do rodapé e ficam no menu do topo, antes do Missão Idiomas (só no site; no app estão na
# aba Mais). No celular são dois links diretos; no computador, um item "Sobre" que abre os dois, para o menu continuar
# numa linha ao lado da marca (regras em TEMA_SITE).
MENU_SOBRE = (("/sobre", "Sobre", "Sobre o %s" % MARCA), ("/contribuir", "Contribua", "Contribua"))
TEMA_SITE = ("\n.menu details.menu-sobre{display:none}"
             "\n@media (min-width:860px){.menu a.menu-so{display:none}.menu details.menu-sobre{display:block}"
             ".menu .menu-sobre .cmds-list{width:200px}.menu>a,.menu>details>summary{padding-inline:7px}}"
             # ao lado da marca o menu nunca quebra de linha (uma letra mais larga noutro navegador não derruba o menu)
             "\n@media (min-width:1060px){.top .wrap{flex-wrap:nowrap}.brand{flex-shrink:0}.menu,.menu.open{flex-wrap:nowrap}}")


def menu_sobre(s, rel):
    onde = re.search(r'(\r?\n[ \t]*)<a class="menu-idi"', s)
    if not onde or s.count('<a class="menu-idi"') != 1:
        raise SystemExit("gerar_bizu: Missão Idiomas não encontrado no menu de %s" % rel)
    nl = onde.group(1)
    atual = lambda href: ' aria-current="page"' if rel == href.strip("/") + ".html" else ""
    diretos = "".join('%s<a class="menu-so" href="%s"%s>%s</a>' % (nl, href, atual(href), curto) for href, curto, _ in MENU_SOBRE)
    lista = "".join('<a href="%s"%s>%s</a>' % (href, atual(href), longo) for href, _, longo in MENU_SOBRE)
    novo = diretos + nl + '<details class="cmds menu-sobre"><summary>Sobre</summary><div class="cmds-list">%s</div></details>' % lista
    return s[:onde.start()] + novo + s[onde.start():]


def avisos(destino, modo="site"):
    """Rodapé compacto: ficam só "Visitas ao site", a linha "Avisos · Política de privacidade" e o "feito por".
    O resto que ficava nele (links do rodapé, aviso de site independente, Google Analytics/AdSense, Contribua, Anuncie
    e o selo da App Store com a nota do nome antigo) vai, com o mesmo texto, para /avisos/.
    No app: sem visitas, sem Anuncie e sem selo da App Store (não fazem sentido dentro do app); a linha do rodapé ganha
    "Contato". A frase do Google Analytics/AdSense é trocada pela do AdMob no build do app (app/scripts/build-www.mjs)."""
    site = modo == "site"
    partes, feitas = None, 0
    for pasta, _, nomes in os.walk(destino):
        for nome in nomes:
            if not nome.endswith(".html"):
                continue
            p = os.path.join(pasta, nome)
            rel = os.path.relpath(p, destino).replace("\\", "/")
            s = ler(p)
            if "<footer" not in s:
                continue
            m = re.search(r'<footer><div class="wrap">(.*?)</div></footer>', s, re.S)
            if not m or s.count("<footer") != 1:
                raise SystemExit("gerar_bizu: rodapé de %s fora do formato esperado (o site mudou? ajuste o gerador)" % rel)
            dentro = m.group(1)
            links = re.search(r'<nav class="rodape-links".*?</nav>', dentro, re.S)
            visitas = re.search(r'<p class="eyebrow"[^>]*id="visitas-wrap">.*?</p>', dentro, re.S)
            feito = re.search(r'<a class="feito".*?</a>', dentro, re.S)
            selo = re.search(r'<div class="app-baixar app-rodape">(<a class="app-selo".*?</a>)<span>[^<]*</span></div>', dentro, re.S)
            outros = re.search(r'%s (<a href="/contribuir"[^>]*>[^<]*</a>) · (<a href="/anuncie"[^>]*>[^<]*</a>) · <a href="/privacidade"' % re.escape(AVISO_GOOGLE), dentro)
            if not (links and visitas and feito and selo and outros and AVISO_INDEPENDENTE in dentro and (NOTA_APP in dentro or not site)):
                raise SystemExit("gerar_bizu: faltou uma parte do rodapé em %s (o site mudou? ajuste o gerador)" % rel)
            if rel == "privacidade.html":
                partes = (links.group(0), selo.group(1), outros.group(1), outros.group(2))
            nl = "\r\n" if "\r\n" in dentro else "\n"
            if site:
                novo = nl + "  " + visitas.group(0) + nl + "  " + RODAPE_LINKS + nl + feito.group(0) + nl
            else:
                novo = nl + "  " + RODAPE_LINKS_APP + nl + feito.group(0) + nl
            s = s[:m.start(1)] + novo + s[m.end(1):]
            if site and '<nav class="menu" id="menu"' in s:
                s = menu_sobre(s, rel)
            gravar(p, s)
            feitas += 1
    if not feitas or not partes:
        raise SystemExit("gerar_bizu: rodapé não encontrado (o site mudou? ajuste o gerador)")

    # a página nova usa a moldura (topo, estilo, rodapé) da política de privacidade, sem o script de anúncios
    s = ler(os.path.join(destino, "privacidade.html"))
    e = lambda t: t.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
    s = re.sub(r"<title>.*?</title>", "<title>%s</title>" % e(AVISOS_TITULO), s, count=1)
    for attr in ('name="description"', 'property="og:description"'):
        s = re.sub(r'<meta %s content="[^"]*">' % attr, '<meta %s content="%s">' % (attr, e(AVISOS_DESCRICAO)), s, count=1)
    s = re.sub(r'<meta property="og:title" content="[^"]*">', '<meta property="og:title" content="%s">' % e(AVISOS_TITULO), s, count=1)
    s = trocar(s, '<link rel="canonical" href="%s/privacidade">' % NOVO, '<link rel="canonical" href="%s/avisos/">' % NOVO, "avisos")
    s = trocar(s, '<meta property="og:url" content="%s/privacidade">' % NOVO, '<meta property="og:url" content="%s/avisos/">' % NOVO, "avisos")
    if site:
        s, n = re.subn(r'<script async src="https://pagead2\.googlesyndication\.com/pagead/js/adsbygoogle\.js[^>]*></script>\r?\n?', "", s)
        if n != 1:
            raise SystemExit("gerar_bizu: script de anúncios não encontrado na moldura de /avisos/")
    limpo = lambda a: re.sub(r' style="[^"]*"', "", a)
    do_rodape = [limpo(a) for a in re.findall(r"<a .*?</a>", partes[0], re.S) if 'href="/contribuir"' not in a]
    h2 = '<h2 style="font-size:1.4rem;text-transform:uppercase;margin:24px 0 8px">%s</h2>'
    lista = lambda itens: '  <ul class="avisos-links">%s</ul>' % "".join("<li>%s</li>" % x for x in itens)
    if site:
        blocos = [
            "  " + h2 % "Site independente",
            "  <p>%s</p>" % AVISO_INDEPENDENTE,
            "  " + h2 % "Estatísticas e anúncios",
            "  <p>%s</p>" % AVISO_GOOGLE,
            "  " + h2 % "Contribua e anuncie",
            lista([limpo(partes[2]), limpo(partes[3])]),
            "  " + h2 % "App para iPhone",
            '  <div class="app-baixar">%s<span>%s</span></div>' % (re.sub(r"ct=[a-z0-9-]+", "ct=site-avisos", partes[1]), NOTA_APP),
            "  " + h2 % "Mais sobre o site",
            lista(do_rodape + ['<a href="/privacidade">Política de privacidade</a>']),
        ]
    else:
        blocos = [
            "  " + h2 % "Guia independente",
            "  <p>%s</p>" % AVISO_INDEPENDENTE,
            "  " + h2 % "Anúncios",
            "  <p>%s</p>" % AVISO_GOOGLE,
            "  " + h2 % "Contribua",
            lista([limpo(partes[2])]),
            "  " + h2 % "Mais informações",
            lista(do_rodape + ['<a href="/privacidade">Política de privacidade</a>', '<a href="/sobre#contato">Contato</a>']),
        ]
    principal = "\n".join(['<main class="wrap" style="max-width:720px;padding-block:32px 48px">',
                           '  <h1 style="font-size:2.4rem;text-transform:uppercase;margin-bottom:16px">Avisos</h1>'] + blocos + ["</main>"])
    s, n = re.subn(r"<main\b.*?</main>", lambda m: principal, s, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("gerar_bizu: conteúdo da moldura de /avisos/ não encontrado")
    gravar(os.path.join(destino, "avisos", "index.html"), s)


def conferir(destino, modo):
    problemas, paginas = [], 0
    existe = lambda p: os.path.isfile(os.path.join(destino, p.lstrip("/")))

    def resolve(p):
        if p == "/":
            return existe("index.html")
        if p.endswith("/"):
            return existe(p + "index.html")
        return existe(p) or existe(p + ".html") or existe(p + "/index.html")

    for pasta, _, nomes in os.walk(destino):
        for nome in nomes:
            rel = os.path.relpath(os.path.join(pasta, nome), destino).replace("\\", "/")
            if not TEXTO.search(rel):
                continue
            s = ler(os.path.join(pasta, nome))
            for m in re.finditer(r"(?<![\w@.-])(?:https?://)?(?:www\.)?guiadeguarnicoes\.com", s):
                problemas.append("%s: ainda aponta para o domínio antigo (%s)" % (rel, s[max(0, m.start() - 30):m.end() + 20]))
            if not rel.endswith(".html"):
                continue
            paginas += 1
            if re.search(r'<a class="brand"[^>]*>(?:(?!</a>).)*%s' % GUIA, s, re.S):
                problemas.append("%s: topo ainda com a marca antiga" % rel)
            for url in re.findall(r'(?:href|src)="(/[^"#?]*)', s):
                if not url.startswith("//") and not resolve(url):
                    problemas.append("%s: link quebrado %s" % (rel, url))
            for bloco in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
                json.loads(bloco)
    if modo == "site":
        locs = re.findall(r"<loc>%s([^<]*)</loc>" % NOVO, ler(os.path.join(destino, "sitemap.xml")))
        problemas += ["sitemap: sem arquivo para %s" % u for u in locs if not resolve(u)]
        print("sitemap: %d endereços" % len(locs))
    print("%s: %d páginas, %d problema(s)" % (modo, paginas, len(problemas)))
    for p in problemas[:25]:
        print("  -", p[:200])
    return len(problemas)


if __name__ == "__main__":
    alvos = [a for a in sys.argv[1:] if not a.startswith("--")] or ["site", "app"]
    total = sum(conferir(gerar(m), m) for m in alvos)
    sys.exit(1 if total else 0)
