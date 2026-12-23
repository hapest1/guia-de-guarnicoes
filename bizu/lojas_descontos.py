#!/usr/bin/env python3
"""Lojas anunciantes nas páginas de descontos (só no site). Chamado por descontos.py.

Cadastro: lista "anunciantes" em bizu/descontos.json (pode não existir: sem loja, as páginas saem iguais às de hoje).
    {"id": "nome-da-loja", "nome": "...", "cidade": "manaus-am" ou "nacional", "desconto": "...", "quem": "...",
     "comprovacao": "...", "cupom": "..." (opcional), "link": "https://...", "inicio": "AAAA-MM-DD", "fim": "AAAA-MM-DD"}
O dia de início e o de fim contam (horário de Brasília). O cartão nasce escondido e só aparece dentro do período, então
some sozinho depois do fim, sem publicar de novo; na geração seguinte a loja vencida nem entra na página.
Só publica com "aviso_publicidade_aprovado": true no mesmo arquivo (ok do usuário no texto AVISO_PUBLICIDADE).
Toques no botão: evento "loja_clique" no GA4, com loja (id) e pagina. Sem imagem no cartão, então sem símbolo de Força.
"""
import datetime
import re

OBRIGATORIOS = ("id", "nome", "cidade", "desconto", "quem", "comprovacao", "link", "inicio", "fim")
OPCIONAIS = ("cupom",)
DIAS_MINIMO = 30  # patrocinio/tabela-precos.md: validade mínima de 30 dias
PREPARO = False  # os testes locais ligam para ver a página antes do ok do aviso
AVISO_PUBLICIDADE = ("<b>Confirme no local antes de usar.</b> Itens marcados como Publicidade são de lojas que anunciam no Bizu da Tropa. "
                     "Os demais vêm de fontes públicas, sem validade garantida e sem parceria com os locais. "
                     "O Bizu da Tropa não pede foto de identidade militar: quem comprova o direito é o local.")
SEM_OUTROS = "<p>Ainda não temos descontos de fontes públicas nesta cidade.</p>"

ESTILO = """<style id="css-lojas">.dc-loja{background:var(--surface);border:2px solid var(--mark);border-radius:10px;padding:16px;margin:0 0 16px;overflow-wrap:anywhere}.dc-loja[hidden]{display:none}
.dc-loja .dc-pub{display:inline-block;background:var(--mark-soft);color:var(--ink);border-radius:4px;padding:3px 10px;font-size:.875rem;font-weight:600}
.dc-pag .dc-loja h2{font-size:1.5rem;margin:10px 0 4px}.dc-loja p{margin:0 0 10px}.dc-loja .dc-of{font-size:1.0625rem}.dc-loja dl{margin:0 0 14px}.dc-loja dt{font-size:.875rem;color:var(--muted);margin-top:8px}.dc-loja dd{margin:0}
.dc-loja .dc-cupom{display:inline-block;border:1px dashed var(--muted);border-radius:6px;padding:2px 10px;font-weight:600;user-select:all;-webkit-user-select:all}
.dc-loja .dc-ver{display:flex;align-items:center;justify-content:center;min-height:48px;padding:8px 20px;border-radius:8px;background:var(--accent);color:var(--accent-ink);font-weight:600;text-decoration:none}@media(min-width:600px){.dc-loja .dc-ver{display:inline-flex}}</style>"""

SCRIPT = """<script>(function(){var d=document,h=new Date(Date.now()-108e5).toISOString().slice(0,10),n=0; /* data de Brasília */
[].forEach.call(d.querySelectorAll('.dc-loja'),function(l){if(l.getAttribute('data-inicio')<=h&&h<=l.getAttribute('data-fim')){l.hidden=false;n++}else l.parentNode.removeChild(l)});
if(!n)return;d.getElementById('dc-av').hidden=true;d.getElementById('dc-av-pub').hidden=false;
d.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('.dc-ver');if(!a)return;
try{gtag('event','loja_clique',{loja:a.closest('.dc-loja').getAttribute('data-loja'),pagina:location.pathname,transport_type:'beacon'})}catch(z){}});
})();</script>"""


