"""Bizu de Viagens (23/12/2026): /viagens/ (lista) e uma página por roteiro, só no site, com --viagens.

Os textos ficam em bizu/viagens/<slug>.md, no modelo do Leonardo; a lista e a ordem, em bizu/viagens/destinos.json.
Os dois são preenchidos por viagens_entrada.py, que lê a pasta de entrada, valida e prepara as fotos; viagens_lote.py
monta o pacote do lote em cima do site no ar. Destino sem arquivo .md não aparece.

Formato do .md:
    Título-gancho: ...
    Resumo: ...
    Quanto separar: ... (o bloco pode seguir em parágrafos e listas)
    ## Dia 1: Título do dia
    Manhã: / Tarde: / Noite: (ou **Manhã**, ou ### Manhã), seguidos de texto ou lista
    Dica do dia: ...
    ## Dicas práticas

As fotos vêm de bizu/viagens/fotos/<slug>/ (preparadas por viagens_fotos.py). Cada foto entra no primeiro turno que cita
o lugar; as que sobram vão para "Mais fotos". O crédito, com link para a origem e a licença, sai embaixo de cada uma.
"""
import html
import json
import os
import re
import shutil
import unicodedata

AQUI = os.environ.get("VIAGENS_BASE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "viagens"))  # outra base só para ensaio
FOTOS = os.environ.get("VIAGENS_FOTOS", os.path.join(AQUI, "fotos"))  # outra pasta só para prévia
PASTA = "/viagens/"
NOME = "Bizu de Viagens"
DESCRICAO = "Roteiros de viagem dia a dia, prontos para a folga e as férias da família militar: o que ver de manhã, à tarde e à noite."
TURNOS = ("manha", "tarde", "noite")
ROTULO = {"manha": "Manhã", "tarde": "Tarde", "noite": "Noite"}
REGIOES = (("norte", "Norte", "AC AP AM PA RO RR TO"), ("nordeste", "Nordeste", "AL BA CE MA PB PE PI RN SE"),
           ("centro-oeste", "Centro-Oeste", "DF GO MT MS"), ("sudeste", "Sudeste", "ES MG RJ SP"), ("sul", "Sul", "PR RS SC"))
ESTADOS = {"AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás",
           "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí",
           "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins"}
REGIAO = {uf: chave for chave, _, ufs in REGIOES for uf in ufs.split()}
IC = {
    "manha": '<path d="M3 18h18M6 18a6 6 0 0 1 12 0M12 5v3M4.6 9.6l2 2M19.4 9.6l-2 2"/>',
    "tarde": '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6L7 7M17 17l1.4 1.4M18.4 5.6L17 7M7 17l-1.4 1.4"/>',
    "noite": '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
    "dica": '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.6 10.8c.6.5.9 1.1.9 1.8V16h5.4v-.4c0-.7.3-1.3.9-1.8A6 6 0 0 0 12 3z"/>',
    "carteira": '<path d="M4 7h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2zM4 7a2 2 0 0 1 2-2h10v2M16 13.5h.01"/>',
    "lista": '<path d="M9 6h11M9 12h11M9 18h11M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2"/>',
    "seta": '<path d="M5 12h14M13 6l6 6-6 6"/>',
}


class RoteiroRuim(SystemExit):
    """Roteiro que não pode ir ao ar; .erros traz uma mensagem por problema."""

    def __init__(self, onde, erros):
        super().__init__("viagens: %s: %s" % (onde, "; ".join(erros)))
        self.erros = erros


def e(t):
    return html.escape(str(t), quote=True)


def n_dias(n):
    return "%d dia%s" % (n, "" if n == 1 else "s")


def rico(t):
    t = e(t.strip())
    t = re.sub(r"^[a-zà-ü]", lambda m: m.group(0).upper(), t).replace("R$ ", "R$\u00a0")
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", t)


def simples(t):
    return re.sub(r"[*_#]", "", t).strip()


def svg(ic, tam=22):
    return ('<svg viewBox="0 0 24 24" width="%d" height="%d" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" '
            'stroke-linejoin="round" aria-hidden="true">%s</svg>' % (tam, tam, IC[ic]))


# ---------------------------------------------------------------- leitura do texto
# O nome do campo precisa vir seguido de dois-pontos, negrito ou fim da linha: "Tarde livre na praia" é texto, não é o turno.
CAMPO = r"^\s*(?:[-*]\s+)?(?:#+\s*)?(?:\*\*)?\s*%s\s*(?::\s*\*\*|\*\*\s*:?|:|$)\s*(.*)$"
TURNO = re.compile(CAMPO % r"((?:o )?dia (?:inteiro|todo)|manhã\s*(?:e|/)\s*tarde|tarde\s*(?:e|/)\s*noite|Manhã|Tarde|Noite)(?:\s*\([^)]*\))?", re.I)
OPCAO = re.compile(r"^\s*\*\*\s*Opção\s+(?:[A-Z]|\d)\b", re.I)  # "**Opção A, Lapa:** ...": o dia todo à escolha do leitor
DICA = re.compile(CAMPO % r"(?:Dica(?: prática)?(?: do dia)?)", re.I)
QUANTO = re.compile(CAMPO % r"(?:Quanto separar)(?:\s*\([^)]*\))?", re.I)
ONDE_FICAR = True  # Júlia liberou em todos os destinos (23/12/2026), com o texto do roteiro e sem link; False tira a seção de todas as páginas
ONDE = re.compile(r"^\s*(?:#+\s*)?\**\s*Onde ficar\b[^*:]*:?\s*\**\s*:?\s*$", re.I)
ANTES = re.compile(r"^\s*(?:#+\s*)?\**\s*(Antes de ir)\b[^*:]*:?\s*\**\s*:?\s*$", re.I)
MARCA = re.compile(r"\s*\[FOTO:\s*([^\]]+)\]", re.I)


def turno_de(nome):
    """(primeiro turno, turnos que o texto cobre, título): "Dia inteiro" vale por manhã e tarde."""
    p = plano(nome).split()
    if "dia" in p:
        return "manha", ("manha", "tarde"), "Dia inteiro"
    k = tuple(x for x in p if x in TURNOS)
    return k[0], k, ROTULO[k[0]] if len(k) == 1 else "%s e %s" % (ROTULO[k[0]], ROTULO[k[1]].lower())


def resto(t):
    """O que sobra depois do nome do campo; "**Manhã: Praia** texto" deixa um negrito sem abertura."""
    return "**" + t if t.count("**") % 2 else t


def blocos(linhas):
    """Parágrafos e listas simples (um nível)."""
    saida, lista, par, tabela = [], [], [], []

    def fecha():
        if par:
            saida.append("<p>%s</p>" % rico(" ".join(par)))
            par.clear()
        if lista:
            saida.append("<ul>%s</ul>" % "".join("<li>%s</li>" % rico(x) for x in lista))
            lista.clear()
        if tabela:
            saida.append('<table class="v-tab"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % ("".join("<th>%s</th>" % rico(c) for c in tabela[0]),
                         "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % rico(c) for c in l) for l in tabela[1:])))
            tabela.clear()
    for ln in linhas:
        if ln.lstrip().startswith("|"):
            if not tabela:
                fecha()
            cel = [c.strip() for c in ln.strip().strip("|").split("|")]
            if not all(re.fullmatch(r":?-+:?", c) for c in cel):
                tabela.append(cel)
            continue
        if tabela:
            fecha()
        m = re.match(r"^\s*(?:[-*•]|\d+[.)])\s+(.*)$", ln)
        if m:
            if par:
                fecha()
            lista.append(m.group(1))
        elif re.match(r"^\s*#{3,}\s+", ln):
            fecha()
            saida.append("<h3>%s</h3>" % rico(re.sub(r"^\s*#+\s+", "", ln)))
        elif not ln.strip() or re.fullmatch(r"\s*-{3,}\s*", ln):
            fecha()
        elif lista and ln.startswith(" "):
            lista[-1] += " " + ln.strip()
        else:
            if lista or par and re.match(r"\s*\*\*[^*]+:\s*\*\*", ln):  # "**Alternativa:** ..." começa outro parágrafo
                fecha()
            par.append(ln.strip())
    fecha()
    return "".join(saida)


def separa_onde_ficar(texto):
    """(texto sem a seção "Onde ficar", linhas da seção). Ela vai até o próximo título, "Antes de ir" ou risco."""
    fica, onde, dentro = [], [], False
    for ln in texto.replace("\r", "").split("\n"):
        if ONDE.match(ln):
            dentro = True
        elif dentro and (re.match(r"\s*#{1,4}\s|\s*-{3,}\s*$|\*\*\s*Dia\s+\d", ln) or ANTES.match(ln)):
            dentro = False
            fica.append(ln)
        else:
            (onde if dentro else fica).append(ln)
    return "\n".join(fica), onde


def ler_roteiro(texto, onde):
    texto, onde_ficar = separa_onde_ficar(texto)
    texto = re.sub(r"(?mi)^#{1,4}\s*\**\s*(Antes de ir\b[^\n*]*?)\s*\**\s*$", r"**\1**", texto)  # "## Antes de ir" também vale
    texto = unicodedata.normalize("NFC", texto.replace("\r", ""))
    texto = re.sub(r"(?m)^(?:#{1,4}\s*\**|\*\*)\s*(Dia\s+\d+\b)", r"## \1", texto)  # "### Dia 1" e "**Dia 1**" também valem
    erros = []
    if re.search(r"https?://|www\.", texto):
        erros.append("tem link para outro site")
    partes = re.split(r"(?m)^##\s+(?!#)", texto)
    topo, r = partes[0], {"dias": [], "extras": [], "onde_ficar": onde_ficar}
    campos = {"titulo": r"T[íi]tulo(?:-gancho)?", "resumo": r"Resumo(?: \([^)]*\))?", "quando": r"Melhor época", "quanto": r"Quanto separar(?: \([^)]*\))?"}
    atual = None
    for ln in topo.split("\n"):
        achou = False
        if re.fullmatch(r"\s*-{3,}\s*", ln):  # risco de separação do modelo
            continue
        if ANTES.match(ln):
            atual, r["antes"] = "antes", []
            continue
        for k, nome in campos.items():
            m = re.match(CAMPO % nome, ln, re.I)
            if m:
                atual, achou = k, True
                r[k] = [resto(m.group(1))]
        if not achou and atual and not ln.startswith("# "):
            r[atual].append(ln)
    for p in partes[1:]:
        cab, _, corpo = p.partition("\n")
        cab, linhas = simples(cab), corpo.split("\n")
        m = re.match(r"Dia\s+(\d+)\s*[:.–-]?\s*(.*)$", cab, re.I)
        if not m:
            k = next((k for k, nome in campos.items() if re.match(nome + r"(?:\s*\([^)]*\))?\s*:?$", cab, re.I)), None)
            if k:
                r[k] = [ln for ln in linhas]
            else:
                r["extras"].append((cab, blocos(linhas)))
            continue
        dia, onde_vai = {"n": int(m.group(1)), "titulo": m.group(2), "antes": [], "dica": [], "quanto": [], "marcas": [], "rotulos": {}, "cobertos": set()}, "antes"
        for ln in linhas:
            t, d, q = TURNO.match(ln), DICA.match(ln), QUANTO.match(ln)
            if t:
                onde_vai, cobre, dia_rotulo = turno_de(t.group(1))
                if set(cobre) & dia["cobertos"]:
                    erros.append("dia %d com %s duas vezes" % (dia["n"], dia_rotulo))
                dia["cobertos"] |= set(cobre)
                dia["rotulos"][onde_vai] = dia_rotulo
                dia[onde_vai] = [resto(t.group(2))]
            elif OPCAO.match(ln) and not dia["cobertos"]:  # vale por manhã e tarde; a Noite continua obrigatória
                onde_vai, dia["cobertos"], dia["rotulos"]["manha"], dia["manha"] = "manha", {"manha", "tarde"}, "Escolha uma opção", [ln]
            elif q:
                onde_vai, dia["quanto"] = "quanto", [resto(q.group(1))]
            elif d:
                onde_vai, dia["dica"] = "dica", dia["dica"] + [resto(d.group(1))]
            else:
                dia[onde_vai].append(ln)
        for k in TURNOS:  # [FOTO: lugar] diz onde a foto entra e sai do texto
            dia["marcas"] += [(k, x.strip()) for ln in dia.get(k, []) for x in MARCA.findall(ln)]
            dia[k] = [MARCA.sub("", ln) for ln in dia.get(k, [])]
        r["dias"].append(dia)
    erros += ["falta o campo %s" % n for k, n in (("titulo", "Título-gancho:"), ("resumo", "Resumo:")) if not simples(" ".join(r.get(k, [])))]
    erros += ["dia %d sem %s" % (d["n"], ROTULO[t]) for d in r["dias"] for t in TURNOS if (t not in d["cobertos"] or t in d["rotulos"]) and not "".join(d.get(t, [])).strip()]
    numeros = [d["n"] for d in r["dias"]]
    if not numeros:
        erros.append('nenhum dia encontrado (use "## Dia 1: título")')
    elif numeros != list(range(1, len(numeros) + 1)):
        erros.append("dias fora de ordem ou faltando (%s)" % ", ".join(map(str, numeros)))
    if len(numeros) > 7:
        erros.append("%d dias; o limite é 7" % len(numeros))
    if erros:
        raise RoteiroRuim(onde, erros)
    r["resumo"] = [re.sub(r"^[a-zà-ü]", lambda m: m.group(0).upper(), " ".join(r["resumo"]).strip())]
    r["titulo"], r["resumo"] = simples(" ".join(r["titulo"])), simples(" ".join(" ".join(r["resumo"]).split()))
    return r


# ---------------------------------------------------------------- fotos
LIGACAO = set("a o as os e de da do das dos em no na nos nas".split())
FOTO_CARD = "(min-width:1040px) 490px, (min-width:700px) 46vw, 94vw"
FOTO_LARGA = "(min-width:1040px) 930px, 92vw"


def plano(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return " %s " % re.sub(r"[^a-z0-9]+", " ", t).strip()


def ler_fotos(slug):
    p = os.path.join(FOTOS, slug, "fotos.json")
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as f:
        fotos = json.load(f)
    for x in fotos:
        falta = [k for k in ("nome", "lugar", "cidade", "autor", "licenca", "origem") if not x.get(k)]
        if falta:
            raise SystemExit("viagens: foto %s sem %s" % (x.get("nome"), ", ".join(falta)))
        x["src"] = "%sfotos/%s/%s" % (PASTA, slug, x["nome"])
        x["legenda"] = x["lugar"] if plano(x["cidade"]).strip() in plano(x["lugar"]) else "%s, %s" % (x["lugar"], x["cidade"])
        x["alt"] = "%s: %s" % (x["legenda"], x["descricao"]) if x.get("descricao") else x["legenda"]
    return fotos


def repartir(d):
    """Põe cada foto na marca [FOTO: lugar] que combina, senão no primeiro turno que cita o lugar; devolve as que sobraram."""
    cidades = {w for x in d["fotos"] for w in plano(x["cidade"]).split()}

    def chaves(nome):
        p = {w for w in plano(nome).split() if w not in LIGACAO}
        return p - cidades or p
    dias, sobra = d["r"]["dias"], []
    marcas = [(x, k, chaves(m)) for x in dias for k, m in x["marcas"]]
    for f in d["fotos"]:
        c, lista = chaves(f.get("marca") or f["lugar"]), lambda x, k: x.setdefault("fotos", {}).setdefault(k, [])
        boas = [(len(c & m), len(m)) + (i,) for i, (x, k, m) in enumerate(marcas) if c <= m or m <= c]
        if boas:
            melhor = max(b[0] for b in boas)
            x, k, _ = min((marcas[b[2]] for b in boas if b[0] == melhor), key=lambda m: len(lista(m[0], m[1])))
        else:
            x, k = next(((x, k) for x in dias for k in TURNOS if len(c) > 1 and c <= set(plano(" ".join(x[k])).split())), (None, None))
        (lista(x, k) if x else sobra).append(f)
    achadas = [chaves(f["lugar"]) for f in d["fotos"]]
    d["faltam"] = list(dict.fromkeys(m for x in dias for _, m in x["marcas"] if not any(c <= chaves(m) or chaves(m) <= c for c in achadas)))
    return sobra


def imagem(f, tam, capa=False):
    return ('<img src="%s.webp" srcset="%s-640.webp %dw, %s.webp %dw" sizes="%s" width="%d" height="%d" alt="%s" %s decoding="async">'
            % (f["src"], f["src"], f["w2"], f["src"], f["w"], tam, f["w"], f["h"], e(f["alt"]), 'fetchpriority="high"' if capa else 'loading="lazy"'))


def credito(f):
    fora = '<a href="%s" target="_blank" rel="noopener">%s</a>'
    origem = fora % (e(f["origem"]), e(f["autor"] + (" / " + f["fonte"] if f.get("fonte") else "")))
    return '<span class="v-cred">Foto: %s, %s</span>' % (origem, (fora % (e(f["licenca_url"]), e(f["licenca"])) if f.get("licenca_url") else e(f["licenca"])))


def galeria(fotos):
    if not fotos:
        return ""
    return '<div class="v-fotos%s">%s</div>' % (" uma" if len(fotos) == 1 else "", "".join(
        '<figure>%s<figcaption><b>%s</b>%s</figcaption></figure>' % (imagem(f, FOTO_LARGA if len(fotos) == 1 else FOTO_CARD), e(f["legenda"]), credito(f)) for f in fotos))


def ficha(g, f):
    o = {"@type": "ImageObject", "contentUrl": g.NOVO + f["src"] + ".webp", "url": g.NOVO + f["src"] + ".webp", "name": f["legenda"], "caption": f["alt"], "width": f["w"], "height": f["h"],
         "creditText": f["autor"] + (" / " + f["fonte"] if f.get("fonte") else ""), "creator": {"@type": "Person", "name": f["autor"]}, "copyrightNotice": f["autor"],
         "acquireLicensePage": f["origem"], "contentLocation": {"@type": "Place", "name": f["legenda"]}}
    if f.get("licenca_url"):
        o["license"] = f["licenca_url"]
    return o


# ---------------------------------------------------------------- desenhos nossos
def pinheiro(x, y, k, cor):
    return ('<g transform="translate(%s %s) scale(%s)"><rect x="-3" y="0" width="6" height="14" fill="#5B3B22"/>'
            '<path d="M0-62l17 28h-9l14 22h-10l12 16h-48l12-16h-10l14-22h-9z" fill="%s"/></g>' % (x, y, k, cor))


def ipe(x, y, k):
    return ('<g transform="translate(%s %s) scale(%s)"><path d="M-3 0c1-20 0-30-10-42l4-2c6 6 8 10 9 16 2-8 6-14 13-19l3 3c-10 10-13 20-12 44z" fill="#6B4A2E"/>'
            '<g fill="#F2C230"><circle cx="-18" cy="-50" r="17"/><circle cx="4" cy="-62" r="22"/><circle cx="24" cy="-50" r="16"/></g>'
            '<g fill="#FFDB66"><circle cx="-20" cy="-55" r="8"/><circle cx="0" cy="-70" r="10"/><circle cx="22" cy="-55" r="7"/></g></g>' % (x, y, k))


def casa(x, y, k, parede="#F7EFD9"):
    return ('<g transform="translate(%s %s) scale(%s)"><rect x="-44" y="-52" width="88" height="52" fill="%s"/>'
            '<path d="M-44-52L0-104 44-52z" fill="%s"/><path d="M-56-48L0-114 56-48l-7 6L0-100l-49 58z" fill="#8E3B2B"/>'
            '<g stroke="#5B3520" stroke-width="5" fill="none"><path d="M-42 0v-52h84V0M-42-52L0-98l42 46M0-98v46M-42-26h20M22-26h20M-42-52l20 26M42-52L22-26"/></g>'
            '<rect x="-10" y="-30" width="20" height="30" fill="#2C5A37"/><g fill="#FFD98A"><rect x="-34" y="-20" width="14" height="14"/><rect x="20" y="-20" width="14" height="14"/><rect x="-8" y="-78" width="16" height="16"/></g>'
            '<g fill="#D9476B"><circle cx="-33" cy="-5" r="3.5"/><circle cx="-27" cy="-6" r="3.5"/><circle cx="-21" cy="-5" r="3.5"/><circle cx="21" cy="-5" r="3.5"/><circle cx="27" cy="-6" r="3.5"/><circle cx="33" cy="-5" r="3.5"/></g></g>' % (x, y, k, parede, parede))


def flores(x, y, cor):
    return "".join('<circle cx="%s" cy="%s" r="9" fill="%s"/><circle cx="%s" cy="%s" r="3.5" fill="#fff" opacity=".45"/>' % (x + i * 17, y - (i % 2) * 7, cor, x + i * 17 - 2, y - (i % 2) * 7 - 3) for i in range(7))


def arte(qual):
    if qual == "serra":
        dentro = ('<rect width="800" height="420" fill="url(#v-ceu)"/><circle cx="640" cy="92" r="42" fill="#FFE7A8"/>'
                  '<path d="M0 230l110-90 90 60 120-110 130 110 110-70 240 130v160H0z" fill="#8DB4A0"/>'
                  '<path d="M0 285l150-80 150 60 170-85 160 80 170-60v220H0z" fill="#5B8F6C"/>'
                  # cachoeira
                  '<path d="M560 214h74l22 120H540z" fill="#4A5A4C"/><path d="M582 214h30l12 124h-54z" fill="#E9F6FA"/><path d="M590 214l-4 122M602 214l4 122" stroke="#B7DCE8" stroke-width="4"/>'
                  '<ellipse cx="598" cy="340" rx="62" ry="13" fill="#CDEAF2"/>'
                  + "".join(pinheiro(x, y, k, c) for x, y, k, c in ((60, 300, 1.2, "#2F6143"), (118, 312, .95, "#3A7350"), (480, 306, 1.1, "#2F6143"), (524, 318, .8, "#3A7350"), (690, 306, 1.25, "#2F6143"), (752, 318, 1, "#3A7350")))
                  + '<path d="M0 330q200-34 400-8t400-6v104H0z" fill="#3F7A4C"/><path d="M0 366q240-24 430-4t370-10v68H0z" fill="#2F6440"/>'
                  + casa(210, 352, 1.35) + casa(372, 356, 1.05, "#F3DDB8")
                  + flores(24, 392, "#6C7FD8") + flores(300, 398, "#8E6FD0") + flores(660, 390, "#6C7FD8"))
        ceu = ("#7FB9D9", "#DDEFEA")
    else:
        dentro = ('<rect width="800" height="420" fill="url(#v-ceu)"/><circle cx="400" cy="196" r="62" fill="#FFE3A0"/>'
                  '<path d="M0 250q200-26 400-10t400-12v192H0z" fill="#C98A56"/>'
                  # torres e cúpulas
                  '<g fill="#F6F4EC"><rect x="372" y="104" width="22" height="146"/><rect x="406" y="104" width="22" height="146"/><rect x="394" y="168" width="12" height="9"/>'
                  '<rect x="256" y="240" width="288" height="16"/><path d="M280 240a38 30 0 0 1 76 0z"/><path d="M446 210h84a42 32 0 0 1-84 0z"/></g><g fill="#D8D5C6"><rect x="386" y="104" width="8" height="146"/><rect x="420" y="104" width="8" height="146"/></g>'
                  # igreja de colunas curvas
                  '<g fill="none" stroke="#F6F4EC" stroke-width="9" stroke-linecap="round"><path d="M60 330q46-60 44-146M88 332q28-62 26-150M124 334V178M160 332q-28-62-26-150M188 330q-46-60-44-146"/></g>'
                  '<path d="M92 240q32 12 64 0l10 44q-42 16-84 0z" fill="#6FB4CF" opacity=".75"/><path d="M124 178v-34M114 154h20" stroke="#F6F4EC" stroke-width="5"/>'
                  '<path d="M0 322q220-24 420-4t380-12v114H0z" fill="#7FA35A"/><path d="M250 344q160-20 300 0t250-6v44q-120 16-270 4t-280-2z" fill="#7CC3DA"/><path d="M300 354h70M430 362h90M600 354h60" stroke="#D8F0F6" stroke-width="4" stroke-linecap="round"/>'
                  '<path d="M0 384q240-18 430-4t370-8v48H0z" fill="#4F7F45"/>'
                  + ipe(258, 352, 1.05) + ipe(590, 338, 1.2)
                  # cristais
                  + '<g transform="translate(700 398)"><path d="M-46 0l-12-50 14-22 16 20 2 52z" fill="#CFE6F5"/><path d="M-44-72l2 72h16l-2-52z" fill="#A9CDE6"/><path d="M-22 0l-4-92 20-30 20 30-2 92z" fill="#E6F3FB"/><path d="M-6-122l2 122H12l2-92z" fill="#B9D8EC"/><path d="M14 0l6-58 18-20 12 24-10 54z" fill="#DCCDF0"/><path d="M38-78l-8 78h10l10-54z" fill="#BFA9E0"/></g>')
        ceu = ("#5E9FD0", "#FBDDA9")
    i = "v-ceu-" + qual
    return ('<svg class="v-arte" viewBox="0 0 800 420" preserveAspectRatio="xMidYMax slice" aria-hidden="true" focusable="false"><defs><linearGradient id="%s" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0" stop-color="%s"/><stop offset=".75" stop-color="%s"/></linearGradient></defs>%s</svg>' % (i, ceu[0], ceu[1], dentro.replace("v-ceu", i)))


def tipografia(d):
    """Cartão sem foto: só cor da região e a sigla do estado, para não parecer foto nem buraco."""
    chave = REGIAO[d["ufs"][0]]
    return '<div class="v-tipo v-%s" aria-hidden="true"><b>%s</b><span>%s</span></div>' % (chave, " + ".join(d["ufs"]), next(n for c, n, _ in REGIOES if c == chave))


ESTILO = """<style id="css-viagens">
#viagens{padding-bottom:32px}#viagens .bz-hero .crumbs-g{color:var(--brand-muted);margin:0 0 6px}#viagens .bz-hero .crumbs-g a{color:var(--gold,#DDB05A)}#viagens .bz-hero h1{max-width:22ch}
#viagens .bz-hero p{max-width:56ch}
.v-arte{display:block;width:100%;height:100%}
.v-corpo{max-width:1040px;margin:0 auto;padding-inline:var(--gutter-l) var(--gutter-r)}
.v-lista{list-style:none;margin:-34px 0 0;padding:0;display:grid;gap:20px;position:relative}
.v-lista>li{display:flex;flex-direction:column}.v-card{display:flex;flex-direction:column;align-items:stretch;padding:0;flex:1;background:var(--surface);border:1px solid var(--line);border-radius:var(--r-card);overflow:hidden;box-shadow:var(--sombra);color:var(--ink);text-decoration:none;transition:transform .18s,box-shadow .18s}
.v-card:hover{transform:translateY(-3px);box-shadow:0 10px 28px rgba(17,38,26,.16)}.v-card:focus-visible{outline:3px solid var(--mark);outline-offset:3px}
.v-foto{position:relative;aspect-ratio:16/9;overflow:hidden}.v-selo{position:absolute;left:14px;top:14px;background:#11261A;color:#DDB05A;border-radius:99px;padding:6px 14px;font:700 1rem/1.2 var(--body)}
.v-tx{display:flex;flex-direction:column;flex:1;padding:18px 18px 20px}.v-uf{color:var(--muted);font-size:.9375rem}.v-card h2{font:700 1.9rem/1.05 var(--display);margin:2px 0 8px}.v-card p{margin:0 0 16px;line-height:1.5}
.v-ir{display:inline-flex;align-items:center;gap:8px;margin-top:auto;color:var(--accent);font-weight:700}
.v-capa{height:clamp(190px,34vw,360px);margin-top:-34px;position:relative;border-radius:var(--r-card);overflow:hidden;box-shadow:var(--sombra)}
.v-dias{position:sticky;top:var(--hdr,49px);z-index:5;background:var(--bg);margin:14px 0 0;padding:10px 0;display:flex;gap:8px;overflow-x:auto;scrollbar-width:none}.v-dias::-webkit-scrollbar{display:none}
.v-dias a{flex:1 0 auto;display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:0 16px;border:1px solid var(--line);border-radius:99px;background:var(--surface);color:var(--ink);font-weight:600;text-decoration:none;white-space:nowrap}
.v-dias a:hover{border-color:var(--accent)}.v-dias a.on{background:#11261A;border-color:#11261A;color:#DDB05A}
.v-dia,.v-bloco{background:var(--surface);border:1px solid var(--line);border-radius:var(--r-card);box-shadow:var(--sombra);margin-top:16px;padding:20px 18px;scroll-margin-top:calc(var(--hdr,49px) + 72px)}
.v-dia>header{display:flex;gap:14px;align-items:center;margin-bottom:16px}.v-n{flex:none;display:grid;place-items:center;align-content:center;width:58px;height:58px;border-radius:14px;background:#11261A;color:#DDB05A;font:700 1.75rem/1 var(--display)}.v-n small{font:600 .75rem/1 var(--body);color:#B9C7B4;margin-bottom:3px}
.v-dia h2,.v-bloco h2{font:700 1.6rem/1.1 var(--display);margin:0}.v-dia h3{font:700 1.2rem/1.2 var(--display);margin:0 0 4px}
.v-turno{position:relative;padding:0 0 18px 52px}.v-turno::before{content:"";position:absolute;left:18px;top:36px;bottom:0;width:2px;background:var(--line)}.v-turno:last-of-type::before{display:none}
.v-turno>svg{position:absolute;left:0;top:-4px;box-sizing:border-box;width:38px;height:38px;padding:8px;border-radius:50%;background:var(--mark-soft);color:var(--mark-ink,#8A6416)}
#viagens :is(.v-turno,.v-bloco,.v-dica,.v-antes) :is(p,ul){margin:0 0 8px;line-height:1.6;max-width:70ch}#viagens :is(.v-turno,.v-bloco,.v-dica) ul{padding-left:1.15em}#viagens :is(.v-turno,.v-bloco) li{margin-bottom:6px}
.v-fotos{display:grid;gap:14px;margin:12px 0 6px}.v-fotos figure{margin:0;min-width:0}.v-fotos img{display:block;width:100%;height:auto;aspect-ratio:3/2;object-fit:cover;border-radius:var(--r);background:var(--line)}.v-fotos figcaption{padding:7px 2px 0;line-height:1.4}.v-fotos b{display:block}
.v-capa.v-sem{height:clamp(150px,18vw,190px)}
.v-cred{color:var(--muted);font-size:.875rem;overflow-wrap:anywhere}.v-cred a{color:inherit;text-decoration:underline;text-underline-offset:2px}.v-foto img,.v-capa img{display:block;width:100%;height:100%;object-fit:cover}#viagens .v-credcapa{margin:8px 2px 0;max-width:none}.v-card+.v-cred{display:block;margin:7px 4px 0}
.v-quanto{margin:0 0 12px;padding:12px 14px;border:1px solid var(--line);border-radius:var(--r);display:flex;gap:10px}.v-quanto>svg{flex:none;color:var(--mark-ink,#8A6416);margin-top:1px}#viagens .v-quanto p{margin:2px 0 0;line-height:1.6;max-width:70ch}
#viagens .v-tab{width:100%;min-width:0;max-width:560px;border-collapse:collapse;margin:0 0 12px}#viagens .v-tab :is(th,td){min-width:0;white-space:normal;position:static;padding:10px 4px;border-bottom:1px solid var(--line);text-align:left}#viagens .v-tab :is(th,td):last-child{text-align:right;text-wrap:balance}.v-tab td:last-child{font-weight:700}
.v-dica{display:flex;gap:10px;background:var(--mark-soft);border-radius:var(--r);padding:12px 14px}.v-dica>svg{flex:none;color:var(--mark-ink,#8A6416);margin-top:1px}#viagens .v-dica p:last-child{margin:0}
.v-bloco>h2{display:flex;align-items:center;gap:10px;margin-bottom:12px}.v-bloco>h2 svg{color:var(--mark-ink,#8A6416)}
.v-guar{display:flex;flex-wrap:wrap;gap:8px}.v-guar a{display:inline-flex;align-items:center;min-height:44px;padding:0 16px;border:1px solid var(--line);border-radius:99px;text-decoration:none;font-weight:600}
.v-outros{margin-top:28px}.v-outros>h2{font:700 1.6rem/1.1 var(--display);margin:0 0 14px}.v-outros .v-lista{margin:0}.v-todos{display:inline-flex;align-items:center;gap:8px;min-height:48px;margin-top:14px;font-weight:700}
.v-lista>li[hidden]{display:none}
.v-tipo{box-sizing:border-box;width:100%;height:100%;display:flex;flex-direction:column;justify-content:flex-end;padding:16px 18px;color:#F4F6EF;background:#1E4F2C}.v-tipo b{font:700 clamp(3.6rem,17vw,5.6rem)/.9 var(--display);letter-spacing:.01em}.v-tipo span{font:600 1rem/1.3 var(--body);margin-top:4px}
.v-norte{background:#1F5A3A}.v-nordeste{background:#8A4216}.v-centro-oeste{background:#6B5312}.v-sudeste{background:#234B6B}.v-sul{background:#5A3560}
.v-filtro{background:var(--surface);border:1px solid var(--line);border-radius:var(--r-card);box-shadow:var(--sombra);margin:-34px 0 0;padding:16px 16px 12px;position:relative;display:grid;gap:14px}.v-filtro[hidden]{display:none}.v-filtro+.v-lista{margin-top:20px}
.v-filtro fieldset{border:0;margin:0;padding:0;min-width:0}.v-filtro legend,.v-sel>span{display:block;padding:0;margin:0 0 6px;font-weight:700}
.v-ops{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;margin:0 -16px;padding:4px 16px}.v-ops::-webkit-scrollbar{display:none}.v-ops label{position:relative;flex:none;display:block;margin:0}
.v-ops input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer}.v-ops span{display:flex;align-items:center;justify-content:center;min-height:48px;min-width:48px;box-sizing:border-box;padding:0 16px;border:1px solid var(--line);border-radius:99px;background:var(--surface);color:var(--ink);font-weight:600;white-space:nowrap}
.v-ops input:checked+span{background:#11261A;border-color:#DDB05A;color:#DDB05A}.v-ops input:focus-visible+span,.v-sel select:focus-visible,.v-limpa:focus-visible{outline:3px solid var(--mark);outline-offset:2px}
.v-sel{display:block;margin:0}.v-sel select{display:block;width:100%;min-height:48px;box-sizing:border-box;margin:0;padding:0 12px;border:1px solid var(--line);border-radius:var(--r);background:var(--surface);color:var(--ink);font:600 1rem/1.2 var(--body)}
.v-pe{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:48px;border-top:1px solid var(--line);padding-top:8px}#viagens .v-conta{margin:0;font-weight:700}
.v-limpa{min-height:48px;margin:0;padding:0 14px;border:1px solid var(--line);border-radius:99px;background:transparent;color:var(--accent);font:700 1rem/1.2 var(--body);cursor:pointer}.v-limpa[hidden]{display:none}
@media (max-width:699px){.v-turno .v-fotos{margin-left:-52px;position:relative;z-index:1}}
@media (min-width:700px){.v-filtro{padding:20px 22px 12px;grid-template-columns:minmax(0,1fr) 230px}.v-filtro fieldset:first-of-type{grid-column:1/-1}.v-ops{flex-wrap:wrap;overflow:visible;margin:0;padding:0}.v-sel{grid-column:2;grid-row:2}.v-pe{grid-column:1/-1}.v-lista{grid-template-columns:repeat(2,minmax(0,1fr))}.v-dia,.v-bloco{padding:26px 28px}.v-dia h2,.v-bloco h2{font-size:1.9rem}.v-fotos:not(.uma){grid-template-columns:1fr 1fr}.v-fotos:not(.uma) figure:last-child:nth-child(odd){grid-column:1/-1}.v-fotos:not(.uma) figure:last-child:nth-child(odd) img,.v-fotos.uma img{aspect-ratio:2/1}.v-par{display:grid;grid-template-columns:1fr 1fr;gap:16px;align-items:start}}
@media (prefers-reduced-motion:reduce){.v-card{transition:none}.v-card:hover{transform:none}}
@media print{.v-dias,.v-outros{display:none}.v-dia{break-inside:avoid;box-shadow:none}}
</style>
"""
SCRIPT = """<script>(function(){var n=document.querySelector('.v-dias');if(!n||!window.IntersectionObserver)return;var a=[].slice.call(n.children),t=document.querySelector('.top');
function h(){if(t)document.documentElement.style.setProperty('--hdr',(getComputedStyle(t).position==='sticky'||getComputedStyle(t).position==='fixed'?t.offsetHeight:0)+'px')}h();addEventListener('resize',h);
var o=new IntersectionObserver(function(l){l.forEach(function(x){if(!x.isIntersecting){a.forEach(function(b){if(b.hash==="#"+x.target.id){b.classList.remove("on");b.removeAttribute("aria-current")}});return}a.forEach(function(b){var s=b.hash==='#'+x.target.id;b.classList.toggle('on',s);if(s){b.setAttribute('aria-current','true');n.scrollTo({left:b.offsetLeft-n.clientWidth/2+b.offsetWidth/2,behavior:'smooth'})}else b.removeAttribute('aria-current')})})},{rootMargin:'-25% 0px -65% 0px'});
[].forEach.call(document.querySelectorAll('.v-dia'),function(d){o.observe(d)})})()</script>
"""
FILTRO = """<script>(function(){var f=document.getElementById('v-filtro');if(!f||!window.URLSearchParams)return;var l=[].slice.call(document.querySelectorAll('#v-lista>li')),s=f.uf,op=[].slice.call(s.options),c=f.querySelector('.v-conta'),b=f.querySelector('.v-limpa');
function rd(n,v){[].forEach.call(f.querySelectorAll('input[name='+n+']'),function(x){x.checked=x.value===v})}
function val(n){var x=f.querySelector('input[name='+n+']:checked');return x?x.value:''}
function tem(a,v){return !v||(' '+a+' ').indexOf(' '+v+' ')>-1}
function estados(v){var r=val('regiao');s.textContent='';op.forEach(function(o){if(!o.value||!r||o.getAttribute('data-r')===r)s.appendChild(o)});s.value=v;if(s.selectedIndex<0)s.value=''}
function mostra(url){var r=val('regiao'),u=s.value,d=val('dias'),n=0;l.forEach(function(x){var v=tem(x.getAttribute('data-r'),r)&&tem(x.getAttribute('data-uf'),u)&&tem(x.getAttribute('data-d'),d);x.hidden=!v;if(v)n++});
c.textContent=n?n+(n===1?' roteiro':' roteiros')+(n<l.length?' de '+l.length:''):'Nenhum roteiro com esses filtros.';b.hidden=!(r||u||d);
if(url){var q=new URLSearchParams(location.search);[['regiao',r],['estado',u.toLowerCase()],['dias',d]].forEach(function(p){p[1]?q.set(p[0],p[1]):q.delete(p[0])});q=q.toString();try{history.replaceState(history.state,'',location.pathname+(q?'?'+q:'')+location.hash)}catch(z){}}}
function le(){var q=new URLSearchParams(location.search);function v(n,k){var t=(q.get(k||n)||'').toLowerCase();return t}
rd('regiao',v('regiao'));if(!f.querySelector('input[name=regiao]:checked'))rd('regiao','');rd('dias',v('dias'));if(!f.querySelector('input[name=dias]:checked'))rd('dias','');estados(v('estado').toUpperCase());mostra()}
f.addEventListener('change',function(e){if(e.target.name==='regiao')estados(s.value);mostra(1);if(e.target.scrollIntoView&&e.target.type==='radio'){var p=e.target.parentNode,o=p.parentNode;o.scrollLeft=p.offsetLeft-o.offsetLeft-o.clientWidth/2+p.offsetWidth/2}});
f.addEventListener('submit',function(e){e.preventDefault()});b.addEventListener('click',function(){rd('regiao','');rd('dias','');estados('');mostra(1);f.querySelector('input').focus({preventScroll:true})});
addEventListener('popstate',le);addEventListener('pageshow',function(e){if(e.persisted)le()});f.hidden=false;le()})()</script>
"""


def moldura(g, base, url, titulo, descricao, ld, main, capa=None):
    s = re.sub(r"<title>.*?</title>", lambda m: "<title>%s</title>" % e(titulo), base, count=1)
    for attr, valor in (('name="description"', descricao), ('property="og:description"', descricao), ('property="og:title"', titulo)):
        s = re.sub(r'<meta %s content="[^"]*">' % attr, lambda m: '<meta %s content="%s">' % (attr, e(valor)), s, count=1)
    if capa:
        for attr, valor in (("og:image", g.NOVO + capa["src"] + ".webp"), ("og:image:width", capa["w"]), ("og:image:height", capa["h"]), ("og:image:alt", capa["alt"])):
            s, n = re.subn(r'<meta property="%s" content="[^"]*">' % attr, lambda m: '<meta property="%s" content="%s">' % (attr, e(valor)), s, count=1)
            if n != 1:
                raise SystemExit("viagens: a moldura mudou (%s)" % attr)
    for rx, novo in ((r'<link rel="canonical" href="[^"]*">', '<link rel="canonical" href="%s">' % url), (r'<meta property="og:url" content="[^"]*">', '<meta property="og:url" content="%s">' % url)):
        s, n = re.subn(rx, lambda m: novo, s)
        if n != 1:
            raise SystemExit("viagens: a moldura mudou (%s)" % rx[:28])
    s = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", s, flags=re.S)
    s = g.trocar(s, "</head>", "".join('<script type="application/ld+json">%s</script>\n' % json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in ld) + ESTILO + "</head>", "viagens")
    s, n = re.subn(r"<main\b.*?</main>", lambda m: main, s, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("viagens: a moldura mudou (privacidade.html)")
    return s


def trilha(g, *itens):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": g.NOVO + u} for i, (n, u) in enumerate(itens)]}


def cartao(d):
    dias = len(d["r"]["dias"])
    dados = 'data-r="%s" data-uf="%s" data-d="%d"' % (" ".join(dict.fromkeys(REGIAO[u] for u in d["ufs"])), " ".join(d["ufs"]), dias)
    return ('<li %s><a class="v-card" href="%s%s"><div class="v-foto">%s<span class="v-selo">%s</span></div><div class="v-tx"><span class="v-uf">%s</span><h2>%s</h2><p>%s</p>'
            '<span class="v-ir">Ver o roteiro %s</span></div></a>%s</li>'
            % (dados, PASTA, d["slug"], imagem(d["capa"], FOTO_CARD) if d["capa"] else arte(d["arte"]) if d.get("arte") else tipografia(d), n_dias(dias), e(d["uf"]), e(d["nome"]), e(d["r"]["titulo"]), svg("seta", 20), credito(d["capa"]) if d["capa"] else ""))


def dia(d):
    t = "".join('<div class="v-turno">%s<h3>%s</h3>%s%s</div>' % (svg(k), d["rotulos"][k], blocos(d[k]), galeria(d.get("fotos", {}).get(k))) for k in TURNOS if k in d["rotulos"])
    antes, dica, quanto = blocos(d["antes"]), blocos(d["dica"]), blocos(d["quanto"])
    return ('<section class="v-dia" id="dia-%d"><header><span class="v-n"><small>Dia</small>%d</span><h2>%s</h2></header>%s%s%s</section>\n'
            % (d["n"], d["n"], e(d["titulo"] or "Dia %d" % d["n"]), '<div class="v-antes">%s</div>' % antes if antes else "", t + ('<div class="v-quanto">%s<div><b>Quanto separar</b>%s</div></div>' % (svg("carteira"), quanto) if quanto else ""),
               '<div class="v-dica">%s<div><b>Bizu do dia</b>%s</div></div>' % (svg("dica"), dica) if dica else ""))


def vizinhos(d, todos):
    """Até 4 outros roteiros: primeiro os do mesmo estado, depois os da mesma região, depois a ordem da lista."""
    perto = lambda x: 0 if set(x["ufs"]) & set(d["ufs"]) else 1 if {REGIAO[u] for u in x["ufs"]} & {REGIAO[u] for u in d["ufs"]} else 2
    return sorted((x for x in todos if x is not d), key=perto)[:4]


def pagina_roteiro(g, base, d, todos):
    r, url = d["r"], g.NOVO + PASTA + d["slug"]
    bloco = lambda ic, t, c: '<section class="v-bloco"><h2>%s%s</h2>%s</section>\n' % (svg(ic, 26), e(t), c)
    fim = "".join(bloco("carteira" if k == "quanto" else "manha", t, blocos(r[k])) for k, t in (("quando", "Melhor época"), ("quanto", "Quanto separar")) if "".join(r.get(k, [])).strip())
    fim += "".join(bloco("lista", t, c) for t, c in r["extras"])
    if d.get("guarnicoes"):
        fim += bloco("seta", "Vai servir por lá?", '<p>Veja o guia da guarnição antes da mudança.</p><div class="v-guar">%s</div>'
                     % "".join('<a href="%s">%s</a>' % (e(u), e(n)) for n, u in d["guarnicoes"]))
    if d["sobra"]:
        fim = bloco("tarde", "Mais fotos", galeria(d["sobra"])) + fim
    capa, dias = d["capa"], n_dias(len(r["dias"]))
    outros = vizinhos(d, todos)
    if capa or d.get("arte"):
        topo = '<div class="v-capa">%s<span class="v-selo">%s · %s</span></div>%s\n' % (
            imagem(capa, "(min-width:1040px) 1000px, 94vw", True) if capa else arte(d["arte"]), e(d["nome"]), dias,
            '<p class="v-credcapa"><b>%s.</b> %s</p>' % (e(capa["legenda"]), credito(capa)) if capa else "")
    else:
        topo = '<div class="v-capa v-sem">%s<span class="v-selo">%s · %s</span></div>\n' % (tipografia(d), e(d["nome"]), dias)
    main = ('<main id="viagens">\n<section class="wrap bz-hero"><nav class="crumbs-g" aria-label="Caminho"><a href="/">Início</a> › <a href="%s">%s</a> › %s</nav><h1>%s</h1><p>%s</p></section>\n'
            % (PASTA, NOME, e(d["nome"]), e(r["titulo"]), e(r["resumo"]))
            + '<div class="v-corpo">' + topo
            + ('<nav class="v-dias" aria-label="Dias do roteiro">%s</nav>\n' % "".join('<a href="#dia-%d">Dia %d</a>' % (x["n"], x["n"]) for x in r["dias"]) if len(r["dias"]) > 1 else "")
            + (bloco("lista", "Onde ficar", blocos(r["onde_ficar"])) if ONDE_FICAR and "".join(r["onde_ficar"]).strip() else "")
            + (bloco("lista", "Antes de ir", blocos(r["antes"])) if r.get("antes") else "")
            + "".join(dia(x) for x in r["dias"]) + fim
            + ('<section class="v-outros"><h2>Outros roteiros</h2><ul class="v-lista">%s</ul><a class="v-todos" href="%s">Ver todos os roteiros %s</a></section>' % ("".join(map(cartao, outros)), PASTA, svg("seta", 20)) if outros else "")
            + "</div>\n" + SCRIPT + "</main>")
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": r["titulo"], "description": r["resumo"], "url": url, "inLanguage": "pt-BR", "dateModified": d["data"],
           "author": {"@type": "Organization", "name": g.MARCA, "url": g.NOVO + "/"}, "publisher": {"@type": "Organization", "name": g.MARCA, "url": g.NOVO + "/"}},
          trilha(g, (g.MARCA, "/"), (NOME, PASTA), (d["nome"], PASTA + d["slug"]))]
    if d["fotos"]:
        ld[0]["image"] = [ficha(g, f) for f in d["fotos"]]
    return moldura(g, base, url, "%s: roteiro de %s · %s" % (d["nome"], dias, g.MARCA), r["resumo"], ld, main, capa)


def filtro(todos):
    """Só oferece região, estado e número de dias que existem na lista. Nasce escondido: sem JavaScript a lista inteira aparece."""
    ufs, dias = {u for d in todos for u in d["ufs"]}, sorted({len(d["r"]["dias"]) for d in todos})
    regioes = [(c, n) for c, n, l in REGIOES if ufs & set(l.split())]
    ops = lambda nome, itens: '<div class="v-ops">%s</div>' % "".join('<label><input type="radio" name="%s" value="%s"%s><span>%s</span></label>' % (nome, v, "" if v else " checked", t) for v, t in itens)
    return ('<form class="v-filtro" id="v-filtro" aria-label="Filtrar roteiros" autocomplete="off" hidden><fieldset><legend>Região</legend>%s</fieldset>'
            '<fieldset><legend>Quantos dias</legend>%s</fieldset><label class="v-sel"><span>Estado</span><select name="uf"><option value="">Todos os estados</option>%s</select></label>'
            '<div class="v-pe"><p class="v-conta" role="status"></p><button class="v-limpa" type="button" hidden>Limpar filtros</button></div></form>\n'
            % (ops("regiao", [("", "Todas")] + regioes), ops("dias", [("", "Todos")] + [(str(n), n_dias(n)) for n in dias]),
               "".join('<option value="%s" data-r="%s">%s</option>' % (u, REGIAO[u], ESTADOS[u]) for u in sorted(ufs, key=lambda u: plano(ESTADOS[u])))))


def pagina_lista(g, base, todos):
    main = ('<main id="viagens">\n<section class="wrap bz-hero"><nav class="crumbs-g" aria-label="Caminho"><a href="/">Início</a> › %s</nav><h1>%s</h1><p>Escolha o destino e siga o roteiro dia a dia: manhã, tarde e noite.</p></section>\n' % (NOME, NOME)
            + '<div class="v-corpo">%s<ul class="v-lista" id="v-lista">%s</ul></div>\n%s</main>' % (filtro(todos), "".join(map(cartao, todos)), FILTRO))
    ld = [{"@context": "https://schema.org", "@type": "ItemList", "name": NOME, "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": d["nome"], "url": g.NOVO + PASTA + d["slug"]} for i, d in enumerate(todos)]},
        trilha(g, (g.MARCA, "/"), (NOME, PASTA))]
    return moldura(g, base, g.NOVO + PASTA, "%s · %s" % (NOME, g.MARCA), DESCRICAO, ld, main, next((d["capa"] for d in todos if d["capa"]), None))


