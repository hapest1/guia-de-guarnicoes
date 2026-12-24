"""Prepara as fotos do Bizu de Viagens. Usado por viagens_entrada.py.

fotos.csv: arquivo,cidade,lugar,autor,licenca,link_origem (e, se houver, descricao). Só entram licenças que permitem
uso em site com anúncio: CC BY, CC BY-SA, CC0 e domínio público. Linha sem arquivo na pasta, mas com link do Wikimedia, é
baixada para a pasta de baixadas. Grava WebP sem metadados (1200 e 640 px de largura), com o lugar e a cidade no nome, e a
ficha em fotos.json. Precisa do Pillow (só para preparar).
"""
import csv
import hashlib
import io
import json
import os
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

from PIL import Image, ImageOps

AGENTE = {"User-Agent": "Mozilla/5.0 (compatible; preparo-de-fotos/1.0)"}
FILA = threading.Lock()  # um download por vez, com intervalo, para não pesar no Wikimedia


def limpo(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def licenca(t):
    """Devolve (nome, endereço da licença) ou None se não for permitida."""
    x = t.upper().replace("_", "-")
    if re.search(r"\b(NC|ND)\b|NONCOMMERCIAL|NODERIV", x):
        return None
    if re.search(r"CC0|CC[- ]ZERO", x):
        return "CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/deed.pt-br"
    if re.search(r"DOM[IÍ]NIO P[UÚ]BLICO|PUBLIC DOMAIN|\bPD\b", x):
        return "domínio público", ""
    m = re.search(r"CC[- ]BY([- ]SA)?(?:[^0-9]{1,12}([1-4]\.\d))?(?:[ -](BR)\b)?", x)
    if not m or not m.group(2):
        return None
    tipo = "by-sa" if m.group(1) else "by"
    pais = "br/" if m.group(3) else ""
    return "CC %s %s%s" % (tipo.upper(), m.group(2), " BR" if pais else ""), "https://creativecommons.org/licenses/%s/%s/%sdeed.pt-br" % (tipo, m.group(2), pais)


def fonte(url):
    for d, n in (("wikimedia.org", "Wikimedia Commons"), ("wikipedia.org", "Wikimedia Commons"), ("flickr.com", "Flickr"), ("agenciabrasil", "Agência Brasil"), ("agenciabrasilia", "Agência Brasília")):
        if d in url:
            return n
    return ""


class FalhaDownload(Exception):
    pass


def endereco_wikimedia(link):
    """Endereço da imagem (até 1280 px) a partir da página do arquivo no Wikimedia, ou None se o link for de outro lugar."""
    u = urllib.parse.urlsplit(link)
    if u.scheme not in ("http", "https") or not re.search(r"(^|\.)(wikimedia|wikipedia)\.org$", u.hostname or ""):
        return None
    m = re.search(r"(?:/wiki/|[?&]title=|#/media/)(?:File|Ficheiro|Arquivo|Image|Imagem|Datei|Archivo|Fichier):([^?#&]+)", link, re.I)
    if m:
        nome = urllib.parse.unquote(m.group(1))
    elif u.hostname == "upload.wikimedia.org":
        nome = urllib.parse.unquote(re.sub(r"^/wikipedia/[^/]+/(?:thumb/)?\w/\w\w/([^/]+).*$", r"\1", u.path))
        if "/" in nome:
            return None
    else:
        return None
    return "https://commons.wikimedia.org/wiki/Special:FilePath/%s?width=1280" % urllib.parse.quote(nome.replace(" ", "_"), safe="")


def baixar(link, pasta):
    """Baixa a foto do Wikimedia uma vez só; devolve o caminho no computador."""
    url = endereco_wikimedia(link)
    os.makedirs(pasta, exist_ok=True)
    destino = os.path.join(pasta, hashlib.sha1(url.encode()).hexdigest()[:20] + ".img")
    if os.path.isfile(destino):
        return destino
    erro = ""
    pedida = 0
    for espera in (0, 5, 20, 40, 60):
        time.sleep(max(espera, pedida))
        try:
            with FILA:
                time.sleep(.5)
                with urllib.request.urlopen(urllib.request.Request(url, headers=AGENTE), timeout=60) as r:
                    if not re.search(r"(^|\.)wikimedia\.org$", urllib.parse.urlsplit(r.geturl()).hostname or "") or not r.headers.get("Content-Type", "").startswith("image/"):
                        raise FalhaDownload("o link não leva a uma foto")
                    dados = r.read(40_000_001)
            if len(dados) > 40_000_000:
                raise FalhaDownload("foto grande demais")
            with open(destino + ".parte", "wb") as f:
                f.write(dados)
            os.replace(destino + ".parte", destino)
            return destino
        except urllib.error.HTTPError as x:
            erro = "HTTP %d" % x.code
            pedida = min(int(x.headers.get("Retry-After") or 0) if (x.headers.get("Retry-After") or "").isdigit() else 0, 90)
            if x.code not in (429, 500, 502, 503, 504):
                break
        except OSError as x:
            erro = type(x).__name__
    raise FalhaDownload("não baixou (%s)" % erro)


def linhas_csv(pasta):
    with io.open(os.path.join(pasta, "fotos.csv"), encoding="utf-8-sig", newline="") as f:
        t = f.read()
    cab = t.split("\n")[0]
    for bruta in csv.DictReader(io.StringIO(t), delimiter=";" if cab.count(";") > cab.count(",") else ","):
        r = {limpo(k or ""): (v if isinstance(v, str) else "").strip() for k, v in bruta.items()}
        if any(r.values()):
            yield r


def preparar(ficha, pastas, destino, baixadas):
    """Grava as fotos de um destino. Devolve (fichas, recusadas, falhou): falhou = algum download para tentar de novo."""
    fichas, recusadas, usados, falhou = [], [], {}, False
    os.makedirs(destino, exist_ok=True)
    cidades = [c for c in re.split(r"\s+e\s+|\s*[,/]\s*", ficha["nome"]) if c]
    cobertos = set()
    for pasta in pastas:
        ja = set(cobertos)
        for r in linhas_csv(pasta):
            pega = lambda *ks: next((r[c] for k in ks for c in r if c.startswith(k) and r[c]), "")
            arq, lugar, autor, lic, link = pega("arquivo"), pega("lugar"), pega("autor"), licenca(pega("licenca")), pega("link", "origem", "url")
            if arq in ficha.get("fotos_fora", []) or limpo(lugar) in ja:
                continue
            junto = re.match(r"(.+?)\s+[-–]\s+([^-–]+)$", lugar) if re.fullmatch(r"[A-Z]{2}", pega("cidade")) or pega("cidade") == lugar else None  # "Praia do Francês - Marechal Deodoro", com só a UF ou o próprio lugar em cidade
            cidade = (junto.group(2).strip() if junto else "") or re.sub(r"(?:^|\s*[,/(-]\s*)[A-Z]{2}\)?$", "", pega("cidade")).split(",")[-1].strip() or next((c for c in cidades if limpo(c) in limpo(lugar)), "") or next((c for c in cidades if limpo(c) == limpo(os.path.basename(pasta.rstrip("/\\")))), "") or (cidades[0] if len(cidades) == 1 else "")
            caminho = os.path.join(pasta, os.path.basename(arq.replace("\\", "/"))) if arq else ""
            local = bool(caminho) and os.path.isfile(caminho)
            falta = [n for n, v in (("licença não permitida ou sem versão (%s)" % (pega("licenca") or "vazia"), lic), ("sem autor completo", autor and not re.search(r"…|\.\.\.$", autor)), ("sem lugar", lugar), ("sem cidade", cidade),
                                    ("sem link de origem", re.match(r"https?://", link)), ("sem arquivo na pasta e sem link do Wikimedia", local or endereco_wikimedia(link))) if not v]
            quem = arq or lugar or link or "linha sem dados"
            if falta:
                recusadas.append("%s: %s" % (quem, ", ".join(falta)))
                continue
            try:
                im = ImageOps.exif_transpose(Image.open(caminho if local else baixar(link, baixadas))).convert("RGB")
            except FalhaDownload as x:
                recusadas.append("%s: %s" % (quem, x))
                falhou = True
                continue
            except (OSError, ValueError, Image.DecompressionBombError):
                recusadas.append("%s: arquivo de imagem com defeito" % quem)
                continue
            if im.width < 640:
                recusadas.append("%s: pequena (%d px de largura; o mínimo é 640)" % (quem, im.width))
                continue
            lugar = re.sub(r"\s*[,(–-]+\s*(?:%s)\b.*$" % "|".join(map(re.escape, cidades + [cidade])), "", lugar).strip() or lugar
            nome = limpo(lugar) + ("" if limpo(cidade) in limpo(lugar) else "-" + limpo(cidade))
            usados[nome] = usados.get(nome, 0) + 1
            if usados[nome] > 1:
                nome += "-%d" % usados[nome]
            nome = ficha.get("fotos_nome", {}).get(arq, nome)  # nome fixo: o já publicado fica 30 dias no cache do visitante
            cobertos.add(limpo(pega("lugar")))
            medidas = []
            for largura in (1200, 640):
                x = im.copy()
                x.thumbnail((largura, 1500 if largura == 1200 else 800), Image.LANCZOS)
                x.save(os.path.join(destino, nome + ("" if largura == 1200 else "-640") + ".webp"), "WEBP", quality=74, method=6)
                medidas.append(x.size)
            fichas.append({"nome": nome, "lugar": lugar, "cidade": cidade, "descricao": pega("descricao", "legenda", "alt"), "autor": autor, "fonte": fonte(link), "licenca": lic[0],
                           "licenca_url": lic[1], "origem": link, "w": medidas[0][0], "h": medidas[0][1], "w2": medidas[1][0], "marca": ficha.get("fotos_marca", {}).get(arq, "")})
    with io.open(os.path.join(destino, "fotos.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(fichas, f, ensure_ascii=False, indent=1)
    return fichas, recusadas, falhou
