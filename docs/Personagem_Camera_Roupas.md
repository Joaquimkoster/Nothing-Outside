# Nothing Outside: personagem, animações, câmera e roupas

Documento de passagem para outra pessoa ou IA. Descreve o que existe no projeto em 25/12/2026, como funciona e o que ainda falta.

- **Motor:** Unity 6000.7.1f1, URP 17.7.0, Input System 6.7.0 (só o sistema novo; a API `Input` antiga não funciona).
- **Jogo:** terror psicológico e sobrevivência em primeira pessoa, visual low-poly PSX/PS2.
- **Personagens:** Thomas William Carter e Kate Victoria Crawford (nos arquivos, `Thomas` e `Kate`). Joga-se com um por vez; a escolha fica no Inspector do `Player`. Os dois usam os mesmos scripts, mas cada um tem pasta, roupas, Animator e estado próprios.
- **Cena de trabalho:** `Assets/Scenes/Prototype.unity`.
- **Estado:** protótipo. Existem movimento, primeira e terceira pessoa, animações de locomoção e troca de roupa.

## 1. Ideia geral

| Parte | O que faz | Não sabe |
|---|---|---|
| `Character` + `CharacterMover` | uma pessoa na cena: anda, corre, pula, agacha | quem manda nela |
| `CharacterOutfit` | roupas, cabelo, barba, encaixes e o que é salvo | qual personagem é |
| `PlayerControls` | lê teclado e mouse | o que as teclas causam |
| `PlayerController` | passa as ordens do jogador para o personagem e cuida da câmera de 1ª pessoa | como se anda |
| `PlayerCharacter` | diz quem o jogador controla | |

Uma IA futura faz o papel do `PlayerController`: preenche `Direction`, `Running` e `Crouching` do `CharacterMover` e chama `Jump()`. Nada mais precisa mudar.

## 2. Arquivos

```
Assets/
  Scenes/Prototype.unity          cena do jogo
  Settings/Controls.inputactions  as teclas (duplo clique para editar)
  Scripts/
    Characters/                   Character, CharacterMover, CharacterMotion, CharacterConfig, CharacterOutfit, CharacterState, WardrobeRules
    Player/                       PlayerControls, PlayerController, PlayerCharacter, ThirdPersonView
    Map/                          MapView, MapDoor, MapInteract
    Editor/                       Inspector do Player, importação e montagem dos personagens e do mapa
    Tests/                        testes automáticos (seção 10)
  Thomas/  Kate/                  um pacote por personagem, com a mesma organização
    Thomas.asset                  nome, velocidades, alturas e câmera (CharacterConfig)
    Prefabs/, Models/, Animations/, Materials/, Textures/
    Metadata/                     roupas, conjuntos, aparência, animações e lista de arquivos (gerados)
  Map/                            o mapa, gerado de ArtSource/Map
```

**Onde fica cada dado:** velocidade, altura e câmera, no `.asset` do personagem; roupa, conjunto, cabelo, encaixe e animação, em `ArtSource/<Nome>/Metadata`, de onde saem os arquivos de `Assets/<Nome>/Metadata`.

## 3. Hierarquia na cena

```
Player    PlayerControls, PlayerController, PlayerCharacter, ThirdPersonView, MapInteract
├ Main Camera                     câmera da primeira pessoa; no Play fica dentro de quem é controlado
├ Thomas  CharacterController, Character, CharacterMover
│  └ Thomas (prefab)              Animator, CharacterOutfit, CharacterMotion
└ Kate    CharacterController, Character, CharacterMover
   └ Kate (prefab)                Animator, CharacterOutfit, CharacterMotion
```

- No Play quem se move é `Thomas` ou `Kate`; o `Player` fica parado.
- **Esconder os outros** (Inspector do `Player`): ligado, só o escolhido aparece, e trocar põe o outro no mesmo lugar. Desligado, os dois ficam na cena, cada um no seu lugar, com a sua roupa.
- O corpo fica em `bodyOffset` dentro da cápsula: `(0, -0.08, -0.18)`.
  - **-0.18 em Z:** ao correr, o corpo se inclina. Sem esse recuo a câmera entra na cabeça.
  - **-0.08 em Y:** o `CharacterController` flutua o valor do Skin Width (0,08 m). Isso encosta os pés no chão.
- O jogador olha para +Z. A esquerda do personagem é -X.

## 4. Controles

