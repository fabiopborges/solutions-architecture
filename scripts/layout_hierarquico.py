#!/usr/bin/env python3
"""Layout hierárquico dos diagramas C4 de Container e Componente (padrão em docs/diagrams/padrao-layout-container-componente.md).

Pessoas no topo; elementos internos em níveis (o orquestrador acima dos pares); repositório e armazenamento à
direita; sistemas externos na base, cada um na sua fronteira; setas retas com cantos arredondados (rotear_setas).
Não decide arquitetura: elementos, textos e relações vêm do spec. A fronteira de ambiente só é desenhada se o
spec trouxer `ambiente: {"nome": ..., "ids": [...]}`.

Usado por `gerar_pagina_c4.py --layout hierarquico`. Problemas geométricos viram avisos [LAYOUT], nunca são omitidos.
"""
import html
import textwrap

import cruzamentos as cz
import rotear_setas as rs
import spec_para_dsl as sd

NIVEIS = ("container", "componente")
MAX_ELEMENTOS, MAX_CONEXOES = 14, 24   # acima disso o padrão não se sustenta; melhor recusar do que entregar ilegível
LARG, ALT, ALT_PESSOA = 260, 140, 190
CABECA_R = 30   # raio da cabeça da figura de pessoa
PASSO_X, PASSO_Y = 360, 380
MAX_POR_LINHA = 5


def _externo(a):
    return a.get("tipo") == "sistema_externo"


def posicoes(ef, otimizar=False):
    """{id: (x, y, w, h)} a partir do spec efetivo."""
    atores, comps, conx = ef.get("atores", []), ef.get("componentes", []), ef.get("conexoes", [])
    pessoas = [a["id"] for a in atores if not _externo(a)]
    externos = [a["id"] for a in atores if _externo(a)]
    stores = [c["id"] for c in comps if c.get("armazenamento") or c.get("mensageria")]
    internos = [c["id"] for c in comps if c["id"] not in stores]
    saidas = {i: {c["para"] for c in conx if c["de"] == i} for i in internos}
    # repositório: entre os internos, só fala com armazenamento (e fica ao lado dele)
    repos = [i for i in internos if saidas[i] & set(stores) and not saidas[i] & set(internos)
             and saidas[i] <= set(stores) and len(internos) > 1]
    centro = [i for i in internos if i not in repos]
    # nível de cada um: distância a partir de quem recebe as pessoas (ou de quem não é chamado)
    raizes = [i for i in centro if any(c["de"] in pessoas and c["para"] == i for c in conx)]
    if not raizes:
        raizes = [i for i in centro if not any(c["para"] == i and c["de"] in centro for c in conx)] or centro[:1]
    nivel = {i: 0 for i in raizes}
    fila = list(raizes)
    while fila:
        u = fila.pop(0)
        for c in conx:
            v = c["para"]
            if c["de"] == u and v in centro and v not in nivel:
                nivel[v] = nivel[u] + 1
                fila.append(v)
    for i in centro:
        nivel.setdefault(i, max(nivel.values(), default=0))
    linhas = []
    for n in sorted(set(nivel.values())):
        grupo = [i for i in centro if nivel[i] == n]
        linhas += [grupo[k:k + MAX_POR_LINHA] for k in range(0, len(grupo), MAX_POR_LINHA)]
    if otimizar:
        todas = cz.ordenar([pessoas, *linhas, externos], conx)
        pessoas, linhas, externos = todas[0], todas[1:-1], todas[-1]
    n_col = max([len(x) for x in linhas] + [len(externos), len(pessoas), 1])
    largura = (n_col - 1) * PASSO_X + LARG

    pos = {}

    def coloca(ids, y, h):
        x0 = (largura - ((len(ids) - 1) * PASSO_X + LARG)) / 2
        for k, i in enumerate(ids):
            pos[i] = (x0 + k * PASSO_X, y, LARG, h)

    coloca(pessoas, 0, ALT_PESSOA)
    y = ALT_PESSOA + 160 if pessoas else 0
    for linha in linhas:
        coloca(linha, y, ALT)
        y += PASSO_Y
    y_base = y

    # colunas da direita: repositórios e, depois deles, armazenamentos, na linha de quem os usa
    def na_direita(ids, x):
        ocupado = []
        for i in ids:
            quem = [pos[c["de"]][1] for c in conx if c["para"] == i and c["de"] in pos]
            yy = min(quem) if quem else (ALT_PESSOA + 160 if pessoas else 0)
            while yy in ocupado:
                yy += ALT + 100
            ocupado.append(yy)
            pos[i] = (x, yy, LARG, ALT)

    x = largura + 200
    if repos:
        na_direita(repos, x)
        x += LARG + 220
    na_direita(stores, x)
    y_base = max([y_base] + [p[1] + p[3] + 220 for p in pos.values()]) + 80
    coloca(externos, y_base - 20, ALT)
    return pos


