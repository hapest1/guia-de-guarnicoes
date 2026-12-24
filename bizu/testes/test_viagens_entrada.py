"""python bizu/testes/test_viagens_entrada.py  (sem rede; tudo em pasta temporária)"""
import io
import json
import os
import sys
import tempfile
import unittest

BASE = tempfile.mkdtemp(prefix="viagens-teste-")
os.environ["VIAGENS_BASE"] = BASE
os.environ.pop("VIAGENS_TEXTOS", None)
os.environ.pop("VIAGENS_FOTOS", None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from PIL import Image  # noqa: E402
import viagens  # noqa: E402
import viagens_entrada as E  # noqa: E402
import viagens_fotos as F  # noqa: E402
import viagens_lote as L  # noqa: E402


def md(nome="Bonito (MS)", titulo="Bonito sem pressa", dias=2, **troca):
    t = "# %s: roteiro de %d dias\n\n**Título-gancho:** %s\n**Resumo:** rios e grutas.\n\n---\n" % (nome, dias, titulo)
    for n in range(1, dias + 1):
        t += "\n## Dia %d: Rio\n**Manhã:** flutuação. [FOTO: Rio da Prata]\n**Tarde:** gruta.\n**Noite:** centro.\n**Quanto separar:** segundo o site oficial, entrada R$ 25,00 (conferido em dez/2026).\n**Dica do dia:** leve água.\n" % n
    for a, b in troca.get("trocas", ()):
        assert a in t, a
        t = t.replace(a, b, 1)
    return t


def erros(*trocas, **k):
    return " | ".join(E.validar(md(trocas=trocas, **k), "x")[1])


class Texto(unittest.TestCase):
    def test_bom(self):
        r, e = E.validar(md(), "x")
        self.assertEqual(e, [])
        self.assertEqual(r["resumo"], "Rios e grutas.")  # o risco --- não entra

    def test_dias(self):
        self.assertEqual(erros(dias=1), "")
        self.assertEqual(erros(dias=7), "")
        self.assertIn("limite é 7", erros(dias=8))
        self.assertIn("fora de ordem", erros(("## Dia 2", "## Dia 3")))

    def test_turnos(self):
        self.assertIn("dia 1 sem Noite", erros(("**Noite:** centro.\n", "")))
        self.assertEqual(erros(("**Manhã:** flutuação. [FOTO: Rio da Prata]\n**Tarde:** gruta.", "**Dia inteiro:** gruta.")), "")
        self.assertIn("duas vezes", erros(("**Manhã:** flutuação. [FOTO: Rio da Prata]", "**Dia inteiro:** rio.")))

    def test_opcoes(self):
        troca = ("**Manhã:** flutuação. [FOTO: Rio da Prata]\n**Tarde:** gruta.", "**Opção A, Rio:** flutuação. [FOTO: Rio da Prata]\n**Opção B (longe):** gruta.")
        r, e = E.validar(md(trocas=[troca]), "x")
        self.assertEqual(e, [])
        self.assertEqual(r["dias"][0]["rotulos"]["manha"], "Escolha uma opção")
        self.assertEqual(viagens.blocos(r["dias"][0]["manha"]).count("<p>"), 2)
        self.assertEqual(r["dias"][0]["marcas"], [("manha", "Rio da Prata")])
        self.assertIn("dia 1 sem Noite", erros(troca, ("**Noite:** centro.\n", "")))

    def test_preco(self):
        self.assertIn("conferido", erros((" (conferido em dez/2026)", "")))
        self.assertIn("site oficial", erros(("segundo o site oficial, ", "")))
        self.assertIn("Dia 1, Noite", erros(("centro.", "jantar por 80 reais.")))
        self.assertEqual(erros(("conferido em dez/2026", "conferido em dezembro de 2026")), "")
        ruim = "segundo o site oficial, entrada R$ 25,00; estacionamento, segundo o site da Prefeitura, R$ 5,00"
        self.assertIn("Prefeitura", erros(("segundo o site oficial, entrada R$ 25,00", ruim)))
        self.assertEqual(erros(("segundo o site oficial,", "segundo o site oficial da Prefeitura,")), "")

    def test_proibido(self):
        for ruim, sinal in (("veja www.site.com", "link"), ("reserve em hotel.com.br", "link"), ("[aqui](x)", "link"), ("por exemplo", "exemplo"), ("guia não oficial", "não oficial"), ("dica do blog", "blog"),
                            ("siga @fulano_viaja", "blog"), ("nota no TripAdvisor", "blog"), ("horário [a confirmar]", "preencher")):
            self.assertIn(sinal, erros(("leve água", ruim)), ruim)
        self.assertEqual(erros(("leve água", "escreva para visitas@orgao.gov.br")), "")
        self.assertEqual(erros(("leve água", "o horário está a confirmar na entrada")), "")

    def test_onde_ficar(self):
        for cab, antes in (("## Onde ficar", "**Antes de ir (vale para os 2 dias)**"), ("**Onde ficar**", "## Antes de ir"), ("## Onde ficar (antes de \"Antes de ir\")", "**Antes de ir:**")):
            r, e = E.validar(md(trocas=[("\n---\n", "\n%s\n- **Centro:** perto de tudo.\n\n%s\n- Leve boné.\n\n---\n" % (cab, antes))]), "x")
            self.assertEqual(e, [], cab)
            self.assertIn("Centro", "".join(r["onde_ficar"]))
            self.assertIn("boné", "".join(r["antes"]))
            self.assertNotIn("Centro", "%s%s%s%s" % (r["resumo"], r["antes"], r["dias"], r["extras"]))
        self.assertEqual(erros(("leve água", "veja Onde ficar")), "")
        viagens.ONDE_FICAR = False
        try:
            self.assertIn("Onde ficar", erros(("leve água", "veja Onde ficar")))
        finally:
            viagens.ONDE_FICAR = True

    def test_primeira_linha(self):
        for linha, certo in (("# Bonito (MS): roteiro de 5 dias", ("Bonito", ["MS"], 5)), ("# Roteiro de Gramado + Canela (RS): 6 dias", ("Gramado e Canela", ["RS"], 6))):
            self.assertEqual(E.ler_titulo(linha, "x", {}), certo)


class Fotos(unittest.TestCase):
    def test_licencas(self):
        for t in ("CC BY 4.0", "CC-BY-SA-3.0", "CC0", "Public domain", "Domínio público", "CC BY 3.0 BR"):
            self.assertTrue(F.licenca(t), t)
        for t in ("CC BY-NC 4.0", "CC BY-ND 2.0", "CC BY-NC-SA 4.0", "Todos os direitos reservados", "CC BY", "", "Uso editorial"):
            self.assertIsNone(F.licenca(t), t)

    def test_wikimedia(self):
        certo = "https://commons.wikimedia.org/wiki/Special:FilePath/Gruta_%C3%A1zul.jpg?width=1280"
        for link in ("https://commons.wikimedia.org/wiki/File:Gruta_%C3%A1zul.jpg", "https://commons.wikimedia.org/wiki/File:Gruta ázul.jpg", "https://upload.wikimedia.org/wikipedia/commons/a/ab/Gruta_%C3%A1zul.jpg",
                     "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Gruta_%C3%A1zul.jpg/800px-Gruta.jpg"):
            self.assertEqual(F.endereco_wikimedia(link), certo, link)
        for link in ("https://flickr.com/File:a.jpg", "https://wikimedia.org.mal.com/wiki/File:a.jpg", "file:///wiki/File:a.jpg", "https://commons.wikimedia.org/wiki/Bonito"):
            self.assertIsNone(F.endereco_wikimedia(link), link)


class Lote(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="viagens-lote-")
        self.ent, self.trab = os.path.join(self.tmp, "e"), os.path.join(self.tmp, "t")
        os.makedirs(os.path.join(self.ent, "fotos", "bonito"))
        self.grava(os.path.join(BASE, "destinos.json"), "[]")
        for f in os.listdir(BASE):
            if f.endswith(".md"):
                os.remove(os.path.join(BASE, f))

    def grava(self, p, t):
        with io.open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(t)

    def importa(self, dia):
        return E.importar(self.ent, self.trab, hoje=dia)

    def test_ruim_nao_derruba(self):
        self.grava(self.ent + "/roteiro-bonito.md", md())
        self.grava(self.ent + "/roteiro-natal.md", md("Natal (RN)", "Natal", trocas=[("centro.", "R$ 9.")]))
        self.grava(self.ent + "/roteiro-olinda.md", md("Olinda (PE)"))  # mesmo título de Bonito
        with open(self.ent + "/roteiro-belem.md", "wb") as f:
            f.write("# Belém".encode("latin-1"))
        r = self.importa("2026-12-24")
        self.assertEqual(r["novos"], ["bonito"])
        fora = dict(r["fora"])
        self.assertEqual(set(fora), {"natal", "olinda", "belem"})
        self.assertIn("título repetido", fora["olinda"][0])
        self.assertFalse(os.path.exists(BASE + "/natal.md"))

    def test_versao_boa_continua_e_data(self):
        self.grava(self.ent + "/roteiro-bonito.md", md())
        self.importa("2026-12-24")
        self.assertEqual(self.importa("2026-12-25")["iguais"], ["bonito"])
        ficha = lambda: json.load(io.open(BASE + "/destinos.json", encoding="utf-8"))[0]
        self.assertEqual(ficha()["data"], "2026-12-24")
        self.grava(self.ent + "/roteiro-bonito.md", md(trocas=[("leve água", "por exemplo")]))
        self.assertEqual([s for s, _ in self.importa("2026-12-25")["fora"]], ["bonito"])
        self.assertIn("leve água", io.open(BASE + "/bonito.md", encoding="utf-8").read())
        self.grava(self.ent + "/roteiro-bonito.md", md(trocas=[("leve água", "leve chapéu")]))
        self.importa("2026-12-26")
        self.assertEqual(ficha()["data"], "2026-12-26")

    def test_fotos(self):
        self.grava(self.ent + "/roteiro-bonito.md", md())
        p = self.ent + "/fotos/bonito/"
        Image.new("RGB", (1600, 1000), "green").save(p + "rio.jpg")
        Image.new("RGB", (400, 300), "green").save(p + "mini.jpg")
        link = "https://commons.wikimedia.org/wiki/File:Rio.jpg"
        self.grava(p + "fotos.csv", "arquivo,cidade,lugar,autor,licenca,link_origem\nrio.jpg,Bonito,Rio da Prata,Ana,CC BY 4.0,%s\nrio.jpg,Bonito,Gruta,Ana,CC BY-NC 4.0,%s\nmini.jpg,Bonito,Praça,Ana,CC0,%s\nfalta.jpg,Bonito,Lago,Ana,CC0,https://flickr.com/1\n" % (link, link, link))
        r = self.importa("2026-12-24")
        self.assertEqual(len(r["fotos"]), 3)
        self.assertEqual(sorted(os.listdir(viagens.FOTOS + "/bonito")), ["fotos.json", "rio-da-prata-bonito-640.webp", "rio-da-prata-bonito.webp"])
        d = viagens.carregar()[0]
        self.assertTrue(d["capa"] and d["capa"]["alt"])
        os.remove(p + "fotos.csv")  # só valem as fotos do fotos.csv
        self.assertEqual(self.importa("2026-12-25")["mudaram"], ["bonito"])
        self.assertIsNone(viagens.carregar()[0]["capa"])
        self.assertEqual(self.importa("2026-12-26")["iguais"], ["bonito"])
        self.grava(p + "fotos.csv", "arquivo,cidade,lugar,autor,licenca,link_origem\nrio.jpg,Bonito,Rio da Prata,Ana,CC BY 4.0,%s\n" % link)
        self.importa("2026-12-27")
        self.assertTrue(viagens.carregar()[0]["capa"])

    def test_sitemap_so_viagens(self):
        self.grava(self.ent + "/roteiro-bonito.md", md())
        self.importa("2026-12-24")
        antes = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n  <url><loc>%s/</loc><lastmod>2026-01-01</lastmod></url>\n  <url><loc>%s/soldo</loc></url>\n</urlset>\n' % (L.SITE, L.SITE)
        depois = viagens.mapa(L.ajudante(), antes, viagens.carregar())
        self.assertIn("<loc>%s/viagens/bonito</loc>" % L.SITE, depois)
        for pedaco in ("<url><loc>%s/</loc><lastmod>2026-01-01</lastmod></url>" % L.SITE, "<url><loc>%s/soldo</loc></url>" % L.SITE):
            self.assertIn(pedaco, depois)
        self.assertEqual(viagens.mapa(L.ajudante(), depois, viagens.carregar()), depois)


if __name__ == "__main__":
    unittest.main()
