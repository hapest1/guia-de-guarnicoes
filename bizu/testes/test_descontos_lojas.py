#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lojas anunciantes nos descontos (bizu/lojas_descontos.py). Uso, na raiz do repositório:
   python -m unittest discover -s bizu/testes -p "test_*.py"
A loja daqui é FICTÍCIA: não existe no site nem em bizu/descontos.json."""
import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lojas_descontos as L  # noqa: E402
import qualidade_adsense  # noqa: E402

HOJE = datetime.date(2026, 12, 21)
CIDADES = {"manaus-am": "Manaus/AM"}


def loja(**mais):
    l = {"id": "loja-teste", "nome": "Loja <Teste>", "cidade": "manaus-am", "desconto": "10% na loja", "quem": "Militares da ativa",
         "comprovacao": "Mostre a identidade no caixa", "link": "https://example.com/", "inicio": "2026-12-01", "fim": "2026-12-30"}
    l.update(mais)
    return {k: v for k, v in l.items() if v is not None}


def dados(*lojas, ok=True):
    return {"cidades": CIDADES, "anunciantes": list(lojas), "aviso_publicidade_aprovado": ok}


class Cadastro(unittest.TestCase):
    def test_completo_passa(self):
        self.assertEqual(L.problemas([loja(), loja(id="outra", cidade="nacional", cupom="BIZU10")], CIDADES), [])

    def test_recusa_obrigatorio_faltando(self):
        for c in L.OBRIGATORIOS:
            for valor in (None, "", "  "):
                with self.assertRaises(SystemExit, msg=c) as r:
                    L.carregar(dados(loja(**{c: valor})), HOJE)
                self.assertIn("falta " + c, str(r.exception))

    def test_recusa_erros(self):
        for mais in ({"link": "http://example.com"}, {"link": "javascript:alert(1)"}, {"cidade": "lugar-nenhum"}, {"id": "Loja 1"}, {"cupom": ""},
                     {"fim": "2026-12-29"}, {"fim": "2026-11-01"}, {"inicio": "01/12/2026"}, {"inicio": "2026-02-30"}, {"preco": "99"}):
            self.assertTrue(L.problemas([loja(**mais)], CIDADES), mais)
        self.assertTrue(L.problemas([loja(), loja()], CIDADES))  # id repetido

    def test_erro_em_loja_vencida_tambem_para(self):
        with self.assertRaises(SystemExit):
            L.carregar(dados(loja(inicio="2026-01-01", fim="2026-03-01", quem="")), HOJE)


class Periodo(unittest.TestCase):
    def test_ultimo_dia_fica_e_depois_sai(self):
        self.assertIn("manaus-am", L.carregar(dados(loja()), datetime.date(2026, 12, 30)))
        self.assertEqual(L.carregar(dados(loja()), datetime.date(2026, 12, 31)), {})

    def test_sem_ok_do_aviso_nao_publica(self):
        with self.assertRaises(SystemExit):
            L.carregar(dados(loja(), ok=False), HOJE)
        self.assertEqual(L.carregar(dados(ok=False), HOJE), {})
        self.assertEqual(L.carregar({"cidades": CIDADES}, HOJE), {})


class Pagina(unittest.TestCase):
    def test_sem_loja_nada_muda(self):
        self.assertEqual(L.bloco(None), "")
        self.assertEqual(L.aviso("x", None), '<p class="dc-aviso">x</p>')

    def test_aviso_com_loja(self):
        self.assertIn("Itens marcados como Publicidade são de lojas que anunciam no Bizu da Tropa. Os demais vêm de fontes públicas, "
                      "sem validade garantida e sem parceria com os locais.", L.aviso("x", [loja()]))

    def test_cartao(self):
        h = L.bloco([loja()])
        for t in (">Publicidade<", 'rel="sponsored noopener"', ">Ver a loja<", "Loja &lt;Teste&gt;", "30/12/2026", " hidden>"):
            self.assertIn(t, h)
        self.assertNotIn("<img", h)
        self.assertNotIn("Cupom", h)
        self.assertIn("BIZU10", L.bloco([loja(cupom="BIZU10")]))

    def test_anuncio_nao_conta_como_conteudo(self):
        n = qualidade_adsense.palavras("<main>um dois</main>")
        self.assertEqual(qualidade_adsense.palavras("<main>um " + L.bloco([loja()]) + "dois</main>"), n)


if __name__ == "__main__":
    unittest.main()
