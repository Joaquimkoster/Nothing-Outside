# Kate

Personagem do Nothing Outside. É independente: arquivos, scripts, prefab, Animator e salvamento são dela. Usa os mesmos formatos e a mesma organização do Thomas, sem depender dele.

| Item | Conteúdo |
|---|---|
| `Kate.blend` | Personagem, 19 roupas, 32 animações e texturas. É o arquivo para editar |
| `Metadata/` | O que existe e como se comporta: peças, aparência, conjuntos, animações, limites |
| `Scripts/` | Só o atalho do painel do Blender; as ferramentas, comuns a todos, estão em `Tools/CharacterPipeline` |
| `CHANGELOG.md` | O que mudou |
| `.build/` | Exportações e projeto de teste. Temporário, fora do git; pode ser apagado |

A Unity não importa esta pasta. O que o jogo usa está em `Assets/Kate`, e a escolha entre ela e o Thomas fica no Inspector do `Player`.

## Depois de mudar a Kate

1. Salve o `Kate.blend`.
2. Na raiz do projeto, rode `bash Tools/CharacterPipeline/make_unity.sh Kate`.

Ele exporta, compara os FBX com o `.blend`, testa em um projeto Unity separado, junto com o Thomas, e só então atualiza `Assets/Kate`. Se algo falhar, o jogo fica como estava.

| Opção | Efeito |
|---|---|
| `so-testar` | Faz tudo, menos mudar o jogo |
| `so-exportar` | Para depois de validar os FBX; não abre a Unity |
| `so-unity` | Repete o teste com a última exportação |
| `-j N`, `--sequencial`, `--pouca-memoria` | Blenders ao mesmo tempo. Neste computador o padrão é 1 |
| `--recursos` | Mostra tempo e memória de cada etapa |
| `--aceitar-conflitos` | Substitui arquivos gerados que foram editados à mão |
| `--limpar` | Apaga `.build` no fim (cerca de 1,5 GB; a próxima vez demora mais) |

Códigos de saída: 0 certo, 1 programa falhou, 2 validação, 3 conflito, 4 teste da Unity, 5 instalação desfeita, 130 interrompido.

No Blender, o painel **Kate** fica na barra lateral (tecla N).

**Regra geral:** o que já existe não muda de nome, de UV nem de número. Coisas novas entram ao lado.

## 1. Usar na Unity

Arraste `Kate/Prefabs/Kate.prefab` para a cena. Ela não lê teclado: qualquer coisa que a mova (NavMeshAgent, script, cena) já faz as pernas andarem.

```csharp
var roupa = kate.GetComponent<CharacterOutfit>();
roupa.ApplyPreset("Summer");                          // Exploration, Indoor, Sleeping, Summer, Base
var r = roupa.Equip("Belt_Woven");                    // if (!r) r.reason diz por que foi recusado
roupa.Unequip("Jacket_Denim");
roupa.SetState("Parka_Mustard", "zipper", "open");    // cada peça tem o próprio estado
roupa.SetState("Parka_Mustard", "hood", "up");
roupa.SetAppearance("Hair", "kate_hair_default");
string texto = roupa.SaveState().ToJson();            // salvar o jogo
roupa.RestoreState(KateState.FromJson(texto));

var corpo = kate.GetComponent<KateMotion>();
corpo.Crouched = true; corpo.Airborne = true; corpo.Jump();
```

- `KateState` guarda roupas, estado de cada peça, cabelo e cor, objetos nos encaixes (`SetEquipment`) e condições (`SetCondition`, só guarda o valor).
- Salvamentos dos formatos anteriores continuam abrindo. O que não existe mais é ajustado e contado em `notes`.
- No editor, esconder a roupa na Hierarchy vale como tirar.
- Velocidades em que o pé não escorrega (m/s): andar 1,10; correr 3,00; para trás 0,80; para os lados 0,68; agachada 0,62.
- Os ids (`Parka_Mustard`, `Joggers_Plum`) vêm das cores antigas e ficam: os salvamentos usam esses nomes.

## 2. Esqueleto

53 ossos exportados, travados em `Metadata/skeleton_lock.json`. O validador acusa se algum mudar de nome, pai ou posição.

```
Root
└ Hips
  ├ Spine > Chest > UpperChest
  │   ├ Neck > Head
  │   └ Shoulder_L/R > UpperArm > LowerArm > Hand
  │        └ Thumb, Index, Middle, Ring, Little (_01, _02, _03)
  └ UpperLeg_L/R > LowerLeg > Foot > Toes
```