| Tecla | Ação |
|---|---|
| W A S D | andar |
| Shift esquerdo | correr |
| Ctrl esquerdo | agachar, segurando |
| Espaço | pular (0,8 m) |
| Mouse | 1ª pessoa: girar o corpo e olhar. 3ª pessoa: girar a câmera em volta dele |
| Roda do mouse | zoom na 3ª pessoa (0,7 a 5 m) |
| Botão direito | andando na 3ª pessoa: olhar em volta sem mudar de rumo |
| M | primeira / terceira pessoa |
| E | usar (portas, portões, alçapão) |

As teclas ficam em `Assets/Settings/Controls.inputactions`. O `PlayerController` trava o cursor no início; no editor, Esc solta para mexer no Inspector.

## 5. Câmera

### Primeira pessoa (`PlayerController`)
- O mouse na horizontal gira o personagem inteiro; na vertical gira só a câmera, de -85° a 85°.
- A altura e o avanço da câmera vêm do `.asset` do personagem (`standingEyes`, `crouchingEyes`, `eyesForward`).
- `hideHead` está **desligado** na cena: a câmera fica à frente do rosto. Ligado, a cabeça de quem é controlado deixa de ser desenhada, mas continua na sombra, e a do outro personagem não muda.

### Ajustes de primeira pessoa feitos pelo `ThirdPersonView`
- **Gola:** quando o corpo se inclina, o personagem recua só o necessário para o pescoço ficar `neckDistance` (0,36 m) atrás da câmera. Por isso o Z local dele varia durante o jogo e volta a -0,18 parado.

### Terceira pessoa (`ThirdPersonView`)
- No `Start`, cria uma **segunda câmera** ("Third Person Camera") copiando a primeira. Só uma fica ligada por vez. A `Main Camera` não é movida.
- **Quem controla o mouse:** enquanto a vista está aberta, o `PlayerController` para de girar (`LooksWithMouse`).
- **Parado:** a câmera gira livre em volta do personagem, e dá para ver o rosto.
- **Andando:** o corpo gira (`turnSpeed`) para onde a câmera olha.
- **Botão direito andando:** a câmera gira livre e o corpo mantém o rumo. Ao soltar, ela volta para trás dele.
- **Zoom:** de `closestDistance` a `farthestDistance`. De perto, o centro passa a ser o osso `Head`.
- **Paredes e chão:** um raio de 0,2 m encurta a distância e ignora o próprio jogador.
- **Sem espaço:** com menos de `minimumDistance` (0,8 m) livre, mostra a primeira pessoa até haver espaço.

Propriedades públicas: `IsThirdPerson`, `ViewCamera`.
**Atenção:** a `Main Camera` fica desligada na terceira pessoa. Uma mira ou interação por raio deve usar `player.playerCamera` (o Transform continua certo), não `Camera.main`.

## 6. Troca de roupas

### No Inspector
Selecione o `Player`. No componente **Player Character**:
- **Jogar com:** Thomas ou Kate.
- **Conjunto pronto:** veste um conjunto inteiro.
- **Roupas:** uma caixa por peça, por grupo. Marcar veste e tira a que estava no mesmo lugar; desmarcar tira. Zíper e capuz aparecem embaixo da peça vestida.
- Uma peça que não pode ser usada agora (cinto sem calça) é recusada, com o motivo escrito embaixo.
- Fora do Play, a mudança fica na cena (salve com Ctrl+S) e aceita Ctrl+Z. No Play também funciona, mas volta ao que era quando parar.
- Não há menu de roupas dentro do jogo. Um inventário futuro deve chamar o `CharacterOutfit` direto.

O resto desta seção descreve o Thomas. A Kate segue as mesmas regras, com as peças dela, listadas em `Assets/Kate/Metadata`.

### Princípio
Todas as roupas já estão dentro do prefab, com peso nos mesmos ossos. Vestir é **ligar a malha certa e desligar as outras**. Nada é instanciado, e toda roupa acompanha as animações.

Um item por slot: vestir tira o anterior do mesmo slot.

| Slot | Itens (id) |
|---|---|
| Underwear | Underwear_Boxers |
| UpperBody | Tshirt_Gray, LongSleeve_Dark, TankTop_White |
| Outerwear | Jacket_Olive, Jacket_Brown |
| LowerBody | Trousers_Cargo, Sweatpants_Gray, Shorts_Dark, Pajama_Trousers |
| Footwear | Boots_Leather, Sneakers_Worn, Slippers_Indoor |
| Hands | Gloves_Work |
| Headwear | Beanie_Dark |
| Waist | Belt_Leather, Waist_Pack |
| Back | Backpack_Small, Bag_Crossbody |

