#!/usr/bin/env python3
"""Clima com números reais (dez/2026): Normais Climatológicas do INMET 1991–2020.

Lê dados/clima-inmet.json (estação do INMET com normais completas na própria
cidade ou a até 60 km, com o nome e a distância no texto) e acrescenta um
parágrafo com os números no fim da seção "Clima" de cada ficha.
Nas fichas de dados/clima-remover.json (sem estação a até 60 km) a seção de
clima modelo sai, sem nada no lugar (regra da Júlia, 20/12/2026).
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
    # o texto modelo antigo sai: a seção fica só com os dados do INMET
    corpo = re.sub(r'(<div class="body">).*$', r"\1", corpo, count=1, flags=re.S)
    return h[:m.start()] + corpo + bloco(c) + m.group(2) + h[m.end():], True


def remove(h):
    """Tira a seção de clima modelo (sem estação do INMET a até 60 km) e as menções a clima no topo da ficha."""
    h, n = re.subn(r'\r?\n?[ \t]*<section class="sec" id="sec-clima">.*?</section>', "", h, count=1, flags=re.S)
    if not n:
        return h, False
    h = h.replace('<a href="#sec-clima">Clima</a>', "")
    h = h.replace(": custo de vida, aluguel e clima", ": custo de vida e aluguel")
    h = h.replace("), clima, saúde", "), saúde").replace("aluguel, clima, saúde", "aluguel, saúde")
    h = re.sub(r", clima em [^,\"]+", "", h)
    return h, True


def main():
    pasta = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ
    for slug in json.loads((RAIZ / "dados" / "clima-remover.json").read_text(encoding="utf-8")):
        arq = pasta / f"{slug}.html"
        if not arq.exists():
            print("falta", arq)
            continue
        h = arq.read_bytes().decode("utf-8")
        novo, ok = remove(h)
        if ok:
            arq.write_bytes(novo.encode("utf-8"))
            print("removida", slug)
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
