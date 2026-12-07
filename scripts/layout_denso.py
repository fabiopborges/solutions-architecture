#!/usr/bin/env python3
"""Layout para diagramas densos de Container/Componente (`gerar_pagina_c4.py --layout denso`).

- Concentradores viram barras: filas/tópicos embaixo dos serviços; quem chama muitos serviços (borda/API) em cima.
  Ponto = conexão; linha que cruza uma barra sem ponto não se conecta a ela.
- Cada seta leva só um número; o texto fica na legenda ao lado (as duas direções de um par com a barra dividem a linha).
- Boundary tracejado por domínio (fronteira do spec), com cor própria; barra leva contorno e selo do domínio; a legenda fica abaixo do diagrama.
- Passar o mouse num número, numa linha da legenda ou numa caixa destaca as setas ligadas.

Não decide arquitetura: elementos, textos e relações vêm do spec; as posições são calculadas dele.
Independente de layout_hierarquico.py (que continua igual); usa apenas utilidades de texto de lá.
"""
import html
import itertools

import cruzamentos as cz
import spec_para_dsl as sd
from layout_hierarquico import ALT_PESSOA, CABECA_R, _externo, _inter, _linhas, _texto, figura_pessoa, sem_elemento, figura_broker, tracejada

NIVEIS = ("container", "componente")
LARG, ALT, VAO = 220, 140, 170
BARRA_ALT, TRILHA, RAIO = 56, 26, 10
FOLGA, CABECA = 40, 62   # boundary de domínio: folga lateral/inferior e faixa do título
MIN_SAIDAS_BARRA = 5

# uma cor por domínio (na ordem das fronteiras do spec; repete depois de 12). O nome continua escrito: cor não é o único sinal.
CORES_DOMINIO = ("#1c7ed6", "#e8590c", "#2f9e44", "#ae3ec9", "#e03131", "#0c8599",
                 "#f08c00", "#6741d9", "#c2255c", "#5c940d", "#846358", "#495057")


def recusa(spec):
    if spec.get("nivel") not in NIVEIS:
        return f"nível {spec.get('nivel')} fora do padrão (só {', '.join(NIVEIS)})"
    soltas = sem_elemento(sd.modelo_efetivo(spec))
    if soltas:
        return f"conexões apontam para id fora dos elementos ({', '.join(soltas[:3])})"
    return None


def classifica(ef):
    """Separa o spec em linhas: pessoas, entrada, barras_topo, servicos, barras_base, externos."""
    atores, comps, conx = ef.get("atores", []), ef.get("componentes", []), ef.get("conexoes", [])
    pessoas = [a["id"] for a in atores if not _externo(a)]
    externos = [a["id"] for a in atores if _externo(a)]
    base = [c["id"] for c in comps if c.get("mensageria")]
    resto = [c["id"] for c in comps if c["id"] not in base]
    saidas = {i: {c["para"] for c in conx if c["de"] == i and c["para"] in resto} for i in resto}
    topo = [i for i in resto if len(saidas[i]) >= MIN_SAIDAS_BARRA]
    entrada = [i for i in resto if i not in topo and topo
               and any(c["de"] in pessoas and c["para"] == i for c in conx)]
    servicos = [i for i in resto if i not in topo and i not in entrada]
    return {"pessoas": pessoas, "entrada": entrada, "topo": topo, "servicos": servicos, "base": base, "externos": externos}


def ordena(ids, conx, fixos):
    """Ordem da linha que minimiza o comprimento horizontal das setas (troca de pares até não melhorar)."""
    ids = list(ids)

    def custo(o):
        x = {i: (k + 0.5) / len(o) for k, i in enumerate(o)}
        x.update(fixos)
        return sum(abs(x[c["de"]] - x[c["para"]]) for c in conx if c["de"] in x and c["para"] in x)

    melhor = custo(ids)
    mudou = True
    while mudou:
        mudou = False
        for a, b in itertools.combinations(range(len(ids)), 2):
            ids[a], ids[b] = ids[b], ids[a]
            c = custo(ids)
            if c < melhor - 1e-9:
                melhor, mudou = c, True
            else:
                ids[a], ids[b] = ids[b], ids[a]
    return ids


