# Como colocar o Thomas no Unity

Feito para Unity 6000.7 com URP. Faça uma cópia do projeto (ou um commit) antes.

O Thomas já está neste projeto, em `Assets/Thomas/Prefabs/Thomas.prefab`. Para levar a outro projeto, copie a pasta `Assets/Thomas` com os arquivos `.meta`.

## Trocar o personagem do jogador
Já feito na cena `Prototype`. Para outra cena:
1. Arraste `Thomas.prefab` para dentro do objeto que tem o `PlayerController`, com posição `0, -0.08, -0.18`, rotação `0, 0, 0` e escala `1`. O -0.18 mantém a câmera fora da cabeça ao correr; o -0.08 encosta os pés no chão (folga do CharacterController).
2. Desative (não apague) o modelo antigo.
3. No `PlayerController`, coloque o Thomas em **Animator** e o osso `Head` do Thomas em **Head Bone**. Se os dois campos estiverem vazios, o script acha sozinho, desde que o modelo antigo esteja desativado.

O `PlayerController` não precisa de nenhuma alteração.

## Atualizar depois de mudanças
Rode `Scripts/make_unity.sh` (veja o `README.md` desta pasta). Os arquivos mantêm a identidade, então as cenas continuam ligadas.
O prefab e o Animator Controller são substituídos: se quiser personalizá-los, crie um **Prefab Variant** e uma cópia do controller fora de `Assets/Thomas`.

## O que é configurado sozinho
- Texturas: filtro Point, sem compressão, sem mipmap.
- Modelos: rig Generic, escala 1, até 4 ossos por vértice, Read/Write ligado (necessário para esconder partes do corpo).
- Animações: 30 FPS, sem root motion, loop só nas cíclicas.
- Materiais: URP/Lit, sem brilho; cabelo e barba com recorte por alfa. O menu **Thomas > Montar prefab** refaz materiais, controller e prefab.

## Generic ou Humanoid?
O pacote usa **Generic**, que reproduz as animações exatamente como no Blender. Use Humanoid só se quiser aproveitar animações de outros personagens; nesse caso será preciso mapear os ossos e conferir mãos e pés de novo.

## FBX separados
Depois de exportar, `.build/FBX/` tem o personagem completo, a base, cada roupa e cada animação em separado. O jogo usa só `Thomas_Modular.fbx` e as animações.
