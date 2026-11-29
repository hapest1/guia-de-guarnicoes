#!/usr/bin/env python3
"""Confere os blocos de afiliados e o Kit da Movimentação antes de publicar (nov/2026).

Uso:
  python3 verificar_monetizacao.py           relatório; sai com erro só se houver ERRO de estrutura
  python3 verificar_monetizacao.py --merge   também falha enquanto houver PENDENTE (PLACEHOLDER, preço provisório,
                                             dados do vendedor): rode isto antes de fundir na main

ERRO (sempre falha):
- <!--afil--> ou <!--kit--> sem o par de fechamento;
- link de afiliado (data-afil) sem rel="sponsored noopener", sem target="_blank" ou sem utm_;
- bloco de afiliado sem o selo "Publicidade";
- link para /kit-da-movimentacao ou /termos-do-kit fora de um trecho <!--kit--> (o build do app só tira o que está marcado);
- AdSense nas páginas do Kit;
- páginas do Kit fora do sitemap.

PENDENTE (falha só com --merge):
- qualquer PLACEHOLDER nos HTML ou em dados/afiliados.json (IDs reais ainda não informados);
- "PROVISÓRIO" em kit.py (preço R$ 29 ainda não confirmado).
"""
import json
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parent
erros, pendentes = [], []


def ler(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


paginas = sorted(list(RAIZ.glob("*.html")) + list(RAIZ.glob("guias/*.html")))
KIT = {"kit-da-movimentacao.html", "termos-do-kit.html"}
n_afil = n_kit = n_links = 0

for p in paginas:
    rel = p.relative_to(RAIZ).as_posix()
    h = ler(p)
    for marca in ("afil", "kit"):
        a, b = len(re.findall(rf"<!--{marca}-->", h)), len(re.findall(rf"<!--/{marca}-->", h))
        if a != b:
            erros.append(f"{rel}: <!--{marca}--> aberto {a}x e fechado {b}x")
    n_afil += len(re.findall(r"<!--afil-->", h))
    n_kit += len(re.findall(r"<!--kit-->", h))
    # links de afiliado
    for m in re.finditer(r"<a [^>]*data-afil=[^>]*>", h):
        n_links += 1
        tag = m.group(0)
        if 'rel="sponsored noopener"' not in tag:
            erros.append(f'{rel}: link de afiliado sem rel="sponsored noopener": {tag[:90]}')
        if 'target="_blank"' not in tag:
            erros.append(f"{rel}: link de afiliado sem target=\"_blank\"")
        if "utm_" not in tag:
            erros.append(f"{rel}: link de afiliado sem UTM")
    for bloco in re.findall(r"<!--afil-->.*?<!--/afil-->", h, re.S):
        if "data-afil" in bloco and "Publicidade" not in bloco:
            erros.append(f"{rel}: bloco de afiliado sem o selo \"Publicidade\"")
    # Kit só dentro de <!--kit-->
    if rel not in KIT:
        fora = re.sub(r"<!--kit-->.*?<!--/kit-->", "", h, flags=re.S)
        if re.search(r'/kit-da-movimentacao|/termos-do-kit|kiwify', fora, re.I):
            erros.append(f"{rel}: referência ao Kit fora de <!--kit--> (o build do app não vai tirar)")
    if rel in KIT and re.search(r"adsbygoogle|pagead2", h):
        erros.append(f"{rel}: AdSense na página do Kit")
    if "PLACEHOLDER" in h:
        pendentes.append(f"{rel}: {h.count('PLACEHOLDER')}x PLACEHOLDER")

for k in KIT:
    if not (RAIZ / k).exists():
        erros.append(f"{k}: página não existe (rode python3 kit.py)")
sm = ler(RAIZ / "sitemap.xml")
for loc in ("/kit-da-movimentacao", "/termos-do-kit"):
    if f"guiadeguarnicoes.com{loc}</loc>" not in sm:
        erros.append(f"sitemap.xml sem {loc}")

cfg = (RAIZ / "dados" / "afiliados.json").read_text(encoding="utf-8")
if "PLACEHOLDER" in cfg:
    pendentes.append(f"dados/afiliados.json: {cfg.count('PLACEHOLDER')}x PLACEHOLDER (IDs reais dos programas)")
if "PROVISÓRIO" in ler(RAIZ / "kit.py"):
    pendentes.append("kit.py: preço do Kit ainda PROVISÓRIO (R$ 29)")

# resumo de pendências por tipo (as fichas repetem o mesmo PLACEHOLDER)
fichas = [x for x in pendentes if re.match(r"^[a-z0-9-]+-[a-z]{2}\.html", x)]
outros = [x for x in pendentes if x not in fichas]

print(f"blocos de afiliado: {n_afil} · links de afiliado: {n_links} · trechos do Kit: {n_kit}")
if erros:
    print(f"\nERROS ({len(erros)}):")
    for e in erros[:40]:
        print("  -", e)
if pendentes:
    print(f"\nPENDENTE antes de publicar ({len(pendentes)} arquivos com PLACEHOLDER ou preço provisório):")
    if fichas:
        print(f"  - {len(fichas)} fichas com IDs de exemplo (ex.: {fichas[0]})")
    for x in outros:
        print("  -", x)
if not erros and not pendentes:
    print("OK: nada pendente.")
sys.exit(1 if erros or ("--merge" in sys.argv and pendentes) else 0)
