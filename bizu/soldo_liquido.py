#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Soldo Líquido (/soldo-liquido). Chamado por: gerar_bizu.py site --soldo-liquido

No site e, a partir da 1.2, no app. Com a opção entram a página, a linha no sitemap e o ícone na grade "Ferramentas" (icones.py).
Números em bizu/ferramentas/soldo-liquido.json; a conta é feita no navegador (bizu/ferramentas/soldo-liquido.js).
Moldura: ferramenta.py. Visual: o do Comparador de Soldo mais o bloco abaixo. Teste: bizu/testes/soldo-liquido.test.mjs.
"""
import io
import json
import os
import re

import comparador_soldo
import posto
from ferramenta import e, link, moeda, pagina

CAMINHO = "/soldo-liquido"
NOME = "Soldo Líquido"
DESCRICAO = "Escolha o posto ou a graduação e calcule quanto cai na conta depois da pensão militar, do fundo de saúde e do Imposto de Renda."

ESTILO = comparador_soldo.ESTILO + """<style id="css-liquido">#soldo-liquido .crumbs-g a{color:#DDB05A}
.sl-f{margin-top:16px}.sl-f>label{display:block;margin-bottom:6px;font-weight:600}.sl-f>p{margin:6px 0 0;font-size:.9375rem;line-height:1.4;color:var(--muted)}
.cs td{white-space:nowrap}.cs thead th{overflow-wrap:normal;word-break:normal}.sl-f .bz-posto-l{font-weight:400}.sl-f input[type=text]{display:block;width:100%;min-height:50px;padding:10px 12px;font:400 1rem/1.3 var(--body);color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:var(--r)}
.sl-f input[aria-invalid=true]{border-color:var(--warn)}#soldo-liquido #sl-saude-e,#soldo-liquido .sl-e{color:var(--warn);font-weight:600}#sl-saude-e:empty,#sl-falta:empty,.sl-e:empty{display:none}
.sl-m{display:flex;align-items:center;gap:12px;min-height:48px;margin-top:10px;cursor:pointer}.sl-m input{flex:none;width:22px;height:22px;margin:0;accent-color:var(--brand)}
#soldo-liquido [hidden]{display:none}#sl-form details{margin-top:18px}#sl-form details .sl-f:first-of-type{margin-top:4px}
#sl-val{font:700 clamp(2.3rem,10vw,3.1rem)/1.02 var(--display);color:var(--accent);margin:4px 0 8px;font-variant-numeric:tabular-nums}
.sl-res p{margin:0}#sl-rot{color:var(--muted)}#sl-falta{margin-top:10px;padding:10px 12px;border-left:4px solid var(--corr);background:var(--bg);font-size:.9375rem;line-height:1.4}
.sl-bar{height:14px;margin:14px 0 8px;border-radius:7px;overflow:hidden;background:var(--corr)}.sl-bar i{display:block;height:100%;background:var(--soldo);border-right:2px solid var(--surface)}
.sl-l{margin:0}.sl-l div{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:9px 0;border-bottom:1px solid var(--line)}.sl-l dt{min-width:0}.sl-l dt small{color:var(--muted);font-size:.875rem;white-space:nowrap}
.sl-l dd{margin:0;white-space:nowrap;font-variant-numeric:tabular-nums}.sl-l .tot{font-weight:700}.sl-l .tot:last-child{border-bottom:0}
@media print{#sl-form details:not([open]){display:none}}
</style>
"""


def carregar():
    d = json.load(io.open(os.path.join(posto.PASTA, "soldo-liquido.json"), encoding="utf-8"))
    ids = [p["id"] for p in posto.carregar()["postos"]]
    usados = d["sem_fundo_saude"] + list(d["casos_especiais"]) + d["representacao"]["sempre"]
    if sorted(d["postos"]) != sorted(ids) or not set(usados) <= set(ids):
        raise SystemExit("soldo líquido: os postos não batem com postos.json")
    faixas = [f[0] for f in d["ir"]["faixas"]]
    if faixas[-1] is not None or faixas[:-1] != sorted(faixas[:-1]):
        raise SystemExit("soldo líquido: faixas do IR fora de ordem (a última tem limite null)")
    return d


def opcoes(itens):
    return "".join('<option value="%s">%s</option>' % (e(str(v)), e(str(t))) for v, t in itens)


def campo(ident, rotulo, itens, ajuda=""):
    return '<div class="sl-f"><label for="%s">%s</label><select class="bz-posto-l" id="%s">%s</select>%s</div>' % (
        ident, e(rotulo), ident, opcoes(itens), "<p>%s</p>" % e(ajuda) if ajuda else "")


def com_pct(lista):
    return [(v, "%s (%d%%)" % (t, p) if p else t) for v, t, p in lista]


CORPO = """<main id="soldo-liquido">
<section class="wrap bz-hero"><nav class="crumbs-g" aria-label="Caminho"><a href="/">Início</a> › @nome@</nav><h1>@nome@</h1><p>Quanto cai na conta depois da pensão militar, do fundo de saúde e do Imposto de Renda. Valores de @ano@.</p></section>
<div class="wrap cs">
<form class="cs-c" id="sl-form" aria-label="Seus dados" autocomplete="off">
@posto@
<label class="sl-m" id="sl-esp-l" hidden><input type="checkbox" id="sl-esp"><span id="sl-esp-t"></span></label>
@hab@
<div class="sl-f" id="sl-saude-c"><label for="sl-saude">Fundo de saúde (%)</label><input type="text" id="sl-saude" inputmode="decimal" maxlength="5" placeholder="De 0 a @teto@" aria-describedby="sl-saude-a sl-saude-e"><p id="sl-saude-a">É o desconto do FUSEx, do FUSMA ou da FAB. Use o percentual do seu contracheque, já com os dependentes. Se não paga, digite 0.</p><p id="sl-saude-e" role="alert"></p></div>
<div class="sl-f" id="sl-sem-saude" hidden><p>No serviço militar obrigatório não há desconto do fundo de saúde.</p></div>
@dep@
<div class="sl-f"><label for="sl-alim">Pensão alimentícia (R$ por mês)</label><input type="text" id="sl-alim" inputmode="decimal" maxlength="12" placeholder="0,00" aria-describedby="sl-alim-a sl-alim-e"><p id="sl-alim-a">@alim@</p><p id="sl-alim-e" class="sl-e" role="alert"></p></div>
<details><summary>Outros adicionais</summary>
<label class="sl-m" id="sl-rep-l"><input type="checkbox" id="sl-rep"><span>Exerço cargo de comando, direção ou chefia (@rep@%)</span></label>
@loc@
@org@
@per@
@anos@
<label class="sl-m"><input type="checkbox" id="sl-opc"><span>Pago a parte opcional da pensão militar (@opc@%)</span></label>
</details>
</form>
<section class="cs-c" aria-label="Resultado">
<noscript><p>Para ver o resultado, ative o JavaScript.</p></noscript>
<div class="sl-res" aria-live="polite" aria-atomic="true"><p id="sl-rot">Líquido estimado por mês</p><p id="sl-val">&nbsp;</p><p id="sl-falta"></p></div>
<div class="sl-bar" aria-hidden="true"><i id="sl-cheio"></i></div><p class="cs-dica" id="sl-cem"></p>
<h3>O que entra</h3><dl class="sl-l" id="sl-ganhos"></dl>
<h3>O que sai</h3><dl class="sl-l" id="sl-desc"></dl>
<details><summary>Ver a conta do Imposto de Renda</summary><dl class="sl-l" id="sl-ir"></dl></details>
<button class="btn cs-comp" id="sl-comp" type="button"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V3M8 7l4-4 4 4M5 12v8h14v-8"/></svg>Compartilhar resultado</button>
<p id="cs-ok" role="status"></p>
</section>
<section class="cs-c cs-como">
<h2>Como a conta é feita</h2>
<ol><li><strong>Bruto:</strong> o soldo mais os adicionais. Cada adicional é um percentual do soldo.</li>
<li><strong>Pensão militar:</strong> @pensao@% do soldo e dos adicionais. A localidade especial e a representação ficam fora dessa base.</li>
<li><strong>Fundo de saúde:</strong> o percentual que você informou, sobre a mesma base. O limite é @teto@%.</li>
<li><strong>Imposto de Renda:</strong> do bruto sai o que for maior: a pensão militar mais R$ @dependente@ por dependente e a pensão alimentícia, ou o desconto simplificado de R$ @simples@. Sobre o resto vale a tabela de @ano@ e a redução da Lei 15.270.</li>
<li><strong>Líquido:</strong> o bruto menos a pensão militar, o fundo de saúde, o imposto e a pensão alimentícia.</li></ol>
<h3>O que levar em conta</h3>
<ul><li>O resultado é uma estimativa. Vale o que está no seu contracheque.</li>
<li>Se o total do mês fica abaixo do salário mínimo (R$ @minimo@), a lei manda completar a diferença. Aqui a pensão não é cobrada sobre esse complemento. Confira no seu contracheque.</li>
<li>O fundo de saúde não é abatido no Imposto de Renda, porque não está na lista de deduções mensais da lei.</li>
<li>A localidade especial e a representação entram no cálculo do imposto.</li>
<li>O adicional de habilitação vale para qualquer posto ou graduação, pelo curso concluído com aproveitamento. Marque o que consta no seu contracheque.</li>
<li>Não entram: 13º, férias, auxílios, ajuda de custo, gratificação de 2% por dia de viagem, instrução ou emprego operacional e empréstimos.</li>
<li>O que você digita fica no seu aparelho.</li></ul>
<details><summary>Soldo e percentuais de cada posto e graduação</summary><table><thead><tr><th scope="col">Posto ou graduação</th><th scope="col">Soldo (R$)</th><th scope="col">Militar</th><th scope="col">Disponi&shy;bilidade</th></tr></thead><tbody>@linhas@</tbody></table></details>
<details><summary>Leis e tabelas usadas</summary><ul>@fontes@</ul></details>
<p class="cs-dica">Dados conferidos em @data@.</p>
</section>
</div>
</main>"""


def numero(v):
    return ("%g" % v).replace(".", ",")


def corpo(d):
    linhas = "".join('<tr><th scope="row">%s</th><td>%s</td><td>%s%%</td><td>%s%%</td></tr>' % (
        e(p["nome"]), moeda(d["postos"][p["id"]]["soldo"]), d["postos"][p["id"]]["militar"], d["postos"][p["id"]]["disponibilidade"])
        for p in posto.carregar()["postos"])
    campos = {
        "nome": NOME, "ano": d["vigencia"], "posto": posto.campo(), "linhas": linhas,
        "hab": campo("sl-hab", "Adicional de habilitação", [("", "Selecione")] + com_pct(d["habilitacao"]), "É o adicional do curso. Vale o maior que você recebe."),
        "dep": campo("sl-dep", "Dependentes no Imposto de Renda", [(n, "Nenhum" if not n else n) for n in range(11)]),
        "loc": campo("sl-loc", "Localidade especial", com_pct(d["localidade"])),
        "org": campo("sl-org", "Compensação orgânica", com_pct(d["organica"])),
        "per": campo("sl-per", "Adicional de permanência", [(p, "%d%%" % p if p else "Não recebo") for p in d["permanencia"]]),
        "anos": campo("sl-anos", "Anos de serviço até 29/12/2000", [(n, "Nenhum" if not n else n) for n in range(21)],
                      "Vale 1% por ano. Não soma com a disponibilidade: entra o maior dos dois."),
        "alim": e(d["pensao_alimenticia_aviso"]), "rep": numero(d["representacao"]["percentual"]), "opc": numero(d["pensao"]["opcional"]), "pensao": numero(d["pensao"]["aliquota"]),
        "teto": numero(d["fundo_saude_maximo"]), "dependente": moeda(d["ir"]["dependente"]), "simples": moeda(d["ir"]["simplificado"]), "minimo": moeda(d["salario_minimo"]),
        "fontes": "".join("<li>%s: %s</li>" % (e(o), link(u, n)) for o, n, u in d["fontes"]), "data": "/".join(reversed(d["atualizado_em"].split("-")))}
    return re.sub(r"@(\w+)@", lambda m: str(campos[m.group(1)]), CORPO)


def gerar(g, destino):
    d = carregar()
    dados = {k: v for k, v in d.items() if k not in ("leia", "atualizado_em", "vigencia", "fontes", "pensao_alimenticia_aviso")}
    pagina(g, destino, CAMINHO, NOME, "calcule o do seu posto", DESCRICAO, d["atualizado_em"], ESTILO, corpo(d), "sl-dados", dados, "soldo-liquido.js")
    print("soldo líquido: %d postos, valores de %d" % (len(d["postos"]), d["vigencia"]))
