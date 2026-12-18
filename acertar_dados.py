#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mantém os mesmos números na ficha, no Comparar e na busca. Pode rodar de novo quantas vezes quiser.

  python acertar_dados.py om         OM de cada cidade, tiradas da tabela "OM sediadas" da ficha:
                                     vão para o Comparar (comparar-dados.js) e para a busca da lista (index.html, data-om).
  python acertar_dados.py populacao  Resumo com rótulo "Censo 2022" e número diferente do Censo citado no texto da
                                     mesma ficha: passa a usar o número do texto.
  python acertar_dados.py cesta      Cesta básica do mês de dados/cesta.json no resumo, no texto e no Comparar.
  python acertar_dados.py aluguel    Fichas com aluguel só em R$/m² (índice FipeZAP): o resumo e o Comparar passam a mostrar
                                     quanto dá por mês num apartamento de 60 m² (o m² e a fonte ficam na linha de baixo).
  python acertar_dados.py            Os quatro.
  --conferir                         Não grava nada; sai com erro se houver algo a acertar.

Depois: python bizu/gerar_bizu.py site --descontos --futuro-soldado
"""
import html
import io
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
CMP_ARQ = os.path.join(RAIZ, "comparar-dados.js")
CONFERIR = "--conferir" in sys.argv
mudou = []


def ler(rel):
    with io.open(os.path.join(RAIZ, rel), encoding="utf-8", newline="") as f:
        return f.read()


def gravar(rel, novo, antigo):
    if novo == antigo:
        return False
    mudou.append(rel)
    if not CONFERIR:
        with io.open(os.path.join(RAIZ, rel), "w", encoding="utf-8", newline="") as f:
            f.write(novo)
    return True


def ler_cmp():
    s = ler("comparar-dados.js")
    a, b = s.index("["), s.rindex("]") + 1
    return s, a, b, json.loads(s[a:b])


def gravar_cmp(s, a, b, dados):
    return gravar("comparar-dados.js", s[:a] + json.dumps(dados, ensure_ascii=False, separators=(",", ":")) + s[b:], s)


def texto(h):
    return html.unescape(re.sub(r"<[^>]+>", "", h)).strip()


# ---------------------------------------------------------------- OM sediadas
SOBRA = re.compile(r",?\s*entre (?:muitas )?outras\s*$")


def om_da_ficha(h, slug):
    """Primeira coluna da tabela "OM sediadas"; as linhas "Outras" e "Escolas" viram os nomes que elas listam."""
    sec = re.search(r'<section class="sec" id="sec-om">(.*?)</section>', h, re.S)
    tab = sec and re.search(r"<table>(.*?)</table>", sec.group(1), re.S)
    if not tab:
        raise SystemExit("acertar_dados: %s sem tabela de OM sediadas" % slug)
    nomes = []
    for k, v in re.findall(r'<tr><td class="k">(.*?)</td><td>(.*?)</td></tr>', tab.group(1), re.S):
        k, v = texto(k), texto(v)
        if k in ("Outras", "Escolas"):
            nomes += [p.strip() for p in SOBRA.sub("", v).split(",") if p.strip()]
        else:
            nomes.append(k)
    vistos, unicos = set(), []
    for n in nomes:
        if n not in vistos:
            vistos.add(n)
            unicos.append(n)
    if not unicos:
        raise SystemExit("acertar_dados: tabela de OM vazia em %s" % slug)
    return unicos


def passo_om():
    s, a, b, dados = ler_cmp()
    index = antigo_index = ler("index.html")
    trocadas = 0
    for g in dados:
        om = om_da_ficha(ler(g["s"] + ".html"), g["s"])
        if om != g.get("om"):
            trocadas += 1
            g["om"] = om
        # cartão da lista: a busca casa a sigla da OM por data-om (uma OM por "|")
        valor = html.escape("|".join(om), quote=True)
        cartao = re.compile(r'(<a class="card" href="/%s" data-uf="[A-Z]{2}" data-cmd="[A-Z]+")(?: data-om="[^"]*")?( data-q=")' % re.escape(g["s"]))
        index, n = cartao.subn(lambda m: '%s data-om="%s"%s' % (m.group(1), valor, m.group(2)), index)
        if n != 1:
            raise SystemExit("acertar_dados: cartão de %s não encontrado na lista (achei %d)" % (g["s"], n))
    gravar_cmp(s, a, b, dados)
    gravar("index.html", index, antigo_index)
    print("om: %d cidades com a lista do Comparar diferente da ficha; %d cartões com data-om" % (trocadas, len(dados)))


# ---------------------------------------------------------------- população
def em_numero(v):
    m = re.search(r"([\d.,]+)\s*(mil|mi)\b", v)
    if not m:
        return None
    return float(m.group(1).replace(".", "").replace(",", ".")) * (1000 if m.group(2) == "mil" else 1000000)


def em_mil(n):
    """25548 -> "25,5 mil"; 45003 -> "45 mil"; 1234567 -> "1,23 mi" (o mesmo formato das outras fichas)."""
    if n >= 1000000:
        return ("%.2f" % (n / 1000000.0)).replace(".", ",") + " mi"
    v = "%.1f" % (n / 1000.0) if n < 100000 else "%.0f" % (n / 1000.0)
    return v.replace(".0", "").replace(".", ",") + " mil"


CENSO_TEXTO = re.compile(r"Censo(?: de)? 2022[^.<]{0,40}?(\d{1,3}(?:\.\d{3})+) (?:moradores|habitantes)")
POP_RESUMO = re.compile(r'(<span class="rl">População</span><span class="rv num">)([^<]*)(</span><span class="rs">)([^<]*)(</span>)')
TOLERANCIA = 0.012  # arredondamento normal de "~39 mil"; acima disso o número não é o do Censo


def passo_populacao():
    s, a, b, dados = ler_cmp()
    achados = []
    for g in dados:
        pop = g.get("pop")
        if not pop or "Censo" not in pop["s"]:
            continue
        rel = g["s"] + ".html"
        h = ler(rel)
        censo = CENSO_TEXTO.search(texto(re.sub(r"<script.*?</script>", "", h, flags=re.S)))
        resumo = em_numero(pop["v"])
        if not censo or not resumo:
            continue
        n = int(censo.group(1).replace(".", ""))
        if abs(resumo - n) / n <= TOLERANCIA:
            continue
        novo_v, novo_s = em_mil(n), "Censo 2022"
        h2, k = POP_RESUMO.subn(lambda m: m.group(1) + novo_v + m.group(3) + novo_s + m.group(5), h)
        if k != 1:
            raise SystemExit("acertar_dados: resumo de população não encontrado em %s" % rel)
        gravar(rel, h2, h)
        achados.append((g["s"], pop["v"], novo_v, n))
        # dados de origem (dados/*.js), para a próxima geração não trazer o número antigo de volta
        cidade = g["c"]
        for js in sorted(os.listdir(os.path.join(RAIZ, "dados"))):
            if not re.match(r"cm[a-z]*\.js$", js):
                continue
            d = ler("dados/" + js)
            bloco = re.search(r'cidade:"%s".*?fatos:\[(POP\("%s"\)|\["População","%s","[^"]*"\])' % (re.escape(cidade), re.escape(pop["v"]), re.escape(pop["v"])), d, re.S)
            if bloco and "\nS(" not in d[bloco.start():bloco.start(1)] and "\naddG(" not in d[bloco.start():bloco.start(1)]:
                gravar("dados/" + js, d[:bloco.start(1)] + '["População","%s","%s"]' % (novo_v, novo_s) + d[bloco.end(1):], d)
        pop["v"], pop["s"] = novo_v, novo_s
    gravar_cmp(s, a, b, dados)
    for slug, de, para, n in achados:
        print("populacao: %-24s %-9s -> %-9s (Censo 2022: %d)" % (slug, de, para, n))
    print("populacao: %d fichas acertadas" % len(achados))


# ---------------------------------------------------------------- cesta básica
def reais(v, centavos=True):
    t = ("%.2f" % v) if centavos else ("%.0f" % v)
    inteiro, _, cent = t.partition(".")
    inteiro = re.sub(r"(?<=\d)(?=(\d{3})+$)", ".", inteiro)
    return "R$ " + inteiro + ("," + cent if centavos else "")


def passo_cesta():
    T = json.loads(ler("dados/cesta.json"))
    mes, extenso, fonte, ant = T["mes"], T["mes_extenso"], T["fonte"], T["anterior"]
    s, a, b, dados = ler_cmp()
    por_slug = {g["s"]: g for g in dados}
    alvos = [(g["s"], g["c"]) for g in dados if g.get("cesta")] + [(sl, c) for sl, c in T["outra_capital"].items() if not por_slug[sl].get("cesta")]
    alvos = [x for x in alvos if x[1] not in T.get("ja_atualizadas", [])]  # já têm mês mais novo que a tabela
    feitas = 0
    for slug, capital in alvos:
        capital = T["outra_capital"].get(slug, capital)
        if capital not in T["capitais"]:
            raise SystemExit("acertar_dados: %s não está na tabela dados/cesta.json (ficha %s)" % (capital, slug))
        valor = T["capitais"][capital]
        g = por_slug[slug]
        rel = slug + ".html"
        h = antigo = ler(rel)
        # resumo do alto da ficha: valor arredondado e mês
        h = re.sub(r'(<div class="eyebrow">Cesta[^<]*</div><div class="v num">)[^<]*(</div><div class="s">DIEESE, )[a-z]{3}/\d{4}',
                   lambda m: m.group(1) + reais(valor, False) + m.group(2) + mes, h)
        # frase do texto que ainda cita o mês anterior da tabela
        h = re.sub(r'(cesta básica[^<.]{0,70}? custou (?:<b class="num">)?)R\$ [\d.]+,\d\d((?:</b>)? em )%s' % re.escape(ant["mes_extenso"]),
                   lambda m: m.group(1) + reais(valor) + m.group(2) + extenso, h)
        # a frase "subiu para ... em setembro" ficaria fora de ordem depois do valor de outubro
        h = re.sub(r"A cesta básica subiu para (R\$ [\d.]+,\d\d) em (\w+ de \d{4}), segundo o DIEESE, alta de",
                   lambda m: m.group(0) if m.group(2) == extenso else "Em %s, a cesta básica custava %s, segundo o DIEESE, com alta de" % (m.group(2), m.group(1)), h)
        if h != antigo:
            h = h.replace(ant["fonte"], fonte)
        if gravar(rel, h, antigo):
            feitas += 1
        if g.get("cesta"):
            g["cesta"]["v"] = reais(valor, False)
            g["cesta"]["s"] = re.sub(r"[a-z]{3}/\d{4}", mes, g["cesta"]["s"], count=1)
    gravar_cmp(s, a, b, dados)
    # dados de origem
    for js in sorted(os.listdir(os.path.join(RAIZ, "dados"))):
        if not re.match(r"(cm[a-z]*|base|fronteira)\.js$", js):
            continue
        d = antigo = ler("dados/" + js)
        d = d.replace(ant["fonte"], fonte).replace("custou <b class=\"num\">R$ ${v}</b> em %s" % ant["mes_extenso"], "custou <b class=\"num\">R$ ${v}</b> em %s" % extenso)
        for capital, valor in T["capitais"].items():
            d = re.sub(r'(TXT\.cesta\("%s",")[\d.,]+("\))' % re.escape(capital), lambda m: m.group(1) + reais(valor)[3:] + m.group(2), d)
        for slug, capital in alvos:
            g = por_slug[slug]
            if not g.get("cesta"):
                continue
            valor = T["capitais"][T["outra_capital"].get(slug, capital)]
            d = re.sub(r'(cidade:"%s",(?:(?!\nS\(|\naddG\().)*?\["Cesta básica",")R\$ [\d.]+(","DIEESE, )[a-z]{3}/\d{4}' % re.escape(g["c"]),
                       lambda m: m.group(1) + reais(valor, False) + m.group(2) + mes, d, flags=re.S)
        gravar("dados/" + js, d, antigo)
    print("cesta: %s em %d fichas (tabela de %d capitais)" % (mes, feitas, len(T["capitais"])))


# ---------------------------------------------------------------- aluguel por mês
AREA = 60  # m²: o mesmo apartamento que as fichas já usam de exemplo ("um apartamento de 60 m² sairia por…")
ROTULO_MES = "Aluguel %d m², por mês" % AREA
ALU_RESUMO = re.compile(r'(<span class="rl">)(Aluguel por m²|%s)(</span><span class="rv num">)([^<]*)(</span><span class="rs">)([^<]*)(</span>)' % re.escape(ROTULO_MES))
ALU_M2 = re.compile(r'<b class="num">R\$ (\d+,\d\d) por m²</b>')
ALU_JA_DIZ = re.compile(r"apartamento de %d m² (?:sai|sairia) por (?:volta|cerca) de R\$ ([\d.]+)" % AREA)
ALU_FRASE = " Na conta do m², um apartamento de %d m² sairia por cerca de %%s por mês, sem condomínio." % AREA
ALU_FRASE_RE = re.compile(re.escape(ALU_FRASE).replace("%s", r"R\$ [\d.]+"))


def passo_aluguel():
    s, a, b, dados = ler_cmp()
    feitas, frases, origem = 0, 0, 0
    for g in dados:
        rel = g["s"] + ".html"
        h = antigo = ler(rel)
        card = ALU_RESUMO.search(h)
        if not card:
            continue
        m2 = ALU_M2.search(h)
        if not m2:
            raise SystemExit("acertar_dados: %s tem o resumo do aluguel por m², mas o texto não traz o valor do m²" % rel)
        fonte = card.group(6).split(" · ")[-1]  # "FipeZAP, fev/2026"
        visivel = texto(re.sub(r"<script.*?</script>", "", ALU_FRASE_RE.sub("", h), flags=re.S))
        ja = ALU_JA_DIZ.search(visivel)
        if ja:   # a ficha já faz a conta no texto: o resumo usa o mesmo número
            mes = int(ja.group(1).replace(".", ""))
        else:    # m² × 60, arredondado para R$ 50 (é uma ordem de grandeza, não um preço)
            mes = int(round(float(m2.group(1).replace(",", ".")) * AREA / 50.0)) * 50
        valor, linha = "~" + reais(mes, False), "R$ %s/m² · %s" % (m2.group(1), fonte)
        h = h[:card.start()] + card.group(1) + ROTULO_MES + card.group(3) + valor + card.group(5) + html.escape(linha, quote=False) + card.group(7) + h[card.end():]
        if not ja:
            h = ALU_FRASE_RE.sub("", h)
            par = re.search(r'<p>(?:(?!</p>).)*?' + re.escape(m2.group(0)) + r'(?:(?!</p>).)*?</p>', h, re.S)
            if not par:
                raise SystemExit("acertar_dados: parágrafo do aluguel não encontrado em %s" % rel)
            h = h[:par.end() - 4] + ALU_FRASE % reais(mes, False) + h[par.end() - 4:]
            frases += 1
        if gravar(rel, h, antigo):
            feitas += 1
        g["alu"] = {"v": valor, "s": "%d m² · %s" % (AREA, linha)}
        # dados de origem (dados/*.js), no mesmo formato do Comparar
        for js in sorted(os.listdir(os.path.join(RAIZ, "dados"))):
            if not re.match(r"cm[a-z]*\.js$", js):
                continue
            d = ler("dados/" + js)
            bloco = re.search(r'cidade:"%s"(?:(?!\nS\(|\naddG\().)*?(\["Aluguel","R\$ \d+/m²","[^"]*"\])' % re.escape(g["c"]), d, re.S)
            if bloco:
                gravar("dados/" + js, d[:bloco.start(1)] + '["Aluguel","%s","%s"]' % (valor, g["alu"]["s"]) + d[bloco.end(1):], d)
                origem += 1
    gravar_cmp(s, a, b, dados)
    total = sum(1 for g in dados if g.get("alu") and g["alu"]["s"].startswith("%d m² · " % AREA))
    print("aluguel: %d fichas com o valor por mês (%d m²); %d gravadas agora, %d com a frase nova no texto, %d acertos em dados/*.js" % (total, AREA, feitas, frases, origem))


if __name__ == "__main__":
    passos = {"om": passo_om, "populacao": passo_populacao, "cesta": passo_cesta, "aluguel": passo_aluguel}
    pedidos = [p for p in sys.argv[1:] if not p.startswith("--")] or list(passos)
    for p in pedidos:
        if p not in passos:
            raise SystemExit("acertar_dados: passo desconhecido %r (use om, populacao, cesta ou aluguel)" % p)
        passos[p]()
    if CONFERIR:
        print("a acertar: %s" % (", ".join(sorted(set(mudou))) or "nada"))
        sys.exit(1 if mudou else 0)
    print("arquivos gravados: %d" % len(set(mudou)))
