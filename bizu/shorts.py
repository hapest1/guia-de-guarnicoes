#!/usr/bin/env python3
"""Vídeo curto (Short) do nosso canal, em pé, logo abaixo do vídeo principal da ficha.

Fonte: dados/shorts.tsv (slug, id, duração, título). Usado por videos_cidades.py e
bizu/video_cidade.py, para que trocar o vídeo principal não apague o curto.

Uso:  python bizu/shorts.py <pasta com as páginas do ar> <pasta de saída>   (arquivos <slug>.html)
Só acrescenta (ou atualiza) o bloco do curto; o resto da página sai igual.
"""
import html, pathlib, re, sys

TSV = pathlib.Path(__file__).resolve().parent.parent / "dados/shorts.tsv"
ARTIGO = {"Rio de Janeiro": "o ", "Guarujá": "o ", "Lapa": "a "}
RE_CURTO = re.compile(r"<!-- curto -->.*?<!-- /curto -->\r?\n", re.S)
RE_JS = re.compile(r"(<section class=\"sec\" id=\"sec-video\">(?:(?!</section>).)*?)(<script>document\.addEventListener\('click')", re.S)


def ler():
    linhas = [l.split("\t") for l in TSV.read_text(encoding="utf-8").splitlines() if l.strip()]
    return {l[0]: l[1:] for l in linhas}


def por(pagina, slug, dados=None):
    """Devolve a página com o curto da cidade (sem mudança se a cidade não tem curto)."""
    item = (dados or ler()).get(slug)
    if not item:
        return pagina
    vid, dur, titulo = item
    cidade = re.search(r'<div class="eyebrow">([^·<]+)·', pagina).group(1).strip()
    nl = "\r\n" if "\r\n" in pagina else "\n"
    t = html.escape(titulo)
    bloco = nl.join([
        "<!-- curto -->",
        f'<h3 style="margin:28px 0 10px">Vídeo curto do Bizu sobre {ARTIGO.get(cidade, "")}{cidade}</h3>',
        f'<button type="button" class="yt" data-yt="{vid}" aria-label="Assistir: {t}" style="width:min(260px,72%);aspect-ratio:9/16"><img src="https://i.ytimg.com/vi/{vid}/sddefault.jpg" alt="" loading="lazy" width="640" height="480"><span class="yt-play"></span></button>',
        f'<p class="yt-cap">{t} · {dur}. Vídeo do nosso canal no YouTube, o Bizu da Tropa. <a href="https://www.youtube.com/shorts/{vid}" target="_blank" rel="noopener">Abrir no YouTube</a></p>',
        "<!-- /curto -->", ""])
    limpa = RE_CURTO.sub("", pagina)
    nova, n = RE_JS.subn(lambda m: m.group(1) + bloco + m.group(2), limpa, count=1)
    if n != 1:
        raise SystemExit(f"{slug}: sem seção de vídeo")
    return nova


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    de, para = map(pathlib.Path, sys.argv[1:])
    para.mkdir(parents=True, exist_ok=True)
    d = ler()
    for s in d:
        p = de / f"{s}.html"
        (para / p.name).write_bytes(por(p.read_bytes().decode("utf-8"), s, d).encode("utf-8"))
    print(len(d), "páginas")
