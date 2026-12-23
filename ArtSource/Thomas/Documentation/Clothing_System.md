# Sistema de roupas

19 itens, 9 slots, 5 conjuntos. Um item por slot: vestir um novo tira o anterior.

| Slot | Itens |
|---|---|
| Underwear | Underwear_Boxers |
| UpperBody | Tshirt_Gray, LongSleeve_Dark, TankTop_White |
| Outerwear | Jacket_Olive, Jacket_Brown |
| LowerBody | Trousers_Cargo, Sweatpants_Gray, Shorts_Dark, Pajama_Trousers |
| Footwear | Boots_Leather, Sneakers_Worn, Slippers_Indoor |
| Hands | Gloves_Work |
| Headwear | Beanie_Dark |
| Waist | Belt_Leather, Waist_Pack (pochete) |
| Back | Backpack_Small (mochila), Bag_Crossbody (bolsa transversal) |

## No código
```csharp
var roupa = thomas.GetComponent<ThomasOutfit>();
roupa.ApplyPreset("Summer");        // Exploration, Indoor, Sleeping, Summer, Base
roupa.Equip("Jacket_Olive");
roupa.Unequip("Back");              // id do item ou nome do slot
roupa.SetHood(true);
roupa.SetZipped(false);
var dados = roupa.Save();           // serializável com JsonUtility
roupa.Restore(dados);
```
O evento `Changed` avisa inventário e interface. `Items` e `Presets` listam tudo com nome em português.

## Corpo-base e roupa de baixo
O corpo é uma malha única, completa e lisa, estilo manequim. A cueca é uma peça comum: `Unequip("Underwear")` tira e `Equip("Underwear_Boxers")` põe, para banho ou troca de roupa. Para o jogador nunca ficar sem ela, ligue **Keep Underwear** no `ThomasOutfit`.

## Como funciona
- **Partes escondidas:** o corpo e algumas roupas têm regiões marcadas no segundo UV (`região = floor(u * 16)`). O script remove os triângulos cobertos, sem material nem draw call extra. As regras estão em `Metadata/ClothingCatalog.json`, no campo `hides`.
- **Bolsas:** cada uma tem formas de ajuste, e só uma fica em 100:

| Roupa de cima | Forma |
|---|---|
| Jaqueta oliva, capuz abaixado / levantado | `Hood_Down` / `Hood_Up` |
| Jaqueta marrom | nenhuma |
| Regata | `Tank_Top` |
| Camiseta ou manga longa | `No_Jacket` |
| Sem camisa | `Bare` (se não existir, `No_Jacket`) |

- **Cabelo:** `Hat_Compress`, na malha `Thomas_Hair`, = 100 com gorro ou capuz levantado.

## Item novo, em FBX separado
Exporte com o mesmo esqueleto. Em jogo, `outfit.AddMesh(renderer)` liga a malha aos ossos do Thomas. Acrescente também o item ao catálogo. Passo a passo em `Character_Foundation.md`.