| Conjunto | Itens |
|---|---|
| Exploration (inicial) | cueca, camiseta, jaqueta oliva, calça cargo, cinto, botas, mochila |
| Indoor | cueca, manga longa, moletom, chinelo |
| Sleeping | cueca, regata, calça de pijama |
| Summer | cueca, camiseta, bermuda, tênis |
| Base | só a cueca |

### Regras de uma troca
- **Tudo ou nada:** a roupa final é calculada antes. Ou a troca inteira acontece, ou nada muda.
- **Dependências:** o cinto precisa de uma calça. Tirar a calça tira o cinto junto; trocar por outra calça mantém o cinto; vestir o cinto sem calça é recusado.
- **Estado por peça:** zíper e capuz são de cada peça e ficam guardados quando ela sai.
- **Aviso:** `Changed` dispara uma vez por troca, já com o resultado final.
- `Equip`, `Unequip`, `ApplyPreset`, `Wear`, `SetState`, `SetAppearance` e `Restore` devolvem `Result`: `ok`, `reason`, `added`, `removed`, `notes`.

### O que acontece a cada mudança
1. Lê os itens vestidos e junta as regras `hides` de cada um no catálogo.
2. Liga as malhas visíveis: corpo, cabeça, olhos, sobrancelhas, cabelo, barba e roupas vestidas. Uma regra com região `*` esconde a peça inteira. Exemplo: qualquer calça esconde a cueca, e qualquer camisa esconde o cinto. Eles continuam vestidos, só não são desenhados.
3. **Corta os triângulos cobertos** do corpo, das camisas e das calças, para a pele não atravessar a roupa. Cada triângulo tem um número de região no segundo UV: `região = floor(uv2.x * 16)`. O script cria uma cópia da malha sem as regiões escondidas.
4. Ajusta as blend shapes:
   - `Jacket_Open`: 0 fechada, 100 aberta. Existe na jaqueta oliva e nos dois capuzes.
   - `Hat_Compress`: achata o cabelo com gorro ou capuz levantado.
   - Mochila, bolsa e pochete: uma forma de ajuste conforme a roupa de baixo (`Hood_Up`, `Hood_Down`, `No_Jacket`, `Tank_Top`, `Bare`).
5. Dispara o evento `Changed`.

**Jaqueta oliva:** um item com 4 estados (zíper e capuz). O capuz são duas malhas, `_HoodDown` e `_HoodUp`, e só uma aparece.

**Nada disso está escrito no código por nome de peça.** O catálogo diz o que cada uma sabe fazer: `states`, `requires`, `variants`, `compressesHairWhen`, `fitShapes`, `fitSurface`. O campo `when` limita uma regra a um estado da própria peça: `zipper.open`, `hood.up` etc.

### API
```csharp
var player = FindAnyObjectByType<PlayerCharacter>();
player.Choose(1);                                      // trocar de personagem, na ordem do Inspector
var outfit = player.Current.Outfit;                    // ou o de outro: player.Characters[0].Outfit
outfit.ApplyPreset("Summer");
outfit.Equip("Jacket_Olive");
outfit.Unequip("Back");            // id do item ou nome do slot
outfit.SetState("Jacket_Olive", "zipper", "open");      // só esta peça
string hood = outfit.GetState("Jacket_Olive", "hood");  // null se ela não tem
outfit.SetAppearance("Beard", "");                      // sem barba; volta com "thomas_beard_default"
var r = outfit.Equip("Belt_Leather");
if (!r) Debug.Log(r.reason);
bool on = outfit.IsEquipped("Beanie_Dark");
string saved = outfit.SaveState().ToJson();             // roupa, cabelo, encaixes e condições
outfit.RestoreState(CharacterState.FromJson(saved));    // recusa o que é de outro personagem
outfit.Changed += AtualizarTela;
foreach (var item in outfit.Items) { /* id, displayName, slot, states, requires */ }
foreach (var slot in outfit.Slots) { /* id, displayName, na ordem do Inspector */ }
```

