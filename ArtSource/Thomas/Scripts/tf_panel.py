# O Thomas.blend procura o painel neste arquivo. O codigo, comum a todos os personagens, fica em Tools/CharacterPipeline/panel.py.
import bpy, os
p = os.path.normpath(bpy.path.abspath('//../../Tools/CharacterPipeline/panel.py'))
exec(compile(open(p, encoding='utf-8').read(), p, 'exec'), {'__file__': p, '__name__': 'character_panel'})
