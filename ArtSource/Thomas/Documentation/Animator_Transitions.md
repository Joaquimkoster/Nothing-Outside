# Animator Controller

Arquivo: `Assets/Thomas/Animations/Thomas_Animator.controller`.

| Parâmetro | Tipo | Quem envia |
|---|---|---|
| Speed, IsCrouching, IsGrounded, JumpTrigger | já existentes | `PlayerController` |
| MoveX, MoveY | float, m/s | `ThomasMoveDirection`, que só lê a velocidade do `CharacterController` |
| IsFalling, IsLongFall | bool | `ThomasMoveDirection` |

| De | Para | Condição | Transição |
|---|---|---|---|
| Standing | Crouch_Enter | IsCrouching | 0,08 s |
| Crouch_Enter | Crouching | fim do clipe | 0,10 s |
| Crouching | Crouch_Exit | não IsCrouching | 0,08 s |
| Crouch_Exit | Standing | fim do clipe | 0,10 s |
| Standing | Jump_Start | JumpTrigger | 0,05 s |
| Jump_Start | Jump_Airborne | fim do clipe | 0,08 s |
| Jump_Airborne | Jump_Land | IsGrounded | 0,06 s |
| Standing, Crouching, Crouch_Enter, Crouch_Exit, Jump_Land | Fall_Loop | IsFalling | 0,20 s |
| Jump_Airborne | Fall_Loop | IsLongFall | 0,25 s |
| Fall_Loop | Jump_Land, ou Crouching se agachado | IsGrounded | 0,06 / 0,15 s |
| Jump_Land, Crouch_Exit | Jump_Start | JumpTrigger | 0,05 s |
| Jump_Land | Standing | Speed > 0,5 ou fim do clipe | 0,15 / 0,12 s |

`Standing` e `Crouching` são misturas 2D por direção (`MoveX`, `MoveY`), com 8 direções cada ritmo.
