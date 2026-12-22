# -*- coding: utf-8 -*-
"""Lista do Instagram -> arquivo que o servidor da Tropa importa (etapa B, fila única, 21/12/2026):

    python bizu/tropa_fila.py membros.csv --total 1234 [--proxima HH:MM]

Confere o CSV com as mesmas regras de tropa_atualiza.py e grava instagram.json (na pasta site/ ao lado do CSV, ou em
--saida). Esse arquivo vai para a pasta PRIVADA do servidor (tropa-privado/entrada/), junto com liberados.csv quando houver;
depois é só abrir https://bizudatropa.com/tropa/api.php?a=importar. Quem monta o dados.json da página é o servidor, que
junta os @ do Instagram com as contas criadas no jogo, na ordem de chegada. O arquivo tem @ com mostrar=nao: não é público
e não entra no repositório.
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
    """CSV -> [[ordem, @, cidade ('' se aguarda), uf, lat, lon, mostrar 0/1]], na ordem do CSV. Valida com montar()."""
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
        if T.sem(l["cidade"]) == "aguardando cidade":
            saida.append([int(l["ordem"]), l["arroba"].lstrip("@"), "", uf, None, None, ver])
        else:
            c = lug[(T.sem(l["cidade"]), uf)]
            saida.append([int(l["ordem"]), l["arroba"].lstrip("@"), c[0], c[1], c[2], c[3], ver])
    return sorted(saida)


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
    espera = {a.lower(): uf for a, uf in ar["aguardando"]}
    falhas = []
    for _, a, cidade, uf, _, _, ver in lin:
        k = a.lower()
        if not ver:
            if k in onde or k in espera:
                falhas.append("@%s é mostrar=nao e está no ar" % a)
        elif cidade:
            if onde.get(k) != (cidade, uf):
                falhas.append("@%s: no ar %r, no CSV %s-%s" % (a, onde.get(k), cidade, uf))
        elif k not in espera and k not in onde:
            falhas.append("@%s (aguardando cidade) não está no ar" % a)
    nums = [m[0] for m in ar["membros"]]
    if nums != sorted(set(nums)) or (nums and nums[-1] > ar["alistados"]):
        falhas.append("numeração fora de ordem")
    if falhas:
        sys.exit("FALHA:\n" + "\n".join(falhas))
    print("no ar: %d militares, %d alistados, %d @ na lista, atualizado em %s%s" % (ar["total"], ar["alistados"], len(ar["membros"]), ar["atualizado"], ", próxima " + ar["proxima"] if ar.get("proxima") else ""))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--total", type=int)
    p.add_argument("--saida")
    p.add_argument("--proxima")
    p.add_argument("--conferir", action="store_true")
    a = p.parse_args()
    with open(a.csv, encoding="utf-8-sig", newline="") as f:
        texto = f.read()
    if a.total is None and not a.conferir:
        sys.exit("PAREI: falta --total (número de seguidores)")
    try:
        lin = linhas(texto, a.total if a.total is not None else 10 ** 9)
    except ValueError as e:
        sys.exit("PAREI, nada foi gravado:\n%s" % e)
    if a.conferir:
        return conferir(lin)
    d = {"total": a.total, "gerado": datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S-03:00"), "linhas": lin}
    if a.proxima:
        d["proxima"] = proxima(a.proxima)
    saida = a.saida or os.path.join(os.path.dirname(os.path.abspath(a.csv)), "site", "instagram.json")
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with open(saida + ".novo", "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(saida + ".novo", saida)
    print("pronto: %d linhas (%d aguardando cidade, %d sem mostrar), total %d" % (len(lin), sum(1 for x in lin if not x[2]), sum(1 for x in lin if not x[6]), a.total))
    print(saida)


if __name__ == "__main__":
    main()
