#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Teste Físico Militar (/teste-fisico): Exército e Aeronáutica; Marinha aguarda a norma. Chamado por: gerar_bizu.py site --teste-fisico

No site e, a partir da 1.2, no app. Com a opção entram a página, a linha no sitemap e o ícone na grade "Ferramentas" (icones.py).
Tabelas em bizu/ferramentas/teste-fisico.json (Portaria EME/C Ex nº 850/2022, anexos A a D, conferidas em 12/12/2026);
Aeronáutica: chave "aeronautica" do mesmo JSON (NSCA 54-3/2026, anexos IV e VI, conferidos em 15/12/2026).
o conceito é calculado no navegador (bizu/ferramentas/teste-fisico.js; a conta da Aeronáutica em teste-fisico-fab.js). Moldura: ferramenta.py. Visual: o do Comparador de Soldo.
Teste: bizu/testes/teste-fisico.test.mjs (os casos de teste vêm do próprio JSON).
"""
import io
import json
import os
import re

import comparador_soldo
import posto
from ferramenta import e, link, pagina

CAMINHO = "/teste-fisico"
NOME = "Teste Físico Militar"
DESCRICAO = ("Digite seus resultados no teste físico do Exército (TAF) ou da Aeronáutica (TACF) e veja o conceito de cada "
             "prova e o resultado global, pelas tabelas da Portaria EME/C Ex nº 850/2022 e da NSCA 54-3/2026.")
NIVEIS = ["I", "R", "B", "MB", "E"]
PROVAS = ["corrida_12min_m", "flexao_bracos", "abdominal_supra", "barra_fixa", "ppm"]

ESTILO = comparador_soldo.ESTILO + """<style id="css-fisico">#teste-fisico .crumbs-g a{color:#DDB05A}#teste-fisico [hidden]{display:none}
.tf-f{margin-top:16px}.tf-f>label{display:block;margin-bottom:6px;font-weight:600}.tf-f>p{margin:6px 0 0;font-size:.9375rem;line-height:1.4;color:var(--muted)}
.tf-f .bz-posto-l{font-weight:400}.tf-f input[type=text]{display:block;width:100%;min-height:50px;padding:10px 12px;font:400 1rem/1.3 var(--body);color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:var(--r)}
.tf-f input[aria-invalid=true]{border-color:var(--warn)}.tf-e{color:var(--warn)!important;font-weight:600}.tf-e:empty{display:none}
#tf-form .cs-tg{margin-top:0}.tf-g{margin:0;padding:0;border:0;min-width:0}.tf-g legend{padding:0;margin-bottom:6px;font-weight:600}
.tf-m{display:flex;align-items:flex-start;gap:12px;min-height:48px;margin-top:16px;cursor:pointer}.tf-m input{flex:none;width:22px;height:22px;margin:1px 0 0;accent-color:var(--brand)}.tf-m small{display:block;margin-top:4px;color:var(--muted);font-size:.9375rem;line-height:1.4}
#tf-form h3,#tf-provas-t{margin-top:24px}.tf-aviso{margin-top:12px;padding:10px 12px;border-left:4px solid var(--corr);background:var(--bg);font-size:.9375rem;line-height:1.4}.tf-aviso:empty{display:none}
.tf-res{--cor:var(--muted);border-left:4px solid var(--cor);padding-left:14px}.tf-res.s{--cor:var(--accent)}.tf-res.ns{--cor:var(--warn)}
.tf-res p{margin:0}#tf-rot{color:var(--muted)}#tf-glob{font:700 clamp(2.1rem,9vw,2.9rem)/1.05 var(--display);color:var(--ink);margin:4px 0 6px}
#tf-suf{font-weight:700;font-size:1.1875rem;color:var(--cor)}
.tf-l{margin:14px 0 0;border-top:1px solid var(--line)}.tf-l div{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid var(--line)}
.tf-l dt{min-width:0}.tf-l dt small{display:block;color:var(--muted);font-size:.875rem;font-variant-numeric:tabular-nums}.tf-l dd{margin:0;display:flex;align-items:center;gap:8px;white-space:nowrap}
.tf-c{font-weight:700}.tf-s{display:inline-block;min-width:40px;padding:3px 8px;border-radius:999px;border:1.5px solid currentColor;text-align:center;font-weight:700;font-size:.875rem}
.tf-s.s{color:var(--accent)}.tf-s.ns{color:var(--warn)}.tf-s.f{color:var(--muted);border-style:dashed;font-weight:400}
#teste-fisico .cs table .tf-min{font-weight:700}#teste-fisico #tf-tab td{white-space:nowrap}#teste-fisico #tf-tab td.tf-so{white-space:normal;text-align:left}
#teste-fisico .cs-como table th,#teste-fisico .cs-como table td{text-align:left;vertical-align:top}
#teste-fisico .cs-como table th:first-child,#teste-fisico .cs-como table td:last-child,#teste-fisico .cs-como thead th:last-child{white-space:nowrap}
#teste-fisico .cs-como table td:nth-child(2){padding-right:12px}
#tf-forca{grid-template-columns:repeat(3,1fr)}#tf-forca button{padding:0 4px}.tf-l dd .tf-s.i{color:var(--warn)}#tf-grau{margin-top:4px;color:var(--muted)}#tf-grau:empty{display:none}
@media print{.cs-comp{display:none}}
</style>
"""


def carregar():
    d = json.load(io.open(os.path.join(posto.PASTA, "teste-fisico.json"), encoding="utf-8"))
    for t in d["tabelas"]:
        for prova, linhas in t["provas"].items():
            if prova not in PROVAS:
                raise SystemExit("teste físico: prova desconhecida %s" % prova)
            idade = linhas[0]["idade_de"]
            for r in linhas:
                if r["idade_de"] != idade or r["idade_ate"] < r["idade_de"]:
                    raise SystemExit("teste físico: faixas de idade com buraco (%s, %s)" % (t["anexo"], prova))
                idade = r["idade_ate"] + 1
                if "I_ate" in r:
                    lim = [r["I_ate"]] + [x for n in NIVEIS[1:4] for x in r[n]] + [r["E_a_partir"]]
                    pares = [(lim[i], lim[i + 1]) for i in range(0, len(lim) - 1, 2)]
                    if any(b != a + 1 for a, b in pares) or any(r[n][0] > r[n][1] for n in NIVEIS[1:4]):
                        raise SystemExit("teste físico: índices fora de ordem (%s, %s, %d)" % (t["anexo"], prova, r["idade_de"]))
    return d


CORPO = """<main id="teste-fisico">
<section class="wrap bz-hero"><nav class="crumbs-g" aria-label="Caminho"><a href="/">Início</a> › @nome@</nav><h1>@nome@</h1><p>Digite seus resultados e veja o conceito de cada prova e o resultado global. Vale para o teste periódico de quem já serve (TAF no Exército, TACF na Aeronáutica), não para o exame físico de concurso.</p></section>
<div class="wrap cs">
<form class="cs-c" id="tf-form" aria-label="Seus dados" autocomplete="off" novalidate>
<fieldset class="tf-g"><legend>Força</legend><div class="cs-tg" id="tf-forca"><button type="button" data-v="exercito" aria-pressed="true">Exército</button><button type="button" data-v="aeronautica" aria-pressed="false">Aeronáutica</button><button type="button" data-v="marinha" aria-pressed="false">Marinha</button></div></fieldset>
<p class="tf-aviso" id="tf-mb" hidden>Marinha: em breve. As tabelas do teste anual entram aqui quando a norma (CGCFN-108) estiver publicada em fonte oficial aberta.</p>
<div id="tf-corpo">
<fieldset class="tf-g tf-f"><legend>Sexo</legend><div class="cs-tg" id="tf-sexo"><button type="button" data-v="masculino" aria-pressed="true">Masculino</button><button type="button" data-v="feminino" aria-pressed="false">Feminino</button></div></fieldset>
<div class="tf-f"><label for="tf-idade">Idade</label><input type="text" id="tf-idade" inputmode="numeric" maxlength="2" placeholder="De 18 a 65" aria-describedby="tf-idade-a tf-idade-e"><p id="tf-idade-a">A norma não diz se vale a idade no dia do teste ou no ano. Na dúvida, confirme na sua unidade.</p><p class="tf-e" id="tf-idade-e" role="alert"></p></div>
<div id="tf-eb">
<div class="tf-f"><label for="tf-linha">Linha</label><select class="bz-posto-l" id="tf-linha"><option value="LEMB">Bélica</option><option value="LEMS_LEMC_LEMCT">Saúde, complementar ou científico-tecnológica</option></select></div>
<div class="tf-f" id="tf-pad-c"><label for="tf-pad">Padrão</label><select class="bz-posto-l" id="tf-pad" aria-describedby="tf-pad-a">@padroes@</select><p id="tf-pad-a"></p></div>
<label class="tf-m" id="tf-pista-l"><input type="checkbox" id="tf-pista" checked><span>Faço a pista de obstáculos (PPM)<small>Vale na linha bélica, no PAD e no PED, de 18 a 39 anos: até capitão (exceto QAO) e até 2º sargento (exceto QE).</small></span></label>
</div>
<div id="tf-fab" hidden>
<div class="tf-f"><label for="tf-est">Estatura (cm)</label><input type="text" id="tf-est" inputmode="numeric" maxlength="3" placeholder="Como 175" aria-describedby="tf-est-a tf-est-e"><p id="tf-est-a">A tabela da cintura muda com a estatura.</p><p class="tf-e" id="tf-est-e" role="alert"></p></div>
<label class="tf-m" id="tf-joe-l" hidden><input type="checkbox" id="tf-joe"><span>Faço a flexão com apoio dos joelhos<small>Só na transição do art. 109: até 6 meses depois de um curso de formação de até 180 dias, para quem entrou por admissão ou seleção. Essa flexão não tem tabela de pontos: aparece só o conceito.</small></span></label>
</div>
<h3 id="tf-provas-t">Seus resultados</h3>
<p class="tf-aviso" id="tf-sem"></p>
<div id="tf-eb-c">@campos@</div>
<div id="tf-fab-c" hidden>@campos_fab@<p class="cs-dica">Com dispensa médica ou da Junta de Saúde, a corrida vira andar de 4,8 km (art. 102). Essa troca não é calculada aqui; confira com a sua unidade.</p></div>
</div>
</form>
<section class="cs-c" aria-label="Resultado">
<noscript><p>Para ver o resultado, ative o JavaScript.</p></noscript>
<div class="tf-res" id="tf-res" aria-live="polite" aria-atomic="true"><p id="tf-rot">Conceito global</p><p id="tf-glob">&nbsp;</p><p id="tf-suf"></p><p id="tf-grau"></p></div>
<p class="tf-aviso" id="tf-falta"></p>
<dl class="tf-l" id="tf-lista"></dl>
<details id="tf-tab-d"><summary>Índices da sua faixa de idade</summary><div id="tf-tab"></div></details>
<button class="btn cs-comp" id="tf-comp" type="button"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V3M8 7l4-4 4 4M5 12v8h14v-8"/></svg>Compartilhar resultado</button>
<p id="cs-ok" role="status"></p>
</section>
<section class="cs-c cs-como">
<div id="tf-como-eb">
<h2>Como o resultado sai no Exército</h2>
<ol><li><strong>Conceito de cada prova:</strong> o resultado é comparado com a tabela do seu sexo, da sua linha e da sua faixa de idade: Insuficiente (I), Regular (R), Bom (B), Muito Bom (MB) ou Excelente (E).</li>
<li><strong>Suficiência de cada prova:</strong> é suficiente (S) quem chega ao mínimo do seu padrão; abaixo dele, não suficiente (NS).</li>
<li><strong>Conceito global:</strong> o menor conceito entre as provas (item 3.3.3).</li>
<li><strong>Suficiência global:</strong> um NS em qualquer prova deixa o resultado global NS (item 3.2.11).</li></ol>
<table><thead><tr><th scope="col">Padrão</th><th scope="col">Quem</th><th scope="col">Mínimo</th></tr></thead><tbody>
<tr><th scope="row">PBD</th><td>Todos os militares</td><td>Regular</td></tr>
<tr><th scope="row">PAD</th><td>Unidade operativa (exceto no 1º teste na unidade, na volta de licença e músicos)</td><td>Bom</td></tr>
<tr><th scope="row">PED</th><td>Força de emprego estratégico da linha bélica</td><td>Muito Bom</td></tr></tbody></table>
<h3>Regras de idade e de linha</h3>
<ul><li>A partir de 50 anos vale só a suficiência, com um mínimo fixo por prova. Não há conceito (item 3.2.4).</li>
<li>Barra fixa: só na linha bélica. Tem conceito até 39 anos; de 40 a 49, só suficiência; a partir de 50, não há (itens 3.4.1 e 3.8.7). De 40 a 49 anos, as mulheres fazem a sustentação na barra, em segundos.</li>
<li>Pista de obstáculos (PPM, 500 m e 20 obstáculos): só na linha bélica, no PAD e no PED, de 18 a 39 anos, até capitão (exceto QAO) e até 2º sargento (exceto QE). Vale só a suficiência: terminar dentro do tempo máximo (itens 3.4.1 e 3.9.11).</li>
<li>Abdominal supra: no máximo 3 minutos (item 3.7.1).</li>
<li>Épocas: abril, julho e novembro nas organizações que não formam recrutas (item 3.1.6).</li></ul>
<h3>Consulte sua unidade</h3>
<ul><li>TAF alternativo, para quem tem restrição de saúde.</li><li>Gestantes e militares de licença (capítulo IV da diretriz).</li>
<li>Cadetes e alunos, que seguem portaria própria.</li></ul>
</div>
<div id="tf-como-fab" hidden>
<h2>Como o resultado sai na Aeronáutica</h2>
<ol><li><strong>Conceito de cada prova:</strong> Insatisfatório (I), Satisfatório (S), Bom (B), Muito Bom (MB) ou Excelente (E), pelo Anexo IV. A cintura vai pela estatura; as outras provas, pela idade.</li>
<li><strong>Pontos:</strong> cada prova vale pontos pelo Anexo VI: cintura até 30, flexão de braços até 10, flexão do tronco até 10 e corrida até 50 (arts. 31 e 32).</li>
<li><strong>Grau final:</strong> a soma dos pontos, de 0 a 100.</li>
<li><strong>Apto:</strong> grau final 20 ou mais e nenhuma prova Insatisfatória. Um I reprova, mesmo com grau alto (arts. 30, 33, 35 e 36).</li>
<li><strong>Conceito global:</strong> pelo grau final: S de 20 a 39,9; B de 40 a 69,9; MB de 70 a 89,9; E de 90 a 100 (art. 41).</li></ol>
<h3>Regras das provas</h3>
<ul><li>Flexão de braços sem limite de tempo; flexão do tronco sobre as coxas em 1 minuto; corrida de 12 minutos.</li>
<li>A cintura é anotada de 0,5 em 0,5 cm e a corrida de 10 em 10 m.</li>
<li>Desde o 1º TACF de 2026, a flexão feminina é sem apoio dos joelhos (art. 108). Com joelhos, só na transição do art. 109.</li>
<li>Épocas: 1º TACF em fevereiro ou março e 2º em setembro ou outubro (art. 25).</li>
<li>Cadetes, alunos e estagiários seguem o plano de avaliação da escola (art. 26).</li></ul>
</div>
<h3>O que levar em conta</h3>
<ul><li>Marinha: as tabelas entram quando a norma do teste anual estiver publicada em fonte oficial aberta.</li>
<li>Vale o resultado lançado pela sua unidade.</li>
<li>O que você digita fica no seu aparelho.</li></ul>
<h3>Norma e tabelas usadas</h3><ul>
<li>@norma@ (@pub@, em vigor desde @vigor@): @pagina@ e @pdf@.</li>
<li>Tabelas: anexo A (masculino, linha bélica), anexo B (feminino, linha bélica), anexo C (masculino, saúde, complementar e científico-tecnológica) e anexo D (feminino, saúde, complementar e científico-tecnológica).</li>
<li>Aeronáutica: @fab_norma@ (@fab_pub@): @fab_pagina@ e @fab_pdf@. Índices no Anexo IV e pontos no Anexo VI.</li></ul>
<p class="cs-dica">Tabelas conferidas com os PDFs oficiais em @data@.</p>
</section>
</div>
</main>"""

CAMPOS_FAB = [("cintura_cm", "Cintura (cm)", "Como 88,5", 5, "decimal"),
              ("flexao_bracos", "Flexão de braços", "Repetições", 3, "numeric"),
              ("abdominal", "Flexão do tronco sobre as coxas (1 minuto)", "Repetições", 3, "numeric"),
              ("corrida_12min_m", "Corrida de 12 minutos", "Distância em metros", 4, "numeric")]

CAMPOS = [("corrida_12min_m", "Corrida de 12 minutos", "Distância em metros", 4),
          ("flexao_bracos", "Flexão de braços", "Repetições", 3),
          ("abdominal_supra", "Abdominal supra", "Repetições", 3),
          ("barra_fixa", "Barra fixa", "Repetições", 3),
          ("ppm", "Pista de obstáculos (PPM)", "Tempo, como 5:30", 5)]


def corpo(d):
    n = d["norma_exercito"]
    campos = "".join(
        '<div class="tf-f" id="tf-c-{i}"><label for="tf-{i}" id="tf-r-{i}">{r}</label><input type="text" id="tf-{i}" inputmode="{m}" maxlength="{x}" '
        'placeholder="{p}" aria-describedby="tf-e-{i}"><p class="tf-e" id="tf-e-{i}" role="alert"></p></div>'.format(
            i=i, r=e(r), p=e(p), x=x, m="decimal" if i == "ppm" else "numeric") for i, r, p, x in CAMPOS)
    campos_fab = "".join(
        '<div class="tf-f"><label for="tf-a-{i}">{r}</label><input type="text" id="tf-a-{i}" inputmode="{m}" maxlength="{x}" '
        'placeholder="{p}" aria-describedby="tf-ae-{i}"><p class="tf-e" id="tf-ae-{i}" role="alert"></p></div>'.format(
            i=i, r=e(r), p=e(p), x=x, m=m) for i, r, p, x, m in CAMPOS_FAB)
    a = d["aeronautica"]["norma"]
    padroes = "".join('<option value="%s">%s</option>' % (v, e(t)) for v, t in (
        ("PBD", "PBD: todos os militares"), ("PAD", "PAD: unidade operativa"), ("PED", "PED: emprego estratégico")))
    campos = {"nome": NOME, "campos": campos, "padroes": padroes, "norma": e(n["nome"]), "pub": e(n["publicacao"]), "vigor": e(n["vigor"]),
              "pagina": link(n["url"], "página no Exército"), "pdf": link(n["pdf"], "PDF oficial"), "campos_fab": campos_fab,
              "fab_norma": e(a["nome"].split(",")[0] + ", " + a["nome"].split(", aprovada pela ")[1]), "fab_pub": e("publicada no " + a["publicacao"]),
              "fab_pagina": link(a["url"], "página no SISLAER"), "fab_pdf": link(a["pdf"], "PDF oficial"),
              "data": "/".join(reversed(d["atualizado_em"].split("-")))}
    return re.sub(r"@(\w+)@", lambda m: str(campos[m.group(1)]), CORPO)


def gerar(g, destino):
    d = carregar()
    a = d["aeronautica"]
    so4 = lambda p: {k: v for k, v in p.items() if k != "andar_4800m"}  # andar 4,8 km: só com dispensa médica, fica fora
    fab = {"conceitos": a["conceitos"], "tabelas": {t["sexo"]: so4(t["provas"]) for t in a["tabelas"]},
           "pontos": {s: so4(a["pontos"][s]) for s in ("masculino", "feminino")}}
    dados = {"tabelas": [{"sexo": t["sexo"], "linha": t["linha"], "provas": t["provas"]} for t in d["tabelas"]], "conceitos": d["conceitos"], "fab": fab}
    pagina(g, destino, CAMINHO, NOME, "veja o seu conceito", DESCRICAO, d["atualizado_em"], ESTILO, corpo(d), "tf-dados", dados,
           ["teste-fisico-fab.js", "teste-fisico.js"], com_posto=False)
    print("teste físico: %d tabelas do Exército (anexos %s) e Aeronáutica (NSCA 54-3)" % (len(d["tabelas"]), ", ".join(t["anexo"] for t in d["tabelas"])))
