# Nothing Outside

> The world ended. Life didn't.

Um jogo 3D de sobrevivência, terror psicológico e simulação de vida, desenvolvido na Unity. Em uma propriedade isolada, dois sobreviventes tentam manter uma rotina enquanto o mundo exterior entra em colapso.

**Documento de referência:** Game Design Document (GDD), versão 1.1 — dezembro de 2026.  
**Estado do projeto:** protótipo em desenvolvimento.

Este README reúne as principais decisões do GDD e padrões técnicos para a produção. As dimensões de arquitetura, a organização das fases e as soluções de implementação indicadas como propostas poderão mudar durante os testes.

## 1. História e premissa

Uma casa. Duas pessoas. Um mundo em colapso.

O jogador vive com uma companheira em uma propriedade isolada, cercada por infectados. A sobrevivência depende de administrar recursos, manter a segurança, cuidar da rotina e lidar com acontecimentos inexplicáveis.

A casa é o centro da experiência. Ela deve parecer familiar, confortável e habitável, mas progressivamente se tornar um lugar de insegurança e tensão.

### Progressão narrativa (proposta)

- **Adaptação:** conhecer a propriedade, os recursos disponíveis e a companheira; estabelecer uma rotina.
- **Desgaste:** enfrentar escassez, conflitos, danos nas defesas, pesadelos e eventos perturbadores.
- **Ruptura:** a invasão da propriedade obriga o jogador a abandonar o refúgio.

### Encerramento (spoiler de desenvolvimento)

Os infectados invadem a propriedade. O jogador precisa reunir o que conseguir, alcançar o carro e fugir. O jogo termina com a fuga, sem exploração posterior do mundo exterior.

A possibilidade de a companheira e o cachorro acompanharem a fuga dependerá de suas condições e é uma variação narrativa proposta. As identidades dos personagens, a duração da partida, os gatilhos da invasão e os desfechos alternativos ainda estão em definição.

## 2. Pilares de design

1. **Liberdade de ação:** o jogador escolhe como ocupar seu tempo e lidar com a sobrevivência.
2. **Convivência:** a companheira deve agir de forma autônoma, com personalidade, rotina e segredos.
3. **Escassez:** recursos limitados criam decisões difíceis e consequências.
4. **Terror psicológico:** o isolamento, a incerteza e os fenômenos anormais são tão importantes quanto os infectados.
5. **Consequências emergentes:** as escolhas podem produzir histórias diferentes em cada partida.

## 3. Mecânicas e sistemas

| Sistema | Direção de desenvolvimento |
|---|---|
| Jogador | Exploração em primeira pessoa, movimentação, interação e rotinas diárias |
| Sobrevivência | Comida, água, sono, saúde, fome, sede e sanidade |
| Inventário | Coleta, armazenamento, consumo e gerenciamento de recursos |
| Agricultura | Horta, jardinagem, cultivo e produção de alimentos |
| Animais | Cachorro, galinhas e porcos; cuidados e uso de recursos |
| Segurança | Cerca, portão, inspeção, danos, reparos e invasões |
| Rádio | Captação de frequências e sinais de outros sobreviventes |
| Terror | Pesadelos, alucinações, fantasmas, criaturas e acontecimentos inexplicáveis |
| Escolhas extremas | Em escassez, decisões de sobrevivência graves, com possíveis consequências psicológicas e narrativas |

A passagem do tempo, as receitas, a economia dos recursos e as regras do inventário são propostas de implementação; seus detalhes ainda não estão fechados. O rádio, a autonomia da companheira, a escassez e a invasão são elementos centrais confirmados.

## 4. Personagens e inteligência artificial

### Jogador

A identidade e o passado ainda estão em aberto. O protótipo utiliza perspectiva em primeira pessoa, corpo visível e um controlador próprio de movimentação.

### Companheira

A segunda personagem deve existir como uma pessoa independente, e não apenas como uma fonte de diálogos:

- Rotina própria, personalidade e segredos.
- Capacidade de agir sem a presença do jogador.
- Proposta de necessidades, preferências, emoções e memória de acontecimentos.
- Variações de confiança, medo, afeto e conflitos conforme a convivência.
- Navegação e interação com o ambiente.

A arquitetura sugerida combina máquina de estados ou IA baseada em utilidade, navegação e memória estruturada. Um modelo de linguagem para diálogo é opcional, não um requisito.

### Ameaças

- Infectados circulando fora da propriedade e capazes de invadir.
- Diferentes tipos de infectados e criaturas monstruosas.
- Eventos que confundem percepção, realidade e alucinação.
- Possíveis sobreviventes externos.

A origem das criaturas, o combate e as regras detalhadas das ameaças ainda estão em aberto.

## 5. Mundo e ambientes

O cenário principal é uma propriedade cercada, organizada ao redor de uma casa com porão, térreo, segundo andar e sótão.

### Dimensões iniciais do blockout (propostas)

| Área | Dimensão |
|---|---|
| Propriedade | 36 × 42 m |
| Casa principal | 16 × 12 m |
| Térreo | 16 × 12 m |
| Segundo andar | 16 × 12 m |
| Porão, incluindo extensão dos túneis | 20 × 12 m |
| Sótão — projeção em planta | 16 × 12 m |
| Sala de estar | 9 × 8 m |
| Jantar / apoio | 9 × 4 m |
| Cozinha | 7 × 4 m |
| Quarto 01 | 7 × 8 m |
| Banheiros | 7 × 4 m cada |

As plantas são esquemáticas, não construtivas. Ajustar a circulação, as espessuras de paredes e as aberturas no blockout.

### Áreas da propriedade