- Os 8 ossos `IK_*` são controles do Blender e não vão para o Unity.
- **Pode** acrescentar ossos no fim de um ramo. Nomes reservados: `Jaw`, `Eye_L`, `Eye_R`. Declare o osso novo em `extraBones`, no `character.json`. As animações atuais continuam valendo, porque cada curva procura o osso pelo caminho.
- **Não pode** renomear, mover nem trocar o pai de um osso existente.
- Pesos: no máximo 4 ossos por vértice, somando 1.

## 3. Canais de UV

Todas as malhas têm os mesmos três, nesta ordem:

| Unity | Blender | Uso |
|---|---|---|
| `uv` | `UVMap` | Textura base. Não reabrir. |
| `uv2` | `UVRegion` | X: região de roupa, `floor(x*16)`. Y: parte do corpo, `floor(y*32)`. |
| `uv3` | `UVOverlay` | Máscaras de efeito. Sem sobreposição e sem espelho. |

No `UVMap`, partes diferentes do corpo dividem os mesmos pixels. Por isso **sangue, cortes e sujeira devem usar `uv3`**; no `uv`, um corte apareceria em mais de um lugar.

Sobrancelhas e olhos usam no `uv3` o mesmo desenho da cabeça: uma única máscara de rosto serve para todos.

### Partes do corpo (números permanentes)

| Nº | Parte | Nº | Parte | Nº | Parte |
|---|---|---|---|---|---|
| 0 | None | 8 | Back_Upper | 16 | Hand_R |
| 1 | Face | 9 | Back_Lower | 17 | UpperLeg_L |
| 2 | Scalp | 10 | Pelvis | 18 | UpperLeg_R |
| 3 | Ear_L | 11 | UpperArm_L | 19 | LowerLeg_L |
| 4 | Ear_R | 12 | UpperArm_R | 20 | LowerLeg_R |
| 5 | Neck | 13 | LowerArm_L | 21 | Foot_L |
| 6 | Chest | 14 | LowerArm_R | 22 | Foot_R |
| 7 | Abdomen | 15 | Hand_L | 23 | Mouth_Inside (sem uso na Kate) |

As roupas usam os mesmos números: a manga esquerda também é 11 e 13. De 24 a 31 está livre.

## 4. Materiais e efeitos futuros

- Um material por malha, URP/Lit, sem brilho. Cabelo e sobrancelhas usam recorte por alfa, sem transparência.

**Para acrescentar sangue, sujeira, suor, hematomas etc.:**
1. Crie um Shader Graph URP Lit que leia `_BaseMap` em UV0 e `_OverlayMask` em UV2 (o terceiro canal).
2. Sugestão de canais da máscara: R sangue, G sujeira, B molhado, A dano.
3. Para controlar por parte do corpo, use uma textura de 32 x 1 lida com `uv2.y`.
4. Troque o shader nos materiais e altere os valores em jogo pela instância do material. Não é preciso outra malha.

O shader ainda não existe; só os dados que ele vai usar.

## 5. Animação nova

1. No Blender, crie a Action com o `Kate_Armature`, a 30 FPS e começando no quadro 1.
2. Ligue o escudo (Fake User).
3. Acrescente uma linha em `Metadata/animations.json`:
```json
{"id": "Wave", "displayName": "Acenar", "loop": false}
```
4. Salve e rode `bash Tools/CharacterPipeline/make_unity.sh Kate`.
5. No Unity, ligue o clipe ao `Kate.controller` à mão, se quiser: **a exportação completa esse arquivo, nunca o refaz**, e o que você criou ali fica. O loop é configurado sozinho.

Para a exportação cuidar também do estado, declare-o em `controller`, no mesmo arquivo:
```json
{"name": "Wave", "clip": "Wave", "speed": 1, "position": [700, 400]}
```
A transição entra em `controller.transitions`: `{"from": "Standing", "to": "Wave", "duration": 0.1, "when": ["WaveTrigger"]}`. Condições: `"Param"`, `"!Param"` ou `"Param>0.5"`; sem `when`, use `exitTime` (0 a 1). O parâmetro entra em `controller.parameters`.

**Quem manda em quê no Animator**

| Situação | O que a exportação faz |
|---|---|
| Parâmetro, estado, transição, camada, máscara, blend tree ou behaviour criado à mão | Não toca |
| Item declarado em `controller` que ainda não existe | Cria |
| Valor declarado que ninguém ajustou | Acompanha os metadados |
| Valor declarado que você ajustou no Unity | Mantém o seu e avisa no log |
| Item declarado que você apagou no Unity | Não recria, exceto os parâmetros que o jogo escreve |
| Item que saiu de `controller` | Fica no Animator, com aviso; apague à mão se não quiser |

