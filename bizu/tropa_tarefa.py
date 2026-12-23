# -*- coding: utf-8 -*-
"""Tarefa do episódio da Tropa do Bizu: monta o arquivo tarefa.json que vai para a pasta privada do servidor
(tropa-privado/entrada), pelo painel, como a lista do alistamento. O servidor liga a tarefa sozinho às 20h do dia
marcado e desliga às 19h59 do dia seguinte (ver bizu/tropa/api.php, "tarefa do episódio").

Tipos (lista fixa do PLANO-GERAL):
  presente   responder à chamada (Presente!)
  partida    jogar N partidas que valem pontos            --meta 1..6 (1..3 com --jogo) [--jogo def|fre]
  pontos     fazer N pontos numa partida                  --meta 100..11000 na Defesa, 100..5500 na Frente [--jogo def|fre] (padrão: def)
  zumbis     espantar N zumbis na Defesa do Quartel       --meta 1..1500 (soma das partidas)
  frente     vencer N partidas na Linha de Frente         --meta 1..10
  senha      digitar a palavra dita no vídeo              --senha PALAVRA (ou variável TROPA_SENHA_EP)

A senha NÃO vai para o arquivo: vai só o resumo embaralhado dela (PBKDF2-SHA256 com sal sorteado). Este arquivo
não guarda senha nenhuma, e o tarefa.json nunca entra no repositório: grave sempre FORA da pasta do repositório.
Prefira passar a senha pela variável TROPA_SENHA_EP (o --senha fica no histórico do terminal).

A tarefa de amanhã precisa subir antes das 20h, com a de hoje ainda valendo. Por isso o arquivo pode levar uma fila:
com --junta, as tarefas que ainda não terminaram no arquivo de saída ficam, e a nova entra junto (até 8).

Exemplos (a palavra abaixo é só exemplo: nunca use num episódio):
  TROPA_SENHA_EP=PALAVRA python bizu/tropa_tarefa.py --episodio 3 --dia 2026-12-22 --tipo senha --saida ../fora-do-repo/tarefa.json
  python bizu/tropa_tarefa.py --episodio 4 --dia 2026-12-23 --tipo zumbis --meta 60 --coletiva 100 --junta --saida ../fora-do-repo/tarefa.json
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import unicodedata

TIPOS = {"presente": (1, 1), "partida": (1, 6), "pontos": (100, 20000), "zumbis": (1, 1500), "frente": (1, 10), "senha": (1, 1)}
# o que um soldado de nível 1 consegue numa partida boa (acima disso a tarefa fica difícil para quem acabou de chegar)
ALCANCE = {"def": 6000, "fre": 3500}
# o máximo que cabe numa partida de soldado de nível 1 (acima disso ninguém novo cumpre: o gerador recusa)
MAXIMO = {"def": 11000, "fre": 5500}
# partidas que valem pontos: 3 por minijogo e por dia
VALEM = 3
FILA = 8
VOLTAS = 20000


def limpa(s):
    """A senha como o servidor confere: só letras sem acento e números, em maiúsculas."""
    s = unicodedata.normalize("NFD", s.upper())
    return re.sub(r"[^A-Z0-9]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def monta(episodio, dia, tipo, meta=1, jogo="", estrelas=1, coletiva=0, senha=""):
    if tipo not in TIPOS:
        raise ValueError("tipo desconhecido: %s (use %s)" % (tipo, ", ".join(TIPOS)))
    if not 1 <= episodio <= 9999:
        raise ValueError("episódio fora de 1 a 9999")
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", dia):
        raise ValueError("dia no formato AAAA-MM-DD")
    datetime.date.fromisoformat(dia)
    a, b = TIPOS[tipo]
    if not a <= meta <= b:
        raise ValueError("meta de %s vai de %d a %d" % (tipo, a, b))
    if jogo not in ("", "def", "fre"):
        raise ValueError("jogo: def (Defesa do Quartel) ou fre (Linha de Frente)")
    if tipo == "partida" and jogo and meta > VALEM:
        raise ValueError("com --jogo, a meta de partidas vai até %d (são %d partidas valendo pontos por minijogo e por dia)" % (VALEM, VALEM))
    if tipo == "pontos" and meta > MAXIMO[jogo or "def"]:
        raise ValueError("meta de pontos acima do que cabe numa partida de soldado de nível 1 (%d)" % MAXIMO[jogo or "def"])
    if not 0 <= estrelas <= 2:
        raise ValueError("no máximo 2 estrelas")
    if not 0 <= coletiva <= 1000000:
        raise ValueError("meta coletiva fora do limite")
    t = {"episodio": episodio, "dia": dia, "tipo": tipo, "meta": meta, "jogo": jogo if tipo in ("partida", "pontos") else "", "estrelas": estrelas, "coletiva": coletiva}
    if tipo == "senha":
        p = limpa(senha)
        if not 3 <= len(p) <= 30:
            raise ValueError("a senha precisa ter de 3 a 30 letras ou números")
        sal = os.urandom(16)
        t["senha"] = {"sal": sal.hex(), "voltas": VOLTAS, "hash": hashlib.pbkdf2_hmac("sha256", p.encode("ascii"), sal, VOLTAS).hex()}
    return t


def junta(antigo, nova, hoje=None):
    """A fila que vai para o arquivo: as tarefas do arquivo antigo que ainda não terminaram (a de dia D termina às 20h de D+1)
    mais a nova, em ordem de dia. A nova troca a que tiver o mesmo dia ou o mesmo episódio."""
    agora = hoje or datetime.datetime.now()
    velhas = antigo if isinstance(antigo, list) else [antigo]
    fila = []
    for v in velhas:
        if not isinstance(v, dict) or not isinstance(v.get("dia"), str) or not re.fullmatch(r"\d{4}-\d\d-\d\d", v["dia"]):
            raise ValueError("o arquivo de saída tem uma tarefa que não entendo; confira antes de juntar")
        fim = datetime.datetime.combine(datetime.date.fromisoformat(v["dia"]) + datetime.timedelta(days=1), datetime.time(20, 0))
        if fim > agora and v["dia"] != nova["dia"] and v.get("episodio") != nova["episodio"]:
            fila.append(v)
    fila.append(nova)
    fila.sort(key=lambda x: x["dia"])
    if len(fila) > FILA:
        raise ValueError("cabem até %d tarefas na fila" % FILA)
    return fila


def main():
    ap = argparse.ArgumentParser(description="Monta o tarefa.json da tarefa do episódio.")
    ap.add_argument("--episodio", type=int, required=True)
    ap.add_argument("--dia", required=True, help="dia do episódio (AAAA-MM-DD); a tarefa vale das 20h desse dia às 19h59 do seguinte")
    ap.add_argument("--tipo", required=True, choices=sorted(TIPOS))
    ap.add_argument("--meta", type=int, default=1)
    ap.add_argument("--jogo", default="", choices=["", "def", "fre"])
    ap.add_argument("--estrelas", type=int, default=1, help="0 a 2 (padrão 1)")
    ap.add_argument("--coletiva", type=int, default=0, help="meta da tropa: quantos militares precisam cumprir (0 = sem meta)")
    ap.add_argument("--senha", default="", help="só para --tipo senha; se faltar, vale a variável TROPA_SENHA_EP")
    ap.add_argument("--junta", action="store_true", help="mantém no arquivo de saída as tarefas que ainda não terminaram (a de hoje) e põe a nova na fila")
    ap.add_argument("--saida", required=True, help="grave fora da pasta do repositório")
    a = ap.parse_args()
    try:
        t = monta(a.episodio, a.dia, a.tipo, a.meta, a.jogo, a.estrelas, a.coletiva, a.senha or os.environ.get("TROPA_SENHA_EP", ""))
        grava = t
        if a.junta and os.path.exists(a.saida):
            with open(a.saida, encoding="utf-8") as f:
                txt = f.read().strip()
            if txt:
                grava = junta(json.loads(txt), t)
                grava = grava[0] if len(grava) == 1 else grava
    except ValueError as e:
        sys.exit("ERRO: %s" % e)
    with open(a.saida, "w", encoding="utf-8", newline="\n") as f:
        json.dump(grava, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    if isinstance(grava, list):
        print("fila: " + ", ".join("ep. %d em %s" % (x["episodio"], x["dia"]) for x in grava))
    if a.tipo == "pontos" and a.meta > ALCANCE[a.jogo or "def"]:
        print("AVISO: %d pontos numa partida é difícil para soldado de nível 1 (referência: %d)." % (a.meta, ALCANCE[a.jogo or "def"]))
    if a.tipo == "zumbis" and a.meta > 300:
        print("AVISO: %d zumbis pedem várias partidas (uma partida boa espanta perto de 100)." % a.meta)
    print("ok: episódio %d, %s, meta %d, de %s 20h até 19h59 do dia seguinte -> %s" % (a.episodio, a.tipo, a.meta, a.dia, a.saida))


if __name__ == "__main__":
    main()
