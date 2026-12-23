# Câmera

A descrição completa (primeira pessoa, terceira pessoa e guarda-roupa) está no projeto do jogo, em `docs/Personagem_Camera_Roupas.md`.

Valores salvos na cena `Prototype`: câmera a 1,65 m em pé e 0,95 m agachado, 0,18 m para a frente, FOV 75, near 0,03, `hideHead` desligado. O Thomas fica em `(0, -0.08, -0.18)` dentro do `Player`.

| Pose | Altura dos olhos do Thomas | Avanço dos olhos |
|---|---|---|
| Em pé | 1,66 m | 0,12 m |
| Agachado | 1,19 m | 0,17 m |
| Agachado andando | 1,19 m | 0,25 m |

- Agachado, a câmera fica abaixo dos olhos. Com o recuo de 0,18 m, o corpo não aparece na frente dela. Para aproximar da altura real, teste **Crouching Camera Height** perto de 1,15.
- Com `hideHead` ligado, o osso `Head` encolhe, junto com gorro e capuz levantado, e a sombra fica sem cabeça.
