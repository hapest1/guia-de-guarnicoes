#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regras dos relatos de quem já serviu (bizu/relatos.py). Uso, na raiz do repositório:
   python -m unittest discover -s bizu/testes -p "test_*.py"
Os relatos daqui são EXEMPLOS inventados para o teste: não existem no site nem em bizu/relatos.json."""
import datetime
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import relatos  # noqa: E402

HOJE = datetime.date(2026, 12, 6)
SLUGS = {"manaus-am", "santa-maria-rs"}
TEXTO = "Cidade quente o ano inteiro. Moramos no Parque Dez, perto de mercado e escola, e o trânsito para o centro pesa no fim da tarde."


def relato(**mais):
    r = {"cidade": "manaus-am", "texto": TEXTO, "quem": "Militar", "periodo": "2022 a 2024", "autorizado": True,
         "recebido_em": "2026-12-01", "aprovado_em": "2026-12-05", "publicar": True}
    r.update(mais)
    return r


def falhas(**mais):
    return relatos.problemas(relato(**mais), SLUGS, HOJE)


class Regras(unittest.TestCase):
    def test_relato_dentro_das_regras_passa(self):
        self.assertEqual(falhas(), [])
        self.assertEqual(falhas(periodo=""), [])
        self.assertEqual(falhas(periodo="desde 2023", quem="Cônjuge ou familiar"), [])

    def test_sem_autorizacao_nao_entra(self):
        for v in (False, None, "sim", 1):
            self.assertTrue(any("autorização" in f for f in falhas(autorizado=v)), v)

    def test_cidade_tem_de_ter_ficha(self):
        self.assertTrue(any("cidade sem ficha" in f for f in falhas(cidade="cidade-que-nao-existe-xx")))

    def test_tamanho_do_texto(self):
        self.assertTrue(any("caracteres" in f for f in falhas(texto="Curto demais.")))
        self.assertTrue(any("caracteres" in f for f in falhas(texto="a" * 701)))
        self.assertTrue(any("caracteres" in f for f in falhas(texto=None)))

    def test_dados_pessoais_e_links(self):
        casos = {
            "tem e-mail": TEXTO + " Escreva para fulano@exemplo.com.",
            "tem link": TEXTO + " Veja em www.exemplo.com.br.",
            "tem @ de rede social": TEXTO + " Sigam @perfil_exemplo.",
            "tem telefone": TEXTO + " Liguem (92) 99999-0000.",
            "tem marcação": TEXTO + " <b>ótimo</b>",
        }
        for motivo, texto in casos.items():
            self.assertTrue(any(f.startswith(motivo) for f in falhas(texto=texto)), motivo)
        self.assertTrue(any(f.startswith("tem telefone") for f in falhas(texto=TEXTO + " Zap 92 99999 0000.")))

    def test_anos_e_precos_nao_sao_telefone(self):
        self.assertEqual(falhas(texto=TEXTO + " Servi em 2023-2024 e paguei de R$ 1.500 a R$ 2.000 de aluguel."), [])

    def test_nao_cita_pessoas(self):
        for trecho in ("O Sgt Fulano ajudou muito.", "Procurem a Capitão Beltrana.", "O Cel. Sicrano recebe bem.", "Falem com o Tenente-Coronel Fulano."):
            self.assertTrue(any(f.startswith("cita uma pessoa") for f in falhas(texto=TEXTO + " " + trecho)), trecho)

    def test_rua_e_escola_com_posto_no_nome_sao_da_cidade(self):
        self.assertEqual(falhas(texto=TEXTO + " O melhor mercado fica na Avenida Coronel Teixeira, perto do Colégio Tenente Rêgo Barros."), [])

    def test_lugar_que_parece_pessoa_precisa_ser_liberado(self):
        texto = TEXTO + " No feriado dá para descer até Cabo Frio."
        self.assertTrue(any(f.startswith("cita uma pessoa") for f in falhas(texto=texto)))
        self.assertEqual(falhas(texto=texto, aceitar=["Cabo Frio"]), [])

    def test_so_sobre_a_cidade(self):
        for trecho in ("A escala de serviço é puxada.", "O efetivo é pequeno.", "Tem muita operação na fronteira.", "A missão lá é dura."):
            self.assertTrue(any("assunto de serviço" in f for f in falhas(texto=TEXTO + " " + trecho)), trecho)

    def test_quem_periodo_e_data(self):
        self.assertTrue(any('"quem"' in f for f in falhas(quem="Sargento Fulano")))
        self.assertTrue(any('"periodo"' in f for f in falhas(periodo="quando eu era do 1º BIS")))
        self.assertTrue(any("futuro" in f for f in falhas(aprovado_em="2027-01-01")))
        self.assertTrue(any("data" in f for f in falhas(aprovado_em="ontem")))


class Arquivo(unittest.TestCase):
    def grava(self, lista):
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump({"relatos": lista}, f, ensure_ascii=False)
        f.close()
        self.addCleanup(os.remove, f.name)
        return f.name

    def test_o_arquivo_do_site_esta_dentro_das_regras(self):
        with io.open(relatos.ARQUIVO, encoding="utf-8") as f:
            d = json.load(f)
        slugs = {n[:-5] for n in os.listdir(os.path.join(relatos.AQUI, "..")) if n.endswith(".html")}
        for r in d["relatos"]:
            if r.get("publicar") is True:
                self.assertEqual(relatos.problemas(r, slugs), [], r.get("cidade"))

    def test_so_entra_o_que_esta_marcado_para_publicar(self):
        arq = self.grava([relato(), relato(publicar=False, texto="x"), relato(cidade="santa-maria-rs", aprovado_em="2026-12-06")])
        por = relatos.carregar(SLUGS, HOJE, arq)
        self.assertEqual({k: len(v) for k, v in por.items()}, {"manaus-am": 1, "santa-maria-rs": 1})

    def test_relato_fora_das_regras_para_a_geracao(self):
        arq = self.grava([relato(), relato(autorizado=False)])
        with self.assertRaises(SystemExit) as erro:
            relatos.carregar(SLUGS, HOJE, arq)
        self.assertIn("relato 2 (manaus-am)", str(erro.exception))

    def test_mais_recente_primeiro(self):
        arq = self.grava([relato(aprovado_em="2026-11-01", texto=TEXTO + " Primeiro."), relato(aprovado_em="2026-12-01", texto=TEXTO + " Segundo.")])
        self.assertTrue(relatos.carregar(SLUGS, HOJE, arq)["manaus-am"][0]["texto"].endswith("Segundo."))


FICHA = ('<html><head><title>x</title></head><body><nav class="secnav" aria-label="Seções da ficha"><div class="wrap">\n'
         '    <a href="#sec-om">OM sediadas</a><a href="#sec-video">Vídeo</a>\n  </div></nav>\n'
         '    <section class="sec" id="sec-video"></section>\n    <section class="fix">\n      <h2>Serve ou já serviu em Manaus?</h2>\n    </section></body></html>')


class Pagina(unittest.TestCase):
    def test_secao_entra_antes_do_convite_e_no_menu(self):
        s = relatos.na_ficha(FICHA, "manaus-am", [relato(texto=TEXTO + "\n\nSegundo parágrafo com <aspas> & tudo.")])
        self.assertLess(s.index('id="sec-relatos"'), s.index('<section class="fix">'))
        self.assertIn('<a href="#sec-video">Vídeo</a><a href="#sec-relatos">Relatos</a>', s)
        self.assertIn("<h2>Quem já serviu conta</h2>", s)
        self.assertIn('<div class="eyebrow">Manaus · relatos de leitores</div>', s)
        self.assertIn("<figcaption>Militar · de 2022 a 2024</figcaption>", s)
        self.assertIn("<p>Segundo parágrafo com &lt;aspas&gt; &amp; tudo.</p>", s, "o texto entra escapado")
        self.assertIn('href="/contribuir?g=manaus-am"', s)
        self.assertEqual(s.count('id="css-relatos"'), 1)

    def test_assinatura(self):
        self.assertEqual(relatos.assinatura(relato(quem="Cônjuge ou familiar", periodo="desde 2023")), "Cônjuge ou familiar de militar · desde 2023")
        self.assertEqual(relatos.assinatura(relato(periodo="2021")), "Militar · em 2021")
        self.assertEqual(relatos.assinatura(relato(quem="Outro", periodo="")), "Leitor do Bizu da Tropa")

    def test_no_maximo_seis_por_cidade(self):
        s = relatos.na_ficha(FICHA, "manaus-am", [relato() for _ in range(9)])
        self.assertEqual(s.count('<figure class="relato">'), relatos.POR_CIDADE)

    def test_ficha_em_outro_formato_para_a_geracao(self):
        with self.assertRaises(SystemExit):
            relatos.na_ficha("<html><head></head><body></body></html>", "manaus-am", [relato()])


if __name__ == "__main__":
    unittest.main()
