#!/usr/bin/env python3
"""Clima com números reais (dez/2026): Normais Climatológicas do INMET 1991–2020.

Lê dados/clima-inmet.json (só cidades com estação do INMET na própria cidade)
e acrescenta um parágrafo com os números no fim da seção "Clima" de cada ficha.
O texto que já existia fica. O bloco fica entre <!-- aprof:clima --> e
<!-- /aprof:clima -->, então dá para rodar de novo:
    python3 clima_inmet.py [pasta]   (padrão: a raiz do repositório)
"""
import html as H
import json
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parent
MES = "dez/2026"
FONTE = ("INMET – Normais Climatológicas 1991–2020", "https://portal.inmet.gov.br/normais")
SEC = re.compile(r'(<section class="sec" id="sec-clima">.*?)(</div>\s*</section>)', re.S)


def bloco(c):
    nome, url = FONTE
    return (f'<!-- aprof:clima --><p>{H.escape(c["texto"], quote=False)}</p>'
            f'<div class="src">Fontes: <a href="{url}" rel="nofollow noopener" target="_blank">{H.escape(nome, quote=False)}</a>'
            f' · conferido em {MES}</div><!-- /aprof:clima -->')


def aplica(h, c):
    h = re.sub(r"<!-- aprof:clima -->.*?<!-- /aprof:clima -->", "", h, flags=re.S)
    m = SEC.search(h)
    if not m:
        return h, False
    corpo = re.sub(r'(<div class="eyebrow">[^<]*· )[a-z]{3}/\d{4}(</div>)', r"\g<1>" + MES + r"\2", m.group(1), count=1)
    return h[:m.start()] + corpo + bloco(c) + m.group(2) + h[m.end():], True


def main():
    pasta = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ
    dados = json.loads((RAIZ / "dados" / "clima-inmet.json").read_text(encoding="utf-8"))
    for slug, c in dados.items():
        arq = pasta / f"{slug}.html"
        if not arq.exists():
            print("falta", arq)
            continue
        h = arq.read_bytes().decode("utf-8")
        novo, ok = aplica(h, c)
        if not ok:
            print("sem seção de clima:", slug)
        elif novo != h:
            arq.write_bytes(novo.encode("utf-8"))
            print("ok", slug)


if __name__ == "__main__":
    main()