- Casa principal com sala, cozinha, jantar, despensa e hall de entrada.
- Dois quartos no segundo andar, cada um com banheiro próprio.
- Porão com depósitos, utilidades, salas reservadas, corredores e túneis.
- Sótão com armazenamento, caixas e espaço reservado.
- Garagem ligada à rota de fuga, pátio e portão de veículos.
- Horta, poço, galinheiro, área para porcos e casinha do cachorro.
- Construção dedicada à comunicação por rádio.
- Cerca em todo o perímetro.

## 6. Escala e proporções 3D

**Regra obrigatória:** 1 unidade na Unity = 1 metro.

Os personagens devem medir entre **1,60 e 1,80 m**, com **1,70 m** como referência média de produção. Todos os ambientes, móveis, veículos e objetos devem ser proporcionais aos personagens.

| Asset | Dimensão de referência (proposta) |
|---|---|
| Porta | 2,10 m de altura × 0,90 m de largura |
| Pé-direito | 2,80 m |
| Espelho do degrau | 0,17 m |
| Cerca | 2,50 m de altura |
| Mesa | 0,75 m de altura |
| Cadeira | 0,45 m de altura do assento |
| Bancada | 0,90 m de altura |
| Geladeira | 1,80 m de altura |
| Cama de solteiro | 0,90 × 1,90 m |
| Carro | Aproximadamente 4,30 m de comprimento |

Antes de integrar um asset, verificar suas medidas na Unity ao lado de um personagem de referência, especialmente a passagem por portas, escadas e espaços estreitos.

## 7. Direção artística

A identidade visual é de **terror retrô PSX/PS2**, com *Stay Out of the House* como referência de atmosfera, geometria e tratamento de texturas, sem reproduzir seus personagens, mapas ou assets.

### Geometria

- Modelos low-poly e silhuetas reconhecíveis.
- Proporções humanas e arquitetônicas realistas, sem aparência cartunesca.
- Bordas angulares e poucos polígonos.
- Pequenos detalhes representados principalmente por texturas.
- Imperfeições sutis e sinais de uso.

### Texturas e materiais

- Texturas pixelizadas, em baixa resolução.
- Cores naturais, pouco saturadas.
- Madeira envelhecida, metal oxidado e tecidos antigos.
- Paredes desgastadas, manchas, sujeira e imperfeições.
- Materiais simples, sem excesso de brilho ou efeitos modernos.

| Categoria | Resolução recomendada (proposta) |
|---|---|
| Objetos pequenos | 64 × 64 ou 128 × 128 px |
| Objetos médios | 128 × 128 ou 256 × 256 px |
| Móveis | 256 × 256 px |
| Paredes e pisos | 256 × 256 ou 512 × 512 px |
| Personagens | 256 × 256 ou 512 × 512 px |
| Veículos | 512 × 512 px |

### Atmosfera

Iluminação opressiva, contraste entre áreas seguras e escuras, sons ambientais, silêncio, interferências de rádio e eventos incompreensíveis. A tensão deve alternar com momentos tranquilos da vida cotidiana.

## 8. Pipeline técnico

| Área | Tecnologia ou padrão |
|---|---|
| Engine | Unity 6 |
| Renderização | Universal Render Pipeline (URP) |
| Código | C# |
| Modelagem 3D | Blender |
| Modelos exportados | FBX |
| Texturas | PNG |
| Filtragem de texturas | Point / Nearest (proposta) |
| Controle de versão | Git e GitHub |
| Plataforma inicial | PC; celular como objetivo posterior de otimização e validação |

### Regras de criação de assets

- Aplicar transformações antes de exportar.
- Utilizar UVs para os modelos texturizados.
- Definir pivôs conforme a função das peças móveis.
- Utilizar colisões simplificadas, proporcionais à geometria.
- Separar peças interativas quando necessário: portas, gavetas, maçanetas, rodas, volante, vidros e controles.
- Validar materiais, orientação, escala, colisões e animações dentro da Unity.
- Preservar os arquivos `.meta` dos assets no Git.
- Manter os arquivos-fonte Blender fora de `Assets` quando não forem necessários à importação.

## 9. Desenvolvimento

### Protótipo atual

O desenvolvimento começou pelo controlador do personagem e sua cena de testes:

- [x] Projeto Unity com URP
- [x] Cena de testes Prototype
- [x] Movimentação e câmera em primeira pessoa
- [x] Corrida, pulo e agachamento
- [x] Character Controller e colisões básicas
- [x] Modelo humanoide low-poly e seis clipes de animação
- [x] Animator Controller com transições
- [ ] Refinamento das animações, visibilidade do corpo e movimentação
- [ ] Validação de todos os comportamentos no cenário definitivo

### Próximas fases

1. **Blockout:** terreno, casa, porão, sótão, garagem, cerca e circulação.
2. **Interações:** portas, objetos, inventário, coleta, relógio e necessidades.
3. **Autonomia e ameaças:** companheira, animais, infectados, recursos e danos nas defesas.
4. **Atmosfera e final:** rádio, pesadelos, alucinações, áudio, iluminação, eventos dinâmicos e fuga.
5. **Polimento:** assets definitivos, testes, acessibilidade e otimização.

## 10. Questões em aberto

- Identidades, história pessoal e segredos dos personagens.
- Duração do dia e da partida.
- Regras detalhadas de combate, inventário, receitas e produção.
- Gatilho da invasão final, condições de derrota e variações do desfecho.
- Origem dos fenômenos e limites entre realidade e alucinação.
- Metas de desempenho e suporte a dispositivos móveis.

---

Projeto em desenvolvimento por Joaquim Köster.
