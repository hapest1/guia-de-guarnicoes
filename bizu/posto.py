#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Escolha do posto ou graduação, comum às ferramentas de cálculo (Comparador de Soldo; depois soldo líquido e teste físico).

Na página: campo() devolve o rótulo e a lista pronta, e script(g, destino) grava /posto.js e devolve a tag.
No JavaScript da ferramenta:  bzPosto.liga(document.getElementById('posto'), function (id, nome) { ... })
A última escolha fica no aparelho (localStorage "bz-posto") e vale para todas as ferramentas. "?posto=<id>" no endereço
abre naquele posto sem trocar a escolha guardada. Lista: bizu/ferramentas/postos.json.
"""
import hashlib
import html
import io
import itertools
import json
import os

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ferramentas")


def carregar():
    d = json.load(io.open(os.path.join(PASTA, "postos.json"), encoding="utf-8"))
    ids = [p["id"] for p in d["postos"]]
    if len(set(ids)) != len(ids) or d["padrao"] not in ids:
        raise SystemExit("posto: id repetido ou padrão fora da lista em postos.json")
    return d


def campo(ident="posto", rotulo="Posto ou graduação"):
    d = carregar()
    grupos = ""
    for nome, itens in itertools.groupby(d["postos"], key=lambda p: p["grupo"]):
        grupos += '<optgroup label="%s">' % html.escape(nome)
        for p in itens:
            grupos += '<option value="%s"%s>%s</option>' % (p["id"], " selected" if p["id"] == d["padrao"] else "", html.escape(p["nome"]))
        grupos += "</optgroup>"
    return '<label class="bz-posto" for="%s">%s</label><select class="bz-posto-l" id="%s">%s</select>' % (ident, html.escape(rotulo), ident, grupos)


CSS = (".bz-posto{display:block;margin:0 0 6px;font:700 1.25rem/1.15 var(--display)}"
       ".bz-posto-l{display:block;width:100%;min-height:50px;padding:10px 12px;font:600 1rem/1.3 var(--body);color:var(--ink);background:var(--bg);"
       "border:1px solid var(--line);border-radius:var(--r);text-overflow:ellipsis;"
       "-webkit-appearance:none;appearance:none;padding-right:40px;background-image:linear-gradient(45deg,transparent 50%,currentColor 50%),"
       "linear-gradient(135deg,currentColor 50%,transparent 50%);background-position:right 21px center,right 15px center;"
       "background-size:6px 6px;background-repeat:no-repeat}")


def arquivo(g, destino, nome):
    """Copia um .js de bizu/ferramentas para a raiz do site; a versão no endereço muda sozinha quando o arquivo muda."""
    s = g.ler(os.path.join(PASTA, nome))
    g.gravar(os.path.join(destino, nome), s)
    return '<script src="/%s?v=%s" defer></script>\n' % (nome, hashlib.md5(s.encode("utf-8")).hexdigest()[:8])


def script(g, destino):
    return arquivo(g, destino, "posto.js")