A lista do que a exportação já criou fica no `.meta` do Animator (`userData`). Leve o `.meta` junto ao copiar o arquivo.

**Eventos de animação** postos no Inspector do FBX, assim como máscara e curvas, também ficam. Nome, quadros e loop vêm da exportação.

Opcionais: `purpose`, `transitionDuration`, `naturalSpeed` (m/s) e `direction` (graus). Clipes `Walk_`, `Run_` e `Crouch_` com `naturalSpeed` entram sozinhos na mistura de direções.

Cada animação sai em um FBX só com o esqueleto. Personagem e roupas não mudam.

**Canais exportados.** A rotação sai em todos os ossos. Posição sai só em `Root` e `Hips`, e escala em nenhum. Se a animação precisar de mais (rosto, mola, interação), diga em quais ossos:
```json
{"id": "Talk", "displayName": "Falar", "loop": true, "export": {"translation": ["Jaw"], "scale": ["Eye_L", "Eye_R"]}}
```
- `["*"]` vale para todos os ossos. Os ossos do padrão continuam incluídos.
- Se a Action mover ou escalar um osso que não está na lista, a validação para e mostra o osso e o quadro.
- `"rootMotion": true` mantém o deslocamento do `Root`. Sem isso, ele fica parado na origem.

**Camadas:** crie um Avatar Mask com os ossos da camada. Exemplo: atirar andando = máscara a partir de `Spine`, em uma camada sobre a de movimento.

**IK:** use o pacote Animation Rigging (não está instalado no projeto) com Two Bone IK em `UpperArm/LowerArm/Hand` e `UpperLeg/LowerLeg/Foot`.

**Humanoid:** o projeto usa Generic. O mapa de ossos para Humanoid está em `humanoid`, no `Metadata/character.json`.

## 6. Cabelo novo

1. Modele com o nome `Kate_Hair_<Nome>` (também vale para `Eyebrows` e `Eyes`).
2. Prenda ao `Kate_Armature`, com peso no osso `Head` (e `Neck` perto da nuca).
3. Use `M_Kate_Hair`, ou um material próprio chamado `M_Kate_Hair_<Nome>`.
4. Para cabelo, crie a forma `Hat_Compress`, para caber em gorro e capuz. Só aproxime o cabelo da cabeça; se a franja subir, a testa aparece.
5. Registre em `items`, no `Metadata/appearance.json`:
```json
{"id": "kate_hair_short", "displayName": "Cabelo curto", "part": "Hair", "mesh": "Kate_Hair_Short", "material": "M_Kate_Hair",
 "style": "loose", "length": "short", "lengthCm": 8, "growthStage": 1, "shapeKeys": ["Hat_Compress"], "compressionShapes": ["Hat_Compress"]}
```
   Um material próprio também entra em `materials`, no `character.json`.
6. No Console Python, rode as duas linhas da seção 10 e depois `prepare_mesh('Kate_Hair_<Nome>')`.
7. No painel **Kate** do Blender, clique em **Recarregar peças** e escolha em **Aparência**.
8. No Unity: `outfit.SetAppearance("Hair", "kate_hair_short")`. Texto vazio tira a parte, se ela for opcional.

| Campo | Para quê |
|---|---|
| `id` | Permanente, em minúsculas. É o que fica salvo. |
| `mesh`, `formerMeshes` | Malha atual e nomes que ela já teve. Ao renomear uma malha, ponha o nome antigo em `formerMeshes`: o id não muda e os salvamentos antigos continuam valendo. |
| `compressionShapes` | Formas ligadas quando um gorro ou capuz achata o cabelo. |
| `hiddenBy` | Some com uma peça: `[{"target": "category:hat"}, {"target": "category:jacket", "when": "hood.up"}]`. |
| `compatibleAccessories` | Se existir, só estas peças da cabeça podem ser usadas junto. As outras são recusadas. |
| `adaptiveFit` | `{"shapes": ["Over_Jacket"]}`: forma que assenta as mechas por cima de gola e suéter. |
| `materialVariants` | Cores: `[{"id": "brown", "displayName": "Castanho", "material": "M_Kate_Hair"}]`. No Unity: `outfit.SetMaterial("Hair", "brown")`. |
| `style`, `length`, `lengthCm`, `growthStage`, `effects` | Só descrevem. O cabelo não cresce no jogo. |

Em `parts`, `default` é também o que entra quando um id salvo não existe mais, e `optional` diz se a parte pode ficar vazia.

O couro cabeludo e o rosto por baixo já são pele limpa.

## 7. Expressões e formas do corpo

