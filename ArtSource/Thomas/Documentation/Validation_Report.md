# Relatório de validação

## Unity (teste real)
Unity 6000.7.1f1, URP, em um projeto separado com as configurações do jogo.
**Todas as verificações aprovadas, 0 falhas:**
- Escala 1, altura 1,82 m, pés no chão, virado para +Z.
- 27 malhas, 1 material URP em cada, texturas Point, 53 ossos ligados.
- 32 animações com duração e loop corretos, todos os ossos encontrados, sem deslocamento do Root.
- Controller: parado, andar, correr e andar agachado em 8 direções, agachar, pular, cair e aterrissar.
- 5 conjuntos, zíper, capuz, alças, salvar e carregar, corpo-base sem peças.
- Fundação modular: cabelo e barba saem sozinhos, 3 canais UV em tudo, 9 encaixes, malha de outro FBX ligada ao esqueleto, máscara de camada, camada aditiva e avatar Humanoid.
- O `PlayerController` compila junto, sem alterações.

Fotos do teste: `.build/unity_sheet.png`, refeitas a cada exportação.

### Jogo
Partida em uma cópia do projeto do jogo, com teclado e mouse simulados, 0 falhas (detalhes em `docs/Personagem_Camera_Roupas.md`, no projeto do jogo).

### O que não foi testado
- Desempenho em build.

## FBX reimportados no Blender
53 arquivos: 21 de malha e 32 de animação. Mesmo esqueleto em todos, pesos somando 1, texturas encontradas. Diferença máxima das animações: 0,03 mm.

## Movimento e roupas
- Nenhum osso salta entre quadros e os loops fecham sem diferença.
- Mãos: sem contato com o corpo ao andar, correr, ir de lado e andar agachado, nos conjuntos testados.
- Bolsas: medidas com 8 combinações de roupa de cima nas 18 animações originais. A mochila foi refeita para encostar nas costas e medida de novo em 7 animações: só a alça de mão do topo encosta na roupa em algumas poses.
- Regata: não aparece através das jaquetas (oliva aberta, fechada e com capuz; marrom).
- Mangas compridas: punhos fechados por dentro nas duas jaquetas e na camisa de manga longa.
- Cueca: cós e pernas fechados por dentro; nenhum vazio visível em primeira pessoa nas poses medidas.

## Problemas conhecidos
- Os pés afundam até cerca de 15 mm no chão em alguns quadros de andar e correr.
