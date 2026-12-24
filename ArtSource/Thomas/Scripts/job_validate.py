"""blender -b --factory-startup export_src.blend -P job_validate.py -- meshes | anims:<i>/<n>
imports every exported FBX and compares it with the .blend it came from. Limits: Metadata/validation.json. Exit code 2 = critical failure"""
import os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tf_core import *
from collections import Counter
mode = sys.argv[sys.argv.index('--') + 1]; rep = tf_meta.Report('fbx ' + mode, LIMITS); BONES = list(LOCK) + CHAR.get('extraBones', []); FPS = SRC['animations']['fps']
MAT = lambda m: np.array(m, dtype=float)


def load_fbx(path):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=path); arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    if not rep.ok(len(arms) == 1, f'{os.path.basename(path)}: {len(arms)} esqueletos'): return None
    return arms[0]


def check_skeleton(a, where, rest=True):
    now = {b.name: b for b in a.data.bones}; rep.ok(set(now) == set(BONES), f'{where}: ossos a mais ou a menos {sorted(set(now) ^ set(BONES))}'); worst = (0, '')
    rep.limit('objectScale', max(abs(x - 1) for x in a.matrix_world.to_scale()), where + ' esqueleto')
    for b, v in LOCK.items():
        if b not in now: continue
        q = now[b].parent.name if now[b].parent else None; rep.ok(q == v['parent'], f'{where}: pai de {b} e {q}, travado em {v["parent"]}')
        worst = max(worst, (float(np.abs(MAT(a.matrix_world @ now[b].matrix_local).ravel() - v['matrix']).max()), b))
    if rest: rep.limit('restMatrix', worst[0], f'{where} {worst[1]}')


def mesh_data(o):
    """geometry in world space, UVs, weights and shape offsets, in the order the exporter keeps"""
    me = o.data; kb = me.shape_keys.key_blocks if me.shape_keys else []; W = MAT(o.matrix_world); names = {g.index: g.name for g in o.vertex_groups}
    def co(data): a = np.empty(len(data) * 3, dtype=np.float32); data.foreach_get('co', a); return a.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
    def uv(l): a = np.empty(len(me.loops) * 2, dtype=np.float32); l.data.foreach_get('uv', a); return a
    base = co(kb[0].data if kb else me.vertices)
    return dict(co=base, faces=[tuple(p.vertices) for p in me.polygons], uv={l.name: uv(l) for l in me.uv_layers}, order=[l.name for l in me.uv_layers],
                weights=[{names[g.group]: g.weight for g in v.groups if g.weight > 0} for v in me.vertices], shapes={k.name: co(k.data) - base for k in list(kb)[1:]})


def image_pixels(im): a = np.empty(len(im.pixels), dtype=np.float32); im.pixels.foreach_get(a); return a


def meshes():
    want = {n: mesh_data(O(n)) for n in BASE + CLOTHES}; color = {}
    for g in [dict(material=m['name'], texture=m['texture'], alpha=m['alphaClip']) for m in CHAR['materials']] + [dict(material=g['material'], texture=tf_meta.texture_of(SRC, g), alpha=False) for g in GARMENTS]:
        im = next(x for x in bpy.data.materials[g['material']].node_tree.nodes if x.type == 'TEX_IMAGE').image; color[g['material']] = (g['texture'], im.size[:], image_pixels(im).reshape(-1, 4), g['alpha'])
    files = {'Thomas_Modular.fbx': BASE + CLOTHES, 'Thomas_Base.fbx': BASE, **{f'Clothing/{g["slot"]}/{g["mesh"]}.fbx': tf_meta.garment_meshes(g) for g in GARMENTS}}; root = BUILD + '/FBX/'
    found = {os.path.relpath(p, root) for p in glob.glob(root + '*.fbx') + glob.glob(root + 'Clothing/*/*.fbx')}; rep.ok(found == set(files), f'arquivos FBX a mais ou a menos: {sorted(found ^ set(files))}')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for mat, (rel, size, px, alpha) in color.items():
        p = f'{BUILD}/{rel}'
        if not rep.ok(os.path.exists(p), f'textura ausente {rel}'): continue
        im = bpy.data.images.load(p); got = image_pixels(im).reshape(-1, 4) if tuple(im.size) == tuple(size) else None; c = 4 if alpha else 3
        rep.ok(got is not None and np.abs(got[:, :c] - px[:, :c]).max() < 1.5 / 255, f'{rel}: imagem diferente da original')
    pngs = {os.path.relpath(p, BUILD) for p in glob.glob(BUILD + '/Textures/*/*.png')}; rep.ok(pngs == {v[0] for v in color.values()}, f'texturas a mais ou a menos: {sorted(pngs ^ {v[0] for v in color.values()})}')
    for f, names in files.items():
        if f not in found: continue
        a = load_fbx(root + f)
        if a is None: continue
        check_skeleton(a, f); ms = {o.name: o for o in bpy.data.objects if o.type == 'MESH'}; rep.ok(set(ms) == set(names), f'{f}: malhas a mais ou a menos {sorted(set(ms) ^ set(names))}')
        if f in ('Thomas_Modular.fbx', 'Thomas_Base.fbx'):
            for t in CHAR['attachments']: e = bpy.data.objects.get(t['name']); rep.ok(e and e.parent_bone == t['bone'], f'{f}: encaixe {t["name"]} fora do osso {t["bone"]}')
        for n in names:
            if n not in ms: continue
            o = ms[n]; got = mesh_data(o); src = want[n]; at = f'{f} {n}' if f == 'Thomas_Modular.fbx' else f
            rep.limit('objectScale', max(abs(x - 1) for x in o.matrix_world.to_scale()), at)
            if rep.ok(len(got['co']) == len(src['co']) and got['faces'] == src['faces'], f'{at}: vertices ou faces diferentes do Thomas.blend'):
                rep.limit('vertexPositionMm', float(np.linalg.norm(got['co'] - src['co'], axis=1).max() * 1000), at)
                if rep.ok(got['order'] == src['order'], f'{at}: canais UV {got["order"]}'): rep.ok(all(np.abs(got['uv'][u] - src['uv'][u]).max() < 1e-4 for u in src['order']), f'{at}: UV diferente da original')
                rep.limit('weightSum', max(max((abs(w.get(b, 0) - s.get(b, 0)) for b in {*w, *s}), default=1) for w, s in zip(got['weights'], src['weights'])), at)
                if rep.ok(list(got['shapes']) == list(src['shapes']), f'{at}: formas {list(got["shapes"])}'):
                    for k, d in src['shapes'].items(): rep.limit('vertexPositionMm', float(np.linalg.norm(got['shapes'][k] - d, axis=1).max() * 1000), f'{at} forma {k}')
            rep.limit('boneInfluences', max(map(len, got['weights'])), at); rep.ok([m.name for m in o.data.materials] == [MATERIAL[n]], f'{at}: material {[m.name for m in o.data.materials]}')
            tex = [x.image for m in o.data.materials for x in m.node_tree.nodes if x.type == 'TEX_IMAGE' and x.image]
            rep.ok(tex and all(os.path.basename(bpy.path.abspath(x.filepath)) == os.path.basename(color[MATERIAL[n]][0]) and os.path.exists(bpy.path.abspath(x.filepath)) for x in tex), f'{at}: textura ausente ou trocada')


