#!/bin/bash
# Depois de salvar o .blend ou mudar Metadata/:  bash Tools/CharacterPipeline/make_unity.sh Kate      (opcoes: --help)
# Exporta, valida, testa em um projeto Unity separado e so entao atualiza Assets/<Nome>. Se algo falhar, o jogo fica como estava.
exec python3 -B "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/pipeline.py" "$@"