Toda forma nova precisa entrar em `shapeKeys` da malha, no `character.json`, `appearance.json` ou `garments.json`, na mesma ordem do Blender. A validação para se faltar.

**Rosto:** crie a forma na cabeça com o nome `Face_<Nome>` e copie para o que acompanha:
```python
transfer_shape('Kate_Head','Face_Blink',['Kate_Eyebrows'])
```
- Piscar: leve a borda de cima da pálpebra até a de baixo e recue `Kate_Eyes` uns 4 mm, com o mesmo nome de forma. Copie também para as sobrancelhas e ajuste ali à mão.
- Olhar: mova `Kate_Eyes` pouco, ou use uma variante com íris separada.

**Corpo** (magro, forte, debilitado): crie `Body_<Nome>` em `Kate_Body` e copie para as roupas:
```python
transfer_shape('Kate_Body','Body_WeightLoss',garments())
```
Depois confira cada roupa. No Unity, use o mesmo valor em todas as malhas com essa forma.

Depois de criar formas, não acrescente nem apague vértices dessas malhas.

## 8. Encaixes para objetos

São objetos vazios presos aos ossos. Entram no FBX do personagem, mas não nas animações.

| Encaixe | Osso | Eixo Z (frente) | Eixo Y (cima) |
|---|---|---|---|
| `Attach_Hand_L/R` | Hand | ao longo dos dedos | lado do polegar |
| `Attach_Wrist_L/R` | LowerArm | para fora do pulso | para a mão |
| `Attach_Head` | Head | para onde o rosto aponta | cima |
| `Attach_Chest` | UpperChest | para fora do peito | cima |
| `Attach_Back` | UpperChest | para fora das costas | cima |
| `Attach_Waist_L/R` | Hips | para fora do quadril | cima |

- Coloque o objeto como filho do encaixe, em posição e rotação zero, e ajuste o ponto de pega no próprio objeto.
- Duas mãos: prenda a arma na mão direita, crie nela um ponto para a esquerda e use esse ponto como alvo do IK.
- No Blender, a coleção `AttachmentPoints` começa escondida.

## 9. Roupa nova

Não é preciso mexer em Python nem em C#. `python3 Tools/CharacterPipeline/tests.py extensao` testa exatamente isto.

1. Modele sobre o corpo com o nome `Kate_<Item>`, preso ao `Kate_Armature`, com um material `M_Kate_<Item>` e a textura nele.
2. No Console Python, rode as duas linhas da seção 10 e depois `prepare_mesh('Kate_<Item>')`.
3. Acrescente a peça **no fim** de `garments`, em `Metadata/garments.json`:
```json
{
  "id": "Skirt_Wool", "displayName": "Saia de lã", "mesh": "Kate_Skirt_Wool", "material": "M_Kate_Skirt_Wool",
  "category": "bottom", "slot": "LowerBody", "regions": ["Leg", "Waist", "Cuff"],
  "hides": [
    {"target": "body", "regions": ["Pelvis", "Thigh", "Knee"]},
    {"target": "slot:Underwear", "regions": ["Briefs"]}
  ]
}
```
4. No painel **Kate** do Blender, clique em **Recarregar peças** e experimente.
5. Salve e rode `bash Tools/CharacterPipeline/make_unity.sh Kate`. A peça entra sozinha no catálogo.

### Campos

| Campo | Para quê |
|---|---|
| `id` | Identificador permanente. Nunca mude: os salvamentos usam. |
| `slot`, `layer` | Onde veste. Só uma peça por slot. `layer` é opcional; o padrão é o do slot. |
| `category` | Grupo livre (`jacket`, `top`, `bag`, `belt`...), usado pelas regras `hides`. |
| `regions` | Partes que outras peças podem esconder, na ordem do número gravado no `UVRegion`. |
| `hides` | O que ela esconde. `target`: `body`, `slot:`, `category:`, `garment:` ou `part:` (cabelo, por exemplo `part:Hair`). `["*"]` esconde a malha toda. `when` limita a um estado. |
| `compatibility` | Do que ela precisa e com o que não combina. Veja abaixo. |
| `bulkiness` | Volume, de 0 a 3. `outfit.Bulkiness` soma o que está vestido. |
| `shapeKeys` | Formas da malha, na ordem do Blender. |
| `variants` | Outras malhas da mesma peça e quando aparecem (`hood.up`, `zipper.open` ou qualquer `estado.valor` dela). |
| `capabilities` | O que ela sabe fazer. O que não estiver aqui não existe na peça. |

### Capacidades

