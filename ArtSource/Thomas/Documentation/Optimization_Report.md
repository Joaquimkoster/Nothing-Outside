# Relatório de otimização

## Conjuntos

| Conjunto | Antes (malhas inteiras) | Agora, visível no Unity | Malhas / draw calls |
|---|---|---|---|
| Exploration | 6508 | 5336 | 12 |
| Indoor | 5169 | 3799 | 9 |
| Sleeping | 4297 | 4138 | 8 |
| Summer | 4565 | 3781 | 9 |
| Base | 3353 | 3341 | 7 |

"Antes" soma as malhas inteiras; "Agora" é o que sobra depois de esconder as partes cobertas, medido no Unity antes do ajuste do cós e das bolsas (diferença de poucas dezenas de triângulos). Cada malha tem 1 material, então cada uma custa 1 draw call por passe (sombra e profundidade somam mais).

## Peças

Corpo 1866 triângulos (fase 4: 1804), cabeça 1363 em 5 malhas (antes 975 em uma). Os 388 a mais são a base do cabelo, a barba, as sobrancelhas, as pálpebras e a boca; ver `Character_Foundation.md`.

| Peça | Triângulos | Textura |
|---|---|---|
| Mochila (`Backpack_Small`) | 1048 | 128 px |
| Gorro escuro (`Beanie_Dark`) | 156 | 64 px |
| Cinto de couro (`Belt_Leather`) | 94 | 64 px |
| Botas de couro marrom (`Boots_Leather`) | 448 | 64 px |
| Luvas de trabalho marrons (`Gloves_Work`) | 220 | 64 px |
| Jaqueta marrom-escura (`Jacket_Brown`) | 1084 | 128 px |
| Jaqueta verde-oliva (`Jacket_Olive`) | 1311 | 256 px |
| Camisa manga longa escura (`LongSleeve_Dark`) | 1088 | 128 px |
| Calça de pijama (`Pajama_Trousers`) | 656 | 128 px |
| Bermuda escura (`Shorts_Dark`) | 352 | 128 px |
| Chinelo de casa (`Slippers_Indoor`) | 334 | 64 px |
| Tênis gasto (`Sneakers_Worn`) | 382 | 64 px |
| Calça moletom cinza (`Sweatpants_Gray`) | 644 | 128 px |
| Regata branca (`TankTop_White`) | 790 | 128 px |
| Calça cargo escura (`Trousers_Cargo`) | 596 | 128 px |
| Camiseta cinza (`Tshirt_Gray`) | 726 | 128 px |
| Cueca boxer cinza-escura (`Underwear_Boxers`) | 238 | 64 px |
| Bolsa transversal (`Bag_Crossbody`) | 478 | 128 px |
| Pochete (`Waist_Pack`) | 412 | 128 px |

Jaqueta oliva: 1311 + 168 com capuz abaixado, ou + 360 com capuz levantado.

## Recursos

- **Materiais:** 22. Cabelo, barba e sobrancelhas dividem um; cabeça e olhos dividem outro. O corpo usava um material por região; agora usa 1.
- **Texturas:** 22, de 64 a 256 px, 1.42 MB na memória de vídeo sem compressão.
- **Esqueleto:** 53 ossos no jogo; os controles de IK ficam só no Blender. Até 4 ossos por vértice.
- **Animações:** 32, 37.0 s no total.

## Limitações

- O recorte do corpo cria uma cópia da malha na troca de roupa. É instantâneo para um personagem, mas não deve ser feito a cada quadro.
- As malhas ficam legíveis pela CPU, o que duplica a memória delas.
- Não há LOD: o alvo é primeira pessoa e um único personagem.
