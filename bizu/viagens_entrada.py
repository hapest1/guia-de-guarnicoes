"""Entrada automática do Bizu de Viagens: python bizu/viagens_entrada.py <pasta de entrada> <pasta de trabalho> [slug ...]

Lê <entrada>/roteiro-<slug>.md e <entrada>/fotos/<slug>/fotos.csv, valida e copia para bizu/viagens (texto, fotos prontas e
destinos.json). Nada precisa ser escrito em código por destino. Roteiro com problema fica de fora e aparece no relatório;
se ele já tinha uma versão boa, ela continua valendo. A pasta de entrada nunca é alterada.
"""
import concurrent.futures
import datetime
import glob
import hashlib
import io
import json
import os
import re
import shutil
import sys
import threading
import unicodedata

import viagens
import viagens_fotos
from viagens import RoteiroRuim

# Endereços que já estavam no ar com nome diferente do arquivo de entrada: arquivo -> (endereço, pastas de fotos).
APELIDOS = {"gramado-canela": ("gramado-e-canela", ["gramado-canela", "gramado", "canela", "gramado-e-canela"]),
            "brasilia-cristalina": ("brasilia-e-cristalina", ["brasilia", "cristalina", "brasilia-cristalina", "brasilia-e-cristalina"])}
MESES = "jan(?:eiro)?|fev(?:ereiro)?|mar(?:ço)?|abr(?:il)?|mai(?:o)?|jun(?:ho)?|jul(?:ho)?|ago(?:sto)?|set(?:embro)?|out(?:ubro)?|nov(?:embro)?|dez(?:embro)?"
CONFERIDO = re.compile(r"conferid[oa]s?\s+em\s+(?:%s)\.?\s*(?:/|\s+de\s+|\s+)\s*20\d\d" % MESES, re.I)
OFICIAL = re.compile(r"\bsites?\s+ofici(?:al|ais)\b", re.I)
PRECO = re.compile(r"R\$\s*[\d.,]*|US\$\s*[\d.,]*|€\s*[\d.,]*|\b\d+(?:[.,]\d+)?\s*(?:reais|real|dólares|euros)\b", re.I)
# E-mail de órgão público pode; fora do .gov.br, só o contato de visitação publicado pela própria universidade (ufac.br/pz, conferido em 23/12/2026).
EMAIL_PUBLICO = re.compile(r"[\w.+-]+@[\w.-]+\.gov\.br\b|\bparquezoobotanico@ufac\.br\b")
FONTE_OU_PRECO = re.compile(r"(\bsegundo [^,.:;]+|\bsites?\s+ofici(?:al|ais)\b)|" + PRECO.pattern, re.I)
LINK = re.compile(r"https?://\S+|\bwww\.\S+|\]\([^)]*\)|\b[\w-]+(?:\.[\w-]+)*\.(?:com|net|org|gov|blog|info|tur|br|app|io|me|ly)\b(?:/\S*)?", re.I)
PROIBIDAS = ((r"\bexemplos?\b", None), (r"\bn[ãa]o[\s-]+(?:é\s+)?ofici(?:al|ais)\b", None), (r"\bsem v[ií]nculo\b", None),
             (r"\[a confirmar\]|\bTODO\b|\bxxx+\b|\blorem\b|<[A-ZÇÃÉ _-]{3,}>", "texto por preencher"))
BLOGS = (r"\bblogs?\b|\bblogueir[oa]s?\b|\binfluenciador(?:a|es|as)?\b|\byoutubers?\b|\byoutube\b|\binstagram\b|\btik\s?tok\b|\bfacebook\b|\bpinterest\b|(?<![\w.])@\w[\w.]{2,}|\btrip\s?advisor\b|\bmelhores destinos\b|\bviaje na viagem\b"
         r"|\b360\s?meridianos\b|\bviagens cinematogr[áa]ficas\b|\bvamos trilhar\b|\bmochileiros(?:\.com)?\b|\bestevam pelo mundo\b"
         r"|\bviagem e turismo\b|\bguia viagens brasil\b|\besse mundo [ée] nosso\b|\bwikip[ée]dia\b|\bguia 4 rodas\b|\blonely planet\b")
# Conversa de bastidor que o leitor não precisa ver: não barra, mas sai nos avisos para o Leonardo ajustar.
BASTIDOR = re.compile(r"\b(?:a|na|nossa) pesquisa\b|\bestimativa nossa\b|\bque achamos\b|\bsem dado confirmado\b|\bnão temos\b[^.]{0,40}\bconfirmad", re.I)
UFS = viagens.ESTADOS


