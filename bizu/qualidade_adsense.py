"""Ajuste para a revisão do AdSense (pedido do usuário de 20/12/2026: "Conteúdo de baixo valor").

Regras (só no site):
- Páginas de /descontos/ com menos de 600 palavras no <main>, /contribuir e /anuncie: sem anúncio e
  <meta name="robots" content="noindex,follow">, e fora do sitemap. Quando uma página de descontos ganhar
  conteúdo próprio e passar de 600 palavras, ela volta sozinha na próxima geração.
- Páginas sem conteúdo editorial (SEM_ANUNCIO): continuam no Google, mas sem anúncio.
- Página inicial: sem texto (pedido do usuário de 21/12/2026); o texto de bizu/inicio-texto.html vai para /sobre.

Funciona na saída do gerador (gerar_bizu.py chama aplicar() no fim) e numa cópia baixada do ar:
    python bizu/qualidade_adsense.py <pasta-com-o-site>
"""
import html
import os
import re
import sys

MINIMO_PALAVRAS = 600
NOINDEX_FIXO = {"contribuir.html", "anuncie.html", "avisos/index.html"}  # avisos: decisão de 20/12/2026
SEM_ANUNCIO = {
    "privacidade.html", "sobre.html", "metodologia.html", "atualizacoes.html", "guias/index.html",
    "calculadora-de-ajuda-de-custo.html", "compensacao-do-temporario.html", "diarias.html",
    "gratificacao-de-representacao.html", "viagens/index.html",
}
TEXTO_INICIO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inicio-texto.html")

ANUNCIO = re.compile(r'<script id="bz-anuncios">.*?</script>\r?\n?'
                     r'|<script async src="https://pagead2\.googlesyndication\.com/[^"]*"[^>]*></script>\r?\n?', re.S)
ROBOTS = re.compile(r'<meta name="robots" content="[^"]*">')
NOINDEX = '<meta name="robots" content="noindex,follow">'


def ler(p):
    with open(p, encoding="utf-8", newline="") as f:
        return f.read()


def gravar(p, s):
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(s)


def palavras(s):
    m = re.search(r"<main\b.*?</main>", s, re.S)
    t = m.group(0) if m else s
    t = re.sub(r"<!--lojas-->.*?<!--/lojas-->", "", t, flags=re.S)  # anúncio de loja não conta como conteúdo (lojas_descontos.py)
    t = re.sub(r"<(script|style|noscript|template)\b.*?</\1>", "", t, flags=re.S)
    return len(re.findall(r"\w+", html.unescape(re.sub(r"<[^>]+>", " ", t))))


def url_de(rel):
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    return "/" + rel[: -len(".html")]


def sem_anuncio(s):
    return ANUNCIO.sub("", s)


def noindex(s, rel):
    s, n = ROBOTS.subn(NOINDEX, s, count=1)
    if n != 1:
        s, n = re.subn(r"(<meta charset=[^>]*>\r?\n?)", lambda m: m.group(1) + NOINDEX + "\n", s, count=1)
    if n != 1:
        raise SystemExit("qualidade_adsense: sem lugar para o noindex em %s" % rel)
    return s


CSS_SOBRE = ('<style id="css-sobre-inicio">.bz-si-cid{display:flex;flex-wrap:wrap;gap:8px;padding:0!important;list-style:none}'
             '.bz-si-cid li{margin:0}.bz-si-cid a{display:inline-flex;align-items:center;min-height:44px;padding:0 14px;'
             'border:1px solid var(--line);border-radius:8px;text-decoration:none}</style>')
CSS_LIMPO = '<style id="css-inicio-limpo">html.abas.bz-busca #inicio{padding-bottom:24px}</style>'
PRIVACIDADE_FIM = '<a href="/privacidade">Política de privacidade</a></p>'


def inicio_limpo(s):
    """21/12/2026 (pedido do usuário): a página inicial fica sem texto; no rodapé, link discreto para /sobre."""
    if 'id="css-inicio-limpo"' in s:
        return s
    if s.count(PRIVACIDADE_FIM) != 1 or s.count("</head>") != 1:
        raise SystemExit("qualidade_adsense: rodapé da página inicial fora do esperado")
    nl = "\r\n" if "\r\n" in s else "\n"
    s = s.replace(PRIVACIDADE_FIM, PRIVACIDADE_FIM[:-4] + ' · <a href="/sobre">Sobre</a></p>')
    return s.replace("</head>", CSS_LIMPO + nl + "</head>")


def texto_sobre(s):
    """O texto que ficava na página inicial (bizu/inicio-texto.html), sem mudar uma palavra, vai para /sobre."""
    if not os.path.isfile(TEXTO_INICIO) or 'id="css-sobre-inicio"' in s:
        return s
    t = ler(TEXTO_INICIO).replace("\r\n", "\n")
    bloco = re.search(r'<div class="bz-si-in">(.*)</div></section>', t, re.S).group(1).strip()
    antes = "<h2>Sem ligação com o Exército</h2>"
    if s.count(antes) != 1 or s.count("</head>") != 1:
        raise SystemExit("qualidade_adsense: lugar do texto não encontrado em sobre.html")
    nl = "\r\n" if "\r\n" in s else "\n"
    return s.replace(antes, bloco.replace("\n", nl) + nl + antes).replace("</head>", CSS_SOBRE + "</head>")


def decidir(rel, s):
    """Devolve (sem_indexar, sem_anuncio) para a página."""
    if rel in NOINDEX_FIXO or (rel.startswith("descontos/") and palavras(s) < MINIMO_PALAVRAS):
        return True, True
    return False, rel in SEM_ANUNCIO


