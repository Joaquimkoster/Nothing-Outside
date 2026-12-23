# Jaqueta verde-oliva

Um único item (`Jacket_Olive`) com 4 estados. Padrão: fechada e capuz abaixado.

| Estado | Chamada |
|---|---|
| Fechada, capuz abaixado | `SetZipped(true); SetHood(false);` |
| Aberta, capuz abaixado | `SetZipped(false); SetHood(false);` |
| Fechada, capuz levantado | `SetZipped(true); SetHood(true);` |
| Aberta, capuz levantado | `SetZipped(false); SetHood(true);` |

- **Zíper:** blend shape `Jacket_Open` (0 fechada, 100 aberta), igual na jaqueta e nos dois capuzes.
- **Capuz:** duas malhas, `..._HoodDown` e `..._HoodUp`; só uma aparece por vez. A troca é instantânea, sem animação.
- Aberta, a frente da camiseta e do corpo volta a aparecer; as regras `open` e `closed` do catálogo cuidam disso.
- Com o capuz levantado, as alças passam ao lado dele; abaixado, passam por cima.