def _arredonda(pts, r=RAIO):
    pts = [p for k, p in enumerate(pts) if k == 0 or p != pts[k - 1]]
    d = [f"M {pts[0][0]:g} {pts[0][1]:g}"]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        l1 = abs(b[0] - a[0]) + abs(b[1] - a[1])
        l2 = abs(c[0] - b[0]) + abs(c[1] - b[1])
        k = min(r, l1 / 2, l2 / 2)
        d.append(f"L {b[0] + (a[0] - b[0]) / l1 * k:g} {b[1] + (a[1] - b[1]) / l1 * k:g} "
                 f"Q {b[0]:g} {b[1]:g} {b[0] + (c[0] - b[0]) / l2 * k:g} {b[1] + (c[1] - b[1]) / l2 * k:g}")
    d.append(f"L {pts[-1][0]:g} {pts[-1][1]:g}")
    return " ".join(d)


def desenhar(spec, tema="light", numerar=False, info=None):
    """Devolve (svg, avisos, caixa). Desenha a ordem original e a que reduz cruzamentos; fica com a melhor.

    "Melhor" = menos avisos, depois menos trechos sobrepostos, depois menos cruzamentos (empate: original).
    `info`, se dado, recebe "cruzamentos", "cruzamentos_antes" e "ordenado".
    """
    opcoes, erro = [], None
    for otimizar in (False, True):
        try:
            res, rotas = _desenhar(spec, tema, numerar, otimizar)
        except ValueError as e:
            erro = e
            continue
        sobre, cruz = cz.contar(rotas)
        opcoes.append(((len(res[1]), sobre, cruz), otimizar, res, cruz))
    if not opcoes:
        raise erro
    nota, otimizado, res, cruz = min(opcoes, key=lambda o: o[:2])
    if info is not None:
        info.update(cruzamentos=cruz, cruzamentos_antes=opcoes[0][3], ordenado=otimizado)
    return res