| Capacidade | Exemplo | Efeito |
|---|---|---|
| `zipper` | `{"shapeKey": "Jacket_Open", "default": "closed"}` | Abre e fecha por uma forma, na peça e nas variantes. |
| `hood` | `{"default": "down"}` | Capuz. Precisa de uma variante `hood.up` e outra `hood.down`. |
| `hairCompression` | `["always"]` ou `["hood.up"]` | Achata o cabelo. |
| `adaptiveFit` | `{"shapes": [...], "fallback": {"Bare": "No_Jacket"}}` | Bolsa que muda de forma conforme a roupa de baixo. |
| `fitSurface` | `{"default": "Hood_Down", "states": {"hood.up": "Hood_Up"}}` | Diz às bolsas qual forma usar sobre esta peça. |
| `buttons` | `{"shapeKey": "...", "default": "closed"}` | Botões, por uma forma. Nenhuma peça atual usa. |
| `states` | veja abaixo | Qualquer outro estado. |

### Estado de cada peça

Cada peça guarda o próprio estado, pelo id. Duas jaquetas nunca dividem o zíper. Estado novo, sem código:
```json
"states": [{"id": "sleeve", "displayName": "Manga", "default": "down", "values": [
  {"id": "down", "displayName": "Abaixada"}, {"id": "rolled", "displayName": "Dobrada", "shapes": {"Sleeve_Rolled": 1}}]}]
```
`shapes` vai de 0 a 1. Para trocar de malha, use uma `variants` com `"when": "sleeve.rolled"`.

- **Tirar e vestir de novo:** a peça volta no estado em que estava.
- **Conjunto pronto:** põe as peças dele no estado pedido em `states`, no `outfits.json`, ou no padrão. As outras peças não mudam.
- **Salvar:** o estado de todas é salvo, vestidas ou não.

### Dependências

```json
"compatibility": {
  "requires": [{"anyOf": ["slot:LowerBody", "garment:Belt_Woven"], "onLoss": "unequip"}],
  "incompatibleWith": ["category:jacket"], "onConflict": "replace", "visibleWith": ["slot:Back"]
}
```

| Campo | Efeito |
|---|---|
| `requires` | Cada linha precisa de **uma** das opções vestida. Várias linhas: todas. Sem isso, a peça é recusada. |
| `onLoss` | O que fazer se o apoio sair: `unequip` (padrão) tira esta junto; `reject` impede a troca. Se outra opção de `anyOf` estiver vestida, nada acontece. |
| `incompatibleWith` | Vestir uma tira a outra. |
| `onConflict` | `replace` (padrão) ou `reject`, para recusar em vez de tirar. |
| `visibleWith` | Continua vestida, mas só aparece junto de uma destas. |

Alvos: `garment:`, `slot:`, `category:`, `layer:` e, só em `requires`, `attachment:` (o personagem ter o encaixe). O jogo nunca veste nada por conta própria.

A conferência recusa alvo que não existe, dependência circular e conjunto inválido.

Uma peça com zíper e capuz tem como modelo a `Parka_Mustard`. Conjuntos prontos ficam em `Metadata/outfits.json`.

Sem refazer o pacote, `outfit.AddMesh(renderer)` liga à Kate uma malha de outro FBX que use os mesmos ossos. Depois, `RegisterItem` ou `RegisterAppearance` a põe no catálogo daquela cópia do personagem.

## 10. Conferir

No Console Python do Blender, com o `Kate.blend` aberto:
```python
import sys; sys.path.insert(0, bpy.path.abspath('//../../Tools/CharacterPipeline'))
from foundation import *
validate()
```
No terminal:

| Comando | O que faz |
|---|---|
| `python3 Tools/CharacterPipeline/meta.py ArtSource/Kate/Metadata` | Confere só os arquivos de `Metadata/` |
| `python3 Tools/CharacterPipeline/tests.py` | Testes rápidos das regras, dos processos e da instalação |
| `python3 Tools/CharacterPipeline/tests.py extensao` | Cria roupa, cabelo e animação temporários em uma cópia e testa tudo |
| `python3 Tools/CharacterPipeline/tests.py animator` | Em uma cópia: edita o Animator à mão, exporta de novo e confere que nada se perdeu |

Os limites da validação e o motivo de cada um estão em `Metadata/validation.json`. O resultado sai em `.build/relatorio.md`.

## 11. Limitações que ficam

- **Rosto simples:** há pálpebras para piscar. A boca é fechada e não abre. Não há formas de expressão prontas.
- **Olhos:** a íris é pintada na peça do olho; olhar para os lados exige uma variante.
- **Tênis:** andando agachada, a pele do tornozelo passa cerca de 1 mm da borda do cano em alguns quadros.
- **Sangue, sujeira e dano:** os dados existem (`uv3`), o shader não.
