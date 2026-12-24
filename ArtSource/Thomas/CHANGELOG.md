# Histórico do Thomas

## 24/12/2026: correções técnicas

Aparência, malhas, texturas, esqueleto e animações não mudaram.

### 1. Validação
- Limites em `Metadata/validation.json`, cada um com aviso, erro crítico e o motivo.
- `job_validate.py` compara **todos** os quadros de cada animação com a Action original (posição, rotação e escala de cada osso) e todas as malhas com o `.blend` (vértices, faces, UV, pesos, formas, material, textura). Antes eram 3 quadros e só a posição.
- Erro crítico para tudo com código 2. Uma checagem que não conseguiu rodar conta como erro.
- Relatório em `.build/relatorio.md`.

### 2 e 3. Roupas por dados
- `Metadata/garments.json` substitui `visibility_rules.json` e as listas que estavam em `tf_core.py`, `job_meta.py`, `job_export.py`, `tf_panel.py`, `Painel_Thomas`, `ThomasOutfit.cs`, `ThomasBuilder.cs`, `WardrobeMenu.cs` e `ThirdPersonView.cs`.
- Nenhum código cita peça por nome. Zíper, capuz, cabelo achatado e ajuste de bolsa são capacidades declaradas.
- As regras miram slots e categorias: uma calça nova já é escondida pelas botas e camisas certas.
- `Painel_Thomas`, dentro do `.blend`, agora só carrega `Scripts/tf_panel.py`. O painel ganhou o botão **Recarregar peças** e usa os mesmos nomes do jogo.

### 4. Testes
- `ThomasTest` tira do catálogo o que deve existir: malhas, materiais, texturas, clipes, formas, encaixes. Falta, sobra e repetição são erros.
- 362 combinações de roupa são resolvidas em Python e comparadas com o que a Unity mostra.
- `tests.py`: 30 testes rápidos e o teste de extensão.

### 5. Metadados
- Um arquivo de origem por assunto, em `Metadata/`, com `schemaVersion` 2 e formato em `schema.json`.
- `CharacterFoundation.json` agora vai para o jogo. Todos levam `buildId`; misturar exportações é recusado.
- Saíram do `.blend` os dados repetidos: propriedades de roupa e de animação e os 5 objetos vazios `Preset_*`.

### 6. Memória
- `pipeline.py` controla os processos: `-j`, `--sequencial`, `--pouca-memoria`, `--recursos`. Padrão de 1 processo com menos de 12 GB de RAM.
- Tempo limite, encerramento de toda a família de processos e trava contra duas execuções ao mesmo tempo.

### 7. Instalação
- `deploy.py`: pacote conferido, manifesto com SHA-256, backup, troca arquivo a arquivo, verificação e rollback.
- Arquivo gerado editado à mão é conflito, não é sobrescrito.
- A mesma origem gera os mesmos bytes, então repetir a exportação não muda nada no jogo.

### 8. Canais de animação
- `export.translation` e `export.scale` por animação, em `animations.json`. O padrão continua igual.
- A importação da Unity descarta as curvas de escala não declaradas. Eram 159 por clipe, só ruído em torno de 1: de 534 para 378 curvas.

### Formato que mudou no `ClothingCatalog.json`
- `slots` virou lista de objetos; `hides.state` virou `hides.when`; `meshVariants` virou `variants`.
- Saiu `assetPath` (apontava para um arquivo que nunca foi para o jogo) e `hoodBlendShape` (sempre vazio).
- Salvamentos (`ThomasOutfit.SaveData`) continuam valendo.

### Arquivos removidos
`visibility_rules.json` (virou `garments.json`), `tf_view.py` e `tf_check.py` (juntados em `tf_core.py`). `skeleton_lock.json` foi para `Metadata/`.

## Testado em 24/12/2026

| Teste | Resultado |
|---|---|
| Validação dos FBX (21 de malha e 32 de animação) | 0 críticos, 0 avisos |
| Pior erro nas animações | 0,03 mm e 0,003 grau |
| Regras de roupa novas contra as antigas | iguais em 39.519 combinações |
| Unity 6000.7.1f1, projeto separado | 209 verificações, 0 falhas |
| Imagens do personagem antes e depois | 6 pixels de borda diferentes em 1,9 milhão |
| Sequencial, `-j 3` e `--pouca-memoria` | arquivos idênticos byte a byte; pico de cerca de 400 MB por Blender |
| Roupa, cabelo e animação com escala temporários | funcionam sem mudar código |
| `.blend` com defeitos de propósito | recusado, código 2 |
| Falha no meio da instalação, em cada passo, e processo morto | tudo volta ao original |
| GUIDs de `Assets` | nenhum mudou |

A cena `Prototype` também foi aberta em modo Play, em uma cópia: sem scripts ausentes, menu e conjuntos corretos, rosto escondido em primeira pessoa, `PlayerController` ligado ao Animator e ao osso Head.

**Não testado:** partida com teclado e mouse depois da mudança em `WardrobeMenu` e `ThirdPersonView`, e o executável final.

## Limitações que ficam
- `buttons` só é registrado e conferido; não há ação no jogo.
- Zíper e capuz têm um estado único por personagem, não por peça. Basta enquanto só uma peça por vez tiver cada um.
- `requiresSlots` é conferido nos conjuntos, mas o jogo não impede tirar a calça com o cinto vestido, como antes.
- FBX de animação não guarda a pose de repouso. Ela é conferida nos FBX com malha; nos de animação, compara-se cada quadro.
- Curvas de escala funcionam no rig Generic. Um clipe que escala um osso pede um Animator com Write Defaults ligado, que é o padrão do projeto.
- A importação da Unity comprime as curvas (até 0,1 grau). A comparação quadro a quadro é feita no FBX, antes disso.
- Com o Animator refeito, os ids internos dele mudam. A cena usa só o GUID do arquivo, que é mantido.
- Na primeira instalação, o teste da Unity parou uma vez com `NullReferenceException` e o jogo não foi alterado; a repetição passou. O erro não voltou em mais 7 execuções (projeto novo, movido, com o jogo antigo e após o teste de extensão), então a causa não foi encontrada. O teste agora parte sempre de uma pasta `Assets` limpa e grava o rastro completo. Se acontecer, rode com `so-unity` e guarde `.build/logs/unity.log`.
