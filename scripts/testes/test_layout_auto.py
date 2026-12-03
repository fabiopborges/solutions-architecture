"""--layout auto: escolha por legibilidade medida (sem Docker nem Chrome)."""
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gerar_pagina_c4 as gp  # noqa: E402
from test_layout_hierarquico import spec  # noqa: E402


def avisos(n):
    return lambda *a, **k: ("<svg/>", ["[LAYOUT] x"] * n, (0, 0, 1, 1))


class LayoutAuto(unittest.TestCase):
    def escolha(self, h, d, s=None):
        with mock.patch.object(gp.layout_hierarquico, "desenhar", avisos(h)), \
                mock.patch.object(gp.layout_denso, "desenhar", avisos(d)):
            return gp.escolher_layout(s or spec())[0]

    def test_hierarquico_limpo_vence(self):
        self.assertEqual(self.escolha(0, 0), "hierarquico")

    def test_com_avisos_fica_o_que_tiver_menos(self):
        self.assertEqual(self.escolha(5, 0), "denso")
        self.assertEqual(self.escolha(1, 3), "hierarquico")
        self.assertEqual(self.escolha(2, 2), "hierarquico")

    def test_grande_demais_vai_para_o_denso(self):
        s = spec()
        s["conexoes"] = s["conexoes"] * 5
        self.assertEqual(self.escolha(0, 4, s), "denso")

    def test_conexao_para_id_inexistente_usa_o_padrao(self):
        s = spec()
        s["conexoes"] = s["conexoes"] + [{"de": "a", "para": "fantasma", "rotulo": "chama"}]
        self.assertEqual(gp.escolher_layout(s)[0], "dagre")

    def test_contexto_usa_o_padrao(self):
        self.assertEqual(gp.escolher_layout({**spec(), "nivel": "contexto"})[0], "dagre")


if __name__ == "__main__":
    unittest.main()
