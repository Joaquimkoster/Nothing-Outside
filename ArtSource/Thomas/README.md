# Thomas: arquivos de origem

Aqui fica o personagem editável. A Unity não importa esta pasta; o que o jogo usa está em `Assets/Thomas`.

| Item | Conteúdo |
|---|---|
| `Thomas.blend` | Personagem, 19 roupas, 32 animações e texturas |
| `Scripts/` | Exportação, testes, regras das roupas e ferramentas para criar peças e animações |
| `Documentation/` | Guias |
| `.build/` | Exportações e projeto de teste. Temporário, fora do git; pode ser apagado |

## Depois de mudar o personagem
1. Salve o `Thomas.blend`.
2. Na raiz do projeto, rode `bash ArtSource/Thomas/Scripts/make_unity.sh`.

Ele exporta, testa em um projeto Unity separado e, se tudo passar, atualiza `Assets/Thomas`. Se algo falhar, o jogo não é alterado. Com `so-testar`, ele só testa.

A primeira vez demora mais e ocupa cerca de 1,3 GB em `.build`. Precisa do Blender 5.3 e da versão da Unity usada no projeto.

**No Blender:** o painel **Thomas** fica na barra lateral (tecla N). Se não aparecer, abra a aba Scripting, escolha o texto `Painel_Thomas` e clique em Executar.

Visão geral do jogo: `docs/Personagem_Camera_Roupas.md`.
