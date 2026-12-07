#!/usr/bin/env python3
"""Redução de cruzamentos (etapas do método de Sugiyama), sem sorteio: o mesmo spec gera o mesmo desenho.

`contar` mede o desenho pronto; `ordenar` decide a ordem das linhas por baricentro e troca de pares.
"""
import itertools


def contar(rotas):
    """(trechos sobrepostos, cruzamentos) entre setas diferentes; rotas = {id: [(x, y), ...]} ortogonais."""
    segs = [(k, p, q) for k, pts in rotas.items() for p, q in zip(pts, pts[1:]) if p != q]
    sobre = cruz = 0
    for (ka, a, b), (kb, c, d) in itertools.combinations(segs, 2):
        if ka == kb:
            continue
        va, vc = a[0] == b[0], c[0] == d[0]
        if va != vc:
            (v1, v2), (h1, h2) = ((a, b), (c, d)) if va else ((c, d), (a, b))
            cruz += (min(h1[0], h2[0]) < v1[0] < max(h1[0], h2[0])) and (min(v1[1], v2[1]) < h1[1] < max(v1[1], v2[1]))
        else:
            e, o = (0, 1) if va else (1, 0)
            sobre += abs(a[e] - c[e]) < 1 and min(max(a[o], b[o]), max(c[o], d[o])) - max(min(a[o], b[o]), min(c[o], d[o])) > 4
    return sobre, cruz


def _lado(p, q, r):
    v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return (v > 1e-9) - (v < -1e-9)


def _custo(linhas, conx, largura):
    """Estimativa antes de rotear: (cruzamentos, comprimento horizontal)."""
    pos = {}
    for n, linha in enumerate(linhas):
        for k, i in enumerate(linha):
            pos[i] = (largura * (k + 0.5) / len(linha), n)
    arestas = [(pos[c["de"]], pos[c["para"]]) for c in conx if c["de"] in pos and c["para"] in pos]
    cruz = 0
    for (a, b), (c, d) in itertools.combinations(arestas, 2):
        if {a, b} & {c, d}:
            continue
        arco1, arco2 = a[1] == b[1], c[1] == d[1]
        if arco1 and arco2:   # duas setas na mesma linha cruzam se os intervalos se intercalam
            if a[1] == c[1]:
                (l1, r1), (l2, r2) = sorted((a[0], b[0])), sorted((c[0], d[0]))
                cruz += l1 < l2 < r1 < r2 or l2 < l1 < r2 < r1
        elif arco1 or arco2:   # a seta vertical que sai de dentro do intervalo corta o arco
            (p, q), outra = ((a, b), (c, d)) if arco1 else ((c, d), (a, b))
            cruz += any(e[1] == p[1] and min(p[0], q[0]) < e[0] < max(p[0], q[0]) for e in outra)
        else:
            cruz += _lado(a, b, c) * _lado(a, b, d) < 0 and _lado(c, d, a) * _lado(c, d, b) < 0
    return cruz, sum(abs(a[0] - b[0]) for a, b in arestas)


def ordenar(linhas, conx, grupos=None, passadas=4):
    """Reordena cada linha (baricentro + troca de pares). `grupos` {id: grupo} mantém o grupo contíguo."""
    grupos = grupos or {}
    linhas = [list(x) for x in linhas]
    largura = 1000.0 * max((len(x) for x in linhas), default=1)

    def blocos(linha):
        b = {}
        for i in linha:
            b.setdefault(grupos.get(i) or i, []).append(i)
        return list(b.values())

    def plano(b):
        return [i for bloco in b for i in bloco]

    linhas = [plano(blocos(x)) for x in linhas]

    def custo(n, linha):
        return _custo(linhas[:n] + [linha] + linhas[n + 1:], conx, largura)

    for volta in range(passadas):
        antes = [list(x) for x in linhas]
        ordem = range(len(linhas)) if volta % 2 == 0 else reversed(range(len(linhas)))
        for n in ordem:
            x = {i: largura * (k + 0.5) / len(l) for l in linhas for k, i in enumerate(l)}

            def media(i):
                v = [x[o] for c in conx for a, o in ((c["de"], c["para"]), (c["para"], c["de"])) if a == i and o in x]
                return sum(v) / len(v) if v else x[i]

            b = blocos(linhas[n])
            cand = plano(sorted((sorted(g, key=media) for g in b), key=lambda g: sum(map(media, g)) / len(g)))
            if custo(n, cand) < custo(n, linhas[n]):
                linhas[n] = cand
            mudou = True
            while mudou:
                mudou = False
                b = blocos(linhas[n])
                trocas = [(None, i, j) for i, j in itertools.combinations(range(len(b)), 2)]
                trocas += [(g, i, j) for g in range(len(b)) for i, j in itertools.combinations(range(len(b[g])), 2)]
                for g, i, j in trocas:
                    novo = [list(v) for v in b]
                    alvo = novo if g is None else novo[g]
                    alvo[i], alvo[j] = alvo[j], alvo[i]
                    if custo(n, plano(novo)) < custo(n, linhas[n]):
                        linhas[n], mudou = plano(novo), True
                        break
        if linhas == antes:
            break
    return linhas
