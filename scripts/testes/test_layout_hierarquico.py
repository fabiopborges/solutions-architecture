"""Layout hierárquico: posições, recusa e avisos (sem Docker nem Chrome)."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import layout_hierarquico as lh  # noqa: E402
import spec_para_dsl as sd  # noqa: E402


def spec():
    comp = lambda i, **k: {"id": i, "nome": i, "descricao": "faz algo", "status": "novo", "tecnologia": "x", **k}
    pares = ["a", "b", "c"]
    return {"nivel": "container", "titulo": "t", "sistema": {"nome": "S"},
            "atores": [{"id": "u", "nome": "Usuario", "tipo": "usuario_externo", "papel": "usa"},
                       {"id": "ext", "nome": "Externo", "tipo": "sistema_externo", "papel": "serve", "status": "existente"}],
            "fronteiras": [],
            "componentes": [comp("sup"), *map(comp, pares), comp("repo"), comp("db", armazenamento="relacional")],
            "conexoes": [{"de": d, "para": p, "rotulo": f"{d} chama {p}"} for d, p in
                         [("u", "sup"), *[("sup", x) for x in pares], ("sup", "repo"), ("repo", "db"), ("a", "ext")]]}


class LayoutHierarquico(unittest.TestCase):
    def test_organizacao_do_padrao(self):
        pos = lh.posicoes(sd.modelo_efetivo(spec()))
        self.assertLess(pos["u"][1], pos["sup"][1])
        self.assertEqual(len({pos[i][1] for i in "abc"}), 1)
        self.assertLess(pos["sup"][1], pos["a"][1])
        self.assertLess(pos["a"][1], pos["ext"][1])
        self.assertEqual(pos["repo"][1], pos["sup"][1])
        self.assertLess(max(pos[i][0] for i in "abc"), pos["repo"][0])
        self.assertLess(pos["repo"][0], pos["db"][0])

    def test_svg_traz_elementos_rotulos_e_fronteira_do_externo(self):
        svg, _, _ = lh.desenhar(spec())
        for trecho in ("Usuario", "Externo", "Sistema externo: Externo", "joint-layers"):
            self.assertIn(trecho, svg)
        self.assertNotIn("Ambiente", svg)   # sem `ambiente` no spec, nada é inventado

    def test_ambiente_so_quando_declarado(self):
        s = spec()
        s["ambiente"] = {"nome": "Ambiente local", "ids": ["sup", "a", "b", "c", "repo", "db"]}
        self.assertIn("Ambiente local", lh.desenhar(s)[0])

    def test_recusa_diagrama_grande_e_contexto(self):
        s = spec()
        s["conexoes"] = s["conexoes"] * 5
        self.assertIn("conexões", lh.recusa(s))
        self.assertIsNotNone(lh.recusa({**spec(), "nivel": "contexto"}))
        self.assertIsNone(lh.recusa(spec()))

    def test_pessoa_tem_figura_propria(self):
        svg = lh.desenhar(spec())[0]
        self.assertEqual(svg.count('class="pessoa"'), 1)   # só o ator humano; sistema externo continua caixa


if __name__ == "__main__":
    unittest.main()
