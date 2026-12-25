"""Exports Map.blend to Assets/Map (FBX by area, PNG textures, metadata). Map.blend is never changed.
   blender -b ArtSource/Map/Map.blend --python ArtSource/Map/export_map.py
   Then, in Unity: menu Map > Build."""
import bpy, bmesh, json, math, os
import numpy as np
from collections import defaultdict
from mathutils import Vector as V

ROOT = os.environ.get('MAP_OUT') or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Assets', 'Map'))
SCENE = bpy.context.scene; C = bpy.data.collections; vl = bpy.context.view_layer
KEEP = ('Casa', 'Ext_Deposito_Gerador', 'Ext_Eletrica', 'Ext_Garagem', 'Ext_Varal')      # stay in separate pieces
LEAVES = {'M_Ext_' + n for n in ('Copa', 'Folhagem', 'Pinheiro', 'Capim', 'Plantas', 'Folha', 'Brejo', 'Mata2D', 'Decais', 'Corda')}      # walked through
FILES = ('House', 'Yard', 'Far')
for d in ('Models', 'Textures', 'Metadata'): os.makedirs(os.path.join(ROOT, d), exist_ok=True)
vl.update()
meshes = lambda: [o for o in SCENE.objects if o.type == 'MESH']
tris = lambda L: sum(len(p.vertices) - 2 for o in L for p in o.data.polygons)
centre = lambda o: o.matrix_world @ (sum((V(c) for c in o.bound_box), V()) / 8)
coll = lambda o: o.users_collection[0].name
before = (len(meshes()), tris(meshes()))

# ---- trees: each shape is exported once, 3D and as a picture for far away; the rest is only a list of places
WOODS = ('Veg_Arvores', 'Ext_Mata', 'Forest_Transitions'); KINDS = sorted({o.data.name for c in WOODS for o in C[c].objects}); KINDS = [k for k in KINDS if k.startswith('Ext_Arvore')]
CELL = (128, 256); GRID = (8, 2)                 # pictures in T_Arvores_Longe.png
trees = [o for c in WOODS for o in C[c].objects if o.data.name in KINDS]
items = []
for o in trees:
    p, r, s = o.matrix_world.decompose()
    items.append({'tree': o.data.name, 'name': o.name, 'x': -p.x, 'y': p.z, 'z': -p.y, 'yaw': -math.degrees(r.to_euler().z), 'width': s.x, 'height': s.z})
