# -*- coding: utf-8 -*-
"""Lista do Instagram -> arquivo que o servidor da Tropa importa (etapa B, fila única, 21/12/2026):

    python bizu/tropa_fila.py membros.csv --total 1234 [--proxima HH:MM] [--seguidores seguidores.csv] [--reordenar]

Confere o CSV com as mesmas regras de tropa_atualiza.py e grava instagram.json (na pasta site/ ao lado do CSV, ou em
--saida). Esse arquivo vai para a pasta PRIVADA do servidor (tropa-privado/entrada/), junto com liberados.csv quando houver;
depois é só abrir https://bizudatropa.com/tropa/api.php?a=importar. Quem monta o dados.json da página é o servidor, que
junta os @ do Instagram com as contas criadas no jogo, na ordem de chegada. O arquivo tem @ com mostrar=nao: não é público
e não entra no repositório.
    --seguidores CSV dos seguidores do perfil (coluna arroba; ordem, uf e mostrar são opcionais): entram na lista sem cidade,
                 como soldados e sem número (regra de 22/12/2026: patente acima de soldado é só para quem se alistou
                 comentando a cidade). Quem já está no membros.csv não repete.
    --reordenar  pede ao servidor para pôr os @ do Instagram na ordem da lista (sem isso, quem já tem número fica com ele)
    --conferir   baixa a lista do ar e confere se todo @ do CSV está lá, na cidade certa, e se quem é mostrar=nao não está"""
import argparse
import datetime
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tropa_atualiza as T  # noqa: E402


def linhas(texto, total):
    """CSV -> [[ordem, @, cidade ('' se não disse), uf ('' se não disse), lat, lon, mostrar 0/1]], na ordem do CSV. Valida com montar()."""
    lug = T.lugares()
    T.montar(texto, total, "", lug)
    texto = texto.lstrip("\ufeff")
    import csv
    saida = []
    for l in csv.DictReader(texto.splitlines(), delimiter=";" if ";" in texto.split("\n")[0] else ","):
        l = {k: (v or "").strip() for k, v in l.items() if k and not isinstance(v, list)}
        if not any(l.values()):
            continue
        uf = l["uf"].upper()
        ver = 1 if T.sem(l["mostrar"]) == "sim" else 0
        if T.sem(l["cidade"]) in ("", "aguardando cidade"):
            saida.append([int(l["ordem"]), l["arroba"].lstrip("@"), "", uf, None, None, ver, "comentario"])
        else:
            c = lug[(T.sem(l["cidade"]), uf)]
            saida.append([int(l["ordem"]), l["arroba"].lstrip("@"), c[0], c[1], c[2], c[3], ver, "comentario"])
    return sorted(saida)


# mesmo filtro de nome do servidor (api.php, nomeRuim): equipe, páginas oficiais, política e palavrão
RUINS = ("bizudatropa tropadobizu guiadeguarnic admin suporte moderador bizuoficial tropaoficial oficialdobizu oficialdatropa avantetropa exercitobrasileiro exercitobr marinhadobrasil forcaaerea "
         "ministeriodadefesa comandodoexercito bolsonaro bolsomito lulalivre foralula lulaladrao petista porra caralh bucet viado viadinho "
         "cuzao cusao foder fodase fodas merda bosta piroca piroka penis vagina xoxota xereca punheta boquete arrombad nazi hitler nigg "
         "negger estupr pedofil putaria porno vagabund retardad otario babaca cacete filhodaput putinha").split()
RUINS_EXATOS = "oficial cu fdp vsf tnc pqp lula pt sexo pau puta putas rola rolas".split()


def nome_ruim(a):
    n = a.lower().translate(str.maketrans("013457", "oieast", "._"))
    return any(p in n for p in RUINS) or n in RUINS_EXATOS


def seguidores(texto, lin):
    """CSV dos seguidores -> linhas sem cidade, numeradas depois da última da lista. Devolve (linhas, resumo)."""
    import csv
    texto = texto.lstrip("\ufeff")
    cab = texto.split("\n")[0]
    tem = {x[1].lower() for x in lin}
    ufs = {u for _, u in T.lugares()}
    brutas, erros, fora = [], [], {"repetidos": 0, "nome": 0}
    for i, l in enumerate(csv.DictReader(texto.splitlines(), delimiter=";" if ";" in cab else ","), 2):
        l = {k.strip().lower(): (v or "").strip() for k, v in l.items() if k and not isinstance(v, list)}
        if not any(l.values()):
            continue
        if "arroba" not in l:
            raise ValueError("seguidores: falta a coluna arroba")
        a = l["arroba"].lstrip("@")
        if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", a):
            erros.append("seguidores, linha %d: @ inválido (%r)" % (i, l["arroba"]))
            continue
        if a.lower() in tem:
            fora["repetidos"] += 1
            continue
        if nome_ruim(a):
            fora["nome"] += 1
            continue
        uf = l.get("uf", "").upper()
        if uf and uf not in ufs:
            erros.append("seguidores, linha %d: estado não achado (%r)" % (i, uf))
        m = T.sem(l.get("mostrar", "") or "sim")
        if m not in ("sim", "nao"):
            erros.append("seguidores, linha %d: mostrar precisa ser sim ou nao" % i)
        o = l.get("ordem", "")
        tem.add(a.lower())
        brutas.append((int(o) if re.fullmatch(r"\d+", o) else 10 ** 9, len(brutas), a, uf, 1 if m == "sim" else 0))
    if erros:
        raise ValueError("\n".join(erros))
    ult = max([x[0] for x in lin] or [0])
    return [[ult + n, a, "", uf, None, None, ver, "seguidor"] for n, (_, _, a, uf, ver) in enumerate(sorted(brutas), 1)], fora


