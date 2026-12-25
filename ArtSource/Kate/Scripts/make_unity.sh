#!/bin/bash
# Depois de salvar o Kate.blend ou mudar Metadata/:  bash ArtSource/Kate/Scripts/make_unity.sh      (opcoes: --help)
# Exporta, valida, testa em um projeto Unity separado e so entao atualiza Assets/Kate. Se algo falhar, o jogo fica como estava.
exec python3 -B "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/pipeline.py" "$@"
