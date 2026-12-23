#!/bin/bash
# Depois de salvar uma mudanca no Thomas.blend:  bash ArtSource/Thomas/Scripts/make_unity.sh
# Exporta FBX, texturas e dados, testa em um projeto Unity separado (.build, fora do git) e so entao atualiza Assets/Thomas.
#   so-testar : faz tudo menos atualizar o jogo          so-unity : repete o teste com os FBX ja exportados
set -e; export THOMAS_SCRIPTS="$(cd "$(dirname "$0")" && pwd)/"; R="$(dirname "$THOMAS_SCRIPTS")"; P="$(cd "$R/../.." && pwd)"; W="$R/.build"; U="$W/UnityTest"
VER=$(sed -n 's/^m_EditorVersion: //p' "$P/ProjectSettings/ProjectVersion.txt"); ED="${UNITY:-$HOME/Unity/Hub/Editor/$VER/Editor/Unity}"
[ -x "$ED" ] || { echo "Unity $VER nao encontrado. Use: UNITY=/caminho/Unity bash make_unity.sh"; exit 1; }
cd "$THOMAS_SCRIPTS"; mkdir -p "$W"; has() { [[ " $ARGS " == *" $1 "* ]]; }; ARGS="$*"
if ! has so-unity; then
rm -rf "$W/FBX" "$W/Textures" "$W/Metadata"; mkdir -p "$W"/FBX/Animations "$W"/Textures/{Body,Head,Clothing,Accessories} "$W/Metadata"; rm -f "$W"/*.log
F="$W/export_src.blend"; cp ../Thomas.blend "$F"
blender -b "$F" -P job_export.py -- meshes > "$W/e0.log" 2>&1 & for i in 0 1 2; do blender -b "$F" -P job_export.py -- anims:$i/3 > "$W/e$((i+1)).log" 2>&1 & done; blender -b "$F" -P job_meta.py > "$W/meta.log" 2>&1 & wait
[ $(cat "$W"/e?.log | grep -c "EXPORT OK") = 4 ] && grep -q "META OK" "$W/meta.log" || { grep -h "AssertionError" "$W"/*.log; echo "exportacao falhou (veja .build/*.log)"; exit 1; }
for m in meshes anims; do blender -b --factory-startup -P job_validate.py -- $m > "$W/val_$m.log" 2>&1 & done; wait
grep -q "VALID DONE" "$W/val_meshes.log" && grep -q "VALID DONE" "$W/val_anims.log" || { echo "validacao falhou (veja .build/val_*.log)"; exit 1; }
! grep "meshes [0-9]* bad" "$W/val_meshes.log" | grep -v "bad \[\]" || { echo "FBX com problema"; exit 1; }
fi
# projeto de teste: configuracoes e pacote do jogo + o que acabou de ser exportado
mkdir -p "$U"/Assets/{Editor,TestOnly,Settings} "$U/Packages" "$U/ProjectSettings"
cp "$P/Packages/"*.json "$U/Packages/"; cp "$P"/ProjectSettings/* "$U/ProjectSettings/"; cp -r "$P/Assets/Settings/." "$U/Assets/Settings/"; cp "$P/Assets/Scripts/Player/PlayerController.cs" "$U/Assets/TestOnly/"
[ -d "$U/Library" ] || { mkdir -p "$U/Library"; cp -r "$P/Library/PackageCache" "$U/Library/"; }
N="$U/Assets/Thomas"; rm -rf "$N"; cp -r "$P/Assets/Thomas" "$P/Assets/Thomas.meta" "$U/Assets/"
cp "$W/FBX/Thomas_Modular.fbx" "$N/Models/"; cp "$W"/FBX/Animations/*.fbx "$N/Animations/"; cp -r "$W/Textures/." "$N/Textures/"; cp "$W"/Metadata/{Animations,ClothingCatalog,OutfitPresets}.json "$N/Metadata/"
for f in "$N"/Animations/*.fbx; do [ -e "$W/FBX/Animations/$(basename "$f")" ] || rm "$f" "$f.meta"; done      # animacao que saiu do Thomas.blend
cp unity/ThomasTest.cs.txt "$U/Assets/Editor/ThomasTest.cs"; cp "$W/FBX/Clothing/UpperBody/Thomas_Tshirt_Gray.fbx" "$W/Metadata/CharacterFoundation.json" "$U/Assets/TestOnly/"
timeout 900 "$ED" -batchmode -projectPath "$U" -executeMethod ThomasTest.Run -logFile "$U/unity.log" || { grep -E "THOMASTEST FALHA|error CS" "$U/unity.log"; echo "teste no Unity falhou; o jogo nao foi alterado"; exit 1; }
grep "THOMASTEST FIM" "$U/unity.log"; cp "$U/unity_sheet.png" "$W/"
has so-testar && { echo "TESTADO (jogo nao alterado)"; exit 0; }
# o jogo recebe exatamente o que foi testado; a versao anterior fica no git
for f in "$P"/Assets/Thomas/Animations/*.fbx; do [ -e "$N/Animations/$(basename "$f")" ] || rm "$f" "$f.meta"; done
cp -r "$N/." "$P/Assets/Thomas/"; echo "PRONTO: Assets/Thomas atualizado"