### Detalhes importantes
- `sourceMeshes` guarda no prefab as malhas originais. As cortadas são temporárias e não são salvas com a cena. Sem essa lista, corpo, calça e camisa ficavam sem malha ao reabrir a cena. **Não remova.**
- As malhas precisam de Read/Write ligado, porque o corte lê os triângulos.
- O script tem `[ExecuteAlways]`: a roupa também aparece no editor.
- O corpo-base é liso, estilo manequim. `keepUnderwear` (desligado) impede tirar a cueca.
- Os atalhos antigos continuam: `SetZipped`, `SetHood`, `jacketZipped`, `jacketHoodUp`, `CanZip` e `CanHood` falam da peça vestida mais externa que tem zíper ou capuz; `hair`, `beard`, `eyebrows` e `eyes` usam o nome da malha. Código novo deve usar os ids.
- Estados salvos no formato anterior são convertidos sozinhos.
- `AddMesh(renderer)` liga aos ossos do personagem uma malha vinda de outro FBX.

## 7. Personagem

- **27 malhas:** 6 da base (`Thomas_Body` 1866 triângulos, `Thomas_Head` 386, `Thomas_Eyes` 4, `Thomas_Eyebrows` 34, `Thomas_Hair` 857, `Thomas_Beard` 82) e 21 de roupa (19 itens, mais os 2 capuzes).
- **Esqueleto:** 53 ossos, rig **Generic**, até 4 ossos por vértice.
  `Root > Hips > Spine > Chest > UpperChest > Neck > Head`; `Shoulder > UpperArm > LowerArm > Hand > dedos`; `UpperLeg > LowerLeg > Foot > Toes`. Lados com `_L` e `_R`.
- **Não renomeie, mova nem troque o pai de ossos.** As animações acham cada osso pelo caminho.
- **Materiais:** URP/Lit sem brilho, um por malha. Cabelo, barba e sobrancelhas usam recorte por alfa.
- **Texturas:** pixeladas (filtro Point), sem compressão e sem mipmap.
- **Três canais de UV em todas as malhas:**
  - `uv`: textura.
  - `uv2`: X = região de roupa (`floor(x*16)`); Y = parte do corpo (`floor(y*32)`, números 0 a 23).
  - `uv3`: sem sobreposição, reservado para sangue, sujeira e ferimentos. O shader ainda não existe.
- **Encaixes para objetos:** `Attach_Hand_L/R`, `Attach_Wrist_L/R`, `Attach_Waist_L/R`, `Attach_Head`, `Attach_Chest`, `Attach_Back`. Coloque o objeto como filho, em posição e rotação zero.
- **Rosto:** pálpebras e boca têm geometria para fechar e abrir, mas nenhuma expressão foi criada.

## 8. Animações

32 clipes a 30 FPS, sem root motion: quem move o personagem é o `CharacterController`.

| Grupo | Clipes |
|---|---|
| Andar (3 m/s) | `Walk_` + Forward, ForwardLeft, ForwardRight, StrafeLeft, StrafeRight, Backward, BackwardLeft, BackwardRight |
| Correr (5,5 m/s) | `Run_` + as mesmas 8 direções |
| Agachado (1,5 m/s) | `Crouch_` + as mesmas 8 direções (para a frente chama-se `Crouch_Walk`) |
| Outros em loop | Idle, Crouch_Idle, Jump_Airborne, Fall_Loop |
| Uma vez | Crouch_Enter, Crouch_Exit, Jump_Start, Jump_Land |

**Pés sem deslizar:** cada clipe traz em `Animations.json` a velocidade real do passo (`naturalSpeed`) e a direção. O Animator toca o clipe a *velocidade do controle ÷ naturalSpeed*. Se mudar `walkSpeed`, `runSpeed` ou `crouchSpeed` no `.asset` do personagem, mude também os mesmos números em `controller.blendStates`, no `ArtSource/<Nome>/Metadata/animations.json`, e rode a exportação.

### Parâmetros do Animator

| Parâmetro | Quem envia |
|---|---|
| `Speed` (float), `IsCrouching`, `IsGrounded` (bool), `JumpTrigger` | CharacterMover |
| `MoveX`, `MoveY` (float, m/s locais) | CharacterMotion, que só lê a velocidade do CharacterController |
| `IsFalling` (bool): mais de 0,15 s sem chão e descendo | CharacterMotion |
| `IsLongFall` (bool): o mesmo, descendo a mais de 5 m/s | CharacterMotion |

