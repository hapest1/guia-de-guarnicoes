"""Lote do Bizu de Viagens: python bizu/viagens_lote.py montar <entrada> <trabalho> [slug ...] | conferir <trabalho>

montar: importa os roteiros (viagens_entrada.py), gera /viagens/ em cima das páginas que estão no ar (o topo, o menu, o rodapé
e os arquivos .css/.js são os publicados, nunca os da main), compara com o site e grava:
  <trabalho>/lote.zip            só o que muda no ar: viagens/ e sitemap.xml
  <trabalho>/antes-<hora>.zip    como esses arquivos estavam no ar
  <trabalho>/lote.json           lista do pacote, usada pelo conferir
  <trabalho>/relatorio.txt       novos, recusados com motivo, fotos recusadas e diferenças
conferir: baixa do ar cada arquivo do pacote e todas as páginas de viagens e compara byte a byte.
Nada é publicado aqui.
"""
import concurrent.futures
import datetime
import io
import json
import os
import re
import shutil
import sys
import time
import types
import urllib.error
import urllib.request
import xml.dom.minidom
import zipfile

import viagens
import viagens_entrada

SITE = "https://bizudatropa.com"
NO_AR = os.environ.get("VIAGENS_SITE", SITE)  # onde ler as páginas; só muda nos testes
MARCA = "Bizu da Tropa"
MOLDE = "viagens/gramado-e-canela"  # página publicada que empresta topo, menu e rodapé


def endereco(rel):
    return NO_AR + "/" + re.sub(r"(^|/)index\.html$", r"\1", rel).removesuffix(".html")


