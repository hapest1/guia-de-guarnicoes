#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comparador de Soldo (/comparador-de-soldo). Chamado por: gerar_bizu.py site --comparador-soldo

No site e, a partir da 1.2, no app. Com a opção entram a página, a linha no sitemap e o ícone na grade "Ferramentas" (icones.py).
Números em bizu/ferramentas/comparador-de-soldo.json: só os dados das fontes; as contas são feitas aqui e no navegador.
Escolha do posto: bizu/posto.py; moldura da página: bizu/ferramenta.py (comuns às ferramentas). Prévia: bizu/previa_ferramenta.py.
"""
import io
import json
import os
import re

import posto
from ferramenta import e, link, moeda, pagina

CAMINHO = "/comparador-de-soldo"
NOME = "Comparador de Soldo"
DESCRICAO = ("Escolha o posto ou a graduação e veja quantos salários mínimos o soldo valia em cada ano desde 2001 "
             "e como ele ficou em relação à inflação (IPCA).")
MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()

ESTILO = """<style id="css-comparador">POSTO
.cs{--soldo:#2F7A45;--corr:#B8862A;display:grid;gap:16px;margin-top:-34px;position:relative;padding-bottom:28px}.cs>*{min-width:0}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .cs{--soldo:#4FA568;--corr:#C98F2B}}:root[data-theme="dark"] .cs{--soldo:#4FA568;--corr:#C98F2B}
.cs-c{background:var(--surface);border:1px solid var(--line);border-radius:var(--r-card);box-shadow:var(--sombra);padding:18px 16px}
.cs h2{font:700 1.6rem/1.1 var(--display);margin:0}.cs h3{font:700 1.2rem/1.2 var(--display);margin:22px 0 6px}
.cs-tg{display:grid;grid-template-columns:1fr 1fr;gap:4px;margin:14px 0 0;padding:4px;background:var(--bg);border:1px solid var(--line);border-radius:var(--r)}
.cs-tg button{min-height:46px;font:600 1rem var(--body);color:var(--ink);background:none;border:0;border-radius:7px;cursor:pointer}.cs-tg button[aria-pressed="true"]{background:var(--brand);color:#F4F6EF}
.cs-res{--cor:var(--warn);margin-top:18px;border-left:4px solid var(--cor);padding-left:14px}.cs-res.acima,.cs-res.igual{--cor:var(--accent)}
.cs-res p{margin:0}#cs-rot{color:var(--muted);font-size:.9375rem;line-height:1.4}
#cs-pct{font:700 clamp(2.1rem,9vw,2.9rem)/1.02 var(--display);color:var(--cor);margin:4px 0 8px}
#cs-vs{margin:16px 0 0;border-top:1px solid var(--line)}#cs-vs div{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:11px 0;border-bottom:1px solid var(--line)}
#cs-vs dt{color:var(--muted)}#cs-vs dd{margin:0;font-weight:700;font-size:1.1875rem;white-space:nowrap;font-variant-numeric:tabular-nums}
.cs-comp{display:flex;align-items:center;justify-content:center;gap:8px;width:100%;min-height:48px;margin-top:18px;font-weight:600;border-radius:var(--r)}
#cs-ok{margin:8px 0 0;font-size:.9375rem;text-align:center;color:var(--muted)}#cs-ok:empty{display:none}
#cs-graf{min-height:230px;margin-top:12px;cursor:pointer;touch-action:pan-y;-webkit-user-select:none;user-select:none}
#cs-graf svg{display:block}#cs-graf text{font:400 13px var(--body);fill:var(--muted);font-variant-numeric:tabular-nums}.cs .gr{stroke:var(--line)}.cs .mira{stroke:var(--muted)}
.cs .l{fill:none;stroke:var(--soldo);stroke-width:2.5;stroke-linejoin:round;stroke-linecap:round}.cs .l.c{stroke:var(--corr);stroke-dasharray:6 5}
.cs .p{fill:var(--soldo);stroke:var(--surface);stroke-width:1.5}.cs .p.c{fill:var(--corr)}
#cs-barra{display:block;width:100%;height:44px;margin:0;accent-color:var(--soldo);cursor:pointer}
.cs-dica{margin:10px 0 0;font-size:.9375rem;color:var(--muted)}
.cs-q{margin-top:6px;padding:12px 14px;background:var(--bg);border:1px solid var(--line);border-radius:var(--r)}
#cs-ano{margin:0;font:700 1.35rem/1.1 var(--display)}#cs-ano small{font:400 .875rem var(--body);color:var(--muted)}
#cs-itens{margin:6px 0 0}#cs-itens div{display:flex;justify-content:space-between;align-items:baseline;gap:10px;padding:3px 0}#cs-itens dt{color:var(--muted);display:flex;align-items:center;gap:8px}
#cs-itens dd{margin:0;font-weight:600;white-space:nowrap;font-variant-numeric:tabular-nums}#cs-itens i{flex:none;width:18px;border-top:3px solid var(--soldo)}#cs-itens i.c{border-top-style:dashed;border-color:var(--corr)}
.cs details{border-top:1px solid var(--line);margin-top:14px}.cs details+details{margin-top:0}.cs summary{min-height:48px;display:flex;align-items:center;gap:8px;font-weight:600;color:var(--accent);cursor:pointer;list-style:none}
.cs summary::-webkit-details-marker{display:none}.cs summary::after{content:"";flex:none;margin:0 4px 0 auto;width:8px;height:8px;border:solid currentColor;border-width:0 2px 2px 0;transform:rotate(45deg)}.cs details[open]>summary::after{transform:rotate(225deg)}
.cs table{width:100%;min-width:0;border-collapse:collapse;font-size:.875rem;line-height:1.35;font-variant-numeric:tabular-nums;margin-bottom:12px}
.cs th,.cs td{padding:8px 4px;border-bottom:1px solid var(--line);text-align:right;vertical-align:top;white-space:normal;background:none;color:var(--ink)}.cs th:first-child{text-align:left;padding-left:0}.cs tbody th{font-weight:400}.cs thead th{font-weight:600;color:var(--muted)}
.cs-como p,.cs-como li{max-width:68ch}.cs-como ol,.cs-como ul{margin:10px 0;padding-left:22px}.cs-como li{margin:6px 0}.cs-como details li{padding:3px 0}
.cs th,.cs td{overflow-wrap:anywhere;hyphens:auto}#comparador .crumbs-g a{color:#DDB05A}
@media (max-width:374px){.cs table{font-size:.8125rem}.cs th,.cs td{padding:8px 3px}.cs-c{padding:16px 12px}}
@media (min-width:900px){.cs{grid-template-columns:minmax(0,5fr) minmax(0,7fr);align-items:start}.cs-como{grid-column:1/-1}.cs-c{padding:24px}
 #cs-itens{display:flex;gap:28px}#cs-itens div{display:block}#cs-itens dt{font-size:.9375rem}}
@media print{.cs-comp,.cs-tg,.cs-dica,#cs-barra{display:none}}
</style>
""".replace("POSTO", posto.CSS)


def sinal(v):
    return ("+" if v > 0 else "−" if v < 0 else "") + ("%.1f" % abs(v)).replace(".", ",") + "%"


def carregar():
    d = json.load(io.open(os.path.join(posto.PASTA, "comparador-de-soldo.json"), encoding="utf-8"))
    ids = [p["id"] for p in posto.carregar()["postos"]]
    anos = [a["ano"] for a in d["anos"]]
    if any(set(r["soldo"]) != set(ids) for r in d["reajustes"]):
        raise SystemExit("comparador: há reajuste sem algum posto de postos.json")
    if anos != list(range(anos[0], anos[0] + len(anos))) or d["reajustes"] != sorted(d["reajustes"], key=lambda r: r["desde"]):
        raise SystemExit("comparador: anos ou reajustes fora de ordem")
    if any(not a["ipca_mes"].startswith(str(a["ano"])) or (a["ano"] != anos[-1] and not a["ipca_mes"].endswith("-12")) for a in d["anos"]):
        raise SystemExit("comparador: só o último ano pode ter IPCA parcial")
    # soldo de cada ano: o que valia no mês do IPCA (dezembro; no último ano, o último mês divulgado)
    vigente = [[r for r in d["reajustes"] if r["desde"][:7] <= a["ipca_mes"]][-1]["soldo"] for a in d["anos"]]
    ano, mes = d["anos"][-1]["ipca_mes"].split("-")
    nome = MESES[int(mes) - 1]
    return d, {"anos": anos, "minimo": [a["salario_minimo"] for a in d["anos"]],
               "fator": [round(a["ipca_indice"] / d["ipca_base"]["indice"], 7) for a in d["anos"]],
               "parcial": "" if mes == "12" else nome,
               "soldos": {i: [v[i] for v in vigente] for i in ids}}, "%s de %s" % (nome, ano)


CORPO = """<main id="comparador">
<section class="wrap bz-hero"><nav class="crumbs-g" aria-label="Caminho"><a href="/">Início</a> › @nome@</nav><h1>@nome@</h1><p>Seu soldo acompanhou o salário mínimo e a inflação? Veja de @ini@ a @fim@.</p></section>
<div class="wrap cs">
<section class="cs-c" aria-label="Resultado">
@campo@
<div class="cs-tg" role="group" aria-label="Comparar com"><button type="button" data-visao="minimo" aria-pressed="true">Salário mínimo</button><button type="button" data-visao="ipca" aria-pressed="false">Inflação</button></div>
<noscript><p>Para ver o resultado e o gráfico, ative o JavaScript. A tabela com todos os postos e graduações está no fim da página.</p></noscript>
<div class="cs-res" id="cs-res" aria-live="polite"><p id="cs-rot"></p><p id="cs-pct">&nbsp;</p><p id="cs-txt">&nbsp;</p></div>
<dl id="cs-vs"></dl>
<button class="btn cs-comp" id="cs-comp" type="button"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V3M8 7l4-4 4 4M5 12v8h14v-8"/></svg>Compartilhar resultado</button>
<p id="cs-ok" role="status"></p>
</section>
<section class="cs-c" aria-labelledby="cs-h2">
<h2 id="cs-h2">Ano a ano</h2>
<div id="cs-graf" aria-hidden="true"></div>
<input type="range" id="cs-barra" min="@ini@" max="@fim@" step="1" value="@fim@" aria-label="Ano">
<div class="cs-q"><p id="cs-ano"></p><dl id="cs-itens"></dl></div>
<p class="cs-dica">Toque no gráfico ou arraste a barra para trocar o ano.</p>
<details><summary>Ver a tabela de todos os anos e as fontes</summary><table id="cs-tab"></table>
<p>Soldo: leis e tabelas oficiais. Salário mínimo: leis e decretos de cada ano. Inflação: @ibge@. <a href="#fontes">Ver os links das leis</a></p></details>
</section>
<section class="cs-c cs-como">
<h2>Como a conta é feita</h2>
<h3>Salário mínimo</h3>
<p>Dividimos o soldo pelo salário mínimo do mesmo mês. O resultado mostra quantos salários mínimos o soldo valia em cada ano.</p>
<h3>Inflação</h3>
<p>Corrigimos o soldo de @ini@ pelo IPCA, o índice oficial de inflação, calculado pelo IBGE, e comparamos com o soldo de cada ano. De janeiro de @ini@ a @ate@, os preços subiram @alta@%.</p>
<h3>O que levar em conta</h3>
<ul><li>O soldo é só a parte básica da remuneração. A conta não inclui adicionais, como o militar e o de habilitação, nem descontos.</li><li>No gráfico, cada ano mostra os valores de dezembro.@parcial@</li></ul>
<details><summary>Todos os postos e graduações</summary><table><thead><tr><th scope="col">Posto ou graduação</th><th scope="col">Mínimos em @ini@</th><th scope="col">Mínimos em @fim@</th><th scope="col">Soldo x inflação</th></tr></thead><tbody>@linhas@</tbody></table></details>
<div id="fontes"><details open><summary>Leis do soldo</summary><ul>@normas@</ul></details>
<details><summary>Leis e decretos do salário mínimo</summary><ul>@minimos@</ul></details></div>
<p class="cs-dica">Inflação: @ibge@. Dados conferidos em @data@.</p>
</section>
</div>
</main>"""


def corpo(d, c, ate):
    ini, fim = c["anos"][0], c["anos"][-1]
    linhas = ""
    for p in posto.carregar()["postos"]:
        s = c["soldos"][p["id"]]
        linhas += '<tr><th scope="row">%s</th><td>%s</td><td>%s</td><td>%s</td></tr>' % (
            e(p["nome"]), moeda(s[0] / c["minimo"][0]), moeda(s[-1] / c["minimo"][-1]), sinal(round((s[-1] / (s[0] * c["fator"][-1]) - 1) * 100, 1)))
    normas = d["normas"].values() if isinstance(d["normas"], dict) else d["normas"]
    campos = {
        "nome": NOME, "ini": ini, "fim": fim, "campo": posto.campo(), "ate": ate, "linhas": linhas,
        "alta": ("%.1f" % ((c["fator"][-1] - 1) * 100)).replace(".", ","),
        "parcial": " Os de %d usam a inflação até %s." % (fim, c["parcial"]) if c["parcial"] else "",
        "normas": "".join("<li>%s</li>" % link(n["url"], n["norma"]) for n in normas),
        "minimos": "".join("<li>%d: R$ %s, %s</li>" % (a["ano"], moeda(a["salario_minimo"]), link(a["url"], a["norma"])) for a in d["anos"]),
        "ibge": link(d["ipca_fonte"]["url"], d["ipca_fonte"]["nome"]), "data": "/".join(reversed(d["atualizado_em"].split("-")))}
    return re.sub(r"@(\w+)@", lambda m: str(campos[m.group(1)]), CORPO)


def gerar(g, destino):
    d, c, ate = carregar()
    pagina(g, destino, CAMINHO, NOME, "salário mínimo e inflação", DESCRICAO, d["atualizado_em"], ESTILO, corpo(d, c, ate), "cs-dados", c, "comparador-de-soldo.js")
    print("comparador de soldo: %d postos, %d anos, IPCA até %s" % (len(c["soldos"]), len(c["anos"]), ate))
