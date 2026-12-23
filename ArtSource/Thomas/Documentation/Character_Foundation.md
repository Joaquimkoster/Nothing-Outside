# Fundação do personagem

Como o Thomas está montado e como acrescentar coisas sem refazer nada. A versão legível por código está em `Metadata/CharacterFoundation.json`.

**Regra geral:** o que já existe não muda de nome, de UV nem de número. Coisas novas entram ao lado.

## 1. Peças

| Peça | Malha | Triângulos | Material |
|---|---|---|---|
| Corpo | `Thomas_Body` | 1866 | `M_Thomas_Body` |
| Cabeça | `Thomas_Head` | 386 | `M_Thomas_Head` |
| Olhos | `Thomas_Eyes` | 4 | `M_Thomas_Head` |
| Sobrancelhas | `Thomas_Eyebrows` | 34 | `M_Thomas_Hair` |
| Cabelo | `Thomas_Hair` | 857 | `M_Thomas_Hair` |
| Barba | `Thomas_Beard` | 82 | `M_Thomas_Hair` |

- Antes, cabelo, olhos e cabeça eram uma malha só, e barba e sobrancelhas eram pintura na pele. Agora a pele embaixo está limpa.
- A cabeça tem pálpebras, uma boca que abre (com interior escuro) e uma linha extra na testa. Fechado, o rosto é igual ao anterior.
- Cada roupa tem malha, material e textura próprios.
- Coleções no Blender: Body, Head, Eyes, Eyebrows, Hair, Beard, Clothing, Accessories, Armature, AttachmentPoints, OutfitPresets, Preview.

## 2. Esqueleto

53 ossos exportados, travados em `Scripts/skeleton_lock.json`. O validador acusa se algum mudar de nome, pai ou posição.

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
- **Pode** acrescentar ossos no fim de um ramo. Nomes reservados: `Jaw`, `Eye_L`, `Eye_R`. As animações atuais continuam valendo, porque cada curva procura o osso pelo caminho.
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

Barba, sobrancelhas e olhos usam no `uv3` o mesmo desenho da cabeça: uma única máscara de rosto serve para todos.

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
| 7 | Abdomen | 15 | Hand_L | 23 | Mouth_Inside |

As roupas usam os mesmos números: a manga esquerda também é 11 e 13. De 24 a 31 está livre.

## 4. Materiais e efeitos futuros

- Um material por malha, URP/Lit, sem brilho. Cabelo, barba e sobrancelhas usam recorte por alfa, sem transparência.

**Para acrescentar sangue, sujeira, suor, hematomas etc.:**
1. Crie um Shader Graph URP Lit que leia `_BaseMap` em UV0 e `_OverlayMask` em UV2 (o terceiro canal).
2. Sugestão de canais da máscara: R sangue, G sujeira, B molhado, A dano.
3. Para controlar por parte do corpo, use uma textura de 32 x 1 lida com `uv2.y`.
4. Troque o shader nos materiais e altere os valores em jogo pela instância do material. Não é preciso outra malha.

O shader ainda não existe; só os dados que ele vai usar.

## 5. Animação nova

1. No Blender, crie a Action com o `Thomas_Armature`, a 30 FPS e começando no quadro 1.
2. Ligue o escudo (Fake User).
3. Na Action, crie a propriedade personalizada `loop` (verdadeiro ou falso). É ela que inclui a animação na exportação. A propriedade `purpose` é opcional e guarda a descrição.
4. Salve e rode `Scripts/make_unity.sh`.
5. No Unity, ligue o clipe ao Animator Controller. O loop é configurado sozinho.

Cada animação sai em um FBX só com o esqueleto. Personagem e roupas não mudam.

**Camadas:** crie um Avatar Mask com os ossos da camada. Exemplo: atirar andando = máscara a partir de `Spine`, em uma camada sobre a de movimento.

**IK:** use o pacote Animation Rigging (não está instalado no projeto) com Two Bone IK em `UpperArm/LowerArm/Hand` e `UpperLeg/LowerLeg/Foot`.

**Humanoid:** o projeto usa Generic. O mapa de ossos para Humanoid está no JSON, em `humanoid`.

