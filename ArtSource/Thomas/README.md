# Thomas: arquivos de origem

Aqui fica o personagem editável. A Unity não importa esta pasta; o que o jogo usa está em `Assets/Thomas`.

| Item | Conteúdo |
|---|---|
| `Thomas.blend` | Personagem, 19 roupas, 32 animações e texturas |
| `Metadata/` | O que existe e como se comporta: peças, aparência, conjuntos, animações, limites |
| `Scripts/` | Só o atalho do painel do Blender; as ferramentas, comuns a todos, estão em `Tools/CharacterPipeline` |
| `Guia.md` | Como criar roupa, cabelo, animação ou expressão |
| `CHANGELOG.md` | O que mudou, o que foi testado e o que ainda falta |
| `.build/` | Exportações e projeto de teste. Temporário, fora do git; pode ser apagado |

## Depois de mudar o personagem
1. Salve o `Thomas.blend`.
2. Na raiz do projeto, rode `bash Tools/CharacterPipeline/make_unity.sh Thomas`.

Ele confere, exporta, compara os FBX com o `.blend`, testa em um projeto Unity separado e, se tudo passar, atualiza `Assets/Thomas`. Se algo falhar, o jogo fica como estava.

| Opção | Efeito |
|---|---|
| `so-testar` | Faz tudo, menos mudar o jogo |
| `so-exportar` | Para depois de validar os FBX; não abre a Unity |
| `so-unity` | Repete o teste com a última exportação validada |
| `-j N` | Blenders ao mesmo tempo. Padrão: 1 com menos de 12 GB de RAM; até 4 nos outros |
| `--sequencial` | Um de cada vez |
| `--pouca-memoria` | Um de cada vez, animações em grupos pequenos, espera haver memória livre |
| `--recursos` | Mostra tempo e memória de cada etapa |
| `--aceitar-conflitos` | Substitui arquivos gerados que foram editados à mão |
| `--limpar` | Apaga `.build` no fim; a próxima vez demora mais |

**Códigos de saída:** 0 certo, 1 programa falhou, 2 validação crítica, 3 conflito, 4 teste da Unity, 5 instalação desfeita, 130 interrompido.

A primeira vez demora mais e ocupa cerca de 1,5 GB em `.build`. Precisa do Blender 5.3, do Python 3 e da versão da Unity usada no projeto.

**No Blender:** o painel **Thomas** fica na barra lateral (tecla N). Se não aparecer, abra a aba Scripting, escolha o texto `Painel_Thomas` e clique em Executar.

## Metadados

Cada assunto tem um só arquivo de origem. Os de `Assets/Thomas/Metadata` são gerados; não edite.

| Origem (`Metadata/`) | Assunto | Gera para o jogo |
|---|---|---|
| `garments.json` | Slots, peças, estados, dependências e capacidades | `ClothingCatalog.json` |
| `outfits.json` | Conjuntos | `OutfitPresets.json` |
| `appearance.json` | Cabelo, barba, sobrancelhas e olhos | `AppearanceCatalog.json` |
| `animations.json` | Animações, canais exportados e a parte do Animator que a exportação cuida (`controller`) | `Animations.json` |
| `character.json` | Corpo e cabeça, materiais, regiões, encaixes, mapa Humanoid | `CharacterFoundation.json` |
| `skeleton_lock.json` | Ossos travados | só a hierarquia, em `CharacterFoundation.json` |
| `validation.json` | Limites da validação e seus motivos | não vai |

| Em `Assets/Thomas/Metadata` | Quem usa |
|---|---|
| `ClothingCatalog.json`, `OutfitPresets.json`, `AppearanceCatalog.json` | O jogo rodando (`CharacterOutfit`) |
| `Animations.json`, `CharacterFoundation.json` | O editor da Unity: importação e montagem do prefab |
| `Manifest.json` | A instalação: lista, SHA-256 e GUID de cada arquivo gerado |

Todos levam `schemaVersion` (formato) e `buildId` (de qual exportação vieram). Arquivos de exportações diferentes são recusados na instalação, na montagem do prefab e no jogo.

## O que a instalação pode mudar

Só estes arquivos de `Assets/Thomas`: `Models/Thomas_Modular.fbx`, `Animations/*.fbx`, `Animations/Thomas.controller`, `Textures/*/T_Thomas_*.png`, `Materials/M_Thomas_*.mat`, `Prefabs/Thomas.prefab` e `Metadata/*.json`. Scripts, cenas e qualquer outro arquivo ficam intocados.

Se um deles foi editado à mão, a instalação para e diz qual (código 3). Mudanças permanentes no prefab vão em `CharacterBuilder.cs`, ou em um Prefab Variant fora da lista.

**O Animator é a exceção:** pode ser editado à vontade no Unity. A exportação só completa o que está em `controller`, no `animations.json`, e confere antes de instalar que nenhum estado, camada, parâmetro ou ligação sumiu. Se você o editar enquanto o teste roda, a instalação para e pede para rodar de novo. Detalhes na seção 5 do `Guia.md`.

Visão geral do jogo: `docs/Personagem_Camera_Roupas.md`.