def proxima(hhmm):
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hhmm):
        sys.exit("PAREI: --proxima tem de ser HH:MM")
    agora = datetime.datetime.now()
    quando = agora.replace(hour=int(hhmm[:2]), minute=int(hhmm[3:]), second=0, microsecond=0)
    if quando <= agora:
        quando += datetime.timedelta(days=1)
    if quando - agora > datetime.timedelta(hours=6):
        sys.exit("PAREI: --proxima está a mais de 6 horas daqui")
    return quando.strftime("%Y-%m-%dT%H:%M:00-03:00")


def conferir(lin):
    r = urllib.request.Request(T.NO_AR + "?t=%d" % datetime.datetime.now().timestamp(), headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(r, timeout=30) as f:
        ar = json.load(f)
    onde = {a.lower(): (ar["cidades"][c]["nome"], ar["cidades"][c]["uf"]) for _, a, c in ar["membros"]}
    espera = {x[0].lower(): x[1] for x in ar["aguardando"]}
    falhas = []
    for _, a, cidade, uf, _, _, ver, _ in lin:
        k = a.lower()
        if not ver:
            if k in onde or k in espera:
                falhas.append("@%s é mostrar=nao e está no ar" % a)
        elif cidade:
            if onde.get(k) != (cidade, uf):
                falhas.append("@%s: no ar %r, no CSV %s-%s" % (a, onde.get(k), cidade, uf))
        elif k not in espera and k not in onde:
            falhas.append("@%s (sem cidade) não está no ar" % a)
        elif k in espera and uf and espera[k] != uf:
            falhas.append("@%s (sem cidade): no ar %r, no CSV %s" % (a, espera[k], uf))
    # fila das patentes (22/12/2026): número só para quem se alistou comentando a cidade, sem repetir e na ordem do comentário.
    # Quem só segue é soldado, sem número (0); quem comentou sem a cidade só ganha número se escolheu a cidade na conta do jogo.
    num = {m[1].lower(): m[0] for m in ar["membros"]}
    num.update({x[0].lower(): x[2] if len(x) > 2 else 0 for x in ar["aguardando"]})
    com = [n for n in num.values() if n]
    if len(set(com)) != len(com) or (com and max(com) > ar["alistados"]):
        falhas.append("numeração repetida ou acima do total de alistados")
    for _, a, cidade, _, _, _, ver, fonte in lin:
        n = num.get(a.lower())
        if not ver or n is None:
            continue
        if fonte == "seguidor" and n:
            falhas.append("@%s só segue o perfil e está com número (%d)" % (a, n))
        if fonte == "comentario" and cidade and not n:
            falhas.append("@%s comentou a cidade e está sem número" % a)
    fila = [num[x[1].lower()] for x in lin if x[6] and x[7] == "comentario" and x[2] and num.get(x[1].lower())]
    if fila != sorted(fila):
        falhas.append("a ordem dos números no ar não é a ordem do comentário")
    if falhas:
        sys.exit("FALHA:\n" + "\n".join(falhas))
    print("no ar: %d militares, %d alistados com cidade (fila das patentes), %d @ na lista (%d sem cidade), atualizado em %s%s" % (ar["total"], ar["alistados"], len(ar["membros"]) + len(ar["aguardando"]), len(ar["aguardando"]), ar["atualizado"], ", próxima " + ar["proxima"] if ar.get("proxima") else ""))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--total", type=int)
    p.add_argument("--saida")
    p.add_argument("--proxima")
    p.add_argument("--conferir", action="store_true")
    p.add_argument("--seguidores")
    p.add_argument("--reordenar", action="store_true")
    a = p.parse_args()
    with open(a.csv, encoding="utf-8-sig", newline="") as f:
        texto = f.read()
    if a.total is None and not a.conferir:
        sys.exit("PAREI: falta --total (número de seguidores)")
    fora = None
    try:
        lin = linhas(texto, a.total if a.total is not None else 10 ** 9)
        if a.seguidores:
            with open(a.seguidores, encoding="utf-8-sig", newline="") as f:
                seg, fora = seguidores(f.read(), lin)
            lin += seg
    except ValueError as e:
        sys.exit("PAREI, nada foi gravado:\n%s" % e)
    if a.conferir:
        return conferir(lin)
    d = {"total": a.total, "gerado": datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S-03:00"), "linhas": lin}
    if a.proxima:
        d["proxima"] = proxima(a.proxima)
    if a.reordenar:
        d["reordenar"] = True
    saida = a.saida or os.path.join(os.path.dirname(os.path.abspath(a.csv)), "site", "instagram.json")
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with open(saida + ".novo", "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(saida + ".novo", saida)
    print("pronto: %d linhas (%d sem cidade, %d sem mostrar, %d seguidores), total %d" % (len(lin), sum(1 for x in lin if not x[2]), sum(1 for x in lin if not x[6]), sum(1 for x in lin if x[7] == "seguidor"), a.total))
    if fora:
        print("seguidores fora: %d já estavam nos comentários, %d pelo filtro de nome" % (fora["repetidos"], fora["nome"]))
    print(saida)


if __name__ == "__main__":
    main()
