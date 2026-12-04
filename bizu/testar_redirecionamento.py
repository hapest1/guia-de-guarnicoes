#!/usr/bin/env python3
"""Confere o redirecionamento página por página (só leitura: pedidos GET).

Depois de publicar:  python bizu/testar_redirecionamento.py
Em servidor local:   python bizu/testar_redirecionamento.py --ip 127.0.0.1 --sem-certificado
"""
import argparse
import concurrent.futures as cf
import csv
import http.client
import io
import os
import socket
import ssl
import sys
from urllib.parse import urlsplit

AQUI = os.path.dirname(os.path.abspath(__file__))
MAPA = os.path.join(AQUI, "saida", "redirecionamento", "mapa-301.csv")
ap = argparse.ArgumentParser()
ap.add_argument("--ip", help="conectar neste IP (teste local)")
ap.add_argument("--sem-certificado", action="store_true")
A = ap.parse_args()
CTX = ssl.create_default_context()
if A.sem_certificado:
    CTX.check_hostname = False
    CTX.verify_mode = ssl.CERT_NONE


class Https(http.client.HTTPSConnection):
    def connect(self):
        s = socket.create_connection((A.ip or self.host, self.port), self.timeout)
        self.sock = CTX.wrap_socket(s, server_hostname=self.host)


class Http(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.create_connection((A.ip or self.host, self.port), self.timeout)


def pedir(url):
    u = urlsplit(url)
    c = (Https if u.scheme == "https" else Http)(u.hostname, timeout=30)
    try:
        c.request("GET", (u.path or "/") + ("?" + u.query if u.query else ""), headers={"User-Agent": "Mozilla/5.0 (teste de redirecionamento)"})
        r = c.getresponse()
        corpo = r.read()
        return r.status, r.getheader("Location"), corpo
    finally:
        c.close()


def salto_unico(velho, esperado):
    st, loc, _ = pedir(velho)
    # Hostinger força o HTTPS antes do .htaccess: em http é um salto a mais, e só esse.
    if velho.startswith("http://") and st == 301 and loc == "https://" + velho[7:]:
        st, loc, _ = pedir(loc)
    if st != 301 or loc != esperado:
        return "%s -> %s %s (esperado 301 %s)" % (velho, st, loc, esperado)


def chega(novo):
    st, loc, corpo = pedir(novo)
    if st != 200:
        return "%s -> %s %s (esperado 200)" % (novo, st, loc)


def main():
    linhas = list(csv.reader(io.open(MAPA, encoding="utf-8-sig"), delimiter=";"))[1:]
    a, n = "https://guiadeguarnicoes.com", "https://bizudatropa.com"
    casos = [(v, d) for v, d, *_ in linhas]
    extras = [
        # variantes: sempre um salto só até o endereço final
        ("http://guiadeguarnicoes.com/alegrete-rs", n + "/alegrete-rs"),
        ("http://www.guiadeguarnicoes.com/alegrete-rs", n + "/alegrete-rs"),
        ("https://www.guiadeguarnicoes.com/", n + "/"),
        ("http://guiadeguarnicoes.com/", n + "/"),
        (a + "/alegrete-rs.html", n + "/alegrete-rs"),
        (a + "/guias/pnr-como-funciona.html", n + "/guias/pnr-como-funciona"),
        (a + "/index.html", n + "/"),
        (a + "/guias/index.html", n + "/guias/"),
        (a + "/guias", n + "/guias/"),
        (a + "/alegrete-rs?utm_source=instagram&utm_medium=social&utm_campaign=x", n + "/alegrete-rs?utm_source=instagram&utm_medium=social&utm_campaign=x"),
        (a + "/?utm_source=tiktok", n + "/?utm_source=tiktok"),
        (a + "/postos-na-rota.html?de=a&para=b", n + "/planejamento-de-rota?de=a&para=b"),
        (a + "/sao-miguel-do-iguacu-pr.html", n + "/sao-miguel-do-oeste-sc"),
        (a + "/og/alegrete-rs.jpg", n + "/og/alegrete-rs.jpg"),
        (a + "/endereco-que-nao-existe", n + "/endereco-que-nao-existe"),
        (a + "/missao-idiomas/", "https://missaoidiomas.com/"),
    ]
    ficam = [a + "/ads.txt", a + "/app-ads.txt", a + "/robots.txt", a + "/sitemap.xml", a + "/oba-food-park/", a + "/videos/planejamento-de-rota.mp4",
             "https://apps.guiadeguarnicoes.com/"]
    erros = []
    with cf.ThreadPoolExecutor(6) as ex:
        erros += [e for e in ex.map(lambda c: salto_unico(*c), casos + extras) if e]
        destinos = sorted({d for _, d in casos} | {n + "/guia-de-guarnicoes", n + "/guia-de-guarnicoes?q=rec", n + "/sitemap.xml",
                                                  n + "/robots.txt", n + "/ads.txt", n + "/app-ads.txt", n + "/planejamento-de-rota?de=a"})
        erros += [e for e in ex.map(chega, destinos) if e]
    for u in ficam:
        st, loc, _ = pedir(u)
        # o subdomínio dos apps já levava para fazedora.com antes da troca
        if u.startswith("https://apps.") and st == 301 and loc == "https://fazedora.com/":
            continue
        if st != 200:
            erros.append("%s deveria continuar no endereço antigo: %s %s" % (u, st, loc))
    st, _, _ = pedir(n + "/endereco-que-nao-existe")
    if st != 404:
        erros.append("página inexistente no novo: %s (esperado 404)" % st)
    print("%d endereços do mapa + %d variantes com 301 num salto; %d destinos; %d que ficam no antigo" % (len(casos), len(extras), len(destinos), len(ficam)))
    print("%d erro(s)" % len(erros))
    for e in erros[:30]:
        print("  -", e)
    sys.exit(1 if erros else 0)


if __name__ == "__main__":
    main()
