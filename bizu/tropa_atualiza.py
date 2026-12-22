# -*- coding: utf-8 -*-
"""Atualiza a lista da página /tropa/ (rodar todo dia, antes das 20h):

    python bizu/tropa_atualiza.py membros.csv --total 1234

Lê ordem,arroba,cidade,uf,data_alistamento,mostrar e o total de seguidores, confere tudo e grava dados.json (na pasta
site/ ao lado do CSV, ou em --saida). Quem está com mostrar=nao conta na cidade, mas o @ não entra no arquivo.
Cidade vazia (ou "Aguardando cidade") é alistado sem cidade: tem número e patente pela ordem, conta no estado (se
disse o estado) e escolhe a cidade ao criar a conta do jogo. Fica fora das cidades e do mapa até lá.
A data de alistamento também não entra. Se algo estiver errado, para e não grava nada.
    --proxima HH:MM   hora da próxima atualização marcada (a página mostra a contagem regressiva); sem isso, só a hora
    --conferir   baixa a lista que está no ar e compara com a gravada (rodar depois de enviar)"""
import argparse
import csv
import datetime
import json
import os
import re
import sys
import unicodedata
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
NO_AR = "https://bizudatropa.com/tropa/dados.json"


def sem(s):
    s = unicodedata.normalize("NFD", s.strip().lower().replace("’", "'"))
    return re.sub(r"[\s-]+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def montar(texto, total, agora, lugares):
    """Texto do CSV -> (dados da página, avisos). Levanta ValueError com todos os problemas achados."""
    texto = texto.lstrip("\ufeff")
    linhas = list(csv.DictReader(texto.splitlines(), delimiter=";" if ";" in texto.split("\n")[0] else ","))
    erros, avisos, ordens, nomes, gente, espera = [], [], set(), set(), [], []
    if not linhas:
        raise ValueError("o CSV está vazio")
    falta = {"ordem", "arroba", "cidade", "uf", "mostrar"} - set(linhas[0])
    if falta:
        raise ValueError("faltam colunas: " + ", ".join(sorted(falta)))
    for i, l in enumerate(linhas, 2):
        l = {k: (v or "").strip() for k, v in l.items() if k and not isinstance(v, list)}
        if not any(l.values()):
            continue
        a = l["arroba"].lstrip("@")
        if not re.fullmatch(r"[1-9]\d*", l["ordem"]):
            erros.append("linha %d: ordem inválida (%r)" % (i, l["ordem"]))
            continue
        o = int(l["ordem"])
        if o in ordens:
            erros.append("linha %d: ordem %d repetida" % (i, o))
        if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", a):
            erros.append("linha %d: @ inválido (%r)" % (i, l["arroba"]))
        if a.lower() in nomes:
            erros.append("linha %d: @%s repetido" % (i, a))
        m = sem(l["mostrar"])
        if m not in ("sim", "nao"):
            erros.append("linha %d: mostrar precisa ser sim ou nao (%r)" % (i, l["mostrar"]))
        sem_cidade = sem(l["cidade"]) in ("", "aguardando cidade")
        c = lugares.get((sem(l["cidade"]), l["uf"].upper()))
        if sem_cidade and l["uf"] and l["uf"].upper() not in {u for _, u in lugares}:
            erros.append("linha %d: estado não achado (%r)" % (i, l["uf"]))
        elif not c and not sem_cidade:
            erros.append("linha %d: cidade não achada (%s %s)" % (i, l["cidade"], l["uf"]))
        ordens.add(o)
        nomes.add(a.lower())
        if sem_cidade:
            espera.append((o, a, l["uf"].upper(), m == "sim"))
        else:
            gente.append((o, a, c, m == "sim"))
    if total < len(gente) + len(espera):
        erros.append("total de seguidores (%d) menor que os alistados (%d)" % (total, len(gente) + len(espera)))
    if erros:
        raise ValueError("\n".join(erros))
    if max(ordens) != len(ordens):
        avisos.append("a ordem vai até %d, mas há %d pessoas" % (max(ordens), len(ordens)))
    # o número de alistamento é a posição na ordem do comentário, com ou sem cidade
    num = {o: n for n, o in enumerate(sorted(ordens), 1)}
    gente = [(num[o], a, c, ver) for o, a, c, ver in sorted(gente, key=lambda x: x[0])]
    espera = [(num[o], a, uf, ver) for o, a, uf, ver in sorted(espera)]
    sc = {}
    for _, _, uf, _ in espera:
        if uf:
            sc[uf] = sc.get(uf, 0) + 1
    conta = {}
    for o, a, c, _ in gente:
        conta.setdefault(tuple(c), [0, o])[0] += 1
    cidades = sorted(conta, key=lambda c: (-conta[c][0], conta[c][1]))
    return {"atualizado": agora, "total": total, "alistados": len(gente) + len(espera),
            "cidades": [{"nome": c[0], "uf": c[1], "lat": c[2], "lon": c[3], "n": conta[c][0]} for c in cidades],
            "membros": [[o, a, cidades.index(tuple(c))] for o, a, c, ver in gente if ver],
            "aguardando": [[a, uf, n] for n, a, uf, ver in espera if ver], "sc": sc}, avisos


# Regiões do DF que as pessoas citam como cidade (não são municípios)
REGIOES = [["Ceilândia", "DF", -15.82, -48.11]]


def lugares():
    with open(os.path.join(AQUI, "tropa", "cidades.json"), encoding="utf-8") as f:
        return {(sem(c[0]), c[1]): c for c in json.load(f) + REGIOES}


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
    saida = a.saida or os.path.join(os.path.dirname(os.path.abspath(a.csv)), "site", "dados.json")
    if a.conferir:
        r = urllib.request.Request(NO_AR + "?t=%d" % datetime.datetime.now().timestamp(), headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(r, timeout=30) as f:
            ar = json.load(f)
        with open(saida, encoding="utf-8") as f:
            aqui = json.load(f)
        if ar != aqui:
            sys.exit("FALHA: no ar está a lista de %s; a gravada é de %s" % (ar.get("atualizado"), aqui["atualizado"]))
        print("no ar: %d militares, %d alistados, atualizado em %s" % (ar["total"], ar["alistados"], ar["atualizado"]))
        return
    if a.total is None:
        sys.exit("PAREI: falta --total (número de seguidores)")
    with open(a.csv, encoding="utf-8-sig", newline="") as f:
        texto = f.read()
    try:
        d, avisos = montar(texto, a.total, datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:00-03:00"), lugares())
    except ValueError as e:
        sys.exit("PAREI, nada foi gravado:\n%s" % e)
    if a.proxima:
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", a.proxima):
            sys.exit("PAREI: --proxima tem de ser HH:MM")
        agora = datetime.datetime.now()
        quando = agora.replace(hour=int(a.proxima[:2]), minute=int(a.proxima[3:]), second=0, microsecond=0)
        if quando <= agora:
            quando += datetime.timedelta(days=1)
        if quando - agora > datetime.timedelta(hours=6):
            sys.exit("PAREI: --proxima está a mais de 6 horas daqui")
        d["proxima"] = quando.strftime("%Y-%m-%dT%H:%M:00-03:00")
    if os.path.exists(saida):
        with open(saida, encoding="utf-8") as f:
            antes = json.load(f)
        if d["alistados"] < antes["alistados"]:
            avisos.append("alistados caiu de %d para %d" % (antes["alistados"], d["alistados"]))
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with open(saida + ".novo", "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(saida + ".novo", saida)
    for x in avisos:
        print("ATENÇÃO:", x)
    print("pronto: %d militares, %d alistados, %d @ na lista, %d cidades, %d aguardando cidade" % (d["total"], d["alistados"], len(d["membros"]), len(d["cidades"]), len(d["aguardando"])))
    print(saida)


if __name__ == "__main__":
    main()