def pedir(rel, metodo="GET"):
    """(código, conteúdo ou tamanho) do arquivo no ar; 404 é resposta válida, falha de rede não."""
    url, erro = endereco(rel), None
    for espera in (0, 2, 6):
        time.sleep(espera)
        try:
            pedido = urllib.request.Request(url, method=metodo, headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache", "Pragma": "no-cache", "Accept-Encoding": "identity"})
            with urllib.request.urlopen(pedido, timeout=40) as r:
                if metodo == "HEAD":
                    return r.status, int(r.headers.get("Content-Length") or -1)
                return r.status, r.read()
        except urllib.error.HTTPError as x:
            if x.code == 404:
                return 404, b""
            erro = "HTTP %d" % x.code
        except OSError as x:
            erro = type(x).__name__
    raise SystemExit("lote: não consegui ler %s (%s). Nada foi montado." % (url, erro))


def lisa(b):
    return b.replace(b"\r\n", b"\n")


def ajudante():
    g = types.SimpleNamespace(NOVO=SITE, MARCA=MARCA, HOJE=datetime.date.today().isoformat())
    g.ler = lambda p: io.open(p, encoding="utf-8", newline="").read()

    def gravar(p, s):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with io.open(p, "w", encoding="utf-8", newline="") as f:
            f.write(s)

    def trocar(s, a, b, onde):
        if s.count(a) != 1:
            raise SystemExit("lote: a página no ar mudou (%s: %s)" % (onde, a[:50]))
        return s.replace(a, b)
    g.gravar, g.trocar = gravar, trocar
    return g


def molde(pagina, neutra):
    """Página de viagem no ar sem o que é próprio dela; a imagem de compartilhamento volta a ser a padrão do site."""
    s, n = re.subn(r'<style id="css-viagens">.*?</style>\r?\n?', "", pagina, flags=re.S)
    if n != 1 or len(re.findall(r"<main\b", s)) != 1:
        raise SystemExit("lote: a página de viagens no ar mudou de formato")
    for attr in ("og:image", "og:image:width", "og:image:height", "og:image:alt"):
        rx = r'<meta property="%s" content="[^"]*">' % attr
        padrao = re.search(rx, neutra)
        if not padrao:
            raise SystemExit("lote: a página de privacidade no ar não tem %s" % attr)
        s = re.sub(rx, lambda m: padrao.group(0), s, count=1)
    return s.replace("</svg>Bizu de Viagens</a>", "</svg>Bizu Viagens</a>")  # rótulo do menu desde 23/12/2026


def pecas(s):
    """Arquivos de estilo e script que a página carrega."""
    return sorted(re.findall(r'<(?:script|link)\b[^>]*(?:src|href)="(/[^"]+\.(?:js|css)[^"]*)"', s))


def montar(entrada, trabalho, so=()):
    t0, g = time.time(), ajudante()
    os.makedirs(trabalho, exist_ok=True)
    rel = viagens_entrada.importar(entrada, trabalho, so)
    todos = viagens.carregar()
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        lista, pagina, neutra, mapa = [f[1].decode("utf-8") for f in ex.map(pedir, ("viagens/index.html", MOLDE + ".html", "privacidade.html", "sitemap.xml"))]
    novo = os.path.join(trabalho, "novo")
    shutil.rmtree(novo, ignore_errors=True)
    viagens.escrever(g, novo, todos, molde(lista, neutra), molde(pagina, neutra))
    g.gravar(os.path.join(novo, "sitemap.xml"), viagens.mapa(g, mapa, todos))

    # travas: o que o sitemap no ar tem fora de viagens fica igual, nenhum roteiro no ar some e nenhum js/css novo entra
    fora = lambda s: re.findall(r"<url>(?:(?!</url>).)*</url>", re.sub(r"[ \t]*<url><loc>%s/viagens/(?:(?!</url>).)*</url>" % SITE, "", s, flags=re.S), re.S)
    feito = g.ler(os.path.join(novo, "sitemap.xml"))
    xml.dom.minidom.parseString(feito.encode())
    if fora(mapa) != fora(feito):
        raise SystemExit("lote: o sitemap mudaria outras páginas do site")
    enderecos = lambda s: set(re.findall(r"<loc>%s/(viagens/[^<]*)</loc>" % SITE, s))
    if enderecos(mapa) - enderecos(feito):
        raise SystemExit("lote: sumiriam do site: %s" % ", ".join(sorted(enderecos(mapa) - enderecos(feito))))
    arquivos = sorted(os.path.relpath(os.path.join(r, f), novo).replace(os.sep, "/") for r, _, fs in os.walk(novo) for f in fs)
    for a in arquivos:
        if a != "sitemap.xml" and not a.startswith("viagens/"):
            raise SystemExit("lote: arquivo fora de viagens/: %s" % a)
        if a.endswith(".html") and pecas(g.ler(os.path.join(novo, a))) != pecas(lista if a == "viagens/index.html" else pagina):
            raise SystemExit("lote: %s carrega js/css diferente do que está no ar" % a)

    def compara(a):
        p = os.path.join(novo, a)
        if a.endswith(".webp"):
            cod, tam = pedir(a, "HEAD")
            return a, "novo" if cod == 404 else "igual" if tam == os.path.getsize(p) else "muda", None
        cod, corpo = pedir(a)
        return a, "novo" if cod == 404 else "igual" if lisa(corpo) == lisa(open(p, "rb").read()) else "muda", corpo
    with concurrent.futures.ThreadPoolExecutor(12) as ex:
        res = list(ex.map(compara, arquivos))
    pacote = [a for a, s, _ in res if s != "igual"]
    hora = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    antes = os.path.join(trabalho, "antes-%s.zip" % hora)
    with zipfile.ZipFile(antes, "w", zipfile.ZIP_DEFLATED) as z:
        for a, s, corpo in res:
            if s == "muda":
                z.writestr(a, corpo if corpo is not None else pedir(a)[1])
    arq = os.path.join(trabalho, "lote.zip")
    if os.path.exists(arq):
        os.remove(arq)
    if pacote:
        with zipfile.ZipFile(arq, "w", zipfile.ZIP_DEFLATED) as z:
            for a in pacote:
                z.write(os.path.join(novo, a), a)
    slugs = [d["slug"] for d in todos]
    no_ar = {u.split("/")[1] for u in enderecos(mapa)}
    estreias = [s for s in slugs if s not in no_ar]
    with io.open(os.path.join(trabalho, "lote.json"), "w", encoding="utf-8") as f:
        json.dump({"hora": hora, "pacote": pacote, "arquivos": arquivos, "estreias": estreias, "slugs": slugs}, f, ensure_ascii=False, indent=1)
    s = [viagens_entrada.relatorio(rel)]
    vazios = [d["slug"] for d in todos if not d["fotos"]]
    marcas = ["  %s: %s" % (d["slug"], ", ".join(d["faltam"])) for d in todos if d["faltam"] and d["slug"] in rel["novos"] + rel["mudaram"]]
    s += ["SEM NENHUMA FOTO (%d): %s" % (len(vazios), ", ".join(vazios) or "nenhum")]
    s += ["LUGARES MARCADOS COM [FOTO: ...] E SEM FOTO:"] + marcas if marcas else []
    s += ["ESTREIAM NO SITE (%d): %s" % (len(estreias), ", ".join(estreias) or "nenhum"),
          "PACOTE: %s" % ("%s, %d arquivos (%d novos, %d mudam), %.1f MB" % (arq, len(pacote), sum(x[1] == "novo" for x in res), sum(x[1] == "muda" for x in res), os.path.getsize(arq) / 1e6) if pacote else "nada a publicar, o site já está igual"),
          "CÓPIA DO QUE ESTÁ NO AR: %s" % antes, "Tempo: %d s" % (time.time() - t0)]
    texto = "\n".join(s)
    with io.open(os.path.join(trabalho, "relatorio.txt"), "w", encoding="utf-8") as f:
        f.write(texto + "\n")
    print(texto)
    return rel


def conferir(trabalho):
    novo = os.path.join(trabalho, "novo")
    with io.open(os.path.join(trabalho, "lote.json"), encoding="utf-8") as f:
        lote = json.load(f)

    def um(a):
        cod, corpo = pedir(a)
        return a, "não está no ar (404)" if cod == 404 else None if lisa(corpo) == lisa(open(os.path.join(novo, a), "rb").read()) else "diferente do pacote"
    alvos = sorted(set(lote["pacote"]) | {a for a in lote["arquivos"] if not a.endswith(".webp")})
    with concurrent.futures.ThreadPoolExecutor(12) as ex:
        ruins = [(a, x) for a, x in ex.map(um, alvos) if x]
    print("%d de %d arquivos no ar iguais ao pacote" % (len(alvos) - len(ruins), len(alvos)))
    for a, x in ruins[:40]:
        print("  FALHA %s: %s" % (a, x))
    return not ruins


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["montar"] and len(sys.argv) > 3:
        montar(sys.argv[2], sys.argv[3], sys.argv[4:])
    elif sys.argv[1:2] == ["conferir"] and len(sys.argv) == 3:
        sys.exit(0 if conferir(sys.argv[2]) else 1)
    else:
        sys.exit(__doc__)
