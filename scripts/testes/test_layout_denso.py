"""Layout denso: barras, numeração e legenda (sem Docker nem Chrome)."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import layout_denso as ld  # noqa: E402
import spec_para_dsl as sd  # noqa: E402


def spec():
    comp = lambda i, **k: {"id": i, "nome": i, "descricao": "faz algo", "status": "novo", "tecnologia": "x", **k}
    servicos = [f"s{n}" for n in range(6)]
    conx = [("u", "api")] + [("api", s) for s in servicos] + [(s, "bus") for s in servicos] + \
           [("bus", "s0"), ("s0", "s3"), ("s5", "ext"), ("s1", "s4")]
    return {"nivel": "container", "titulo": "t", "sistema": {"nome": "S"}, "fronteiras": [],
            "atores": [{"id": "u", "nome": "Usuario", "tipo": "usuario_externo", "papel": "usa"},
                       {"id": "ext", "nome": "Externo", "tipo": "sistema_externo", "papel": "serve", "status": "existente"}],
            "componentes": [comp("api"), *map(comp, servicos), comp("bus", mensageria="topico")],
            "conexoes": [{"de": d, "para": p, "rotulo": f"{d} chama {p}"} for d, p in conx]}


class LayoutDenso(unittest.TestCase):
    def test_concentradores_viram_barras(self):
        linhas = ld.classifica(sd.modelo_efetivo(spec()))
        self.assertEqual(linhas["topo"], ["api"])
        self.assertEqual(linhas["base"], ["bus"])
        self.assertNotIn('width="{}" height="56" rx="6"', ld.desenhar(spec())[0])
        self.assertEqual(len(linhas["servicos"]), 6)

    def test_todo_rotulo_esta_na_legenda_e_geometria_limpa(self):
        s = spec()
        svg, avisos, _ = ld.desenhar(s)
        for c in s["conexoes"]:
            self.assertIn(f'{c["de"]} chama {c["para"]}', svg)
        self.assertEqual(svg.count('class="l e'), len(s["conexoes"]))
        self.assertEqual([a for a in avisos if "atravessa" in a or "sobrepostas" in a], [])

    def test_boundary_de_dominio_junta_componentes(self):
        s = spec()
        s["fronteiras"] = [{"id": "d1", "nome": "Dominio Um"}]
        for c in s["componentes"]:
            if c["id"] in ("s0", "s5"):
                c["fronteira_id"] = "d1"
        svg = ld.desenhar(s)[0]
        self.assertEqual(svg.count('class="dom"'), 1)   # vizinhos: um só boundary
        self.assertIn("Dominio", svg)
        self.assertIn(ld.CORES_DOMINIO[0], svg)

    def test_event_broker_com_dominio_fica_dentro_do_boundary(self):
        s = spec()
        s["fronteiras"] = [{"id": "p", "nome": "Plataforma"}]
        for c in s["componentes"]:
            if c["id"] == "bus":
                c["fronteira_id"] = "p"
        svg = ld.desenhar(s)[0]
        self.assertNotIn("Domínio: Plataforma", svg)   # não é mais barra com selo
        self.assertIn('class="dom"', svg)

    def test_mensageria_vira_event_broker(self):
        svg = ld.desenhar(spec())[0]
        self.assertEqual(svg.count('class="broker"'), 1)   # só o tópico; a barra de API continua retangular
        self.assertIn("Event broker", svg)

    def test_publicacao_continua_e_consumo_tracejado(self):
        from layout_hierarquico import tracejada
        brokers = {"t"}
        self.assertFalse(tracejada({"de": "a", "para": "t", "assincrona": True}, brokers))
        self.assertTrue(tracejada({"de": "t", "para": "a", "assincrona": True}, brokers))
        self.assertTrue(tracejada({"de": "a", "para": "t", "acesso": "consome"}, brokers))
        self.assertTrue(tracejada({"de": "a", "para": "b", "assincrona": True}, brokers))

    def test_recusa_contexto(self):
        self.assertIsNotNone(ld.recusa({**spec(), "nivel": "contexto"}))
        self.assertIsNone(ld.recusa(spec()))

    def test_pessoa_tem_figura_propria(self):
        svg = ld.desenhar(spec())[0]
        self.assertEqual(svg.count('class="pessoa"'), 1)   # só o ator humano; sistema externo continua caixa


if __name__ == "__main__":
    unittest.main()