def _lados(c, pos):
    a, b = pos[c["de"]], pos[c["para"]]
    if b[1] >= a[1] + a[3]:
        return "S", "N"
    if a[1] >= b[1] + b[3]:
        return "N", "S"
    return ("E", "W") if b[0] > a[0] else ("W", "E")


def _linhas(t, n):
    return textwrap.wrap(t, n, break_long_words=False, break_on_hyphens=False) if t else []


def _texto(x, y, ls, cor, tam, peso="normal"):
    return "".join(f'<text x="{x:g}" y="{y + i * tam * 1.25:g}" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" '
                   f'font-size="{tam}" font-weight="{peso}" fill="{cor}">{html.escape(t, quote=False)}</text>' for i, t in enumerate(ls))


def figura_pessoa(x, y, w, h, cor):
    """Pessoa na notação C4 (cabeça e corpo), para nunca se confundir com um componente."""
    corpo_y = y + 2 * CABECA_R - 6
    return (f'<g class="pessoa"><circle cx="{x + w / 2:g}" cy="{y + CABECA_R:g}" r="{CABECA_R}" fill="{cor}"/>'
            f'<rect x="{x:g}" y="{corpo_y:g}" width="{w:g}" height="{y + h - corpo_y:g}" rx="44" fill="{cor}"/></g>')


def figura_broker(x, y, w, h, cor, traco, ponta=22):
    """Event broker: tubo deitado com mensagens enfileiradas, para fila, tópico e stream."""
    ry = h / 2
    corpo = (f'M {x + ponta:g} {y:g} H {x + w - ponta:g} A {ponta} {ry:g} 0 0 1 {x + w - ponta:g} {y + h:g} '
             f'H {x + ponta:g} A {ponta} {ry:g} 0 0 1 {x + ponta:g} {y:g} Z')
    boca = (f'<ellipse cx="{x + w - ponta:g}" cy="{y + ry:g}" rx="{ponta}" ry="{ry:g}" fill="none" stroke="{traco}" stroke-opacity=".75" stroke-width="2"/>')
    mh = min(h * .3, 22)
    fila = "".join(f'<rect x="{x + w - 2 * ponta - 20 - k * 17:g}" y="{y + ry - mh / 2:g}" width="11" height="{mh:g}" rx="2" '
                   f'fill="{traco}" fill-opacity=".55"/>' for k in range(3))
    return f'<g class="broker"><path d="{corpo}" fill="{cor}"/>{boca}', fila + "</g>"


def tracejada(c, brokers):
    """Com event broker na ponta: publicação é contínua, consumo é tracejado. Nas demais, assíncrono é tracejado."""
    if c["de"] in brokers or c["para"] in brokers:
        return c.get("acesso") == "consome" or (c["de"] in brokers and c.get("acesso") != "publica")
    return bool(c.get("assincrona") or c.get("acesso") in sd.ACESSOS_ASSINCRONOS)


