#!/usr/bin/env python3
"""Põe (ou troca) o vídeo do nosso canal na página de uma cidade do bizudatropa.com.

Uso:  python bizu/video_cidade.py "Campo Grande-MS" https://www.youtube.com/watch?v=ID [--sem-tsv]

Parte sempre da página que está no ar, então só o bloco do vídeo muda. Faz:
1. confere se o vídeo é do canal @bizudatropa e lê título e duração;
2. guarda a página atual em <SAIDA>/<cidade>/antes/<cidade>.html;
3. grava a página pronta em <SAIDA>/<cidade>/publicar/<cidade>.html;
4. atualiza dados/videos.tsv (fonte do videos_cidades.py), para a próxima geração manter o vídeo.
Só vídeo longo: Short nunca entra no site (regra de 18/12/2026), então link ou duração de Short é recusado.
Não publica: o envio do .html é feito pelo Gerenciador de Arquivos (raiz do public_html), depois do teste.
"""
import datetime, html, json, os, pathlib, re, subprocess, sys, unicodedata, urllib.error, urllib.parse, urllib.request

RAIZ = pathlib.Path(__file__).resolve().parent.parent
TSV = RAIZ / "dados/videos.tsv"
SAIDA = pathlib.Path(os.environ.get("VIDEOS_SAIDA", "C:/Users/harie/OpenBot/Shared/guiadeguarnicoes/bizu-da-tropa/videos-cidades"))
CANAL = "https://www.youtube.com/@bizudatropa"
INSCREVER = "https://www.youtube.com/channel/UCEF9dezRi8AT8xLC0eAaaZQ?sub_confirmation=1"
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()
RE_SEC = re.compile(r'    <section class="sec" id="sec-video">.*?</section>', re.S)


def slug(t):
    t = unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for vez in range(4):  # o YouTube às vezes demora e cai: tenta de novo
        try:
            return urllib.request.urlopen(req, timeout=25).read().decode("utf-8")
        except (TimeoutError, urllib.error.URLError):
            if vez == 3:
                raise


def id_do_link(link):
    m = re.search(r"(?:v=|youtu\.be/|embed/|shorts/)([\w-]{11})", link)
    if not m:
        sys.exit("Link sem id de vídeo: " + link)
    return m.group(1)


def trocar(pagina, vid, titulo, dur, mes):
    """Só mexe na seção do vídeo e, se faltar, no atalho "Vídeo" do menu."""
    curto = re.search(r'<div class="eyebrow">([^·<]+)·', pagina).group(1).strip()
    script = re.search(r"<script>document\.addEventListener\('click',function\(e\)\{var b=e\.target\.closest\('\.yt'\).*?</script>", pagina, re.S)
    js = script.group(0) if script else (
        "<script>document.addEventListener('click',function(e){var b=e.target.closest('.yt');"
        "if(!b||b.querySelector('iframe'))return;var f=document.createElement('iframe');"
        "f.src='https://www.youtube-nocookie.com/embed/'+b.dataset.yt+'?autoplay=1&rel=0';"
        "f.title=b.getAttribute('aria-label');f.allow='autoplay; encrypted-media; picture-in-picture; fullscreen';"
        "f.allowFullscreen=true;b.replaceChildren(f);});</script>")
    t = html.escape(titulo)
    sec = f'''    <section class="sec" id="sec-video">
      <div><h2>Vídeo de {curto}</h2><div class="eyebrow">{curto} · {mes}</div></div>
      <div class="body">
<button type="button" class="yt" data-yt="{vid}" aria-label="Assistir: {t}"><img src="https://i.ytimg.com/vi/{vid}/hqdefault.jpg" alt="" loading="lazy" width="480" height="360"><span class="yt-play"></span></button>
<p class="yt-cap">{t} · {dur}. Vídeo do nosso canal no YouTube, o Bizu da Tropa. <a href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener">Abrir no YouTube</a> · <a href="{INSCREVER}" target="_blank" rel="noopener">Inscreva-se no canal</a></p>
{js}</div>
    </section>'''
    if RE_SEC.search(pagina):
        nova = RE_SEC.sub(lambda m: sec, pagina, count=1)
    else:
        ancora = '\n    <section class="fix">'
        if pagina.count(ancora) != 1:
            sys.exit("Não achei onde pôr o vídeo nesta página.")
        nova = pagina.replace(ancora, "\n" + sec + ancora, 1)
    if 'href="#sec-video"' not in nova:
        nova = re.sub(r'(<nav class="secnav".*?)(</div></nav>)', r'\1<a href="#sec-video">Vídeo</a>\2', nova, count=1, flags=re.S)
    return nova


def atualizar_tsv(s, vid, titulo, dur, mes):
    bruto = TSV.read_bytes().decode("utf-8")
    linhas = bruto.split("\r\n")
    for i, l in enumerate(linhas):
        c = l.split("\t")
        if len(c) >= 7 and slug(f"{c[1]}-{c[2]}") == s:
            linhas[i] = "\t".join(c[:3] + [vid, "Guia de Guarnições", dur, titulo, "", "guia", mes])
            TSV.write_bytes("\r\n".join(linhas).encode("utf-8"))
            return True
    return False


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    if "/shorts/" in args[1]:
        sys.exit("Este link é de um Short. No site só entra o vídeo longo.")
    s, vid = slug(args[0]), id_do_link(args[1])
    link = "https://www.youtube.com/watch?v=" + vid
    o = json.loads(baixar("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(link, safe="")))
    if o["author_url"].lower() != CANAL:
        sys.exit(f'Este vídeo não é do nosso canal: {o["author_name"]}')
    titulo = o["title"].replace("\t", " ").strip()
    dur = subprocess.run(["yt-dlp", "--skip-download", "--no-warnings", "--print", "%(duration_string)s", link],
                         capture_output=True, text=True, timeout=180).stdout.strip()
    if not re.fullmatch(r"[\d:]+", dur):
        sys.exit("Não consegui ler a duração do vídeo; tente de novo.")
    if sum(int(n) * 60 ** i for i, n in enumerate(reversed(dur.split(":")))) <= 180:
        sys.exit(f"Vídeo de {dur}: tem duração de Short. No site só entra o vídeo longo.")
    hoje = datetime.date.today()
    mes = f"{MESES[hoje.month - 1]}/{hoje.year}"
    url = f"https://bizudatropa.com/{s}/"
    antes = baixar(url)
    if 'class="secnav"' not in antes:
        sys.exit("Não achei a ficha desta cidade: " + url)
    nova = trocar(antes, vid, titulo, dur, mes)
    for sub, txt in (("antes", antes), ("publicar", nova)):
        p = SAIDA / s / sub / f"{s}.html"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(txt.encode("utf-8"))
    print("vídeo:", titulo, dur)
    print("página pronta:", SAIDA / s / "publicar" / f"{s}.html")
    if "--sem-tsv" not in sys.argv:
        print("videos.tsv:", "atualizado" if atualizar_tsv(s, vid, titulo, dur, mes) else "cidade não encontrada, acrescente a linha")


if __name__ == "__main__":
    main()
