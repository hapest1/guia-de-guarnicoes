#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cinco calculadoras de carreira. Chamado por: gerar_bizu.py site --calculadoras

/previsao-de-reserva, /diarias, /compensacao-do-temporario, /gratificacao-de-representacao e /verbas-da-inatividade.
No site e, a partir da 1.2, no app. Com a opção entram as páginas, as linhas no sitemap e os ícones na grade (icones.py).
Números em bizu/ferramentas/<ferramenta>.json, copiados da pesquisa (Shared/guiadeguarnicoes/ferramentas-calculo, 04 a 08);
soldos e adicionais vêm de soldo-liquido.json. A conta é feita no navegador: calc-comum.js mais o .js de cada uma.
Moldura: ferramenta.py. Visual: o do Comparador de Soldo mais o bloco abaixo. Teste: bizu/testes/calculadoras.test.mjs.
"""
import io
import json
import os

import comparador_soldo
import posto
from ferramenta import e, link, moeda, pagina

ESTILO = comparador_soldo.ESTILO + """<style id="css-calc">.calc .crumbs-g a{color:#DDB05A}.calc [hidden]{display:none}
.ca-f{margin-top:16px}.ca-f>label{display:block;margin-bottom:6px;font-weight:600}.ca-f>p{margin:6px 0 0;font-size:.9375rem;line-height:1.4;color:var(--muted)}
.ca-f .bz-posto-l{font-weight:400}.ca-f input[type=text],.ca-f input[type=date]{display:block;width:100%;min-height:50px;padding:10px 12px;font:400 1rem/1.3 var(--body);color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:var(--r)}
.ca-f input[type=date]{-webkit-appearance:none;appearance:none;text-align:left}.ca-f input[type=date]::-webkit-date-and-time-value{text-align:left}
.ca-f input[aria-invalid=true]{border-color:var(--warn)}.calc .ca-e{color:var(--warn);font-weight:600}.ca-e:empty{display:none}
.ca-2{display:grid;grid-template-columns:1fr 1fr;gap:0 12px}.ca-2>.ca-f>label{font-weight:400}.ca-2+p{margin:6px 0 0;font-size:.9375rem;line-height:1.4;color:var(--muted)}
.ca-t{margin:16px 0 0;font-weight:600}
.ca-m{display:flex;align-items:flex-start;gap:12px;min-height:48px;margin-top:14px;cursor:pointer}.ca-m input{flex:none;width:22px;height:22px;margin:1px 0 0;accent-color:var(--brand)}.ca-m small{display:block;margin-top:4px;color:var(--muted);font-size:.9375rem;line-height:1.4}
.calc form details{margin-top:18px}.calc form details .ca-f:first-of-type{margin-top:4px}
.ca-res{border-left:4px solid var(--accent);padding-left:14px}.ca-res p{margin:0}.ca-rot{color:var(--muted)}
.ca-val{font:700 clamp(2.1rem,9vw,2.9rem)/1.05 var(--display);color:var(--accent);margin:4px 0 8px;font-variant-numeric:tabular-nums}
.ca-sub{font-size:.9375rem;line-height:1.4}.ca-sub:empty{display:none}
.ca-aviso{margin:12px 0 0;padding:10px 12px;border-left:4px solid var(--corr);background:var(--bg);font-size:.9375rem;line-height:1.4}.ca-aviso:empty{display:none}
.ca-mais{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px}.ca-mais div{padding:10px 12px;background:var(--bg);border:1px solid var(--line);border-radius:var(--r)}
.ca-mais p{margin:0;font-size:.9375rem;color:var(--muted)}.ca-mais p+p{margin-top:2px;font:700 1.25rem/1.2 var(--display);color:var(--ink);font-variant-numeric:tabular-nums}
.ca-l{margin:16px 0 0;border-top:1px solid var(--line)}.ca-l div{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:9px 0;border-bottom:1px solid var(--line)}.ca-l dt{min-width:0}
.ca-l dd{margin:0;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}.ca-l .tot{font-weight:700}
.calc .cs-como table th,.calc .cs-como table td{text-align:left}.calc .cs-como table td:not(:first-child),.calc .cs-como thead th:not(:first-child){text-align:right;white-space:nowrap}.calc .cs-como thead th:not(:first-child){white-space:normal;hyphens:auto}.calc .cs-como table th[scope=row]{overflow-wrap:anywhere}
@media (max-width:374px){.ca-mais{grid-template-columns:1fr}}
@media print{.calc form details:not([open]){display:none}}
</style>
"""

BOTAO = ('<button class="btn cs-comp" id="%s-comp" type="button"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" '
         'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V3M8 7l4-4 4 4M5 12v8h14v-8"/></svg>'
         'Compartilhar resultado</button>\n<p id="cs-ok" role="status"></p>')


def ler(nome):
    return json.load(io.open(os.path.join(posto.PASTA, nome), encoding="utf-8"))


def constantes(d):
    return {c["nome"]: c["valor"] for c in d["constantes"]}


def data_br(iso):
    return "/".join(reversed(iso.split("-")))


def opcoes(itens, marcado=None):
    return "".join('<option value="%s"%s>%s</option>' % (e(str(v)), " selected" if v == marcado else "", e(str(t))) for v, t in itens)


def ajuda(ident, texto):
    return '<p id="%s-a">%s</p>' % (ident, texto) if texto else ""


def sel(ident, rotulo, itens, texto="", marcado=None, oculto=False):
    return '<div class="ca-f" id="%s-c"%s><label for="%s">%s</label><select class="bz-posto-l" id="%s"%s>%s</select>%s</div>' % (
        ident, " hidden" if oculto else "", ident, e(rotulo), ident, ' aria-describedby="%s-a"' % ident if texto else "", opcoes(itens, marcado), ajuda(ident, texto))


def txt(ident, rotulo, dica="", texto="", modo="numeric", tam=5, tipo="text", oculto=False):
    desc = " ".join(x for x in (ident + "-a" if texto else "", ident + "-e") if x)
    attrs = ' inputmode="%s" maxlength="%d"' % (modo, tam) if tipo == "text" else ""
    return ('<div class="ca-f" id="%s-c"%s><label for="%s">%s</label><input type="%s" id="%s"%s%s aria-describedby="%s">%s<p class="ca-e" id="%s-e" role="alert"></p></div>'
            % (ident, " hidden" if oculto else "", ident, e(rotulo), tipo, ident, attrs, ' placeholder="%s"' % e(dica) if dica else "", desc, ajuda(ident, texto), ident))


def chk(ident, rotulo, texto=""):
    return '<label class="ca-m" id="%s-l"><input type="checkbox" id="%s"><span>%s%s</span></label>' % (ident, ident, e(rotulo), "<small>%s</small>" % texto if texto else "")


def resultado(p, rotulo, mais=""):
    return ('<noscript><p>Para ver o resultado, ative o JavaScript.</p></noscript>\n'
            '<div class="ca-res" id="%s-res" aria-live="polite" aria-atomic="true"><p class="ca-rot" id="%s-rot">%s</p><p class="ca-val" id="%s-val">&nbsp;</p><p class="ca-sub" id="%s-sub"></p></div>\n'
            '%s<p class="ca-aviso" id="%s-aviso" role="status"></p>\n<dl class="ca-l" id="%s-l"></dl>\n%s' % (p, p, rotulo, p, p, mais, p, p, BOTAO % p))


def lista(itens):
    return "<ul>%s</ul>" % "".join("<li>%s</li>" % i for i in itens)


def montar(ident, nome, intro, p, campos, rotulo, como, levar, faltam, fontes, data, extra="", mais=""):
    return """<main id="%s" class="calc">
<section class="wrap bz-hero"><nav class="crumbs-g" aria-label="Caminho"><a href="/">Início</a> › %s</nav><h1>%s</h1><p>%s</p></section>
<div class="wrap cs">
<form class="cs-c" id="%s-form" aria-label="Seus dados" autocomplete="off" novalidate>
%s
</form>
<section class="cs-c" aria-label="Resultado">
%s
</section>
<section class="cs-c cs-como">
<h2>Como a conta é feita</h2>
<ol>%s</ol>
<h3>O que levar em conta</h3>
%s
<h3>O que os textos da lei não detalham</h3>
%s
%s<details><summary>Leis usadas</summary><ul>%s</ul></details>
<p class="cs-dica">Dados conferidos em %s.</p>
</section>
</div>
</main>""" % (ident, e(nome), e(nome), intro, p, campos, resultado(p, rotulo, mais), "".join("<li>%s</li>" % x for x in como), lista(levar), lista(faltam),
              extra, "".join("<li>%s</li>" % link(u, n) for n, u in fontes), data_br(data))


# ------------------------------------------------------------------ leis (endereços dos .md da pesquisa)
ESTATUTO = ("Estatuto dos Militares, Lei 6.880/1980", "https://www.planalto.gov.br/ccivil_03/leis/l6880.htm")
L13954 = ("Lei 13.954/2019", "https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2019/lei/l13954.htm")
D11002 = ("Decreto 11.002/2022", "https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2022/Decreto/D11002.htm")
MP2215 = ("Medida Provisória 2.215-10/2001", "https://www.planalto.gov.br/ccivil_03/mpv/2215-10.htm")
D4307 = ("Decreto 4.307/2002", "https://www.planalto.gov.br/ccivil_03/decreto/2002/d4307.htm")


# ------------------------------------------------------------------ 04 Previsão de Reserva
def reserva(g, destino):
    d = ler("previsao-reserva.json")
    k = constantes(d)
    idades = k["idades_limite"]
    A, B, P = idades["A_oficiais_gerais_e_demais_quadros"], idades["B_quadros_listados_na_lei"], idades["C_pracas"]
    pracas = "".join('<option data-a="%d"%s>%s</option>' % (v, " selected" if n == "3º Sargento" else "", e(n)) for n, v in P.items())
    oficiais = "".join('<option data-a="%d"%s>%s</option>' % (v, ' data-b="%d"' % B[n] if n in B else "", e(n)) for n, v in A.items())
    quadros = "; ".join("%s: %s" % x for x in next(c for c in d["constantes"] if c["nome"] == "idades_limite")["quadros_da_tabela_B"].items())
    campos = "\n".join([
        txt("pr-praca", "Data de praça", tipo="date", texto="O dia em que você entrou nas Forças Armadas."),
        txt("pr-nasc", "Data de nascimento", tipo="date"),
        '<div class="ca-f"><label for="pr-posto">Posto ou graduação no fim da carreira</label><select class="bz-posto-l" id="pr-posto" aria-describedby="pr-posto-a">'
        '<optgroup label="Praças">%s</optgroup><optgroup label="Oficiais">%s</optgroup></select><p id="pr-posto-a">Define a idade-limite. Use o posto que você espera ter ao sair.</p></div>' % (pracas, oficiais),
        sel("pr-quadro", "Quadro", [("A", "Demais quadros"), ("B", "Quadro listado na lei")], "Quadros listados: " + e(quadros) + ".", oculto=True),
        sel("pr-classe", "Classe de atividade militar", [("A", "A: praças, oficiais formados na EN, AMAN, AFA, IME ou ITA e oficiais vindos de praça"), ("B", "B: demais oficiais")],
            "Não é a mesma letra do quadro da idade-limite."),
        '<details><summary>Tempo que se soma (opcional)</summary>',
        txt("pr-antes", "Dias de acréscimo até 17/12/2019", "0", tam=5),
        txt("pr-depois", "Dias de acréscimo depois de 17/12/2019", "0", tam=5,
            texto="Serviço público anterior, órgão de formação da reserva, 1/3 do tempo em guarnição especial categoria A, licença especial e férias de até 29/12/2000 contadas em dobro."),
        "</details>"])
    como = ["<strong>Entrou antes de 17/12/2019:</strong> vale a regra de transição da Lei 13.954 (art. 22). Se em 17/12/2019 você já tinha 30 anos de serviço, o direito está assegurado pelas regras antigas.",
            "<strong>Pedágio:</strong> do que faltava para 30 anos em 17/12/2019, soma-se mais 17%. A data do tempo de serviço é 17/12/2019 mais o que faltava e o pedágio, menos os acréscimos de depois.",
            "<strong>Atividade militar mínima na transição:</strong> classe B, 25 anos. Classe A, 25 anos mais 4 meses por ano a partir de 2021, até 30 anos. A data a pedido é o primeiro dia em que as duas condições estão cumpridas.",
            "<strong>Entrou em 17/12/2019 ou depois:</strong> 35 anos de serviço e 30 (classe A) ou 25 (classe B) de atividade militar (Estatuto, art. 97).",
            "<strong>Idade-limite:</strong> se chegar antes, a ida para a reserva é de ofício, com soldo integral (Estatuto, arts. 98, I, e 50, II, b).",
            "Tudo é contado em dias, com 1 ano = 365 dias (Estatuto, art. 136, § 4º)."]
    levar = ["Vale para militar de carreira das Forças Armadas. Militar temporário não entra.",
             "É previsão: quem decide a data é a sua Força.",
             "Soldo integral: com mais de 35 anos de serviço ou pela idade-limite (Estatuto, art. 50, II). Em casos como a quota compulsória, os proventos são proporcionais; a conta das cotas de quem está na transição está no Decreto 11.002, art. 11.",
             "Curso de mais de 6 meses pago pela União há menos de 3 anos exige indenização antes da reserva (Estatuto, art. 97, § 2º).",
             "A transferência pode ser suspensa em guerra, estado de sítio, emergência ou mobilização (Estatuto, art. 96).",
             "O que você digita fica no seu aparelho."]
    faltam = ["Como o acréscimo de 4 meses por ano é aplicado na classe A. A conta usa 25 anos mais 4 meses vezes (ano do pedido menos 2020), até 30.",
              "Como os 4 meses viram dias (a conta usa 1/3 de ano de 365 dias) e como as datas são arredondadas (aqui, meio dia para cima).",
              "Se o dia de praça entra na contagem. A data pode mudar em 1 dia.",
              "Quem tinha poucos meses de serviço em 17/12/2019: o pedágio leva a pouco mais de 35 anos, e a lei não traz teto.",
              "O que conta como atividade de natureza militar (curso de formação da reserva, tempo em polícia militar ou bombeiro). A conta usa só o tempo desde a data de praça nas Forças Armadas.",
              "Data de publicação da Lei 13.954: a conta usa 17/12/2019, dia da publicação no Diário Oficial; a lei foi assinada em 16/12/2019.",
              "Quota compulsória, permanência no posto, não habilitação ao acesso e outras saídas de ofício ficam fora desta conta."]
    linhas = "".join("<tr><th scope=\"row\">%s</th><td>%d</td></tr>" % (e(n), v) for n, v in P.items())
    linhas_of = "".join("<tr><th scope=\"row\">%s</th><td>%d</td><td>%s</td></tr>" % (e(n), v, B.get(n, "—")) for n, v in A.items())
    extra = ('<details><summary>Idades-limite (Estatuto, art. 98, I)</summary><table><thead><tr><th scope="col">Praças</th><th scope="col">Anos</th></tr></thead><tbody>%s</tbody></table>'
             '<table><thead><tr><th scope="col">Oficiais</th><th scope="col">Demais quadros</th><th scope="col">Quadros listados</th></tr></thead><tbody>%s</tbody></table>'
             '<p class="cs-dica">Quadros listados: %s.</p></details>\n' % (linhas, linhas_of, e(quadros)))
    dados = {"lei": k["data_publicacao_lei_13954"], "dias_ano": k["dias_por_ano"], "base": k["anos_base_transicao"], "pedagio": k["pedagio_sobre_tempo_que_falta"],
             "atividade_a": k["atividade_militar_classe_A"], "atividade_b": k["atividade_militar_classe_B"], "transicao_inicial": k["atividade_militar_transicao_inicial"],
             "acrescimo_meses": k["acrescimo_meses_por_ano_classe_A_desde_2021"], "servico_novo": k["anos_servico_minimo_novo"]}
    miolo = montar("previsao-de-reserva", "Previsão de Reserva",
                   "Veja a partir de quando você pode pedir a reserva remunerada e quando chega a idade-limite, pelas regras da Lei 13.954 e do Estatuto dos Militares.",
                   "pr", campos, "Primeira data possível", como, levar, faltam, [ESTATUTO, L13954, D11002, MP2215], d["atualizado_em"], extra)
    pagina(g, destino, "/previsao-de-reserva", "Previsão de Reserva", "quando você pode ir para a reserva",
           "Digite a data de praça e a de nascimento e veja quando pode pedir a reserva remunerada e quando chega a idade-limite, com a regra de transição e o pedágio da Lei 13.954.",
           d["atualizado_em"], ESTILO, miolo, "pr-dados", dados, ["calc-comum.js", "previsao-reserva.js"], com_posto=False)


# ------------------------------------------------------------------ 05 Diárias
DESTINOS = [("BSB_MAO_RIO_SP", "Brasília, Manaus, Rio de Janeiro ou São Paulo"), ("OUTRA_CAPITAL", "Outra capital"), ("DEMAIS", "Demais lugares")]


def diarias(g, destino):
    d = ler("diarias.json")
    ac = d["acrescimo_deslocamento"]["valor"]
    campos = "\n".join([
        sel("di-grupo", "Seu grupo", [(t["grupo"], "%s: %s" % (t["grupo"], t["postos"])) for t in d["tabela"]], marcado="E"),
        sel("di-destino", "Destino", DESTINOS),
        txt("di-noites", "Noites fora da sede", "Bate-volta é 0", tam=3),
        chk("di-pousada", "Tenho alojamento ou pousada de graça"),
        txt("di-horas", "Horas fora da sede", "De 0 a 23", modo="decimal", tam=4, oculto=True),
        chk("di-carro", "Vou e volto em veículo oficial", "Sem o acréscimo de R$ %s de deslocamento." % moeda(ac)),
        '<details><summary>Casos sem diária</summary>',
        chk("di-garantido", "Alimentação, pousada e locomoção urbana garantidas", "Por órgão público ou instituição (art. 19, I)."),
        chk("di-longo", "O afastamento passa de 3 meses", "Nesse caso cabe só ajuda de custo (art. 18, § 2º)."),
        "</details>"])
    como = ["<strong>Diária inteira:</strong> cada pernoite fora da sede sem alojamento (Decreto 4.307, art. 18, I).",
            "<strong>Meia diária:</strong> quando não há pernoite, quando há alojamento ou pousada de graça, e sempre no dia da volta (art. 18, II).",
            "<strong>Acréscimo de R$ %s</strong> por localidade de destino, para ir e voltar do embarque. Não vale para trajeto em veículo oficial (art. 20, §§ 1º e 2º)." % moeda(ac),
            "<strong>Total:</strong> diárias inteiras vezes o valor, mais meias diárias vezes metade do valor, mais o acréscimo.",
            "Afastamento de menos de %d horas seguidas não dá diária (art. 19)." % d["minimo_horas"]["valor"]]
    levar = ["Valores em vigor desde 01/01/2025 (Decreto 12.324/2024).",
             "Com alojamento, se a organização militar der a comida, o militar paga a etapa de alimentação (art. 18, § 1º). A conta não desconta.",
             "Não soma com a gratificação de representação de viagem ou operação: fica a diária (Decreto 11.002, art. 8º).",
             "Mudança de sede com desligamento da organização militar, ou junto com ajuda de custo, não dá diária (art. 19). Se couber diária e ajuda de custo, paga-se o menor valor.",
             "Voltou antes ou não viajou: devolve em até 5 dias úteis (art. 21).",
             "O que você digita fica no seu aparelho."]
    faltam = ["Se o auxílio-alimentação ou o auxílio-transporte é descontado da diária do militar. O Decreto 4.307 não traz essa regra.",
              "Pernoite em mais de uma cidade na mesma viagem: o decreto fala em um acréscimo por localidade de destino, mas não diz como contar o dia de troca.",
              "Quando só parte dos trajetos é em veículo oficial: o art. 20, § 2º, lista quatro trajetos, mas não diz como dividir os R$ %s." % moeda(ac),
              "Normas de cada Força sobre autorização e prazo de pagamento."]
    linhas = "".join("<tr><th scope=\"row\">%s: %s</th>%s</tr>" % (t["grupo"], e(t["postos"]), "".join("<td>%s</td>" % moeda(t[x]) for x, _ in DESTINOS)) for t in d["tabela"])
    extra = ('<details><summary>Valor da diária por grupo (R$)</summary><table><thead><tr><th scope="col">Grupo</th><th scope="col">Brasília, Manaus, Rio, São Paulo</th>'
             '<th scope="col">Outras capitais</th><th scope="col">Demais lugares</th></tr></thead><tbody>%s</tbody></table></details>\n' % linhas)
    dados = {"tabela": [{k: t[k] for k in ("grupo", "BSB_MAO_RIO_SP", "OUTRA_CAPITAL", "DEMAIS")} for t in d["tabela"]], "acrescimo": ac, "minimo_horas": d["minimo_horas"]["valor"]}
    miolo = montar("diarias", "Diárias", "Quanto você recebe de diárias numa viagem a serviço dentro do Brasil, pela tabela das Forças Armadas.",
                   "di", campos, "Total da viagem", como, levar, faltam,
                   [("Decreto 4.307/2002, arts. 18 a 21", D4307[1]), ("Decreto 12.324/2024 (tabela atual)", "https://www.planalto.gov.br/ccivil_03/_Ato2023-2026/2024/Decreto/D12324.htm"),
                    ("Decreto 11.002/2022, art. 8º", D11002[1])], d["atualizado_em"], extra)
    pagina(g, destino, "/diarias", "Diárias", "calcule as da sua viagem",
           "Calcule as diárias de uma viagem a serviço no Brasil: diárias inteiras, meias diárias e o acréscimo de deslocamento, pela tabela do Decreto 4.307.",
           d["atualizado_em"], ESTILO, miolo, "di-dados", dados, ["calc-comum.js", "diarias.js"], com_posto=False)


# ------------------------------------------------------------------ 06 Compensação do Temporário
def compensacao(g, destino):
    d = ler("compensacao-temporario.json")
    k = constantes(d)
    campos = "\n".join([
        sel("ct-mot", "Motivo do licenciamento", [("prorrogacao", "Fim da prorrogação, pela própria Força"),
                                                   ("disciplina", "A bem da disciplina ou por condenação"),
                                                   ("outro", "Outro motivo (a pedido, saúde, conveniência do serviço)")]),
        txt("ct-rem", "Remuneração mensal (R$)", "5.000,00", "Soldo, adicionais e gratificações, como no contracheque. Sem diárias, ajuda de custo, transporte, fardamento, etapas, 13º e adicional de férias.", modo="decimal", tam=12),
        '<p class="ca-t">Tempo total de serviço</p><div class="ca-2">',
        txt("ct-anos", "Anos", "0", tam=2), txt("ct-dias", "Dias", "0", tam=3),
        "</div>",
        txt("ct-obr", "Dias de serviço militar obrigatório", "0", "Esse período não conta. Se não fez, deixe 0.", tam=4)])
    como = ["<strong>Dias que contam:</strong> o tempo de efetivo serviço menos o período de serviço obrigatório (Lei 7.963, art. 1º, § 2º).",
            "<strong>Anos:</strong> os anos inteiros. Sobra de %d dias ou mais vale mais 1 ano (art. 1º, § 1º)." % k["fracao_que_vira_um_ano_dias"],
            "<strong>Valor:</strong> anos vezes 1 remuneração mensal do posto ou da graduação na data do pagamento (art. 1º).",
            "1 ano = 365 dias (Estatuto, art. 136, § 4º)."]
    levar = ["Tem direito o oficial ou a praça temporária licenciada pela própria Força ao fim da prorrogação do tempo de serviço.",
             "Não recebe quem é licenciado a bem da disciplina ou por condenação transitada em julgado (art. 3º).",
             "O pagamento é feito em até %d dias do licenciamento, de uma vez ou parcelado por acordo (art. 2º)." % k["prazo_pagamento_dias"],
             "O serviço temporário não passa de %d meses (Lei 4.375, art. 27, § 3º)." % k["maximo_servico_temporario_meses"],
             "Não acumula com outras indenizações citadas no art. 3º do Decreto 99.425; nesse caso, há opção.",
             "O valor mostrado é o bruto.",
             "O que você digita fica no seu aparelho."]
    faltam = ["Imposto de Renda e pensão militar sobre a compensação: o Regulamento do IR e a Lei 7.963 não trazem a regra.",
              "Quais adicionais e gratificações eventuais entram na remuneração, além do que o Decreto 99.425 exclui.",
              "Licenciamento no meio do período, a pedido, por saúde ou por conveniência do serviço: a Lei 7.963 só trata do fim da prorrogação.",
              "Contagem dos %d dias com tempo em mais de uma Força ou com interrupção." % k["fracao_que_vira_um_ano_dias"]]
    dados = {"dias_ano": 365, "fracao": k["fracao_que_vira_um_ano_dias"]}
    miolo = montar("compensacao-do-temporario", "Compensação do Temporário",
                   "Quanto o militar temporário recebe de compensação pecuniária ao ser licenciado no fim da prorrogação: uma remuneração por ano de serviço.",
                   "ct", campos, "Compensação (bruto)", como, levar, faltam,
                   [("Lei 7.963/1989", "https://www.planalto.gov.br/ccivil_03/leis/1989_1994/L7963.htm"), ("Decreto 99.425/1990", "https://www.planalto.gov.br/ccivil_03/decreto/1990-1994/D99425.htm"),
                    ("Lei do Serviço Militar, Lei 4.375/1964", "https://www.planalto.gov.br/ccivil_03/leis/l4375.htm"), MP2215, ESTATUTO], d["atualizado_em"])
    pagina(g, destino, "/compensacao-do-temporario", "Compensação do Temporário", "calcule a sua",
           "Calcule a compensação pecuniária do militar temporário licenciado no fim da prorrogação: uma remuneração por ano de serviço, pela Lei 7.963.",
           d["atualizado_em"], ESTILO, miolo, "ct-dados", dados, ["calc-comum.js", "compensacao-temporario.js"], com_posto=False)


# ------------------------------------------------------------------ 07 Gratificação de Representação
def representacao(g, destino, soldo):
    d = ler("gratificacao-representacao.json")
    k = constantes(d)
    campos = "\n".join([
        posto.campo(),
        '<p class="ca-aviso" id="gr-geral" hidden>Oficial-general recebe %d%% do soldo todo mês.</p>' % k["pct_oficial_general_mensal"],
        txt("gr-cmd", "Dias no comando, direção ou chefia neste mês", "0", "De 0 a 30. Mês inteiro no cargo: 30.", tam=2),
        txt("gr-ev", "Dias de viagem de representação ou instrução, emprego operacional ou às ordens de autoridade estrangeira", "0",
            "Período de %d horas a menos de 24 horas conta como um dia." % k["horas_minimas_que_contam_um_dia"], tam=2),
        chk("gr-dia", "Recebo diárias nesses dias")])
    como = ["<strong>Oficial-general:</strong> %d%% do soldo, todo mês (Lei 13.954, art. 10 e Anexo IV)." % k["pct_oficial_general_mensal"],
            "<strong>Comando, direção ou chefia de organização militar:</strong> %d%% do soldo por mês no cargo. Se o comando é interrompido por movimentação, paga-se pelos dias: soldo vezes %d%% vezes os dias, dividido por 30 (Decreto 11.002, art. 4º, § 2º)." % (k["pct_comando_mensal"], k["pct_comando_mensal"]),
            "<strong>Viagem de representação ou de instrução, emprego operacional ou às ordens de autoridade estrangeira:</strong> %d%% do soldo por dia." % k["pct_evento"],
            "A de oficial-general e a de comando somam com as de %d%%. As de %d%% não somam entre si (art. 4º, §§ 3º e 4º)." % (k["pct_evento"], k["pct_evento"])]
    levar = ["As de %d%% só são pagas com autorização do Ministro da Defesa ou do Comandante da Força (art. 6º)." % k["pct_evento"],
             "As de %d%% não somam com diárias: se as duas couberem, ficam as diárias (art. 8º)." % k["pct_evento"],
             "As de %d%% não entram no cálculo de férias, adicional de férias e 13º (art. 8º, I)." % k["pct_evento"],
             "A gratificação não entra na pensão militar (art. 7º; Lei 13.954, art. 10, § 2º).",
             "Adestramento na própria sede não conta como emprego operacional, salvo preparo para missão de paz (art. 5º, parágrafo único).",
             "O valor mostrado é o bruto. Soldos de %d." % soldo["vigencia"],
             "O que você digita fica no seu aparelho."]
    faltam = ["O divisor dos dias no comando quando o mês é incompleto. O decreto diz só “proporcional ao número de dias”; a conta usa 30.",
              "Se os %d%% são mesmo por dia: o decreto conta dias (art. 4º, § 1º), mas a lei só mostra o percentual. A conta usa %d%% por dia." % (k["pct_evento"], k["pct_evento"]),
              "Imposto de Renda sobre a gratificação.",
              "Período com menos de %d horas: o decreto só fala do período de %d horas a menos de 24 horas." % (k["horas_minimas_que_contam_um_dia"], k["horas_minimas_que_contam_um_dia"]),
              "Se a de oficial-general soma com a de comando."]
    dados = {"geral": k["pct_oficial_general_mensal"], "comando": k["pct_comando_mensal"], "evento": k["pct_evento"], "divisor": 30,
             "gerais": soldo["representacao"]["sempre"], "soldos": {i: p["soldo"] for i, p in soldo["postos"].items()}}
    miolo = montar("gratificacao-de-representacao", "Gratificação de Representação",
                   "Quanto você recebe no mês de gratificação de representação: comando, direção ou chefia, oficial-general e dias de viagem ou operação.",
                   "gr", campos, "Gratificação no mês (bruto)", como, levar, faltam,
                   [("Lei 13.954/2019, art. 10 e Anexo IV", L13954[1]), ("Decreto 11.002/2022, arts. 4º a 9º", D11002[1]),
                    ("Decreto 13.052/2026", "https://www.planalto.gov.br/ccivil_03/_Ato2023-2026/2026/Decreto/D13052.htm")] +
                   [(n, u) for o, n, u in soldo["fontes"]][:1], d["atualizado_em"])
    pagina(g, destino, "/gratificacao-de-representacao", "Gratificação de Representação", "calcule a do seu posto",
           "Calcule a gratificação de representação do mês: 10% por comando, direção ou chefia, 10% de oficial-general e 2% por dia de viagem ou operação.",
           d["atualizado_em"], ESTILO, miolo, "gr-dados", dados, ["calc-comum.js", "gratificacao-representacao.js"])


# ------------------------------------------------------------------ 08 Verbas da Inatividade
CIRCULOS = {"Oficiais-generais": "oficial_general", "Oficiais superiores": "oficial_superior", "Praças especiais": None}
CIRCULO_NOME = {"oficial_general": "oficial-general", "oficial_superior": "oficial superior", "oficial_intermediario": "oficial intermediário",
                "oficial_subalterno": "oficial subalterno", "praca": "praça"}


def circulo(p):
    if p["grupo"] in CIRCULOS:
        return CIRCULOS[p["grupo"]]
    if p["grupo"].startswith("Oficiais"):
        return "oficial_intermediario" if p["id"] == "cap" else "oficial_subalterno"
    return "praca"


def verbas(g, destino, soldo):
    d = ler("verbas-inatividade.json")
    k = constantes(d)
    ref = k["soldo_de_referencia_por_circulo"]
    mapa = {p["id"]: circulo(p) for p in posto.carregar()["postos"]}
    pct = lambda l: [(v, "%s (%d%%)" % (t, p) if p else t) for v, t, p in l]
    campos = "\n".join([
        posto.campo(),
        sel("vi-hab", "Adicional de habilitação", [("", "Selecione")] + pct(soldo["habilitacao"]), "É o adicional do curso. Vale o maior que você recebe."),
        sel("vi-tipo", "Proventos", [("int", "Integrais (soldo cheio)"), ("prop", "Proporcionais (por quotas)")],
            "Integrais, entre outros casos, para quem sai pela idade-limite (Lei 13.954, art. 12, § 3º)."),
        txt("vi-anos", "Anos de serviço", "De 0 a %d" % k["quotas_divisor_anos"], "A quota é anos de serviço dividido por %d, com 3 casas." % k["quotas_divisor_anos"], tam=2, oculto=True),
        '<details><summary>Outros adicionais</summary>',
        sel("vi-org", "Compensação orgânica", pct(soldo["organica"])),
        sel("vi-perm", "Adicional de permanência", [(p, "%d%%" % p if p else "Não recebo") for p in soldo["permanencia"]]),
        sel("vi-a2000", "Anos de serviço até 29/12/2000", [(n, "Nenhum" if not n else n) for n in range(21)], "Vale 1% por ano. Não soma com a disponibilidade: entra o maior dos dois."),
        "</details>",
        '<details><summary>Férias não gozadas</summary>',
        txt("vi-per", "Períodos completos", "0", tam=2),
        '<p class="ca-t">Período incompleto</p><div class="ca-2">',
        txt("vi-mes", "Meses", "0", tam=2), txt("vi-dia", "Dias", "0", tam=2),
        "</div><p>Cada mês vale 1/12. %d dias ou mais contam como mês.</p>" % k["fracao_de_mes_de_ferias_dias"],
        "</details>"])
    mais = ('<div class="ca-mais"><div><p>Ajuda de custo (uma vez)</p><p id="vi-aj">&nbsp;</p></div>'
            '<div><p>Férias na saída</p><p id="vi-fe">&nbsp;</p></div></div>\n')
    como = ["<strong>Proventos por mês:</strong> soldo (ou soldo vezes a quota) mais adicional militar, habilitação, tempo de serviço ou disponibilidade (o maior dos dois), compensação orgânica e permanência (Lei 13.954, art. 12; art. 8º, § 1º). Os adicionais incidem sobre o soldo já reduzido pela quota.",
            "<strong>Quota:</strong> anos de serviço divididos por %d, com 3 casas (Decreto 11.002, art. 11)." % k["quotas_divisor_anos"],
            "<strong>Ajuda de custo:</strong> %d vezes a remuneração calculada sobre o soldo de referência do seu círculo, com os seus percentuais (Lei 13.954, Anexo V, f)." % k["ajuda_de_custo_multiplicador"],
            "<strong>Férias na saída:</strong> uma remuneração da ativa por período a que tiver direito, mais 1/12 por mês do período incompleto; %d dias ou mais contam como mês (MP 2.215-10, art. 9º)." % k["fracao_de_mes_de_ferias_dias"],
            "Cada parcela é arredondada em centavos antes da soma."]
    levar = ["Quem já servia em 17/12/2019 e tem pedágio usa outro divisor na quota (Decreto 11.002, art. 11, I e II). Veja a Previsão de Reserva.",
             "Férias e licença especial adquiridas até 29/12/2000 podem contar em dobro para a inatividade (MP 2.215-10, arts. 33 e 36). Contam tempo, não viram dinheiro aqui.",
             "Os valores mostrados são brutos.",
             "O que você digita fica no seu aparelho."]
    faltam = ["Quais percentuais entram na remuneração calculada sobre o soldo de referência da ajuda de custo. A conta usa os do próprio militar, não os do posto de referência.",
              "Na proporção por quotas, se os adicionais incidem sobre o soldo reduzido (usado aqui) ou sobre o soldo cheio.",
              "Se as férias na saída somam o 1/3 de adicional de férias. A conta não soma (MP 2.215-10, art. 9º, II; Decreto 4.307, art. 80, § 1º).",
              "13º no ano da passagem para a reserva: o militar na inatividade tem direito (MP 2.215-10, art. 11, I), mas a divisão entre ativa e reserva nesse ano não está nos textos lidos.",
              "Transporte e bagagem na passagem para a reserva.",
              "Imposto de Renda sobre a ajuda de custo e as férias indenizadas.",
              "Grau hierárquico superior e adicionais de casos antigos ficam fora desta conta."]
    linhas = "".join("<tr><th scope=\"row\">%s</th><td>%s</td></tr>" % (e(CIRCULO_NOME[c].capitalize()), moeda(v)) for c, v in sorted(ref.items(), key=lambda x: x[1]))
    extra = ('<details><summary>Soldo de referência da ajuda de custo</summary><table><thead><tr><th scope="col">Círculo</th><th scope="col">Soldo (R$)</th></tr></thead>'
             '<tbody>%s</tbody></table><p class="cs-dica">É o soldo do último posto ou graduação do círculo.</p></details>\n' % linhas)
    dados = {"multiplicador": k["ajuda_de_custo_multiplicador"], "divisor": k["quotas_divisor_anos"], "fracao_dias": k["fracao_de_mes_de_ferias_dias"],
             "referencia": ref, "circulo": mapa, "circulo_nome": CIRCULO_NOME, "habilitacao": soldo["habilitacao"], "organica": soldo["organica"],
             "postos": soldo["postos"]}
    miolo = montar("verbas-da-inatividade", "Verbas da Inatividade",
                   "O que você recebe ao passar para a inatividade: proventos por mês, ajuda de custo e férias não gozadas.",
                   "vi", campos, "Proventos por mês (bruto)", como, levar, faltam, [L13954, MP2215, D4307, D11002, ESTATUTO], d["atualizado_em"], extra, mais)
    pagina(g, destino, "/verbas-da-inatividade", "Verbas da Inatividade", "calcule as do seu posto",
           "Calcule os proventos da inatividade, integrais ou por quotas, a ajuda de custo de 8 remunerações e as férias não gozadas na passagem para a reserva.",
           d["atualizado_em"], ESTILO, miolo, "vi-dados", dados, ["calc-comum.js", "verbas-inatividade.js"])


def gerar(g, destino):
    soldo = ler("soldo-liquido.json")
    reserva(g, destino)
    diarias(g, destino)
    compensacao(g, destino)
    representacao(g, destino, soldo)
    verbas(g, destino, soldo)
    print("calculadoras: 5 páginas (previsão de reserva, diárias, compensação do temporário, gratificação de representação, verbas da inatividade)")
