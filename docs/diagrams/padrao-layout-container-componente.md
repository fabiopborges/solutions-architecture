# Padrão de layout: diagramas de Container e Componente

Aprovado pelo operador na DEMO7077 (2026-12-03), depois de o layout automático sair desorganizado, com texto transbordando e setas sobrepostas. Vale para a **disposição visual**; não decide arquitetura.

## Organização
0. **Pessoa nunca parece componente:** ator humano é desenhado como figura de pessoa (cabeça e corpo), na notação C4.
0b. **Mensageria com figura própria:** fila, tópico ou stream é desenhado como event broker (tubo deitado), nunca como caixa comum.
1. **Leitura de cima para baixo:** pessoa no topo, aplicação no meio, sistemas externos na base.
2. **Orquestrador em destaque:** o componente que coordena fica no topo da aplicação, centralizado sob a pessoa.
3. **Pares alinhados:** os componentes coordenados ficam numa mesma linha, com mesmo tamanho e espaçamento, na ordem do fluxo.
4. **Dados à direita:** a interface de memória/repositório fica ao lado do orquestrador; o banco, na mesma linha, à direita dela.

## Fronteiras
5. Uma fronteira para o **ambiente de execução** (ex.: "Ambiente local da PoC (Jupyter Notebook)"), envolvendo aplicação e banco local.
6. Dentro dela, a fronteira do **container de aplicação** (processo). O banco fica fora desta e dentro da do ambiente: ele não é componente do processo.
7. **Uma fronteira por sistema externo**, rotulada ("Sistema externo: <nome>").

A fronteira de ambiente só entra se `infraestrutura.md` disser onde cada elemento roda.

## Setas e textos
8. Setas ortogonais (retas) com cantos arredondados. Com event broker na ponta: **publicação em linha contínua, consumo em linha tracejada**. Nas demais, assíncrono tracejado.
9. Rótulos nunca sobre caixa, outro rótulo, seta alheia ou borda de fronteira.
10. Textos curtos; nada transborda da caixa (atenção ao cilindro). Retenção e sensibilidade ficam em `dados.md`, não na caixa.
11. Setas de mesmo destino podem compartilhar tronco. Cruzamento que não dê para eliminar é declarado no relatório.

## Conferência
12. Gerar PNG e **inspecionar visualmente** cada diagrama, inclusive os Dynamic. Validador sem FAIL não prova layout legível.
13. Teto de 3 tentativas; o que não convergir vira pendência.
14. Ajuste pedido pelo operador depois da aprovação preserva as posições já aprovadas.

## Escolha automática: `--layout auto`
Gera o hierárquico em memória. Sem avisos `[LAYOUT]`, usa-o. Recusado ou com avisos, compara com o denso e fica o que tiver menos (empate: hierárquico). Contexto e fluxo de dados usam o padrão. O motivo sai em `[LAYOUT-AUTO]`. Os avisos medem sobreposição, não cruzamentos nem preferência: o layout continua podendo ser forçado.

## Como aplicar
```bash
python3 scripts/gerar_diagramas_demanda.py demandas/<nome> --layout hierarquico
```
Implementação: `scripts/layout_hierarquico.py` (testes em `scripts/testes/test_layout_hierarquico.py`). É opção; o padrão do gerador continua `dagre`.

A fronteira de ambiente exige no spec (ou no que o gera) `"ambiente": {"nome": "...", "ids": ["..."]}`, com fonte em `infraestrutura.md`.

## Limites conhecidos
- Só Container e Componente. Contexto e fluxo de dados usam o layout padrão.
- Acima de 14 elementos ou 24 conexões não é aplicado (`[LAYOUT-HIERARQUICO-NAO-APLICADO]`).
- Muitas ligações entre elementos da mesma linha geram rótulos sobre caixas: saem como `[LAYOUT]` no relatório. Validador sem FAIL não significa layout limpo.
- Jornadas em nível de componente não têm Dynamic no pipeline.
- `derivar_c4.py` não preenche `ambiente`: nos specs derivados de jornadas ele precisa ser incluído à parte.
- As abas Vertical e Horizontal mostram o mesmo desenho, e o DSL embutido não descreve este layout.

## Diagramas densos: `--layout denso`
Para quando o hierárquico recusa (acima de 14 elementos ou 24 conexões). Implementação: `scripts/layout_denso.py`.

- Filas e tópicos viram **barras** abaixo dos serviços; quem chama 5 ou mais componentes vira barra acima. Ponto = conexão; linha que passa por uma barra sem ponto não se liga a ela.
- Setas **numeradas**, com o texto numa legenda abaixo, e boundary tracejado por domínio (fronteira do spec); mouse sobre número, legenda ou caixa destaca as setas.
- Ida e volta entre um elemento e uma barra dividem a mesma linha, com dois números.
- Avisos `[LAYOUT]` para seta atravessando caixa, trechos sobrepostos ou número sem espaço. Cruzamentos entre setas não são contados.
- Limites: o desenho é largo (usar zoom); não desenha a fronteira de ambiente; componentes desenhados como barra ficam fora do boundary e mostram o domínio por contorno colorido e selo; cores repetem depois de 12 domínios; a legenda lateral da página ainda cita fronteiras; descrições longas podem ser cortadas na caixa, com aviso.
