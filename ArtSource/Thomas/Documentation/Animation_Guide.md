# Animações

32 animações, 30 FPS, no lugar (sem root motion). Valores completos em `Assets/Thomas/Metadata/Animations.json`.

| Grupo | Direções | Velocidade natural | No jogo | Aceleração |
|---|---|---|---|---|
| Walk | frente, diagonais da frente, lados | 2,0 m/s | 3,0 | 1,5x |
| Walk | trás e diagonais de trás | 1,9 m/s | 3,0 | 1,58x |
| Run | frente, diagonais da frente, lados | 4,1 m/s | 5,5 | 1,34x |
| Run | trás e diagonais de trás | 3,5 m/s | 5,5 | 1,57x |
| Crouch | frente, diagonais da frente, lados | 0,90 m/s | 1,5 | 1,67x |
| Crouch | trás e diagonais de trás | 0,85 m/s | 1,5 | 1,76x |

A aceleração é calculada pelo `ThomasBuilder`: velocidade do controle ÷ velocidade natural. Assim o pé apoiado fica parado no chão.
Esses clipes são gerados por `Scripts/tf_moves.py`. Todos começam com o pé esquerdo tocando o chão, para se misturarem no mesmo passo.
`Fall_Loop`: queda sem pulo ou de muito alto.

Sem deslocamento: Idle, Crouch_Idle, Jump_Airborne (loop); Crouch_Enter, Crouch_Exit, Jump_Start, Jump_Land (uma vez).

## Medidas
- Em pé: topo da cabeça 1,81 m, olhos 1,66 m. Agachado: 1,35 m e 1,19 m.

## Para o futuro
- **Estados** (cansado, com fome, assustado, ferido, com frio, exausto): camadas aditivas sobre a base, com peso controlado pelo valor de cada necessidade. Não crie uma animação de andar para cada estado.
- **Parte de cima separada:** crie um Avatar Mask a partir de `Spine`, para usar itens andando.
- **Pés e mãos no lugar certo:** pacote Animation Rigging, com Two Bone IK em `UpperLeg/LowerLeg/Foot` e `UpperArm/LowerArm/Hand`. O osso `Head` serve para olhar para um alvo.
- **Eventos sugeridos:** som de passo no contato de cada pé.