def _inter(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _caixa_de(pos, ids, folga, base=0):
    cs = [pos[i] for i in ids]
    return (min(c[0] for c in cs) - folga, min(c[1] for c in cs) - folga,
            max(c[0] + c[2] for c in cs) + folga, max(c[1] + c[3] for c in cs) + folga + base)


def sem_elemento(ef):
    """Pontas de conexão que não são elemento desenhável do modelo efetivo (réplica, fronteira etc.)."""
    ids = {x["id"] for x in ef.get("atores", []) + ef.get("componentes", [])}
    return sorted({i for c in ef.get("conexoes", []) for i in (c["de"], c["para"]) if i not in ids})


def recusa(spec):
    """Motivo para não aplicar o layout a este spec, ou None."""
    if spec.get("nivel") not in NIVEIS:
        return f"nível {spec.get('nivel')} fora do padrão (só {', '.join(NIVEIS)})"
    ef = sd.modelo_efetivo(spec)
    soltas = sem_elemento(ef)
    if soltas:
        return f"conexões apontam para id fora dos elementos ({', '.join(soltas[:3])})"
    n_el = len(ef.get("atores", [])) + len(ef.get("componentes", []))
    n_cx = len(ef.get("conexoes", []))
    if n_el > MAX_ELEMENTOS or n_cx > MAX_CONEXOES:
        return f"{n_el} elementos e {n_cx} conexões (limite {MAX_ELEMENTOS} e {MAX_CONEXOES})"
    return None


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
    pos = posicoes(ef, otimizar)
    pt, pal = sd.PALETA_TEMA[tema], sd.PALETA_ELEMENTOS
    nos = [rs.No(i, *p) for i, p in pos.items()]
    lig = [{"id": k, "origem": c["de"], "destino": c["para"]} for k, c in enumerate(conx)]
    rotas = rs.rotear(nos, lig, {k: _lados(c, pos) for k, c in enumerate(conx)})
    avisos, svg, bordas, titulos = [], [], [], []

    def fronteira(r, titulo, tracejado="4 5"):
        x0, y0, x1, y1 = r
        bordas.append((titulo, r))
        svg.append(f'<rect x="{x0:g}" y="{y0:g}" width="{x1 - x0:g}" height="{y1 - y0:g}" rx="16" fill="none" '
                   f'stroke="{pt["grupo_borda"]}" stroke-width="2" stroke-dasharray="{tracejado}"/>')
        larg_t = len(titulo) * 7.8
        tx = x1 - 14 - larg_t / 2 if x1 - x0 > larg_t * 1.6 else (x0 + x1) / 2
        titulos.append((titulo, (tx - larg_t / 2, y1 - 28, tx + larg_t / 2, y1 - 6)))
        svg.append(_texto(tx, y1 - 12, [titulo], pt["grupo_txt"], 14, "bold"))

    internos_foco = [i for i, c in comps.items() if spec.get("nivel") == "componente" and c.get("container_id") == spec.get("foco_id")]
    if internos_foco:
        foco = ef["_foco"]
        fronteira(_caixa_de(pos, internos_foco, 34, 26), f'{foco["nome"]} [Container: {foco.get("tecnologia", "")}]', "10 6")
    amb = spec.get("ambiente")
    if amb:
        ids = [i for i in amb.get("ids", []) if i in pos]
        ids += [i for i in internos_foco if spec.get("foco_id") in amb.get("ids", []) and i not in ids]
        if ids:
            fronteira(_caixa_de(pos, ids, 54, 52), amb["nome"])
            dentro = _caixa_de(pos, ids, 54, 52)
            avisos += [f"[LAYOUT] '{i}' aparece dentro da fronteira '{amb['nome']}' sem pertencer a ela"
                       for i, p in pos.items() if i not in ids and _inter((p[0], p[1], p[0] + p[2], p[1] + p[3]), dentro)]
    for i, a in atores.items():
        if _externo(a):
            t = f'Sistema externo: {a["nome"]}'
            fronteira(_caixa_de(pos, [i], 18, 24), t if len(t) * 7.8 <= LARG else "Sistema externo")

    # setas
    segs = []
    for k, c in enumerate(conx):
        pts = rotas.get(k)
        if not pts:
            raise ValueError(f"[LAYOUT] sem rota para {c['de']} -> {c['para']}")
        assinc = tracejada(c, brokers)
        cor = pt["condicional"] if c.get("condicao") else pt["seta"]
        dash = ' stroke-dasharray="9 7"' if assinc else ""
        svg.append(f'<path d="{rs.caminho_arredondado(pts, 18)}" fill="none" stroke="{cor}" stroke-width="2"{dash}/>')
        (ax, ay), (bx, by) = pts[-2], pts[-1]
        comp = abs(bx - ax) + abs(by - ay)
        ux, uy = (bx - ax) / comp, (by - ay) / comp
        svg.append(f'<path d="M {bx:g} {by:g} L {bx - 14 * ux - 6 * uy:g} {by - 14 * uy + 6 * ux:g} '
                   f'L {bx - 14 * ux + 6 * uy:g} {by - 14 * uy - 6 * ux:g} Z" fill="{cor}"/>')
        segs += [(k, p, q) for p, q in zip(pts, pts[1:])]

    # rótulos: por cima de todas as setas, na posição que menos atrapalha
    faixas = []   # bordas de fronteira, como obstáculo para os rótulos
    for _, (x0, y0, x1, y1) in bordas:
        faixas += [(x0 - 2, y0, x0 + 2, y1), (x1 - 2, y0, x1 + 2, y1), (x0, y0 - 2, x1, y0 + 2), (x0, y1 - 28, x1, y1 + 2)]
    avisos += [f"[LAYOUT] seta {k + 1} corta o título '{t}'" for k, p, q in segs for t, r in titulos if rs._cruza_caixa(p, q, r)]
    postos = []
    for k, c in enumerate(conx):
        rot = (f"{k + 1}. " if numerar else "") + sd.rotulo_exibido(c)
        ls = _linhas(rot, 24)
        tec = _linhas(f'[{c["tecnologia"]}]', 28) if c.get("tecnologia") and not numerar else []
        larg = max(len(t) for t in ls + tec) * 7.4 + 10
        alt = len(ls) * 17.5 + len(tec) * 15 + 6
        outros = [(p, q) for j, p, q in segs if j != k]
        (cx, cy), _r = rs.posicao_rotulo(rotas[k], larg, alt, nos, outros, postos + faixas + [r for _, r in titulos])
        r = (cx - larg / 2, cy - alt / 2, cx + larg / 2, cy + alt / 2)
        nome = f"rótulo {k + 1} ({c['de']} -> {c['para']})"
        avisos += [f"[LAYOUT] {nome} sobre a caixa '{n.id}'" for n in nos if _inter(r, n.caixa())]
        avisos += [f"[LAYOUT] {nome} sobre outro rótulo" for o in postos if _inter(r, o)][:1]
        avisos += [f"[LAYOUT] {nome} cobre outra seta" for p, q in outros if rs._cruza_caixa(p, q, r)][:1]
        avisos += [f"[LAYOUT] {nome} sobre borda de fronteira" for f in faixas if _inter(r, f)][:1]
        postos.append(r)
        svg.append(f'<rect x="{r[0]:g}" y="{r[1]:g}" width="{larg:g}" height="{alt:g}" fill="{pt["canvas"]}"/>')
        svg.append(_texto(cx, r[1] + 16, ls, pt["seta"], 14) + _texto(cx, r[1] + 16 + len(ls) * 17.5, tec, pt["seta"], 12))

    # caixas
    for i, (x, y, w, h) in pos.items():
        a, c = atores.get(i), comps.get(i)
        if a:
            pessoa = not _externo(a)
            bg, fg = pal["Person"] if pessoa else pal["Existente"]
            nome, tipo, desc = a["nome"], "[Pessoa]" if pessoa else "[Sistema externo]", a.get("papel", "")
        else:
            bg, fg = pal[sd.STATUS_TAG.get(c.get("status"), "Existente")]
            nome, desc = c["nome"], c.get("descricao", "")
            kind = "Event broker" if c.get("mensageria") else "Componente" if c.get("container_id") else "Container"
            tec = c.get("tecnologia", "")
            tipo = f"[{kind}: {tec}]" if tec else f"[{kind}]"
        cil = bool(c and c.get("armazenamento"))
        eh_pessoa = bool(a and not _externo(a))
        if eh_pessoa:
            svg.append(figura_pessoa(x, y, w, h, bg))
            y, h = y + 2 * CABECA_R - 6, h - 2 * CABECA_R + 6   # o texto fica no corpo
        broker = bool(c and c.get("mensageria"))
        if broker:
            inicio, fim_fig = figura_broker(x, y, w, h, bg, fg)
            svg.append(inicio + (fim_fig if w > 400 else "</g>"))   # caixa curta: sem a fila, para não cobrir o texto
        if cil:
            svg.append(f'<path d="M {x:g} {y + 14:g} A {w / 2:g} 14 0 0 1 {x + w:g} {y + 14:g} L {x + w:g} {y + h - 14:g} '
                       f'A {w / 2:g} 14 0 0 1 {x:g} {y + h - 14:g} Z" fill="{bg}"/>'
                       f'<path d="M {x:g} {y + 14:g} A {w / 2:g} 14 0 0 0 {x + w:g} {y + 14:g}" fill="none" stroke="{fg}" stroke-opacity=".6"/>')
        elif not eh_pessoa and not broker:
            svg.append(f'<rect x="{x:g}" y="{y:g}" width="{w}" height="{h}" rx="8" fill="{bg}"/>')
        nl, tl, dl = _linhas(nome, 24), _linhas(tipo, 40), _linhas(desc, 34)
        alt = len(nl) * 20 + len(tl) * 14 + len(dl) * 16
        if alt + (30 if cil else 8) > h:
            avisos.append(f"[LAYOUT] texto transborda em '{i}': encurte no catálogo")
        yy = y + max((h - alt) / 2, 4) + 15 + (10 if cil else 0)
        svg.append(_texto(x + w / 2, yy, nl, fg, 16, "bold"))
        yy += len(nl) * 20
        svg.append(_texto(x + w / 2, yy, tl, fg, 11))
        yy += len(tl) * 14 + 2
        svg.append(_texto(x + w / 2, yy, dl, fg, 13))

    # setas que atravessam caixas alheias
    for k, p, q in segs:
        c = conx[k]
        avisos += [f"[LAYOUT] seta {k + 1} atravessa '{n.id}'" for n in nos
                   if n.id not in (c["de"], c["para"]) and rs._cruza_caixa(p, q, n.caixa())]

    xs = [n.x for n in nos] + [n.x + n.w for n in nos] + [v for _, r in bordas for v in (r[0], r[2])] + [p[0] for _, p, q in segs] + [v for r in postos for v in (r[0], r[2])]
    ys = [n.y for n in nos] + [n.y + n.h for n in nos] + [v for _, r in bordas for v in (r[1], r[3])] + [p[1] for _, p, q in segs] + [v for r in postos for v in (r[1], r[3])]
    x0, y0, x1, y1 = min(xs) - 20, min(ys) - 20, max(xs) + 20, max(ys) + 20
    corpo = '<svg xmlns="http://www.w3.org/2000/svg" style="width:100%;height:100%"><g class="joint-layers">' + "".join(svg) + "</g></svg>"
    return (corpo, list(dict.fromkeys(avisos)), (x0, y0, x1 - x0, y1 - y0)), rotas
