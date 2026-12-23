"""Prepara as fotos do Bizu de Viagens: python bizu/viagens_fotos.py <slug> <pasta com fotos.csv> [outra pasta...]

fotos.csv: arquivo, lugar, autor, licença, link da origem (e, se houver, cidade e descrição). Só entram licenças que permitem
uso em site com anúncio: CC BY, CC BY-SA, CC0 e domínio público. Grava WebP sem metadados (1200 e 640 px de largura) em
bizu/viagens/fotos/<slug>/, com o lugar e a cidade no nome, e a ficha em fotos.json. Precisa do Pillow (só para preparar).
"""
import csv
import io
import json
import os
import re
import shutil
import sys
import unicodedata

from PIL import Image, ImageOps

AQUI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "viagens")
FOTOS = os.environ.get("VIAGENS_FOTOS", os.path.join(AQUI, "fotos"))  # outra pasta só para prévia
CIDADES = {"gramado-e-canela": ["Gramado", "Canela"], "brasilia-e-cristalina": ["Brasília", "Cristalina"]}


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


def main(slug, pastas):
    destino, fichas, recusadas, usados = os.path.join(FOTOS, slug), [], [], {}
    with io.open(os.path.join(AQUI, "destinos.json"), encoding="utf-8") as f:
        ficha = next(d for d in json.load(f) if d["slug"] == slug)  # fotos_fora: não usar; fotos_marca: em que [FOTO: ...] entra
    if os.path.isdir(destino):
        shutil.rmtree(destino)
    os.makedirs(destino)
    for pasta in pastas:
        with io.open(os.path.join(pasta, "fotos.csv"), encoding="utf-8-sig", newline="") as f:
            t = f.read()
        for bruta in csv.DictReader(io.StringIO(t), delimiter=";" if t.split("\n")[0].count(";") > t.split("\n")[0].count(",") else ","):
            r = {limpo(k or ""): (v if isinstance(v, str) else "").strip() for k, v in bruta.items()}
            pega = lambda *ks: next((r[c] for k in ks for c in r if c.startswith(k) and r[c]), "")
            arq, lugar, autor, lic, link = pega("arquivo"), pega("lugar"), pega("autor"), licenca(pega("licenca")), pega("link", "origem", "url")
            if arq in ficha.get("fotos_fora", []):
                continue
            cidade = pega("cidade") or next((c for c in CIDADES[slug] if limpo(c) in limpo(lugar)), "") or next((c for c in CIDADES[slug] if limpo(c) == limpo(os.path.basename(pasta.rstrip("/\\")))), "")
            caminho = os.path.join(pasta, arq)
            falta = [n for n, v in (("licença não permitida ou sem versão: " + pega("licenca"), lic), ("autor completo", autor and not re.search(r"…|\.\.\.$", autor)), ("lugar", lugar), ("cidade", cidade), ("link", link.startswith("https://") or link.startswith("http://")), ("arquivo", arq and os.path.isfile(caminho))) if not v]
            if falta:
                recusadas.append("%s: %s" % (arq, ", ".join(falta)))
                continue
            im = ImageOps.exif_transpose(Image.open(caminho)).convert("RGB")
            if im.width < 640:
                recusadas.append("%s: pequena (%d px)" % (arq, im.width))
                continue
            lugar = re.sub(r"\s*[,(–-]+\s*(?:%s)\b.*$" % "|".join(CIDADES[slug]), "", lugar).strip()
            nome = limpo(lugar) + ("" if limpo(cidade) in limpo(lugar) else "-" + limpo(cidade))
            usados[nome] = usados.get(nome, 0) + 1
            if usados[nome] > 1:
                nome += "-%d" % usados[nome]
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
    print("%s: %d fotos prontas, %d recusadas" % (slug, len(fichas), len(recusadas)), *recusadas, sep="\n  ")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