shapes = []; models = []
for k in KINDS: o = bpy.data.objects.new(k, bpy.data.meshes[k]); models.append(o)
for o in trees: bpy.data.objects.remove(o)
def pictures():
    sc = bpy.data.scenes.new('pictures'); r = sc.render; r.engine = 'BLENDER_WORKBENCH'; r.film_transparent = True; r.resolution_x, r.resolution_y = CELL; r.resolution_percentage = 100; r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'
    sc.display.shading.light = 'FLAT'; sc.display.shading.color_type = 'TEXTURE'; sc.display.render_aa = 'OFF'; sc.view_settings.view_transform = 'Standard'
    cd = bpy.data.cameras.new('c'); cd.type = 'ORTHO'; cam = bpy.data.objects.new('c', cd); sc.collection.objects.link(cam); sc.camera = cam; cam.rotation_euler = (math.pi / 2, 0, 0); cd.clip_end = 200
    A = np.zeros((GRID[1] * CELL[1], GRID[0] * CELL[0], 4), np.float32); tmp = os.path.join(bpy.app.tempdir, 'tree.png')
    for i, o in enumerate(models):
        vs = [v.co for v in o.data.vertices]; top = max(v.z for v in vs); w = 2 * max(abs(v.x) for v in vs); h = top + .1; size = max(h, w * 2)      # the cell is twice as tall as wide
        sc.collection.objects.link(o); cam.location = (0, -60, size / 2 - .1); cd.ortho_scale = size; r.filepath = tmp
        with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]): bpy.ops.render.render(write_still=True, scene=sc.name)
        sc.collection.objects.unlink(o); im = bpy.data.images.load(tmp); a = np.empty(CELL[0] * CELL[1] * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(CELL[1], CELL[0], 4); bpy.data.images.remove(im)
        m = a[..., 3] > .5; assert .04 < m.mean() < .9, (o.name, m.mean()); a[..., :3] *= np.linspace(.72, 1.08, CELL[1])[:, None, None]; a[~m, :3] = a[m, :3].mean(0); a[..., 3] = m
        x, y = i % GRID[0], i // GRID[0]; A[y * CELL[1]:(y + 1) * CELL[1], x * CELL[0]:(x + 1) * CELL[0]] = np.clip(a, 0, 1)
        shapes.append({'name': o.name, 'width': size / 2, 'bottom': -.1, 'height': size, 'top': top, 'u': x / GRID[0], 'v': y / GRID[1], 'du': 1 / GRID[0], 'dv': 1 / GRID[1]})
    im = bpy.data.images.new('T_Arvores_Longe', A.shape[1], A.shape[0], alpha=True); im.pixels.foreach_set(A.ravel()); im.filepath_raw = os.path.join(ROOT, 'Textures', 'T_Arvores_Longe.png'); im.file_format = 'PNG'; im.save(); bpy.data.scenes.remove(sc)
pictures(); import time; T0 = time.time()

# ---- modifiers applied, one user per mesh, one UV name
dg = bpy.context.evaluated_depsgraph_get()
for o in meshes():
    if o.modifiers: me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me
    if o.data.users > 1: o.data = o.data.copy()
    if o.data.uv_layers: o.data.uv_layers[0].name = 'UVMap'

# ---- the fence bars have faces turned inwards: Blender shows them, Unity would not
for o in meshes():
    if o.name.startswith('Cerca_'):
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()

# ---- which FBX, which draw distance (layer) and which joined object each piece goes to
def cell(o, s): p = centre(o); return f'{int((p.x + 200) // s)}_{int((p.y + 200) // s)}'
def moves(o): return o.get('interaction') in ('open', 'slide', 'move') and 'axis' in o or o.name == 'Cerca_Corrente'
def place(o):
    n, c = o.name, coll(o)
    if n.startswith('COL_'): return 'Collision', 'Default', None      # only for bumping into, never drawn
    if n.startswith(('Terrain_Boundary', 'Terrain_Distant', 'Forest_Distant', 'Road_Distant')): return 'Far', 'MapSky', None
    if n.startswith(('Rock_Boundary', 'Log_Boundary')): return 'Far', 'MapFar', 'Boundary_Rocks_' + cell(o, 70)
    p = centre(o); far = max(abs(p.x) - 39, abs(p.y) - 43) > 0
    if n == 'Terrain_Ground': return 'Yard', 'Default', None
    if n in ('Terrain_Distante', 'Rua_Asfalto', 'Torre_Cabos', 'Marcas_Chao'): return 'Far', 'MapSky', None      # one piece across the map: distance is measured to its middle, so never cut
    if c.startswith('Casa'): return 'House', 'Default', None
    if c == 'Ext_Montanhas': return ('Far', 'MapSky', None) if 'Veiculo' not in n else ('Far', 'MapFar', 'Tunel_Veiculos')
    if moves(o): return ('Far' if far else 'Yard'), 'MapMid', None
    if c in KEEP: return 'Yard', 'MapMid', None
    if c == 'Ext_Casas_Interior' or n.startswith('Celeiro_Interior'): return 'Far', 'MapDetail', None
    if c == 'Ext_Mato' or n.startswith(('Casa_Longe', 'Celeiro_')): return 'Far', 'MapFar', None
    if c == 'Ext_Fazendas': return 'Far', 'MapFar', 'Fazenda_' + n[-1]
    if c == 'Ext_Mundo': return 'Far', 'MapFar', 'Mundo_' + cell(o, 50)
    if c == 'Ext_Rua': return 'Far', 'MapFar', 'Rua_' + cell(o, 100)
    if c == 'Ext_Casas_Rua': return 'Far', 'MapFar', 'Vizinhanca_' + cell(o, 50)
    if c == 'Ext_Natureza':
        if n.startswith(('Capim', 'Samambaia', 'Taboa')): return 'Far', 'MapDetail', 'Capim_' + cell(o, 25)
        if n.startswith('Moita'): return 'Far', 'MapMid', 'Moitas_' + cell(o, 40)
        return 'Far', 'MapMid', 'Natureza_' + cell(o, 40)
    if c == 'Ext_Cerca': return 'Yard', 'MapMid', 'Cerca_' + (('Frente' if p.y < 0 else 'Fundo') if abs(p.y) / 42 > abs(p.x) / 38 else 'Esquerda' if p.x < 0 else 'Direita')
    if c == 'Veg_Grama': return 'Yard', 'MapDetail', 'Grama_' + cell(o, 25)
    if c == 'Veg_Arbustos': return 'Yard', 'MapDetail', 'Arbustos_' + cell(o, 50)
    if c == 'Veg_Lixo_Espalhado': return 'Yard', 'MapDetail', 'Lixo_Espalhado'
    return 'Yard', 'MapMid', c.replace('Ext_', '')
groups = defaultdict(list); info = {}; props = []; held = []
for o in meshes():
    f, layer, g = place(o)
    if g: groups[f, layer, g].append(o)
    else:
        info[o] = (f, layer)
        if 'interaction' in o: props.append({'name': o.name, 'properties': [{'key': k, 'value': str(v)} for k, v in o.items() if not k.startswith('_')]})
        if o.parent and o.parent.type == 'MESH' and moves(o.parent): held.append({'child': o.name, 'parent': o.parent.name})      # glass of a door...
group_of = {o: coll(o) for o in info}
for (f, layer, g), L in groups.items():
    a = L[0]; c = coll(a)
    if len(L) > 1:
        with bpy.context.temp_override(active_object=a, object=a, selected_objects=L, selected_editable_objects=L): bpy.ops.object.join()
    a.name = 'tmp_' + g; info[a] = (f, layer); group_of[a] = c
joined = {o for o in info if o.name.startswith('tmp_')}
for o in joined: o.name = o.name.removeprefix('tmp_')
vl.update()
worlds = {o: o.matrix_world.copy() for o in info}
for o in info:
    mw = worlds[o]; o.parent = None
    if o not in joined and 'interaction' in o: o.matrix_world = mw          # keeps its pivot
    else:
        o.data.transform(mw); o.matrix_world.identity()
        if mw.determinant() < 0: o.data.flip_normals()

# ---- leaves in their own object, so that the rest can have collision
for o in list(info):
    if 'interaction' in o and o not in joined: continue
    leaf = {i for i, m in enumerate(o.data.materials) if m.name in LEAVES}; n = sum(p.material_index in leaf for p in o.data.polygons)
    if not n or n == len(o.data.polygons): continue
    q = o.copy(); q.data = o.data.copy(); q.name = o.name + '_Folhas'; o.users_collection[0].objects.link(q); info[q] = info[o]; group_of[q] = group_of[o]
    for x, keep in ((o, False), (q, True)):
        bm = bmesh.new(); bm.from_mesh(x.data); bmesh.ops.delete(bm, geom=[p for p in bm.faces if (p.material_index in leaf) != keep], context='FACES'); bm.to_mesh(x.data); bm.free()
def tidy(o):                                     # drop unused material slots
    if not o.data.materials: o.data.name = o.name; return
    used = sorted({p.material_index for p in o.data.polygons}); mats = [o.data.materials[i] for i in used]; idx = [used.index(p.material_index) for p in o.data.polygons]
    o.data.materials.clear(); [o.data.materials.append(m) for m in mats]; o.data.polygons.foreach_set('material_index', idx); o.data.name = o.name
for o in info: tidy(o)

# ---- a wide piece must not vanish while its near end is close: distance is measured to its middle
def radius(o): v = [o.matrix_world @ V(c) for c in o.bound_box]; return max((max(p.x for p in v) - min(p.x for p in v)), (max(p.y for p in v) - min(p.y for p in v))) / 2
for o, (f, layer) in list(info.items()):
    if layer == 'MapMid' and 'interaction' not in o and radius(o) > 18 and group_of[o] != 'Ext_Natureza': info[o] = (f, 'MapSky' if radius(o) > 48 else 'MapFar'); print('MAP wide', o.name, round(radius(o)), info[o][1])

# ---- far version of the big pieces: only what is seen from outside, no small parts, one texture (T_Longe) for everything
from mathutils.bvhtree import BVHTree
SIDE, CELLS = 128, 8                              # T_Longe.png: 8 x 8 pictures of 128 pixels
RAYS = [V((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) for e in (.4, .06) for a in (i * math.pi / 4 + e for i in range(8))] + [V((0, 0, 1))]
image = lambda m: next(x.image for x in m.node_tree.nodes if x.type == 'TEX_IMAGE' and x.image)
def distant(o):
    me = o.data; bm = bmesh.new(); bm.from_mesh(me); uv = bm.loops.layers.uv.active; tree = BVHTree.FromBMesh(bm); names = [m.name for m in me.materials]; seen = set(); keep = []
    small = set()
    for f0 in bm.faces:                           # loose parts under 60 cm
        if f0 in seen: continue
        part, todo = [], [f0]; seen.add(f0)
        while todo:
            f = todo.pop(); part.append(f)
            for v in f.verts:
                for g in v.link_faces:
                    if g not in seen: seen.add(g); todo.append(g)
        c = [v.co for f in part for v in f.verts]
        if max(max(p[i] for p in c) - min(p[i] for p in c) for i in range(3)) < .6: small.update(part)
    for f in bm.faces:
        n = names[f.material_index]
        if f in small or n == 'M_Ext_Decais' or f.calc_area() < .012: continue
        mid = f.calc_center_median(); N = f.normal; both = me.materials[f.material_index].name in TWO
        spots = [mid] + ([mid.lerp(v.co, .8) for v in f.verts] if f.calc_area() > .15 else [])
        if any(tree.ray_cast(p + N * s * .01, d, 60)[0] is None for s in ((1, -1) if both else (1,)) for p in spots for d in RAYS if d.dot(N) * s > .02): keep.append(f)
    out = [(names[f.material_index], [v.co.copy() for v in f.verts], f.normal.copy(), [l[uv].uv.copy() for l in f.loops]) for f in keep]; bm.free(); return out
TWO = {m.name for m in bpy.data.materials if m.node_tree and any(n.type == 'BSDF_PRINCIPLED' and n.inputs['Alpha'].is_linked for n in m.node_tree.nodes)}
import time; t0 = time.time()
far_faces = {o: distant(o) for o in info if info[o][1] == 'MapFar' and 'interaction' not in o and (len(o.data.materials) > 1 or len(o.data.polygons) > 150)}
span = lambda uv: max(max(p[i] for p in uv) - min(p[i] for p in uv) for i in (0, 1))
spans = defaultdict(list); [spans[m].append(span(uv)) for L in far_faces.values() for m, _, _, uv in L]
order = sorted(spans); assert len(order) <= CELLS ** 2, len(order)
REP = {m: 1 if np.mean(np.array(v) <= 1.05) > .7 and m in TWO or 'Rua' in m or 'Placa' in m else 4 for m, v in spans.items()}      # how many times the texture fits in its picture
SHEET = np.zeros((SIDE * CELLS, SIDE * CELLS, 4), np.float32)
for i, m in enumerate(order):
    im = image(bpy.data.materials[m]); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4); n = SIDE // REP[m]; cut = m in TWO and m not in ('M_Casa_Vidro', 'M_Ext_Plastico')
    k = (a[..., 3:] > .5).astype(np.float32) if cut else np.ones((h, w, 1), np.float32); s = max(1, w // n); g = a[::1, ::1]
    if w >= n: rgb = (g[..., :3] * k).reshape(n, h // n, n, w // n, 3).sum((1, 3)); q = k.reshape(n, h // n, n, w // n).mean((1, 3)); rgb = np.where(q[..., None] > 0, rgb / np.maximum(q[..., None] * s * s, 1e-6), (g[..., :3] * k).sum((0, 1)) / max(1, k.sum()))
    else: rgb = np.repeat(np.repeat(g[..., :3], n // h, 0), n // w, 1); q = np.repeat(np.repeat(k[..., 0], n // h, 0), n // w, 1)
    if cut: q = (q >= max(1e-3, np.quantile(q, 1 - k.mean()))).astype(np.float32)      # the same amount of holes as up close
    y, x = i // CELLS * SIDE, i % CELLS * SIDE; SHEET[y:y + SIDE, x:x + SIDE] = np.tile(np.dstack([rgb, q]), (REP[m], REP[m], 1))
im = bpy.data.images.new('T_Longe', SIDE * CELLS, SIDE * CELLS, alpha=True); im.pixels.foreach_set(SHEET.ravel()); im.filepath_raw = os.path.join(ROOT, 'Textures', 'T_Longe.png'); im.file_format = 'PNG'; im.save()
far_mats = [bpy.data.materials.new(n) for n in ('M_Longe', 'M_Longe_Recorte')]; distants = []
for o, L in far_faces.items():
    if not L: continue
    me = bpy.data.meshes.new(o.name + '_Longe'); bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap'); [me.materials.append(m) for m in far_mats]
    mw = o.matrix_world.copy()
    for m, vs, N, uv in L:
        f = bm.faces.new([bm.verts.new(mw @ v) for v in vs]); f.material_index = int(m in TWO and m not in ('M_Casa_Vidro', 'M_Ext_Plastico')); f.normal_update()
        r = REP[m]; i = order.index(m); lo = [min(p[k] for p in uv) for k in (0, 1)]; sp = [max(p[k] for p in uv) - lo[k] for k in (0, 1)]; e = .5 / SIDE
        for l, p in zip(f.loops, uv):
            c = []
            for k in (0, 1): t = lo[k] - math.floor(lo[k] + 1e-4); t = min(t, r - sp[k]) if sp[k] <= r else 0; c.append((max(0, t) + (p[k] - lo[k]) * min(1, r / max(sp[k], 1e-6))) / r)
            l[uvl].uv = ((i % CELLS + e + c[0] * (1 - 2 * e)) / CELLS, (i // CELLS + e + c[1] * (1 - 2 * e)) / CELLS)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); bm.to_mesh(me); bm.free(); q = bpy.data.objects.new(o.name + '_Longe', me); SCENE.collection.objects.link(q); tidy(q); distants.append(q)
print('MAP seconds', round(time.time() - t0)); full = tris(list(far_faces)); print('MAP far versions', len(distants), 'triangles', full, '->', tris(distants), 'materials', sum(len(o.data.materials) for o in far_faces), '->', sum(len(o.data.materials) for o in distants), 'textures', len(order))

print('MAP middle', round(time.time() - T0))
# ---- write
two_sided = {m.name for m in bpy.data.materials if m.node_tree and any(n.type == 'BSDF_PRINCIPLED' and n.inputs['Alpha'].is_linked for n in m.node_tree.nodes)}
mats = [{'name': 'M_Arvores_Longe', 'texture': 'T_Arvores_Longe', 'kind': 'cutout', 'twoSided': True}, {'name': 'M_Longe', 'texture': 'T_Longe', 'kind': 'opaque', 'twoSided': False}, {'name': 'M_Longe_Recorte', 'texture': 'T_Longe', 'kind': 'cutout', 'twoSided': True}]
for m in {m for o in [*info, *models] for m in o.data.materials}:
    n = m.node_tree.nodes; img = next(x.image for x in n if x.type == 'TEX_IMAGE' and x.image); b = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    img.filepath_raw = os.path.join(ROOT, 'Textures', img.name + '.png'); img.file_format = 'PNG'; img.save()
    kind = 'opaque'
    if b.inputs['Alpha'].is_linked: kind = 'transparent' if m.name in ('M_Casa_Vidro', 'M_Ext_Plastico', 'M_Ext_Decais') else 'cutout'
    mats.append({'name': m.name, 'texture': img.name, 'kind': kind, 'twoSided': m.name in two_sided})
def fbx(name, L):
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in L]
    with bpy.context.temp_override(selected_objects=L, active_object=L[0], object=L[0]):
        bpy.ops.export_scene.fbx(filepath=os.path.join(ROOT, 'Models', f'Map_{name}.fbx'), use_selection=True, object_types={'MESH'}, apply_scale_options='FBX_SCALE_ALL', axis_forward='-Z', axis_up='Y',
                                 bake_space_transform=True, use_mesh_modifiers=False, mesh_smooth_type='OFF', use_tspace=False, bake_anim=False, path_mode='STRIP', use_custom_props=False)
for o in models: SCENE.collection.objects.link(o)
vl.update()
for f in (*FILES, 'Collision'): fbx(f, [o for o in info if info[o][0] == f])
fbx('Trees', models); fbx('Distance', distants)
def slots(o):      # material and triangles of each submesh, in order
    n = [0] * len(o.data.materials)
    for p in o.data.polygons: n[p.material_index] += len(p.vertices) - 2
    return [{'material': m.name, 'triangles': k} for m, k in zip(o.data.materials, n)]
write = lambda name, d: json.dump(d, open(os.path.join(ROOT, 'Metadata', name), 'w'), indent=1)
objs = [{'name': o.name, 'group': group_of[o], 'layer': info[o][1], 'interactive': 'interaction' in o and o not in joined, 'leaves': all(m.name in LEAVES for m in o.data.materials), 'slots': slots(o)} for o in info if info[o][0] != 'Collision']
objs += [{'name': o.name, 'group': 'Trees', 'layer': 'MapFar', 'interactive': False, 'leaves': False, 'slots': slots(o)} for o in models]
objs += [{'name': o.name, 'group': 'Longe', 'layer': 'MapFar', 'interactive': False, 'leaves': False, 'slots': slots(o)} for o in distants]
write('Map.json', {'materials': sorted(mats, key=lambda m: m['name']), 'objects': sorted(objs, key=lambda m: m['name'])})
write('Interactables.json', {'items': sorted(props, key=lambda m: m['name']), 'held': held})
write('Trees.json', {'shapes': shapes, 'items': items})
print('MAP objects %d -> %d + %d trees, triangles %d -> %d' % (before[0], len(info), len(items), before[1], tris(info)), {f: (sum(i[0] == f for i in info.values()), tris([o for o in info if info[o][0] == f])) for f in FILES}, 'interactive', len(props), 'held', held)
