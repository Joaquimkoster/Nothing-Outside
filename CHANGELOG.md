# Mudanças

O histórico de cada modelo fica em `ArtSource/<Nome>/CHANGELOG.md`.

## 25/12/2026: organização do projeto

**Código**
- Thomas e Kate usam os mesmos scripts (`Assets/Scripts/Characters`). Saíram as cópias: `ModularOutfit`, `ThomasOutfit`, `KateModularOutfit`, `KateOutfit` → `CharacterOutfit`; `KateWardrobeRules` → `WardrobeRules`; `ThomasMoveDirection`, `KateMotion` → `CharacterMotion`; `KateState` → `CharacterState`; os `Builder`, `Import` e `AnimatorMerge` de cada um → um só.
- Cada personagem tem corpo, posição e roupa próprios na cena, e o jogador só dá ordens a ele (`CharacterMover`). Os dois podem estar na cena ao mesmo tempo.
- Velocidades, alturas e câmera saíram do código e da cena e foram para `Thomas.asset` e `Kate.asset`, com os mesmos valores.
- Teclas em `Assets/Settings/Controls.inputactions`.
- Pulo com a mesma altura em qualquer taxa de quadros. Consultas de física sem alocar memória. A cabeça escondida continua na sombra.
- Namespaces `NothingOutside.*`, assemblies separados (jogo, editor, testes) e testes automáticos.

**Ferramentas**
- `ArtSource/Kate/Scripts` e `ArtSource/Thomas/Scripts` eram duas cópias; agora é `Tools/CharacterPipeline`, com o nome do personagem no comando. Os `.blend` não mudaram: ficou um atalho para o painel.
- `Thomas_Animator.controller` → `Thomas.controller` (mesmo GUID).
- Saiu o conversor de metadados da versão 2 para a 3, já usado.

**Pacotes:** saíram `com.unity.collab-proxy` (o projeto usa Git) e `com.unity.ide.rider` (editor não instalado). Entrou `com.unity.test-framework`, que já vem com a Unity.

**Como recuperar algo que saiu:** está no commit `0c6e09a` (`git show 0c6e09a:<caminho>`).