def carregar():
    """Lista de destinos com texto, já lidos e com as fotos repartidas."""
    pasta = os.environ.get("VIAGENS_TEXTOS", AQUI)  # outra pasta só para prévia
    with open(os.path.join(AQUI, "destinos.json"), encoding="utf-8") as f:
        todos = [d for d in json.load(f) if os.path.isfile(os.path.join(pasta, d["slug"] + ".md"))]
    if not todos:
        raise SystemExit("viagens: nenhum roteiro em bizu/viagens")
    for d in todos:
        with open(os.path.join(pasta, d["slug"] + ".md"), encoding="utf-8-sig") as f:
            d["r"] = ler_roteiro(f.read(), d["slug"])
        d["uf"] = " e ".join(ESTADOS[u] for u in d["ufs"])
        d["fotos"] = ler_fotos(d["slug"])
        d["sobra"] = repartir(d)
        d["capa"] = next((f for f in d["fotos"] if f["nome"] == d.get("capa")), None) or next((f for f in d["fotos"] if f["w"] >= f["h"]), d["fotos"][0] if d["fotos"] else None)
    return sorted(todos, key=lambda d: d.get("ordem", 1000))


def escrever(g, destino, todos, base_lista, base):
    raiz = os.path.join(destino, "viagens")
    os.makedirs(raiz, exist_ok=True)
    g.gravar(os.path.join(raiz, "index.html"), pagina_lista(g, base_lista, todos))
    for d in todos:
        for f in d["fotos"]:
            os.makedirs(os.path.join(raiz, "fotos", d["slug"]), exist_ok=True)
            for fim in (".webp", "-640.webp"):
                shutil.copyfile(os.path.join(FOTOS, d["slug"], f["nome"] + fim), os.path.join(raiz, "fotos", d["slug"], f["nome"] + fim))
        g.gravar(os.path.join(raiz, d["slug"] + ".html"), pagina_roteiro(g, base, d, todos))


