#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Relatos de quem já serviu, na ficha da cidade ("Quem já serviu conta").

Os relatos chegam pelo formulário Contribua ("Minha vivência"), por e-mail. Nada entra no site sozinho: a equipe lê,
corta o que não é sobre a cidade e só então copia o trecho para bizu/relatos.json. Este arquivo confere de novo cada
relato na hora de gerar e para a geração se algum fugir das regras:

  - só com a autorização marcada no formulário ("autorizado": true);
  - só sobre a cidade (moradia, bairros, custo, escola, saúde, clima, lazer): nada de assunto de serviço;
  - sem o nome de quem escreveu e sem citar outras pessoas; sem e-mail, telefone, link ou @ de rede social;
  - texto puro, de 60 a 700 caracteres.

Nome de lugar que parece nome de pessoa ("Cabo Frio", "Coronel Fabriciano") entra em "aceitar" no próprio relato.

Sem relato aprovado para uma cidade, a ficha dela não muda em nada. Regras e passo a passo: bizu/LEIAME.md.
"""
import datetime
import html
import io
import json
import os
import re

AQUI = os.path.dirname(os.path.abspath(__file__))
ARQUIVO = os.path.join(AQUI, "relatos.json")
MINIMO, MAXIMO, POR_CIDADE = 60, 700, 6
QUEM = {"Militar": "Militar", "Cônjuge ou familiar": "Cônjuge ou familiar de militar", "Outro": ""}
PERIODO = re.compile(r"(desde )?(19|20)\d\d( a ((19|20)\d\d|hoje))?")

# o que um relato não pode trazer (cada item: expressão, motivo)
POSTOS = (r"General|Gen|Coronel|Cel|Tenente[- ]Coronel|Ten Cel|TC|Major|Maj|Capitão|Cap|Tenente|Ten|Aspirante|Asp|"
          r"Subtenente|S Ten|ST|Sargento|Sgt|Cabo|Cb|Soldado|Sd|Comandante|Cmt")
# nome de rua, escola ou bairro com posto ("Avenida Coronel Teixeira") é da cidade, não de uma pessoa
LUGAR = (r"Rua|R\.|Avenida|Av\.?|Praça|Travessa|Rodovia|Estrada|Bairro|Vila|Conjunto|Parque|Ponte|Colégio|Escola|"
         r"Hospital|Estádio|Ginásio|Residencial|Loteamento|Jardim|Largo|Alameda|Viaduto|Terminal")
PESSOA = re.compile(r"(?<![\w-])(?:(?P<lugar>%s) )?(?:%s)\.? (?:[A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wÀ-ÿ]+)" % (LUGAR, POSTOS))
PROIBIDO = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "tem e-mail"),
    (re.compile(r"(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|net|org|br|app|io)\b", re.I), "tem link"),
    (re.compile(r"(?<![\w.])@\w{2,}"), "tem @ de rede social"),
    (re.compile(r"\(\d{2}\)\s?\d{4,5}[ .-]?\d{4}|\b\d{2}[ .-]9\d{4}[ .-]?\d{4}\b|\b9\d{4}[ .-]?\d{4}\b|\b\d{10,11}\b"), "tem telefone"),
    (re.compile(r"[<>]"), "tem marcação (< ou >): use texto puro"),
    (re.compile(r"\b(?:efetivo|escalas? de serviço|armamento|muni[cç][aã]o|muni[cç][oõ]es|paiol|patrulha\w*|opera[cç][aã]o|opera[cç][oõ]es|"
                r"miss[aã]o|miss[oõ]es|sentinela|guarda do quartel|plano de chamada)\b", re.I), "fala de assunto de serviço (o relato é só sobre a cidade)"),
]


def problemas(r, slugs, hoje=None):
    """Lista o que impede o relato de ser publicado (vazia = pode)."""
    hoje = hoje or datetime.date.today()
    erros = []
    if r.get("cidade") not in slugs:
        erros.append("cidade sem ficha: %r" % r.get("cidade"))
    if r.get("autorizado") is not True:
        erros.append('sem autorização de quem escreveu ("autorizado": true)')
    t = r.get("texto")
    if not isinstance(t, str) or not (MINIMO <= len(t.strip()) <= MAXIMO):
        erros.append("texto precisa ter de %d a %d caracteres (tem %d)" % (MINIMO, MAXIMO, len(t.strip()) if isinstance(t, str) else 0))
        t = t if isinstance(t, str) else ""
    for exp, motivo in PROIBIDO:
        if exp.search(t):
            erros.append("%s: %r" % (motivo, exp.search(t).group(0)))
    # "aceitar": nomes de lugar que parecem pessoa ("Cabo Frio", "Coronel Fabriciano"), liberados por quem revisou
    sem_lugares = t
    for nome in r.get("aceitar", []):
        sem_lugares = sem_lugares.replace(str(nome), "")
    for m in PESSOA.finditer(sem_lugares):
        if not m.group("lugar"):
            erros.append("cita uma pessoa: %r" % m.group(0))
    if r.get("quem") not in QUEM:
        erros.append('"quem" precisa ser um de: %s' % ", ".join(sorted(QUEM)))
    if r.get("periodo") and not PERIODO.fullmatch(str(r["periodo"])):
        erros.append('"periodo" no formato "2022 a 2024", "desde 2023" ou "2021": %r' % r["periodo"])
    try:
        if datetime.date.fromisoformat(str(r.get("aprovado_em"))) > hoje:
            erros.append('"aprovado_em" está no futuro')
    except ValueError:
        erros.append('"aprovado_em" precisa ser uma data (AAAA-MM-DD)')
    return erros


def carregar(slugs, hoje=None, arquivo=ARQUIVO):
    """Relatos que podem ser publicados, por cidade, do mais recente para o mais antigo. Para se houver erro."""
    with io.open(arquivo, encoding="utf-8") as f:
        d = json.load(f)
    por_cidade, erros = {}, []
    for n, r in enumerate(d.get("relatos", [])):
        if r.get("publicar") is not True:
            continue
        falhas = problemas(r, slugs, hoje)
        if falhas:
            erros += ["relato %d (%s): %s" % (n + 1, r.get("cidade"), f) for f in falhas]
            continue
        por_cidade.setdefault(r["cidade"], []).append(r)
    if erros:
        raise SystemExit("relatos: corrija bizu/relatos.json antes de gerar\n  - " + "\n  - ".join(erros))
    for lista in por_cidade.values():
        lista.sort(key=lambda r: r["aprovado_em"], reverse=True)
    return por_cidade


def e(t):
    return html.escape(str(t), quote=True)


def assinatura(r):
    partes = [QUEM[r["quem"]]]
    if r.get("periodo"):
        p = str(r["periodo"])
        partes.append(p if p.startswith("desde") else ("em %s" % p if " a " not in p else "de %s" % p))
    return " · ".join(x for x in partes if x) or "Leitor do Bizu da Tropa"


def secao(slug, cidade, relatos):
    cartoes = "".join('<figure class="relato"><blockquote><p>%s</p></blockquote><figcaption>%s</figcaption></figure>'
                      % ("</p><p>".join(e(p.strip()) for p in re.split(r"\n\s*\n", r["texto"].strip()) if p.strip()), e(assinatura(r)))
                      for r in relatos[:POR_CIDADE])
    return ('<section class="sec" id="sec-relatos">\n'
            '      <div><h2>Quem já serviu conta</h2><div class="eyebrow">%s · relatos de leitores</div></div>\n'
            '      <div class="body">%s<p class="relatos-nota">Relatos de leitores, publicados sem o nome de quem escreveu e depois de lidos pela equipe. '
            'Falam só da cidade e são opinião pessoal, não informação oficial. <a href="/contribuir?g=%s">Conte a sua vivência →</a></p></div>\n'
            '    </section>\n    ' % (e(cidade), cartoes, e(slug)))


ESTILO = ('<style id="css-relatos">.relato{margin:0 0 14px;padding:14px 16px;background:var(--surface);border:1px solid var(--line);'
          'border-left:4px solid var(--mark);border-radius:8px}.relato blockquote{margin:0}.relato blockquote p{margin:0 0 8px}'
          '.relato figcaption{font-size:1rem;color:var(--muted);font-weight:600}.relatos-nota{font-size:1rem;color:var(--muted)}</style>')
ALVO = '<section class="fix">'
MENU = re.compile(r'(<nav class="secnav"[^>]*><div class="wrap">\s*(?:<a href="#sec-[a-z]+">[^<]*</a>)+)')


def na_ficha(s, slug, relatos):
    """Põe a seção antes de "Serve ou já serviu em…?" e o item no menu de seções da ficha."""
    if s.count(ALVO) != 1 or "</head>" not in s:
        raise SystemExit("relatos: a ficha %s mudou de formato" % slug)
    cidade = re.search(r"<h2>Serve ou já serviu em ([^<?]+)\?</h2>", s)
    if not cidade:
        raise SystemExit("relatos: nome da cidade não encontrado em %s" % slug)
    s = s.replace(ALVO, secao(slug, html.unescape(cidade.group(1)), relatos) + ALVO, 1)
    s = MENU.sub(lambda m: m.group(1) + '<a href="#sec-relatos">Relatos</a>', s, count=1)
    return s.replace("</head>", ESTILO + "\n</head>", 1)


def gerar(g, destino, modo):
    slugs = {f[:-5] for f in os.listdir(destino) if re.fullmatch(r"[a-z0-9-]+-[a-z]{2}\.html", f)}
    por_cidade = carregar(slugs)
    for slug, relatos in sorted(por_cidade.items()):
        p = os.path.join(destino, slug + ".html")
        g.gravar(p, na_ficha(g.ler(p), slug, relatos))
    print("relatos: %d em %d fichas" % (sum(min(len(v), POR_CIDADE) for v in por_cidade.values()), len(por_cidade)))
    return por_cidade
