#!/bin/bash
# Depois de salvar o Thomas.blend ou mudar Metadata/:  bash ArtSource/Thomas/Scripts/make_unity.sh      (opcoes: --help)
# Exporta, valida, testa em um projeto Unity separado e so entao atualiza Assets/Thomas. Se algo falhar, o jogo fica como estava.
exec python3 "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/pipeline.py" "$@"
