"""Redução de cruzamentos: contagem, ordenação por linha e garantia de não piorar."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cruzamentos as cz  # noqa: E402
import layout_denso as ld  # noqa: E402
from test_layout_denso import spec  # noqa: E402


def liga(*pares):
    return [{"de": a, "para": b} for a, b in pares]


class Cruzamentos(unittest.TestCase):
    def test_conta_cruzamento_e_sobreposicao(self):
        self.assertEqual(cz.contar({1: [(0, 5), (10, 5)], 2: [(5, 0), (5, 10)]}), (0, 1))
        self.assertEqual(cz.contar({1: [(0, 5), (20, 5)], 2: [(10, 5), (30, 5)]}), (1, 0))

    def test_ordenar_descruza(self):
        linhas = cz.ordenar([["a", "b"], ["x", "y"]], liga(("a", "y"), ("b", "x")))
        self.assertEqual(cz._custo(linhas, liga(("a", "y"), ("b", "x")), 2000)[0], 0)

    def test_grupo_continua_junto(self):
        conx = liga(("p", "a"), ("p", "c"), ("q", "b"))
        linha = cz.ordenar([["p", "q"], ["a", "b", "c"]], conx, {"a": "d", "b": "d"})[1]
        self.assertEqual(abs(linha.index("a") - linha.index("b")), 1)

    def test_denso_nunca_piora_e_e_repetivel(self):
        info = {}
        um, dois = ld.desenhar(spec(), info=info)[0], ld.desenhar(spec())[0]
        self.assertEqual(um, dois)
        if info["ordenado"]:
            self.assertLessEqual(info["cruzamentos"], info["cruzamentos_antes"] + 0)


if __name__ == "__main__":
    unittest.main()