def unidades(texto):
    """Divide o texto nos trechos em que o preço precisa ter a fonte ao lado: turno, campo, item de lista ou parágrafo.
    A seção "Quanto separar" vale inteira, porque a tabela vem depois da frase com o site e o mês."""
    for i, p in enumerate(re.split(r"(?m)^##\s+(?!#)", texto)):
        cab = viagens.simples(p.split("\n")[0]) if i else "começo"
        if i and viagens.plano(cab).strip().startswith("quanto separar"):
            yield cab, p
            continue
        nome, atual = cab, []
        for ln in p.split("\n"):
            marca = viagens.TURNO.match(ln) or viagens.QUANTO.match(ln) or viagens.DICA.match(ln)
            if marca or not ln.strip() or (re.match(r"^\s*[-*•]\s", ln) and not nome.endswith("Quanto separar")):
                if nome.endswith("Quanto separar") and not marca:
                    atual.append(ln)  # dentro de "Quanto separar", listas e parágrafos seguem a mesma fonte
                    continue
                yield nome, "\n".join(atual)
                atual = []
                if marca:
                    t = viagens.TURNO.match(ln)
                    nome = "%s, %s" % (cab.split(":")[0], viagens.turno_de(t.group(1))[2] if t else "Quanto separar" if viagens.QUANTO.match(ln) else "Dica")
            atual.append(ln)
        yield nome, "\n".join(atual)


def validar(texto, onde):
    """Lê o roteiro e devolve o resultado; junta todos os problemas numa RoteiroRuim só."""
    erros, r = [], None
    try:
        r = viagens.ler_roteiro(texto, onde)
    except RoteiroRuim as x:
        erros += [t for t in x.erros if "link" not in t]
    links = [m.group(0) for m in LINK.finditer(EMAIL_PUBLICO.sub("", texto))]  # e-mail de órgão público pode
    if links:
        erros.append("link ou endereço de site no texto: %s" % ", ".join(sorted(set(links))[:3]))
    for rx, motivo in PROIBIDAS:
        m = re.search(rx, texto, re.I if not motivo else 0)
        if m:
            erros.append('%s: "%s"' % (motivo or "palavra proibida", m.group(0)))
    m = re.search(BLOGS, EMAIL_PUBLICO.sub("", texto), re.I)
    if m:
        erros.append('cita blog, rede social ou criador: "%s"' % m.group(0).strip())
    if not viagens.ONDE_FICAR and re.search(r"\bonde ficar\b", viagens.separa_onde_ficar(texto)[0], re.I):
        erros.append('o texto cita a seção "Onde ficar", que está desligada')
    for nome, t in unidades(texto):
        p = PRECO.search(t)
        if p and not (OFICIAL.search(t) and CONFERIDO.search(t)):
            falta = " e ".join(x for x, ok in (('"segundo o site oficial"', OFICIAL.search(t)), ('"(conferido em mês/ano)"', CONFERIDO.search(t))) if not ok)
            erros.append('%s: preço "%s" sem %s' % (nome, p.group(0).strip(), falta))
            continue
        fonte = ""
        for m in FONTE_OU_PRECO.finditer(t):  # em cada preço vale a última fonte citada antes dele; Prefeitura ou governo sem "site oficial" não serve
            if m.group(1):
                fonte = m.group(1)
            elif re.search(r"prefeitura|governo", fonte, re.I) and not OFICIAL.search(fonte):
                erros.append('%s: preço "%s" com a fonte "%s"; a regra pede "segundo o site oficial"' % (nome, m.group(0).strip(), fonte.strip()))
                break
    return r, erros


def ler_titulo(texto, slug, lote):
    """Nome do destino, estados e número de dias prometido, da primeira linha; o que faltar vem da LOTE-100.md."""
    linha = next((ln[1:].strip() for ln in texto.split("\n") if re.match(r"#\s+\S", ln)), "")
    m = re.match(r"(?:roteiro\s+(?:de\s+)?)?(.+?)\s*[:–-]\s*(?:roteiro\s+(?:de\s+)?)?(\d+)\s+dias?\b.*$", linha, re.I)
    bruto, dias = (m.group(1), int(m.group(2))) if m else ("", None)
    da_lista = lote.get(slug, {})
    achadas = lambda t: list(dict.fromkeys(u for p in re.findall(r"\(([^)]*)\)", t) for u in re.findall(r"\b[A-Z]{2}\b", p) if u in UFS))
    ufs = achadas(bruto) or achadas(da_lista.get("nome", ""))
    nome = bruto or da_lista.get("nome", "")
    nome = re.sub(r"[\s,]*\(\s*[A-Z]{2}(?:\s*(?:[/,+]|e)\s*[A-Z]{2})*\s*\)", "", nome)
    nome = re.sub(r"\s*[,/-]\s*[A-Z]{2}(?=\))", "", nome)
    return re.sub(r"\s+", " ", viagens.simples(re.sub(r"\s*\+\s*", " e ", nome))).strip(), ufs, dias


