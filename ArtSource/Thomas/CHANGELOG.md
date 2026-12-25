# Histórico do Thomas

## 24/12/2026: escolha de personagem

- O menu de roupas (Tab) saiu. As roupas ficam no Inspector do `Player`, em `PlayerCharacter`.
- O rosto não é mais escondido em primeira pessoa.
- Sem o aviso `maxBonesPerVertex is ignored` ao importar.

## 24/12/2026: arquitetura final

Aparência, malhas, texturas, esqueleto, animações, peças e conjuntos não mudaram. Formato dos metadados: versão 3.

### 1. Animator protegido
- **Antes:** a montagem criava um Animator novo e gravava por cima do arquivo do jogo; tudo feito à mão sumia.
- **Agora:** `AnimatorMerge.cs` completa o arquivo no lugar. O que a exportação cuida está na seção `controller` de `animations.json`; o resto não é tocado. O que ela já criou fica anotado no `.meta` do Animator.
- A instalação não trata mais o Animator editado como conflito. Antes de instalar, confere que nenhum objeto, parâmetro, camada ou ligação com outro arquivo sumiu. Edição feita enquanto o teste roda para a instalação.
- Máscaras, clipes e scripts de fora da pasta usados no Animator vão junto para o projeto de teste.
- Eventos, máscara e curvas postos no Inspector de um clipe sobrevivem à reimportação.

### 2. Estado por peça
- Zíper, capuz e outros estados pertencem a cada peça, pelo id, e são declarados nos metadados. Novo: `SetState`, `GetState`, `StatesOf`, e `capabilities.states` para estados novos.
- O estado fica guardado quando a peça sai. Conjunto pronto define só o das peças dele.
- `SetZipped`, `SetHood`, `jacketZipped`, `jacketHoodUp`, `CanZip` e `CanHood` continuam.

### 3. Dependências em jogo
- **Antes:** `requiresSlots` só era conferido nos conjuntos; no jogo, o cinto ficava sem calça.
- **Agora:** `WardrobeRules.cs` decide toda troca, com as regras de `compatibility`. Alternativas, cascata, recusa, incompatibilidade por peça, slot, categoria ou camada, encaixe e visibilidade.
- Cada troca é inteira ou não acontece, e `Changed` avisa uma vez, no fim. Quem escuta pode trocar de roupa sem recursão.
- `Equip`, `Unequip`, `ApplyPreset` e `Restore` devolvem o resultado e o motivo da recusa.
- As mesmas regras valem no painel do Blender (`tf_rules.py`).

### 4. Catálogo de aparência
- `appearance.json`: cabelo, barba, sobrancelhas e olhos com id permanente. Os quatro atuais foram registrados; nada foi criado.
- Salvar guarda o id. Renomear a malha não invalida nada, com o nome antigo em `formerMeshes`.
- Achatar, esconder e aceitar gorro ou capuz vêm dos metadados. `"Hat_Compress"` saiu do código.
- Comprimento, estilo, crescimento, variações de material e efeitos só têm o lugar reservado.

### 5. Base comum
- `ModularOutfit.cs` tem todo o sistema e não cita personagem nem peça. `ThomasOutfit` é filha dela, com o mesmo arquivo e GUID.

### 6. Compatibilidade
- Salvamentos, cenas e prefabs antigos são convertidos sozinhos; metadados, com `tf_meta.py migrar`. Tabela na seção 13 do `Guia.md`.

### Mudanças que podem ser notadas
- Vestir o cinto sem calça é recusado. Um salvamento antigo com cinto sem calça volta sem o cinto, com aviso.
- No menu, uma peça que não pode ser usada agora é pulada.
- `ApplyPreset` não mexe no estado de uma jaqueta que não faz parte do conjunto. Antes, qualquer conjunto fechava o zíper global.
- Mudar `hair`, `jacketZipped` etc. por código já aplica na hora; `Refresh()` depois não faz mal.
- No Inspector, os campos de zíper, capuz e malhas da cabeça deram lugar às listas `States` e `Appearance`.

### Corrigido no caminho
- Uma troca feita por script no editor, em cena já salva, agora é gravada com a cena.
- O cache de testes copiado de outra pasta podia montar o prefab sem os scripts; agora é detectado.

### Testado

| Teste | Resultado |
|---|---|
| Validação dos FBX contra o `.blend` | 4680 checagens, 0 críticas, 0 avisos |
| Unity 6000.7.1f1, projeto separado | 263 verificações, 0 falhas |
| `tests.py` (metadados, regras, migração, instalação, rollback, processos) | 57 testes, 0 falhas |
| `tests.py animator`: estado, transição, parâmetro, camada com máscara, grupo e behaviour postos à mão; exportar e instalar de novo | os 39 objetos do Animator continuam; repetir não muda nenhum arquivo |
| `tests.py extensao`: roupa, cabelo e animação temporários | 272 verificações, 0 falhas |
| Regras antigas contra as novas, em toda combinação válida | iguais em 32.256 |
| 600 trocas seguidas, Python contra Unity | iguais |
| Painel do Blender, sem janela | 9 verificações, 0 falhas |
| Partida em uma cópia do jogo, teclado simulado: menu, dependência, zíper, capuz, câmeras, pulo | 0 falhas, Console sem erros |
| FBX, texturas e `.blend` | nenhum byte mudou |
| GUIDs | nenhum mudou; 4 arquivos novos |

**Não testado:** executável final e desempenho em computador fraco.

### Limitações
- As regras existem em Python e em C#. Quem mudar uma muda a outra; o teste acusa a diferença.
- `RegisterItem` e `RegisterAppearance` valem só para aquela cópia do personagem e não são salvos.
- Um salvamento novo lido pela versão antiga do jogo perde o estado separado por peça.
- Um item gerenciado que sai de `controller` não é apagado do Animator, só avisado.
- `Thomas.prefab` ainda é refeito; editado à mão, a instalação para e avisa.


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
- FBX de animação não guarda a pose de repouso. Ela é conferida nos FBX com malha; nos de animação, compara-se cada quadro.
- Curvas de escala funcionam no rig Generic. Um clipe que escala um osso pede um Animator com Write Defaults ligado, que é o padrão do projeto.
- A importação da Unity comprime as curvas (até 0,1 grau). A comparação quadro a quadro é feita no FBX, antes disso.
- Na primeira instalação, o teste da Unity parou uma vez com `NullReferenceException` e o jogo não foi alterado; a repetição passou. O erro não voltou em mais 7 execuções (projeto novo, movido, com o jogo antigo e após o teste de extensão), então a causa não foi encontrada. O teste agora parte sempre de uma pasta `Assets` limpa e grava o rastro completo. Se acontecer, rode com `so-unity` e guarde `.build/logs/unity.log`.