### Estados (uma camada)
- **Standing** (inicial): blend tree 2D por `MoveX`/`MoveY`, com Idle no centro, 8 direções andando e 8 correndo.
- **Crouching:** blend tree 2D igual, com Crouch_Idle no centro e 8 direções.
- `Standing → Crouch_Enter → Crouching → Crouch_Exit → Standing`, por `IsCrouching`.
- `Standing → Jump_Start → Jump_Airborne → Jump_Land → Standing`, por `JumpTrigger` e `IsGrounded`.
- **Queda:** `Standing`, agachado ou aterrissando `→ Fall_Loop`, por `IsFalling`; `Jump_Airborne → Fall_Loop`, por `IsLongFall`. Termina em `Jump_Land`, ou em `Crouching` se estiver agachado. Degraus baixos não contam como queda.

## 9. De onde vem o pacote e como alterar

`Assets/<Nome>` é gerado a partir de `ArtSource/<Nome>`, neste repositório. A Unity não importa essa pasta.

1. O modelo é editado em `ArtSource/<Nome>/<Nome>.blend`; peças, conjuntos e animações são declarados em `ArtSource/<Nome>/Metadata`.
2. `bash Tools/CharacterPipeline/make_unity.sh <Nome>` exporta os FBX, compara com o `.blend` e testa em um projeto Unity separado (`ArtSource/<Nome>/.build`, fora do git).
3. Se tudo passar, o próprio script atualiza `Assets/<Nome>`. Os GUIDs são mantidos, então a cena continua ligada. Se algo falhar no meio, tudo volta ao que era.

Consequências:
- O prefab é **refeito** quando a exportação muda, por `Editor/CharacterBuilder.cs`. Se foi editado à mão, a instalação para e avisa. Mudanças permanentes vão nesse script, ou em um Prefab Variant.
- **O `.controller` pode ser editado no Unity.** A exportação completa o que falta e mantém o que é seu: estados, transições, camadas, máscaras, parâmetros, behaviours e ajustes. Eventos postos nos clipes também ficam.
- A exportação não toca em nenhum script do jogo nem no `.asset` do personagem.
- Guia para criar roupa, cabelo, animação ou expressão: `Guia.md` de cada personagem.

### Um terceiro personagem
1. Crie `ArtSource/<Nome>` com o `.blend` e `Metadata/`, no formato dos outros dois (mesmos ossos).
2. Copie um dos `Tools/CharacterPipeline/unity/*Test.cs.txt` para `<Nome>Test.cs.txt` e troque os nomes das peças citadas.
3. Rode a exportação. O menu **Nothing Outside > Montar personagens** também acha a pasta nova sozinho.
4. Em `Assets/<Nome>`, crie o arquivo de dados: **Create > Nothing Outside > Character**.
5. No Inspector do `Player`, use **Adicionar personagem**.

## 10. Testes

| Onde | Como rodar | O que confere |
|---|---|---|
| Unity | **Window > General > Test Runner**, EditMode e PlayMode | roupas, estados salvos, Animator, independência entre personagens, velocidades, pulo, agachar sob teto, troca, câmeras |
| Ferramentas | `python3 Tools/CharacterPipeline/tests.py` | regras das roupas, metadados e instalação com desfazer |
| Exportação | `make_unity.sh <Nome> so-testar` | FBX contra o `.blend` e o pacote inteiro em um projeto separado, sem mudar o jogo |

**Não testado:** executável final (build).

## 11. Limitações conhecidas

- A pochete afunda em parte ao dobrar muito o corpo.
- A 5,5 m/s de costas ou de lado os passos ficam muito rápidos, porque a corrida é igual em todas as direções.
- Ao mudar de direção, os pés deslizam um pouco durante a mistura das animações (cerca de 0,1 s). Eles também podem afundar até 13 mm no chão.
- Aterrissando de um pulo e olhando reto para baixo, pode aparecer uma ponta da gola.
- Trocar de roupa e o capuz são instantâneos, sem animação.

## 12. Regras para quem continuar

1. Código comum fica em `Assets/Scripts` e não cita personagem pelo nome; o que é de um só vai no `.asset` ou nos metadados dele.
2. Não renomear ossos, malhas, ids de itens, slots nem os números de região.
3. Em `Assets/<Nome>`, editar à mão só o Animator e o `.asset`; ver seção 9.
4. Usar só o Input System novo.
5. Novos sistemas devem usar a API do `CharacterOutfit` e os parâmetros do Animator, sem ligar malhas ou tocar clipes direto.
6. Manter o visual low-poly, com texturas pixeladas.