def e(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def problemas(lojas, cidades):
    """Lista o que está errado no cadastro (vazia = tudo certo)."""
    if not isinstance(lojas, list):
        return ['"anunciantes" tem de ser uma lista']
    out, ids = [], set()
    for n, l in enumerate(lojas):
        if not isinstance(l, dict):
            out.append("anunciante %d: formato inválido" % n)
            continue
        quem = "anunciante %d (%s)" % (n, l.get("nome") or l.get("id") or "sem nome")
        faltam = [c for c in OBRIGATORIOS if not isinstance(l.get(c), str) or not l[c].strip()]
        out += ["%s: falta %s" % (quem, c) for c in faltam]
        out += ["%s: campo desconhecido %s" % (quem, c) for c in l if c not in OBRIGATORIOS + OPCIONAIS]
        if "cupom" in l and (not isinstance(l["cupom"], str) or not l["cupom"].strip()):
            out.append("%s: cupom vazio (sem cupom, tire o campo)" % quem)
        if "id" not in faltam:
            if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", l["id"]):
                out.append("%s: id só com letras minúsculas sem acento, números e hífen" % quem)
            if l["id"] in ids:
                out.append("%s: id repetido (%s)" % (quem, l["id"]))
            ids.add(l["id"])
        if "cidade" not in faltam and l["cidade"] != "nacional" and l["cidade"] not in cidades:
            out.append('%s: cidade %s não está em "cidades" de descontos.json' % (quem, l["cidade"]))
        if "link" not in faltam and not re.fullmatch(r"https://[^\s/\"<>]+\.[^\s\"<>]+", l["link"]):
            out.append("%s: o link tem de começar com https://" % quem)
        datas = {}
        for c in ("inicio", "fim"):
            if c in faltam:
                continue
            try:
                if not re.fullmatch(r"\d{4}-\d\d-\d\d", l[c]):
                    raise ValueError
                datas[c] = datetime.date.fromisoformat(l[c])
            except ValueError:
                out.append("%s: %s tem de ser uma data AAAA-MM-DD" % (quem, c))
        if len(datas) == 2 and (datas["fim"] - datas["inicio"]).days + 1 < DIAS_MINIMO:
            out.append("%s: período menor que %d dias" % (quem, DIAS_MINIMO))
    return out


def carregar(d, hoje=None):
    """Lojas ainda não vencidas, por cidade. Para a geração se o cadastro tiver erro ou o aviso não tiver ok."""
    lojas = d.get("anunciantes", [])
    erros = problemas(lojas, d["cidades"])
    if erros:
        raise SystemExit("descontos, lojas anunciantes:\n  - " + "\n  - ".join(erros))
    hoje = (hoje or datetime.date.today()).isoformat()
    por_cidade = {}
    for l in lojas:
        if l["fim"] >= hoje:
            por_cidade.setdefault(l["cidade"], []).append(l)
    if por_cidade and not PREPARO and d.get("aviso_publicidade_aprovado") is not True:
        raise SystemExit("descontos: há loja anunciante, mas o aviso da página ainda não tem o ok do usuário (aviso_publicidade_aprovado)")
    return por_cidade


def cartao(l):
    a, m, d = l["fim"].split("-")
    linhas = [("Quem tem direito", e(l["quem"])), ("Como comprovar na loja", e(l["comprovacao"]))]
    if l.get("cupom"):
        linhas.append(("Cupom", '<span class="dc-cupom">%s</span>' % e(l["cupom"])))
    linhas.append(("Válido até", "%s/%s/%s" % (d, m, a)))
    return ('<aside class="dc-loja" aria-label="Publicidade: %s" data-loja="%s" data-inicio="%s" data-fim="%s" hidden>'
            % (e(l["nome"]), l["id"], l["inicio"], l["fim"])
            + '<span class="dc-pub">Publicidade</span><h2>%s</h2><p class="dc-of">%s</p>' % (e(l["nome"]), e(l["desconto"]))
            + "<dl>%s</dl>" % "".join("<dt>%s</dt><dd>%s</dd>" % x for x in linhas)
            + '<a class="dc-ver" href="%s" target="_blank" rel="sponsored noopener">Ver a loja</a></aside>' % e(l["link"]))


def aviso(atual, lojas):
    """Sem loja, o aviso de hoje, sem mudar nada. Com loja, os dois: o script troca só enquanto houver loja no período."""
    if not lojas:
        return '<p class="dc-aviso">%s</p>' % atual
    return ('<p class="dc-aviso" id="dc-av">%s</p><!--lojas--><p class="dc-aviso" id="dc-av-pub" hidden>%s</p><!--/lojas-->'
            % (atual, AVISO_PUBLICIDADE))


def bloco(lojas):
    """Cartões das lojas (mais antigas primeiro). As marcas <!--lojas--> deixam o anúncio fora da conta de palavras (qualidade_adsense.py)."""
    if not lojas:
        return ""
    return "<!--lojas-->" + ESTILO + "".join(cartao(l) for l in sorted(lojas, key=lambda l: (l["inicio"], l["id"]))) + SCRIPT + "<!--/lojas-->"