def ler_lote(entrada):
    lote, p = {}, os.path.join(entrada, "LOTE-100.md")
    if os.path.isfile(p):
        for ln in io.open(p, encoding="utf-8-sig"):
            m = re.match(r"\s*- \[.\]\s*(\d+)\s+([a-z0-9-]+)\s*\|\s*(.+?)\s*\|\s*(\d+)", ln)
            if m:
                lote[m.group(2)] = {"ordem": int(m.group(1)), "nome": m.group(3), "dias": int(m.group(4))}
    return lote


def marca_pastas(pastas):
    """Impressão digital das fotos de entrada: muda quando muda o csv ou algum arquivo citado."""
    h = hashlib.sha256()
    for p in pastas:
        with open(os.path.join(p, "fotos.csv"), "rb") as f:
            h.update(f.read().replace(b"\r\n", b"\n"))
        for r in viagens_fotos.linhas_csv(p):
            a = os.path.join(p, os.path.basename(next((v for k, v in r.items() if k.startswith("arquivo")), "") or "-"))
            h.update(b"%d" % os.path.getsize(a) if os.path.isfile(a) else b"-")
    return h.hexdigest()[:20]


def importar(entrada, trabalho, so=(), hoje=None):
    hoje = hoje or datetime.date.today().isoformat()
    base, lote = viagens.AQUI, ler_lote(entrada)
    arq = os.path.join(base, "destinos.json")
    with io.open(arq, encoding="utf-8") as f:
        fichas = {d["slug"]: d for d in json.load(f)}
    rel = {"novos": [], "mudaram": [], "iguais": [], "fora": [], "fotos": [], "avisos": []}
    titulos, nomes, aceitos = {}, {}, []
    for d in fichas.values():  # o que já está valendo tem preferência no título
        p = os.path.join(base, d["slug"] + ".md")
        if os.path.isfile(p):
            titulos[viagens.plano(viagens.ler_roteiro(io.open(p, encoding="utf-8-sig").read(), d["slug"])["titulo"])] = d["slug"]
            nomes[viagens.plano(d["nome"])] = d["slug"]
    achados = []
    for p in glob.glob(os.path.join(glob.escape(entrada), "roteiro-*.md")):
        origem = os.path.basename(p)[8:-3]
        achados.append((p, origem) + APELIDOS.get(origem, (origem, [origem])))
    vistos = set()
    for p, origem, slug, pastas in sorted(achados, key=lambda x: (x[2] not in fichas, lote.get(x[2], {}).get("ordem", 1000), x[2])):
        if so and slug not in so and origem not in so:
            continue
        try:
            texto = unicodedata.normalize("NFC", io.open(p, encoding="utf-8-sig").read().replace("\r\n", "\n"))
        except UnicodeDecodeError:
            rel["fora"].append((slug, ["o arquivo não está em UTF-8"]))
            continue
        r, erros = validar(texto, slug)
        nome, ufs, dias = ler_titulo(texto, slug, lote)
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or slug in ("index", "fotos"):
            erros.append("nome de arquivo inválido: use só letras minúsculas sem acento, números e hífen")
        if slug in vistos:
            erros.append("dois arquivos para o mesmo endereço")
        if not nome or not ufs:
            erros.append('primeira linha sem o destino ou o estado (use "# Bonito (MS): roteiro de 5 dias")')
        if r:
            if dias and dias != len(r["dias"]):
                erros.append("a primeira linha diz %d dias e o texto tem %d" % (dias, len(r["dias"])))
            for tabela, chave, que in ((titulos, viagens.plano(r["titulo"]), "título"), (nomes, viagens.plano(nome), "nome de destino")):
                if tabela.get(chave, slug) != slug:
                    erros.append("%s repetido (igual ao de %s)" % (que, tabela[chave]))
        vistos.add(slug)
        if erros:
            rel["fora"].append((slug, erros))
            continue
        titulos[viagens.plano(r["titulo"])] = nomes[viagens.plano(nome)] = slug
        previsto = lote.get(slug, {}).get("dias")
        if previsto and previsto != len(r["dias"]):
            rel["avisos"].append("%s: a LOTE-100 previa %d dias e vieram %d" % (slug, previsto, len(r["dias"])))
        if lote and slug not in lote and slug not in fichas:
            rel["avisos"].append("%s: não está na LOTE-100" % slug)
        bastidor = list(dict.fromkeys(m.group(0).lower() for m in BASTIDOR.finditer(texto)))
        if bastidor:
            rel["avisos"].append('%s: fala do bastidor da pesquisa (%s); vale reescrever' % (slug, ", ".join('"%s"' % x for x in bastidor)))
        aceitos.append((slug, texto, nome, ufs, [x for x in [os.path.join(entrada, "fotos", y) for y in dict.fromkeys(pastas)] if os.path.isfile(os.path.join(x, "fotos.csv"))]))

    trava = threading.Lock()

    def um(item):
        slug, texto, nome, ufs, pastas = item
        antes, nova = fichas.get(slug), dict(fichas.get(slug) or {"slug": slug})
        nova.update(nome=nome, ufs=ufs, ordem=nova.get("ordem", lote.get(slug, {}).get("ordem", 1000)), texto_marca=hashlib.sha256(texto.encode()).hexdigest()[:20])
        if nova.get("fotos_espera"):  # pasta de fotos sendo refeita: a página fica com a faixa de cor
            pastas = []
        final, prova, recusadas, falhou, qtd = os.path.join(viagens.FOTOS, slug), os.path.join(trabalho, "preparo", slug), [], False, None
        try:
            marca = marca_pastas(pastas) if pastas else ""  # só valem as fotos do fotos.csv: sem ele, as antigas saem
            if marca != nova.get("fotos_marca_csv", "") or (antes or {}).get("nome", nome) != nome or (not pastas and os.path.isdir(final)):
                shutil.rmtree(prova, ignore_errors=True)
                prontas, recusadas, falhou = viagens_fotos.preparar(nova, pastas, prova, os.path.join(trabalho, "baixadas"))
                qtd = len(prontas)
                if not pastas:
                    recusadas = ["sem fotos.csv na pasta de fotos: as fotos que a página tinha saíram"]
                nova["fotos_marca_csv"] = "" if falhou else marca
        except (OSError, UnicodeDecodeError, ValueError) as x:
            recusadas, qtd = ["fotos.csv com defeito (%s): fotos não atualizadas" % type(x).__name__], None
        if nova != antes:
            nova["data"] = hoje
        with trava:
            if qtd is not None:
                if os.path.isdir(final):
                    shutil.rmtree(final)
                os.makedirs(os.path.dirname(final), exist_ok=True)
                shutil.move(prova, final)
            with io.open(os.path.join(base, slug + ".md"), "w", encoding="utf-8", newline="\n") as f:
                f.write(texto)
            fichas[slug] = nova
            rel["novos" if antes is None else "iguais" if nova == antes else "mudaram"].append(slug)
            rel["fotos"] += ["%s: %s" % (slug, x) for x in recusadas]

    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        list(ex.map(um, aceitos))
    with io.open(arq + ".parte", "w", encoding="utf-8", newline="\n") as f:
        f.write("[\n%s\n]\n" % ",\n".join("  " + json.dumps(d, ensure_ascii=False) for d in sorted(fichas.values(), key=lambda d: (d.get("ordem", 1000), d["slug"]))))
    os.replace(arq + ".parte", arq)
    for k in ("novos", "mudaram", "iguais"):
        rel[k].sort(key=lambda s: fichas[s]["ordem"])
    return rel


def relatorio(rel):
    s = ["NOVOS (%d): %s" % (len(rel["novos"]), ", ".join(rel["novos"]) or "nenhum"), "MUDARAM (%d): %s" % (len(rel["mudaram"]), ", ".join(rel["mudaram"]) or "nenhum"), "SEM MUDANÇA: %d" % len(rel["iguais"]),
         "FICARAM DE FORA (%d)%s" % (len(rel["fora"]), ":" if rel["fora"] else "")]
    s += ["  %s\n%s" % (slug, "\n".join("    - " + x for x in erros)) for slug, erros in rel["fora"]]
    for k, t in (("fotos", "FOTOS RECUSADAS"), ("avisos", "AVISOS")):
        if rel[k]:
            s += ["%s (%d):" % (t, len(rel[k]))] + ["  " + x for x in rel[k]]
    return "\n".join(s)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(relatorio(importar(sys.argv[1], sys.argv[2], sys.argv[3:])))