def _desenhar(spec, tema, numerar, otimizar):
    ef = sd.modelo_efetivo(spec)
    brokers = {x["id"] for x in ef.get("componentes", []) if x.get("mensageria")}
    atores = {a["id"]: a for a in ef.get("atores", [])}
    comps = {c["id"]: c for c in ef.get("componentes", [])}
    conx = ef.get("conexoes", [])
    pt, pal = sd.PALETA_TEMA[tema], sd.PALETA_ELEMENTOS
    linhas = classifica(ef)
    barras = set(linhas["topo"])   # event broker mantém a figura e o tamanho de componente

    # ordem horizontal: serviços primeiro; as outras linhas seguem a posição de quem ligam
    servicos = ordena(linhas["servicos"], conx, {})
    dominio = {i: c.get("fronteira_id") for i, c in comps.items()}
    primeiro = {}
    for k, i in enumerate(servicos):
        primeiro.setdefault(dominio.get(i) or i, k)
    servicos.sort(key=lambda i: primeiro[dominio.get(i) or i])   # estável: mantém a ordem interna
    n = max(len(servicos), len(linhas["base"]), len(linhas["externos"]), len(linhas["pessoas"]) + len(linhas["entrada"]), 3)
    largura = n * LARG + (n - 1) * VAO
    centro = {}

    def espalha(ids):
        passo = largura / max(len(ids), 1)
        for k, i in enumerate(ids):
            centro[i] = passo * (k + 0.5)

    espalha(servicos)
    topicos = list(linhas["base"])

    def por_vizinho(ids):
        def media(i):
            xs = [centro[o] for c in conx for a, o in ((c["de"], c["para"]), (c["para"], c["de"])) if a == i and o in centro]
            return sum(xs) / len(xs) if xs else largura / 2
        return sorted(ids, key=media)

    externos, entrada = por_vizinho(linhas["externos"]), por_vizinho(linhas["entrada"])
    espalha(externos)
    espalha(entrada)
    pessoas = por_vizinho(linhas["pessoas"])
    espalha(pessoas)
    topicos = por_vizinho(topicos)
    espalha(topicos)
    if otimizar:
        pessoas, entrada, servicos, topicos, externos = cz.ordenar([pessoas, entrada, servicos, topicos, externos], conx, dominio)
        for linha in (pessoas, entrada, servicos, topicos, externos):
            espalha(linha)
    for t in topicos:   # event broker de um único publicador (`publicador`) fica abaixo dele
        if comps[t].get("publicador") in centro:
            centro[t] = centro[comps[t]["publicador"]]
    topicos = sorted(topicos, key=lambda t: centro[t])

    # faixas verticais, de cima para baixo
    ordem = [("pessoas", pessoas), ("entrada", entrada)]
    ordem += [("barra", [i]) for i in linhas["topo"]]
    ordem += [("servicos", servicos)]
    ordem += [("topicos", topicos)]
    ordem += [("externos", externos)]
    ordem = [(t, ids) for t, ids in ordem if ids]
    faixa = {i: k for k, (_, ids) in enumerate(ordem) for i in ids}

    # quantas trilhas horizontais cada canal precisa (um canal abaixo de cada faixa)
    def direta(c):
        """Seta vertical simples entre um nó e uma barra sem outra caixa no meio."""
        a, b = c["de"], c["para"]
        if (a in barras) == (b in barras):
            return False
        bar, no = (a, b) if a in barras else (b, a)
        lo, hi = sorted((faixa[bar], faixa[no]))
        return all(ordem[k][0] == "barra" for k in range(lo + 1, hi))

    demanda = {k: 0 for k in range(-1, len(ordem))}
    plano = {}
    for k, c in enumerate(conx):
        if direta(c):
            continue
        a, b = c["de"], c["para"]
        fa, fb = faixa[a], faixa[b]
        if fa == fb:
            canais = [fa]
        else:
            passo = 1 if fb > fa else -1
            meio = [j for j in range(fa + passo, fb, passo) if ordem[j][0] != "barra"]
            c1 = fa if passo > 0 else fa - 1
            c2 = fb - 1 if passo > 0 else fb
            canais = [c1] if (c1 == c2 or not meio) else [c1, c2]
        plano[k] = []
        for j in canais:
            plano[k].append((j, demanda[j]))
            demanda[j] += 1

    y, topo_y, alt, base_faixa = 0, {}, {}, {}
    for k, (tipo, ids) in enumerate(ordem):
        h = BARRA_ALT if tipo == "barra" else ALT_PESSOA if tipo == "pessoas" else ALT
        topo_y[k], alt[k] = y, h
        com_dominio = any(dominio.get(i) for i in ids if i not in barras)
        prox = ordem[k + 1][1] if k + 1 < len(ordem) else []
        antes = CABECA if any(dominio.get(i) for i in prox if i not in barras) else 0
        folga_dom = FOLGA if com_dominio else 0
        base_faixa[k] = folga_dom
        y += h + folga_dom + antes + max(130, 70 + demanda[k] * TRILHA)
    pos = {}
    for i, f in faixa.items():
        if i in barras:
            pos[i] = (-40, topo_y[f], largura + 80, alt[f])
        else:
            pos[i] = (centro[i] - LARG / 2, topo_y[f], LARG, alt[f])

    def trilha(j, t):
        return topo_y[j] + alt[j] + base_faixa[j] + 36 + t * TRILHA

    # portas: cada seta que sai de um lado (cima/baixo) de uma caixa ganha um x próprio
    pedidos = {}
    for k, c in enumerate(conx):
        a, b = c["de"], c["para"]
        if k in plano:
            canais = [j for j, _ in plano[k]]
            for i, j, outro, papel in ((a, canais[0], b, "o"), (b, canais[-1], a, "d")):
                if i not in barras:
                    lado = "S" if j >= faixa[i] else "N"
                    pedidos.setdefault((i, lado), []).append((centro.get(outro, largura / 2), k, papel, None))
        else:
            no, bar = (b, a) if a in barras else (a, b)
            lado = "S" if faixa[bar] > faixa[no] else "N"
            lst = pedidos.setdefault((no, lado), [])
            if not any(p[3] == bar for p in lst):   # ida e volta com a mesma barra dividem a linha
                lst.append((centro[no], k, "b", bar))
    for lst in pedidos.values():
        lst.sort(key=lambda p: (p[0], p[1]))

    def rotear():
        porta, porta_barra = {}, {}
        for (i, lado), lst in pedidos.items():
            for m, (_, k, papel, bar) in enumerate(lst):
                x = pos[i][0] + 18 + (LARG - 36) * (m + 0.5) / len(lst)
                porta[(k, papel)] = x
                if bar:
                    porta_barra[(i, bar)] = x

        # corredores verticais entre caixas, para setas que atravessam faixas
        corredores = [-60 - VAO / 4] + [pos[i][0] + LARG + VAO / 2 for i in servicos] + [largura + 60 + VAO / 4]
        usos = {}

        def corredor(alvo, faixas_meio):
            livres = []
            ocup = [pos[i] for j in faixas_meio for i in ordem[j][1] if i not in barras]
            cands = corredores + [alvo] + [v for p in ocup for v in (p[0] - 24, p[0] + p[2] + 24)]
            for x in cands:
                if all(not (p[0] - 12 < x < p[0] + p[2] + 12) for p in ocup):
                    livres.append(x)
            x = min(livres, key=lambda v: abs(v - alvo) + 60 * usos.get(round(v), 0))
            m = usos.get(round(x), 0)
            usos[round(x)] = m + 1
            return x + ((m + 1) // 2) * 9 * (1 if m % 2 else -1)

        rotas = {}
        for k, c in enumerate(conx):
            a, b = c["de"], c["para"]
            if k not in plano:
                no, bar = (b, a) if a in barras else (a, b)
                x = porta_barra[(no, bar)]
                abaixo = faixa[bar] > faixa[no]
                p_no = (x, pos[no][1] + (pos[no][3] if abaixo else 0))
                p_bar = (x, pos[bar][1] + (0 if abaixo else pos[bar][3]))
                rotas[k] = [p_bar, p_no] if a == bar else [p_no, p_bar]
                continue
            canais = plano[k]
            pontas = []
            for i, j, papel in ((a, canais[0][0], "o"), (b, canais[-1][0], "d")):
                x = porta.get((k, papel))
                abaixo = j >= faixa[i]
                yy = pos[i][1] + (pos[i][3] if abaixo else 0)
                pontas.append((x, yy))
            (x1, y1), (x2, y2) = pontas
            ys = [trilha(j, t) for j, t in canais]
            if x1 is None:   # origem é barra: sai na vertical do destino
                x1 = x2 if x2 is not None else largura / 2
            if x2 is None:
                x2 = x1
            if len(canais) == 1:
                rotas[k] = [(x1, y1), (x1, ys[0]), (x2, ys[0]), (x2, y2)]
            else:
                lo, hi = sorted(j for j, _ in canais)
                xm = corredor((x1 + x2) / 2, range(lo + 1, hi + 1))
                rotas[k] = [(x1, y1), (x1, ys[0]), (xm, ys[0]), (xm, ys[1]), (x2, ys[1]), (x2, y2)]
        return rotas

    rotas = rotear()
    if otimizar:   # ordem das saídas de cada lado e altura dos trechos horizontais: troca de pares enquanto melhorar
        def troca_porta(lst, a, b):
            lst[a], lst[b] = lst[b], lst[a]

        def troca_trilha(j, a, b):
            for k, canais in plano.items():
                plano[k] = [(c, b if (c, t) == (j, a) else a if (c, t) == (j, b) else t) for c, t in canais]

        trocas = [(troca_porta, lst, a, b) for lst in pedidos.values() for a, b in itertools.combinations(range(len(lst)), 2)]
        trocas += [(troca_trilha, j, a, b) for j, n in demanda.items() for a, b in itertools.combinations(range(n), 2)]
        melhor = cz.contar(rotas)
        for _ in range(3):
            mudou = False
            for f, alvo, a, b in trocas:
                f(alvo, a, b)
                nota = cz.contar(rotear())
                if nota < melhor:
                    melhor, mudou = nota, True
                else:
                    f(alvo, a, b)
            if not mudou:
                break
        rotas = rotear()

    # ------------------------------------------------------------------ desenho
    avisos, svg = [], []
    cor_foco = "#d9480f" if tema == "light" else "#ffa94d"

    def seta(p, q):
        (ax, ay), (bx, by) = p, q
        comp = abs(bx - ax) + abs(by - ay) or 1
        ux, uy = (bx - ax) / comp, (by - ay) / comp
        return (f'M {bx:g} {by:g} L {bx - 11 * ux - 5 * uy:g} {by - 11 * uy + 5 * ux:g} '
                f'L {bx - 11 * ux + 5 * uy:g} {by - 11 * uy - 5 * ux:g} Z')

    for k, c in enumerate(conx):
        pts = [p for m, p in enumerate(rotas[k]) if m == 0 or p != rotas[k][m - 1]]
        assinc = tracejada(c, brokers)
        cor = pt["condicional"] if c.get("condicao") else pt["seta"]
        dash = ' stroke-dasharray="7 5"' if assinc else ""
        svg.append(f'<g class="e e{k + 1}"><path d="{_arredonda(pts)}" fill="none" stroke="{cor}" stroke-width="1.4"{dash}/>'
                   f'<path d="{seta(pts[-2], pts[-1])}" fill="{cor}"/></g>')
        for i, p in ((c["de"], pts[0]), (c["para"], pts[-1])):
            if i in barras:
                svg.append(f'<circle cx="{p[0]:g}" cy="{p[1]:g}" r="5" fill="{cor}" class="e e{k + 1}"/>')

    # boundaries de domínio: um por fronteira do spec, em cada faixa onde há componentes dela (barras ficam fora)
    nome_dom = {f["id"]: f.get("nome", f["id"]) for f in ef.get("fronteiras", [])}
    cor_dom = {d: CORES_DOMINIO[k % len(CORES_DOMINIO)] for k, d in enumerate(nome_dom)}
    for k, (tipo, ids) in enumerate(ordem):
        if tipo == "barra":
            continue
        grupos = {}
        for i in ids:
            if dominio.get(i):
                grupos.setdefault(dominio[i], []).append(i)
        for d, membros in grupos.items():
            x0 = min(pos[i][0] for i in membros) - FOLGA
            x1 = max(pos[i][0] + pos[i][2] for i in membros) + FOLGA
            y0, y1 = topo_y[k] - CABECA, topo_y[k] + alt[k] + FOLGA
            svg.append(f'<g class="dom"><rect x="{x0:g}" y="{y0:g}" width="{x1 - x0:g}" height="{y1 - y0:g}" rx="14" fill="{cor_dom.get(d, pt["grupo_borda"])}" '
                       f'fill-opacity=".10" stroke="{cor_dom.get(d, pt["grupo_borda"])}" stroke-width="2" stroke-dasharray="7 5"/></g>')
            # o título vai no maior vão sem setas da faixa superior do boundary
            cortes = sorted({p[0] for pts in rotas.values() for p, q in zip(pts, pts[1:])
                             if p[0] == q[0] and x0 < p[0] < x1 and min(p[1], q[1]) < y0 + CABECA - 6 and max(p[1], q[1]) > y0})
            limites = [x0] + cortes + [x1]
            a, b = max(zip(limites, limites[1:]), key=lambda v: v[1] - v[0])
            ls = _linhas(nome_dom.get(d, d), max(8, int((b - a - 16) / 7.2)))
            if len(ls) > 3 or max(len(t) for t in ls) * 7.2 > b - a - 8:
                avisos.append(f"[LAYOUT] título do domínio '{d}' cruzado por setas")
            larg_t = max(len(t) for t in ls) * 7.2 + 8
            cx = (a + b) / 2
            svg.append(f'<rect x="{cx - larg_t / 2:g}" y="{y0 + 8:g}" width="{larg_t:g}" height="{len(ls) * 16 + 4}" fill="{pt["canvas"]}"/>'
                       f'<rect x="{cx - larg_t / 2:g}" y="{y0 + 8:g}" width="{larg_t:g}" height="{len(ls) * 16 + 4}" '
                       f'fill="{cor_dom.get(d, pt["grupo_borda"])}" fill-opacity=".10"/>'
                       + _texto(cx, y0 + 21, ls, pt["grupo_txt"], 13, "bold"))

    # caixas e barras
    ligadas = {i: [k + 1 for k, c in enumerate(conx) if i in (c["de"], c["para"])] for i in pos}
    nome_dom = {f["id"]: f.get("nome", f["id"]) for f in ef.get("fronteiras", [])}
    for i, (x, yy, w, h) in pos.items():
        a, c = atores.get(i), comps.get(i)
        if a:
            pessoa = not _externo(a)
            bg, fg = pal["Person"] if pessoa else pal["Existente"]
            nome, tipo, desc = a["nome"], "[Pessoa]" if pessoa else "[Sistema externo]", a.get("papel", "")
        else:
            bg, fg = pal[sd.STATUS_TAG.get(c.get("status"), "Existente")]
            nome, desc, tec = c["nome"], c.get("descricao", ""), c.get("tecnologia", "")
            kind = "Event broker" if c.get("mensageria") else "Componente" if c.get("container_id") else "Container"
            tipo = f"[{kind}: {tec}]" if tec else f"[{kind}]"
        broker = bool(c and c.get("mensageria"))
        if broker:
            inicio, fim_fig = figura_broker(x, yy, w, h, bg, fg)
            svg.append(f'<g class="n n-{i}">' + inicio + (fim_fig if i in barras else "</g>"))
        elif a and not _externo(a):
            svg.append(f'<g class="n n-{i}">' + figura_pessoa(x, yy, w, h, bg))
            yy, h = yy + 2 * CABECA_R - 6, h - 2 * CABECA_R + 6   # o texto fica no corpo
        elif c and c.get("armazenamento"):
            # base de dados: cilindro (mesma figura do layout hierárquico)
            svg.append(f'<g class="n n-{i}"><path d="M {x:g} {yy + 14:g} A {w / 2:g} 14 0 0 1 {x + w:g} {yy + 14:g} L {x + w:g} {yy + h - 14:g} '
                       f'A {w / 2:g} 14 0 0 1 {x:g} {yy + h - 14:g} Z" fill="{bg}"/>'
                       f'<path d="M {x:g} {yy + 14:g} A {w / 2:g} 14 0 0 0 {x + w:g} {yy + 14:g}" fill="none" stroke="{fg}" stroke-opacity=".6"/>')
            yy, h = yy + 10, h - 10   # o texto fica abaixo da tampa
        else:
            svg.append(f'<g class="n n-{i}"><rect x="{x:g}" y="{yy:g}" width="{w:g}" height="{h:g}" rx="8" fill="{bg}"/>')
        if i in barras:
            # texto repetido ao longo da barra não é necessário: um só, centrado entre as conexões
            d = dominio.get(i)
            if d:
                rotulo = f"Domínio: {nome_dom.get(d, d)}"
                lt = len(rotulo) * 7.4 + 20
                svg.append(f'<rect class="dom-barra" x="{x - 4:g}" y="{yy - 4:g}" width="{w + 8:g}" height="{h + 8:g}" rx="{(h + 8) / 2 if broker else 11:g}" fill="none" '
                           f'stroke="{cor_dom.get(d, pt["grupo_borda"])}" stroke-width="4"/>'
                           f'<rect x="{x + 14:g}" y="{yy + 16:g}" width="{lt:g}" height="24" rx="12" fill="{pt["canvas"]}" '
                           f'stroke="{cor_dom.get(d, pt["grupo_borda"])}" stroke-width="2.5"/>'
                           + _texto(x + 14 + lt / 2, yy + 32, [rotulo], pt["grupo_txt"], 12, "bold"))
            svg.append(_texto(x + w / 2, yy + 23, [f"{nome}  {tipo}"], fg, 15, "bold") + _texto(x + w / 2, yy + 43, _linhas(desc, 140)[:1], fg, 11))
        else:
            nl, tl, dl = _linhas(nome, 23), _linhas(tipo, 36), _linhas(desc, 33)
            cabe = max(0, (h - len(nl) * 18 - len(tl) * 13 - 12) // 15)
            if len(dl) > cabe:
                avisos.append(f"[LAYOUT] descrição de '{i}' cortada no desenho (completa na tabela da página)")
                dl = dl[:int(cabe)]
            total = len(nl) * 18 + len(tl) * 13 + len(dl) * 15
            t = yy + (h - total) / 2 + 13
            svg.append(_texto(x + w / 2, t, nl, fg, 14, "bold") + _texto(x + w / 2, t + len(nl) * 18, tl, fg, 10)
                       + _texto(x + w / 2, t + len(nl) * 18 + len(tl) * 13 + 2, dl, fg, 11))
        svg.append("</g>")

    # fundo do texto das barras fica sob as linhas que cruzam: as caixas são desenhadas depois das setas
    # números: perto da origem; desliza até achar espaço livre
    caixas = [(p[0], p[1], p[0] + p[2], p[1] + p[3]) for p in pos.values()]
    postos = []
    for k, c in enumerate(conx):
        pts = rotas[k]
        cands = []
        for p, q in zip(pts, pts[1:]):
            comp = abs(q[0] - p[0]) + abs(q[1] - p[1])
            for d in range(14, int(comp) - 8, 11):
                cands.append((p[0] + (q[0] - p[0]) * d / comp, p[1] + (q[1] - p[1]) * d / comp))
        livre = None
        for cx, cy in cands:
            r = (cx - 11, cy - 9, cx + 11, cy + 9)
            if not any(_inter(r, o) for o in postos + caixas):
                livre = (cx, cy, r)
                break
        if livre is None:
            cx, cy = cands[0] if cands else pts[0]
            livre = (cx, cy, (cx - 11, cy - 9, cx + 11, cy + 9))
            avisos.append(f"[LAYOUT] número {k + 1} sem espaço livre")
        cx, cy, r = livre
        postos.append(r)
        svg.append(f'<g class="b e{k + 1}"><rect x="{r[0]:g}" y="{r[1]:g}" width="22" height="18" rx="9" fill="{pt["canvas"]}" '
                   f'stroke="{pt["seta"]}"/>' + _texto(cx, cy + 4, [str(k + 1)], pt["seta"], 11, "bold") + "</g>")

    # legenda numerada abaixo do diagrama, em colunas
    nome_de = {i: (atores.get(i) or comps.get(i))["nome"] for i in pos}
    altura = max(p[1] + p[3] for p in pos.values())
    col_w = 430
    n_col = max(2, int((largura + 120) // col_w))
    itens = []
    for k, c in enumerate(conx):
        tec = f'[{c["tecnologia"]}]' if c.get("tecnologia") else ""
        cab = _linhas(f'{nome_de[c["de"]]} → {nome_de[c["para"]]}', 56)
        corpo = _linhas(sd.rotulo_exibido(c), 60) + _linhas(tec, 62)
        itens.append((k, cab, corpo, (len(cab) + len(corpo)) * 15 + 12))
    alvo = sum(h for *_, h in itens) / n_col
    y_leg = max([altura] + [p[1] for pts in rotas.values() for p in pts]) + 110
    svg.append(f'<text x="-40" y="{y_leg - 28:g}" font-family="Arial, Helvetica, sans-serif" font-size="18" font-weight="bold" '
               f'fill="{pt["seta"]}">Interações</text>')
    col, yy, fim_leg = 0, 0, 0
    for k, cab, corpo, h in itens:
        if yy and yy + h / 2 > alvo and col < n_col - 1:
            col, yy = col + 1, 0
        x, y0 = -40 + col * col_w, y_leg + yy
        esq = lambda ls, base, peso: "".join(
            f'<text x="{x + 30:g}" y="{base + m * 15:g}" font-family="Arial, Helvetica, sans-serif" font-size="12" font-weight="{peso}" '
            f'fill="{pt["seta"]}">{html.escape(t, quote=False)}</text>' for m, t in enumerate(ls))
        svg.append(f'<g class="l e{k + 1}"><rect x="{x:g}" y="{y0:g}" width="{col_w - 20}" height="{h - 4}" fill="{pt["canvas"]}"/>'
                   + _texto(x + 14, y0 + 13, [str(k + 1)], pt["seta"], 12, "bold") + esq(cab, y0 + 13, "bold")
                   + esq(corpo, y0 + 13 + len(cab) * 15, "normal") + "</g>")
        yy += h
        fim_leg = max(fim_leg, y_leg + yy)

    # destaque ao passar o mouse (número, legenda ou caixa)
    css = [".b,.l{cursor:pointer}"]
    for k in range(1, len(conx) + 1):
        sel = f"svg:has(.b.e{k}:hover) .e{k}, svg:has(.l.e{k}:hover) .e{k}"
        css.append(f"{sel.replace(f' .e{k}', f' g.e.e{k} path')}{{stroke:{cor_foco};stroke-width:4}}")
        css.append(f"{sel.replace(f' .e{k}', f' .b.e{k} rect')},{sel.replace(f' .e{k}', f' .l.e{k} rect')}{{stroke:{cor_foco};stroke-width:3}}")
    for i, ks in ligadas.items():
        if ks:
            css.append(",".join(f"svg:has(.n-{i}:hover) g.e.e{k} path" for k in ks) + f"{{stroke:{cor_foco};stroke-width:3.5}}")

    # checagem geométrica: seta por dentro de caixa alheia, e trechos de setas diferentes sobrepostos
    segs = [(k, p, q) for k, pts in rotas.items() for p, q in zip(pts, pts[1:]) if p != q]
    for k, p, q in segs:
        for i, (x, y0, w, h) in pos.items():
            if i in barras or i in (conx[k]["de"], conx[k]["para"]):
                continue
            if min(p[0], q[0]) < x + w and max(p[0], q[0]) > x and min(p[1], q[1]) < y0 + h and max(p[1], q[1]) > y0:
                avisos.append(f"[LAYOUT] seta {k + 1} atravessa '{i}'")
    for (k, p, q), (j, r, t) in itertools.combinations(segs, 2):
        for e in (0, 1):   # e = coordenada fixa do trecho
            o = 1 - e
            ida_volta = k not in plano and j not in plano and {conx[k]["de"], conx[k]["para"]} == {conx[j]["de"], conx[j]["para"]}
            if k != j and not ida_volta and p[e] == q[e] and r[e] == t[e] and abs(p[e] - r[e]) < 3 \
                    and min(max(p[o], q[o]), max(r[o], t[o])) - max(min(p[o], q[o]), min(r[o], t[o])) > 20:
                avisos.append(f"[LAYOUT] setas {min(k, j) + 1} e {max(k, j) + 1} sobrepostas num trecho")

    larg_total = max([largura + 100, -40 + (col + 1) * col_w] + [p[0] + 30 for pts in rotas.values() for p in pts])
    corpo = ('<svg xmlns="http://www.w3.org/2000/svg" style="width:100%;height:100%"><style>' + "".join(css) +
             '</style><g class="joint-layers">' + "".join(svg) + "</g></svg>")
    esq_x = min([p[0] for pts in rotas.values() for p in pts] + [-40]) - 20
    base_y = fim_leg + 20
    topo = min([p[1] for pts in rotas.values() for p in pts] + [-CABECA if any(dominio.get(i) for i in ordem[0][1]) else 0]) - 20
    return (corpo, list(dict.fromkeys(avisos)), (esq_x, topo, larg_total - esq_x, base_y - topo)), rotas
