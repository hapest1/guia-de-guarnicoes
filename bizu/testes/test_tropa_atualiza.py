# -*- coding: utf-8 -*-
"""python bizu/testes/test_tropa_atualiza.py   (só @ inventados)"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from tropa_atualiza import lugares, montar

L = lugares()
CAB = "ordem,arroba,cidade,uf,data_alistamento,mostrar\n"
AGORA = "2026-12-21T18:00:00-03:00"


class Tropa(unittest.TestCase):
    def ok(self, corpo, total=100):
        return montar(CAB + corpo, total, AGORA, L)

    def erro(self, corpo, trecho, total=100):
        with self.assertRaises(ValueError) as e:
            self.ok(corpo, total)
        self.assertIn(trecho, str(e.exception))

    def test_lista(self):
        d, av = self.ok("2,soldado02,manaus,am,2026-12-20,sim\n1,@Soldado01,São Gabriel da Cachoeira,AM,2026-12-20,sim\n3,soldado03,Manaus,AM,2026-12-21,Não\n")
        self.assertEqual([(c["nome"], c["n"]) for c in d["cidades"]], [("Manaus", 2), ("São Gabriel da Cachoeira", 1)])
        self.assertEqual(d["membros"], [[1, "Soldado01", 1], [2, "soldado02", 0]])
        self.assertEqual((d["total"], d["alistados"], av), (100, 3, []))

    def test_nao_mostrar_fora_do_arquivo(self):
        s = json.dumps(self.ok("1,soldado01,Recife,PE,2026-12-20,sim\n2,soldado02,Recife,PE,2026-12-20,nao\n")[0])
        self.assertNotIn("soldado02", s)
        self.assertNotIn("2026-12-20", s)

    def test_erros(self):
        self.erro("1,soldado01,Recife,PE,,sim\n1,soldado02,Recife,PE,,sim\n", "ordem 1 repetida")
        self.erro("1,soldado01,Recife,PE,,sim\n2,@SOLDADO01,Recife,PE,,sim\n", "repetido")
        self.erro("1,<b>x</b>,Recife,PE,,sim\n", "@ inválido")
        self.erro("1,soldado01,Recife,SP,,sim\n", "cidade não achada")
        self.erro("1,soldado01,Recife,PE,,\n", "mostrar precisa")
        self.erro("x,soldado01,Recife,PE,,sim\n", "ordem inválida")
        self.erro("1,soldado01,Recife,PE,,sim\n", "menor que os alistados", 0)
        self.erro("", "vazio")

    def test_furo_na_ordem_avisa(self):
        self.assertTrue(self.ok("1,soldado01,Recife,PE,,sim\n3,soldado03,Recife,PE,,sim\n")[1])

    def test_alistado_sem_cidade(self):
        # sem cidade (vazia ou "Aguardando cidade"): tem número pela ordem, conta no estado e fica fora das cidades
        d, av = self.ok("1,soldado01,Recife,PE,,sim\n2,soldado02,Aguardando cidade,rs,,sim\n3,soldado03,Natal,RN,,sim\n4,soldado04,,BA,,nao\n5,soldado05,Recife,PE,,sim\n6,soldado06,,,,sim\n7,soldado07,,RS,,sim\n")
        self.assertEqual(d["membros"], [[1, "soldado01", 0], [3, "soldado03", 1], [5, "soldado05", 0]])
        self.assertEqual((d["alistados"], len(d["cidades"]), av), (7, 2, []))
        self.assertEqual(d["aguardando"], [["soldado02", "RS", 2], ["soldado06", "", 6], ["soldado07", "RS", 7]])
        self.assertEqual(d["sc"], {"RS": 2, "BA": 1})
        self.assertEqual(sum(c["n"] for c in d["cidades"]) + sum(d["sc"].values()) + 1, d["alistados"])
        self.assertNotIn("soldado04", json.dumps(d))
        self.erro("1,soldado01,Aguardando cidade,XX,,sim\n", "estado não achado")
        self.erro("1,soldado01,,XX,,sim\n", "estado não achado")

    def test_ponto_e_virgula_e_bom(self):
        d, _ = montar("\ufeff" + (CAB + "1,soldado01,Santa Maria,RS,,sim\n").replace(",", ";"), 5, AGORA, L)
        self.assertEqual(d["cidades"][0]["uf"], "RS")


unittest.main()