def aplicar(destino, so_listar=False):
    fora, mudou = [], []
    for pasta, _, nomes in os.walk(destino):
        for nome in nomes:
            if not nome.endswith(".html"):
                continue
            p = os.path.join(pasta, nome)
            rel = os.path.relpath(p, destino).replace("\\", "/")
            s = antes = ler(p)
            if rel == "index.html":
                s = inicio_limpo(s)
            elif rel == "sobre.html":
                s = texto_sobre(s)
            tirar_indice, tirar_anuncio = decidir(rel, s)
            if tirar_anuncio:
                s = sem_anuncio(s)
            if tirar_indice:
                s = noindex(s, rel)
                fora.append(url_de(rel))
            if s != antes:
                mudou.append(rel)
                if not so_listar:
                    gravar(p, s)
    mapa = os.path.join(destino, "sitemap.xml")
    if os.path.isfile(mapa) and fora:
        s = antes = ler(mapa)
        for u in fora:
            s = re.sub(r"[ \t]*<url><loc>https://bizudatropa\.com%s</loc>.*?</url>\r?\n" % re.escape(u), "", s)
        if s != antes:
            mudou.append("sitemap.xml")
            if not so_listar:
                gravar(mapa, s)
    return sorted(mudou), sorted(fora)


def gerar(g, destino, modo):
    if modo == "site":
        mudou, fora = aplicar(destino)
        sitemap_real(os.path.join(destino, "sitemap.xml"), os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        print("qualidade_adsense: %d arquivo(s) ajustados, %d página(s) fora do Google" % (len(mudou), len(fora)))


if __name__ == "__main__":
    mudou, fora = aplicar(sys.argv[1], so_listar="--listar" in sys.argv)
    print("mudou:", *mudou, sep="\n  ")
    print("fora do Google:", *fora, sep="\n  ")


# ---------------------------------------------------------------- lastmod real no sitemap
# A data de cada endereço é a do último commit que mudou o conteúdo dele (arquivo da raiz, dados da ferramenta,
# linha do vídeo da cidade em dados/videos.tsv). Faça o commit antes de gerar. Páginas mudadas e ainda não
# commitadas podem ser forçadas com datas={url: "AAAA-MM-DD"}.
FONTES = {
    "/guia-de-guarnicoes": ["index.html"],
    "/bizu-do-futuro-soldado": ["bizu/futuro_soldado.json"],
    "/comparador-de-soldo": ["bizu/ferramentas/comparador-de-soldo.json", "bizu/ferramentas/comparador-de-soldo.js"],
    "/soldo-liquido": ["bizu/ferramentas/soldo-liquido.json", "bizu/ferramentas/soldo-liquido.js"],
    "/teste-fisico": ["bizu/ferramentas/teste-fisico.json", "bizu/ferramentas/teste-fisico.js", "bizu/ferramentas/teste-fisico-fab.js"],
    "/previsao-de-reserva": ["bizu/ferramentas/previsao-reserva.json", "bizu/ferramentas/previsao-reserva.js"],
    "/diarias": ["bizu/ferramentas/diarias.json", "bizu/ferramentas/diarias.js"],
    "/compensacao-do-temporario": ["bizu/ferramentas/compensacao-temporario.json", "bizu/ferramentas/compensacao-temporario.js"],
    "/gratificacao-de-representacao": ["bizu/ferramentas/gratificacao-representacao.json", "bizu/ferramentas/gratificacao-representacao.js"],
    "/verbas-da-inatividade": ["bizu/ferramentas/verbas-inatividade.json", "bizu/ferramentas/verbas-inatividade.js"],
}


def _git(raiz, *args):
    import subprocess
    r = subprocess.run(["git", "-C", raiz] + list(args), capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip()


def _slug(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def datas_reais(locs, raiz, datas=None):
    datas = dict(datas or {})
    videos = {}
    for linha in _git(raiz, "blame", "--line-porcelain", "--", "dados/videos.tsv").split("\n"):
        if linha.startswith("committer-time "):
            import datetime
            quando = datetime.datetime.fromtimestamp(int(linha.split()[1])).date().isoformat()
        elif linha.startswith("\t") and linha.count("\t") >= 3:
            c = linha[1:].split("\t")
            videos[_slug(c[1] + " " + c[2])] = quando
    out = {}
    for u in locs:
        if u in datas:
            out[u] = datas[u]
            continue
        if u in FONTES:
            fontes = FONTES[u]
        elif u.startswith("/descontos/"):
            fontes = ["bizu/descontos.json"]
        elif u == "/":
            fontes = ["index.html"]
        else:
            r = u.strip("/")
            fontes = [r + "/index.html" if u.endswith("/") else r + ".html"]
        dd = [_git(raiz, "log", "-1", "--format=%cs", "--", f) for f in fontes]
        slug = u.strip("/")
        if slug in videos:
            dd.append(videos[slug])
        dd = [d for d in dd if d]
        if dd:
            out[u] = max(dd)
    return out


def sitemap_real(caminho, raiz, datas=None):
    s = ler(caminho)
    locs = re.findall(r"<loc>https://bizudatropa\.com([^<]*)</loc>", s)
    reais = datas_reais(locs, raiz, datas)
    s = re.sub(r"(<loc>https://bizudatropa\.com([^<]*)</loc><lastmod>)([^<]*)(</lastmod>)",
               lambda m: m.group(1) + reais.get(m.group(2), m.group(3)) + m.group(4), s)
    gravar(caminho, s)
    return reais
