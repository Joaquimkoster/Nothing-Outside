# Histórico da Kate

## 25/12/2026: novo nome

- Ela agora se chama **Kate Victoria Crawford**. Pastas, arquivos, modelos, materiais, scripts e ids passaram a usar `Kate`. Os GUIDs da Unity são os mesmos.
- **Corrigido:** o teste da exportação copiava as animações que já estavam no jogo por cima das novas, então uma animação alterada não chegava ao pacote.
- **No projeto:** os arquivos de edição ficam em `ArtSource/Kate`, como os do Thomas, e o `make_unity.sh` atualiza `Assets/Kate` direto. A pasta `Assets_Unity`, que era uma repetição, saiu.

## 24/12/2026: acertos depois de ver no jogo

- **Andar:** o Animator tocava a corrida, porque o jogo anda a 3 m/s e a caminhada dela era para 1,1. Agora ela tem velocidades próprias (1,8 / 4 / 1) e os clipes acompanham.
- **Bota:** com a perna de fora havia um vão de 1,5 cm. A perna agora entra 3 cm no cano.
- **Casaco aberto:** ganhou as faces internas que faltavam, com a cor do forro.
- **Cabelo:** desenhado dos dois lados.
- **Capuz abaixado:** a aba afundava no ombro do casaco e parecia rasgada, pior correndo. Agora fica por cima do tecido e acompanha o ombro.
- **Bolsas:** a de couro acompanha a curva do quadril, com a alça presa nas duas pontas e por fora da roupa; mochila e pochete ficaram mais perto do corpo.

## 24/12/2026: no jogo

- Está em `Assets/Kate` e na cena `Prototype`. A escolha entre ela e o Thomas, e as roupas, ficam no Inspector do `Player`.
- Sem o aviso `maxBonesPerVertex is ignored` ao importar.

## 24/12/2026: arquitetura final

Corpo, rosto, roupas, cores, texturas e animações não mudaram: o `.blend` tem o mesmo conteúdo, fora o texto que abre o painel.

- **Independente:** `Character_Core` deixou de existir. Os scripts são só dela (`KateOutfit`, `KateMotion`, `KateState`...) e podem ficar no mesmo projeto que os do Thomas.
- **Estado por peça:** zíper e capuz são de cada roupa, pelo id. Salvamentos antigos são convertidos.
- **Dependências:** o cinto precisa de algo nas pernas; sem isso é recusado, e sai junto com a calça.
- **Aparência:** cabelo, sobrancelhas e olhos têm id permanente em `appearance.json`. Trocar o nome da malha não invalida o salvamento.
- **Animator:** o que for feito à mão continua depois de exportar, com a mesma lógica do Thomas.
- **Dados:** formato 3. As regras novas dão a mesma roupa das antigas nas 32.256 combinações válidas.
- **Pasta:** saíram backups, prévias, relatórios soltos e o `.unitypackage`, que repetia `Assets_Unity`.
- **Nomes que mudaram:** `CharacterOutfit` → `KateOutfit`, `CharacterMotion` → `KateMotion`, `CharacterState` → `KateState` (mesmos GUIDs). `Save/Restore` completos → `SaveState/RestoreState`; `SetHair` → `SetAppearance("Hair", ...)`.

## 24/12/2026: mesma base técnica do Thomas

Corpo, rosto em repouso, roupas, cores e texturas são os que já estavam no Blender.

- **Cabelo com capuz e gorro:** a forma `Hat_Compress` ainda guardava a franja antiga, até 22 mm mais alta. Foi refeita: a franja fica na altura certa e sem falha.
- **Animações:** de 13 para 32, com os mesmos nomes do Thomas. As 19 novas são direções de andar, correr e agachar. `Walk_Left` e `Walk_Right` viraram `Walk_StrafeLeft` e `Walk_StrafeRight`.
- **Roupas:** 19. A calça jeans saiu.
- **Rosto:** ganhou pálpebras, escondidas atrás dos olhos (436 triângulos na cabeça). A boca continua fechada, com a malha original.
- **Parka aberta:** a frente fica junto da manga na cava, sem fresta no ombro; o capuz levantado acompanha a abertura; a ponta do capuz abaixado passa por baixo da alça da mochila.
- **Tênis:** a borda do cano dobra junto com o tornozelo.
- **Bermuda:** 24 faces do alto da coxa estavam com um número no Blender e outro na UV; agora coincidem.
- **Animator:** exportar de novo não apaga parâmetros, camadas, estados nem transições feitos à mão.