def mapa(g, s, todos):
    """Devolve o sitemap com os endereços de viagens de agora; o resto fica como está."""
    s = re.sub(r"[ \t]*<url><loc>%s%s[^<]*</loc>(?:(?!</url>).)*</url>\r?\n?" % (re.escape(g.NOVO), PASTA), "", s, flags=re.S)
    nl = "\r\n" if "\r\n" in s else "\n"
    linhas = "".join("  <url><loc>%s%s</loc><lastmod>%s</lastmod><changefreq>monthly</changefreq><priority>0.8</priority>%s</url>%s" % (g.NOVO, u, dia_, "".join("<image:image><image:loc>%s%s.webp</image:loc></image:image>" % (g.NOVO, f["src"]) for f in fotos), nl)
                     for u, dia_, fotos in [(PASTA, max(d["data"] for d in todos), [d["capa"] for d in todos if d["capa"]])] + [(PASTA + d["slug"], d["data"], d["fotos"]) for d in todos])
    if "<image:image>" in linhas and "xmlns:image" not in s:
        s = g.trocar(s, "<urlset ", '<urlset xmlns:image="http://www.google.com/schemas/sitemap-image/1.1" ', "sitemap.xml")
    return g.trocar(s, "</urlset>", linhas + "</urlset>", "sitemap.xml")


def gerar(g, destino, modo):
    todos = carregar()
    for d in todos:
        for _, u in d.get("guarnicoes", []):
            if not os.path.isfile(os.path.join(destino, u.strip("/") + ".html")):
                raise SystemExit("viagens: página %s não existe" % u)
    base = g.ler(os.path.join(destino, "privacidade.html"))
    escrever(g, destino, todos, base, base)
    arq = os.path.join(destino, "sitemap.xml")
    g.gravar(arq, mapa(g, g.ler(arq), todos))
    print("viagens: %d roteiro(s); fotos: %s" % (len(todos), ", ".join("%s %d (%d fora dos dias)" % (d["slug"], len(d["fotos"]), len(d["sobra"])) for d in todos)))
    for d in todos:
        if d["faltam"]:
            print("viagens: %s sem foto de: %s" % (d["slug"], ", ".join(d["faltam"])))