def anims(mine):
    A = ARM(); src = {}
    for o in [o for o in bpy.data.objects if o.type == 'MESH']: bpy.data.objects.remove(o)
    def pose(arm, first, n):
        out = np.empty((n, len(BONES), 4, 4))
        for f in range(n):
            bpy.context.scene.frame_set(first + f)
            for j, b in enumerate(BONES): out[f, j] = MAT(arm.matrix_world @ arm.pose.bones[b].matrix)
        return out
    for c in mine: play(c); src[c] = pose(A, 1, frames(c))
    folder = BUILD + '/FBX/Animations/'; found = {os.path.basename(p)[:-4] for p in glob.glob(folder + '*.fbx')}; rep.ok(found == set(CLIPS), f'animacoes a mais ou a menos: {sorted(found ^ set(CLIPS))}')
    for c in mine:
        if c not in found: continue
        a = load_fbx(folder + c + '.fbx'); n = len(src[c]); info = next(x for x in SRC['animations']['animations'] if x['id'] == c); moves, scales = tf_meta.channels(SRC, c, BONES)
        if a is None: continue
        check_skeleton(a, c, rest=False);      # without a mesh the FBX has no bind pose; every frame is compared below instead
        rep.ok(not any(o.type == 'MESH' for o in bpy.data.objects), f'{c}: o FBX de animacao tem malha')
        act = a.animation_data.action if a.animation_data else None
        if not rep.ok(act, f'{c}: FBX sem animacao'): continue
        first, last = act.frame_range; sc = bpy.context.scene; fps = sc.render.fps / sc.render.fps_base; got = int(round(last - first)) + 1
        rep.limit('frameCount', abs(got - n), c); rep.limit('durationMs', abs((last - first) / fps - (n - 1) / FPS) * 1000, c)
        have = Counter(fc.data_path for l in act.layers for s in l.strips for b in s.channelbags for fc in b.fcurves); need = [('rotation_quaternion', 4, set(BONES)), ('location', 3, moves), ('scale', 3, scales)]
        for chan, k, bones in need: miss = [b for b in BONES if b in bones and have[f'pose.bones["{b}"].{chan}'] != k]; rep.ok(not miss, f'{c}: faltam curvas de {chan} em {miss}')
        if got != n or set(BONES) - set(a.pose.bones.keys()): continue
        P = pose(a, int(round(first)), n); S = src[c]
        def worst(key, e, unit=1): f, j = np.unravel_index(int(np.argmax(e)), e.shape); rep.limit(key, float(e[f, j]) * unit, f'{c} quadro {f + 1} {BONES[j]}')
        still = np.zeros(n) if info.get('rootMotion') else np.linalg.norm(P[:, BONES.index('Root'), :3, 3], axis=1); rep.limit('rootDisplacementMm', float(still.max() * 1000), c)
        worst('bonePositionMm', np.linalg.norm(P[..., :3, 3] - S[..., :3, 3], axis=-1), 1000)
        sp, ss = np.linalg.norm(P[..., :3, :3], axis=-2), np.linalg.norm(S[..., :3, :3], axis=-2); worst('boneScale', np.abs(sp - ss).max(-1))
        # chord between the axes: stable for very small angles, unlike arccos of the trace
        chord = np.linalg.norm(P[..., :3, :3] / sp[..., None, :] - S[..., :3, :3] / ss[..., None, :], axis=(-2, -1)) / np.sqrt(8); worst('boneRotationDeg', np.degrees(2 * np.arcsin(np.clip(chord, 0, 1))))


try:
    if mode == 'meshes': meshes()
    else: i, n = map(int, mode.split(':')[1].split('/')); anims(CLIPS[i::n])
except Exception as e:      # a check that could not run is a failure, never a pass
    import traceback; traceback.print_exc(); rep.ok(False, f'{mode}: validacao interrompida: {e!r}')
rep.finish(f'{BUILD}/report_{mode.replace(":", "_").replace("/", "de")}.json')