## 6. Cabelo ou barba nova

1. Modele com o nome `Thomas_Hair_<Nome>` ou `Thomas_Beard_<Nome>` (também vale para `Eyebrows` e `Eyes`).
2. Prenda ao `Thomas_Armature`, com peso no osso `Head` (e `Neck` perto da nuca).
3. Use `M_Thomas_Hair`, ou um material próprio chamado `M_Thomas_Hair_<Nome>`.
4. Para cabelo, crie a forma `Hat_Compress`, achatada para caber em gorro e capuz.
5. No Console Python: `exec(open(".../Scripts/tf_foundation.py").read())` e depois `prepare_mesh('Thomas_Hair_<Nome>')`.
6. Para ver no Blender, troque o nome em `base_parts`, nas propriedades do `Thomas_Armature`.
7. No Unity: `outfit.hair = "Thomas_Hair_<Nome>"; outfit.Refresh();`. Texto vazio tira a peça.

O couro cabeludo e o rosto por baixo já são pele limpa.

## 7. Expressões e formas do corpo

**Rosto:** crie a forma na cabeça com o nome `Face_<Nome>` e copie para o que acompanha:
```python
transfer_shape('Thomas_Head','Face_JawOpen',['Thomas_Beard'])
```
- Boca: desça a borda de baixo dos lábios, o queixo e o chão do bolso da boca.
- Piscar: leve a borda de cima da pálpebra até a de baixo e recue `Thomas_Eyes` uns 4 mm, com o mesmo nome de forma. Copie também para as sobrancelhas e ajuste ali à mão.
- Olhar: mova `Thomas_Eyes` pouco, ou use uma variante com íris separada.

**Corpo** (magro, forte, debilitado): crie `Body_<Nome>` em `Thomas_Body` e copie para as roupas:
```python
transfer_shape('Thomas_Body','Body_WeightLoss',garments())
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

1. Modele sobre o corpo com o nome `Thomas_<Item>`, preso ao `Thomas_Armature`, com um material `M_Thomas_<Item>`.
2. No objeto, crie as propriedades `slot` (um dos 9 slots) e `display` (nome em português).
3. Rode `prepare_mesh('Thomas_<Item>')`.
4. Em `Scripts/visibility_rules.json`, diga o que ela esconde do corpo e das outras roupas.
5. Para aparecer no painel do Blender, acrescente em `SLOTS`, no texto `Painel_Thomas` e em `tf_panel.py`.
6. Salve e rode `make_unity.sh`.

Sem refazer o pacote, `outfit.AddMesh(renderer)` liga ao Thomas uma malha de outro FBX que use os mesmos ossos.

## 10. Conferir

```python
exec(open(bpy.path.abspath('//Scripts/tf_foundation.py')).read())
print(validate())     # lista vazia = tudo certo
```
Confere peças, UVs, pesos, material, esqueleto, encaixes e animações. O `make_unity.sh` roda isso sozinho e para se houver problema. Se você acrescentar malhas à base, o teste do Unity precisa do novo total: procure `smr.Length` em `Scripts/unity/ThomasTest.cs.txt`.

## 11. Limitações que ficam

- **Rosto simples:** dá para piscar, abrir a boca, sorrir e mexer sobrancelhas no estilo PSX. Não há dentes, língua nem nariz modelado.
- **Textura do rosto:** cada pixel cobre cerca de 1 cm. Ferimentos finos precisam de uma máscara maior no `uv3`.
- **Olhos:** a íris é pintada na peça do olho; olhar para os lados exige uma variante.
- **Custo:** a cabeça passou de 1 para 5 malhas, ou seja, 4 draw calls a mais por passe.
- **Capuzes da jaqueta:** usam a mesma textura da jaqueta, e o `uv3` deles pode coincidir com o dela.
- **Mudanças de peso:** a cópia para as roupas é aproximada e pede conferência, principalmente em jaquetas e bolsas.
- **Defeitos anteriores que continuam:** pochete afunda ao dobrar e pés afundam até 15 mm.

## 12. Voltar atrás

Use o histórico do git: `Thomas.blend` e `Assets/Thomas` são versionados juntos.
