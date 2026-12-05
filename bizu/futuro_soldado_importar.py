#!/usr/bin/env python3
"""Lê o arquivo de textos do "Bizu do futuro Soldado" (Markdown do Leonardo) e grava bizu/futuro_soldado.json.

uso: python bizu/futuro_soldado_importar.py <bizu-futuro-soldado-textos.md>

Não muda nenhuma palavra: só separa título, resumo, itens, tabela, "Bizu de ouro" e fontes de cada seção.
Para se o arquivo tiver algo que ele não reconhece (para nada ficar de fora sem aviso).
"""
import io
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
IDS = ["alistamento", "selecao", "incorporacao", "dinheiro-e-direitos", "preparacao-fisica", "hierarquia-e-conduta",
       "depois-do-servico", "perguntas-da-familia"]
TOPO = {"Título da página": "h1", "Linha de abertura": "intro", "Título para o Google": "titulo",
        "Descrição para o Google": "descricao", "Aviso no topo": "aviso"}
NOTA = ("Página /bizu-do-futuro-soldado. Pesquisa: Matheus. Textos: Leonardo, aprovados pela Júlia. Este arquivo é gravado por "
        "futuro_soldado_importar.py a partir do Markdown dos textos: para trocar um texto, corrija o Markdown e importe de novo. "
        "'provisorio': true (aqui em cima ou numa seção) faz a página sair com o aviso TEXTO PROVISÓRIO, sem indexação, fora do "
        "sitemap e sem o FAQ para o Google. Seção final exige fonte e 'conferido' (AAAA-MM-DD). Em 'texto': frase = parágrafo; "
        "{\"lista\": [...]}; {\"sub\": \"...\"}; {\"tabela\": {\"cabeca\": [...], \"linhas\": [[...]]}}. No texto: **negrito** e [link](https://...).")


def erro(msg):
    raise SystemExit("importar: " + msg)


def fontes(linha):
    saida = []
    for parte in linha.split(" · "):
        m = re.fullmatch(r"\[([^\]]+)\]\((https?://[^\s)]+)\)(?: \(([^)]+)\))?", parte.strip())
        if not m:
            erro("fonte fora do formato [nome](endereço): %s" % parte)
        f = {"nome": m.group(1), "url": m.group(2)}
        if m.group(3):
            f["nota"] = m.group(3)
        saida.append(f)
    return saida


def importar(caminho):
    linhas = io.open(caminho, encoding="utf-8").read().replace("\r", "").split("\n")
    d = {"_nota": NOTA, "provisorio": False, "menu": "Futuro Soldado"}
    secoes, faq, atual, bloco = [], [], None, None
    for n, linha in enumerate(linhas[1:], 2):
        t = linha.strip()
        if not t or t == "---" or t.startswith("Base:"):
            continue
        if t.startswith("## "):
            nome = t[3:]
            m = re.fullmatch(r"(\d+)\. (.+)", nome)
            if m:
                atual = {"id": IDS[int(m.group(1)) - 1], "titulo": m.group(2), "resumo": "", "provisorio": False, "texto": [], "bizu": "", "fontes": [], "conferido": ""}
                secoes.append(atual)
                bloco = "secao"
            elif nome.startswith("Topo"):
                bloco = "topo"
            elif nome.startswith("FAQ"):
                bloco = "faq"
            else:
                erro("linha %d: título desconhecido: %s" % (n, nome))
            continue
        if bloco == "topo":
            m = re.fullmatch(r"- \*\*([^*]+):\*\* (.+)", t)
            if not m:
                erro("linha %d: não entendi: %s" % (n, t))
            if m.group(1) == "Cartão da tela inicial":
                c = re.fullmatch(r"\*\*([^*]+)\*\* · (.+) · \[([^\]]+)\]", m.group(2))
                if not c:
                    erro("linha %d: cartão da tela inicial fora do formato" % n)
                d["inicio_resumo"], d["inicio_botao"] = c.group(2), c.group(3)
            elif m.group(1) in TOPO:
                d[TOPO[m.group(1)]] = m.group(2)
            else:
                erro("linha %d: campo desconhecido: %s" % (n, m.group(1)))
        elif bloco == "faq":
            m = re.fullmatch(r"\d+\. \*\*([^*]+)\*\* (.+)", t)
            if not m:
                erro("linha %d: pergunta fora do formato: %s" % (n, t))
            faq.append({"pergunta": m.group(1), "resposta": m.group(2)})
        elif bloco == "secao":
            if t.startswith("**Resumo do cartão:** "):
                atual["resumo"] = t[len("**Resumo do cartão:** "):]
            elif t.startswith("**Bizu de ouro:** "):
                atual["bizu"] = t[len("**Bizu de ouro:** "):]
            elif t.startswith("**Fontes ("):
                m = re.fullmatch(r"\*\*Fontes \((?:conferidas em )?(\d\d)/(\d\d)/(\d{4})\):\*\* (.+)", t)
                if not m:
                    erro("linha %d: linha de fontes fora do formato" % n)
                atual["conferido"] = "%s-%s-%s" % (m.group(3), m.group(2), m.group(1))
                atual["fontes"] = fontes(m.group(4))
            elif t.startswith("- "):
                if not (atual["texto"] and "lista" in atual["texto"][-1] and linhas[n - 2].strip().startswith("- ")):
                    atual["texto"].append({"lista": []})
                atual["texto"][-1]["lista"].append(t[2:])
            elif t.startswith("|"):
                celulas = [c.strip() for c in t.strip("|").split("|")]
                if all(re.fullmatch(r"-+", c) for c in celulas):
                    continue
                if not (atual["texto"] and "tabela" in atual["texto"][-1]):
                    atual["texto"].append({"tabela": {"cabeca": celulas, "linhas": []}})
                else:
                    atual["texto"][-1]["tabela"]["linhas"].append(celulas)
            else:
                erro("linha %d: não entendi: %s" % (n, t))
        else:
            erro("linha %d fora de seção: %s" % (n, t))
    d["faq"], d["secoes"] = faq, secoes
    faltam = [c for c in ("h1", "intro", "titulo", "descricao", "aviso", "inicio_resumo", "inicio_botao") if not d.get(c)]
    if faltam or len(secoes) != len(IDS) or not faq:
        erro("faltou no arquivo: %s; seções: %d; perguntas: %d" % (faltam, len(secoes), len(faq)))
    for s in secoes:
        if not (s["resumo"] and s["texto"] and s["bizu"] and s["fontes"] and s["conferido"]):
            erro("seção incompleta: %s" % s["titulo"])
    if re.search(r"\b(PENDENTE|PROVIS[ÓO]RIO)\b", "\n".join(linhas), re.I):
        erro("o texto ainda tem marca de pendente ou provisório")
    return d


if __name__ == "__main__":
    dados = importar(sys.argv[1])
    io.open(os.path.join(AQUI, "futuro_soldado.json"), "w", encoding="utf-8", newline="\n").write(json.dumps(dados, ensure_ascii=False, indent=1) + "\n")
    print("importado: %d seções, %d itens, %d fontes, %d perguntas" % (
        len(dados["secoes"]), sum(len(b["lista"]) for s in dados["secoes"] for b in s["texto"] if "lista" in b),
        sum(len(s["fontes"]) for s in dados["secoes"]), len(dados["faq"])))
