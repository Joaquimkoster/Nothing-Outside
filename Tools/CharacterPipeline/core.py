"""Blender helpers, the same for every character. Everything about clothes, clips and parts comes from ArtSource/<Name>/Metadata (see meta.py)."""
import os, sys, math, bpy
import numpy as np
SCRIPTS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.environ.get('CHARACTER_DIR') or os.path.dirname(bpy.data.filepath)); META = os.path.join(ROOT, 'Metadata')
BUILD = os.environ.get('CHARACTER_BUILD') or os.path.join(ROOT, '.build')      # exports and tests, not in git
if SCRIPTS not in sys.path: sys.path.insert(0, SCRIPTS)
import meta, rules

SRC = meta.load(META); LIMITS = SRC['validation']['limits']; LOCK = SRC['skeleton']
CHAR = SRC['character']; NAME = CHAR['character']; GARMENTS = SRC['garments']['garments']; ITEMS = meta.expand(SRC)
CLIPS = [a['id'] for a in SRC['animations']['animations']]; PRESETS = {p['id']: p for p in SRC['outfits']['presets']}
BODY = meta.body_of(SRC); PARTS_ALL = meta.base_parts(SRC); LOOKS = meta.looks(SRC); POINTS = meta.points(SRC); BY = {i['id']: i for i in ITEMS}
BASE = [p['mesh'] for p in PARTS_ALL]                                        # with every registered hair, beard...
DEFAULT_BASE = [p['mesh'] for p in PARTS_ALL if p['default']]
FIXED = [p['mesh'] for p in CHAR['baseParts'] if p['default']]
CLOTHES = [m for g in GARMENTS for m in meta.garment_meshes(g)]
MATERIAL = {**{p['mesh']: p['material'] for p in PARTS_ALL}, **{m: g['material'] for g in GARMENTS for m in meta.garment_meshes(g)}}
SHAPES = {**{p['mesh']: p.get('shapeKeys', []) for p in PARTS_ALL}, **{g['mesh']: g.get('shapeKeys', []) for g in GARMENTS}}
REGIONS = {**CHAR['regions'], **{g['mesh']: g['regions'] for g in GARMENTS if g.get('regions')}}
O = lambda n: bpy.data.objects[n]
ARM = lambda: O(NAME + '_Armature')
def attr(me, what): return next((a for a in me.attributes if a.name.endswith('_' + what)), None)      # face attributes of the preview: <xx>_hide, <xx>_region


def show(o, v):
    if o.name in bpy.context.view_layer.objects: o.hide_set(not v)
    o.hide_viewport = not v; o.hide_render = not v


def unhide_collections():
    def rec(lc):
        lc.exclude = False; lc.hide_viewport = False; lc.collection.hide_viewport = False; lc.collection.hide_render = False
        for c in lc.children: rec(c)
    rec(bpy.context.view_layer.layer_collection)


def play(n):
    o = ARM(); a = bpy.data.actions[n]; o.animation_data.action = a; o.animation_data.action_slot = a.slots[0]
    bpy.context.scene.frame_start = 1; bpy.context.scene.frame_end = int(a.frame_range[1])


def frames(n): return int(bpy.data.actions[n].frame_range[1])


def base_now():
    """base meshes on screen; the panel chooses them (base_parts on <Name>_Armature)"""
    return [n for n in str(ARM().get('base_parts', ','.join(DEFAULT_BASE))).split(',') if n in bpy.data.objects]


def equip(items, states=None):
    """dress the preview with the rules of Metadata/. states: {'Parka_Mustard': {'zipper': 'open'}}; what is missing is at its default.
    What has no support (a belt without trousers) is left out, as in the game"""
    base = base_now(); items = rules.repair(BY, items, POINTS); looks = [l for l in LOOKS if l['meshName'] in base]; loose = [m for m in base if m not in {l['meshName'] for l in LOOKS}]
    vis, hide, shapes, flat = rules.resolve(ITEMS, items, states or {}, looks, loose)
    for o in bpy.data.objects:
        if o.type in ('MESH', 'EMPTY') and not o.name.startswith('Attach_'): show(o, o.name in vis)
    def reopen(l):      # a closed eye on a collection would keep a worn garment invisible
        hit = any(o.name in vis for o in l.collection.objects)
        for c in l.children: hit = reopen(c) or hit
        if hit and l.hide_viewport: l.hide_viewport = False
        return hit
    reopen(bpy.context.view_layer.layer_collection)
    for n in vis:
        me = O(n).data; a = attr(me, 'hide'); r = attr(me, 'region')
        if a and r and n in REGIONS: a.data.foreach_set('value', [REGIONS[n][d.value] in hide.get(n, ()) for d in r.data]); me.update()
    def shape(mesh, key, v):
        kb = O(mesh).data.shape_keys
        if kb and key in kb.key_blocks: kb.key_blocks[key].value = v
    for m, keys in shapes.items():
        if m in bpy.data.objects:
            for k, v in keys.items(): shape(m, k, v)
    eyes = {}
    for n in CLOTHES:       # the eye icon must be enough to show a garment again: keep the monitor switch on
        o = bpy.data.objects.get(n)
        if o and n in bpy.context.view_layer.objects: o.hide_viewport = False; o.hide_set(n not in vis); eyes[n] = not o.hide_get()
    bpy.app.driver_namespace[NAME.lower() + '_eyes'] = eyes
    return vis


def foot_slide(n, shoe=None):
    """how much the planted foot slides in a clip: foot_slide('Walk_Forward')"""
    shoe = shoe or next(g['mesh'] for g in GARMENTS if g['slot'] == 'Footwear'); c = next(a for a in SRC['animations']['animations'] if a['id'] == n); d = math.radians(c.get('direction', 0)); s = c.get('naturalSpeed', 0)
    v = np.array((-s * math.sin(d), s * math.cos(d))) / SRC['animations']['fps']; play(n); P = []
    for f in range(1, frames(n) + 1):
        bpy.context.scene.frame_set(f); o = O(shoe).evaluated_get(bpy.context.evaluated_depsgraph_get()); me = o.to_mesh(); a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', a); o.to_mesh_clear(); P.append(a.reshape(-1, 3))
    P = np.array(P); slide = []
    for i in range(1, len(P)):
        low = (P[i, :, 2] < .006) & (P[i - 1, :, 2] < .006)
        for side in (P[0, :, 0] > 0, P[0, :, 0] < 0):
            q = low & side
            if q.sum() > 3: slide.append(np.median(np.linalg.norm((P[i] - P[i - 1])[q][:, :2] - v, axis=1)) * 1000)
    return dict(clip=n, lowest_mm=(round(P[:, :, 2].min() * 1000), round(P[:, :, 2].min(1).max() * 1000)), slide_mm_per_frame=(round(float(np.median(slide)), 1), round(float(max(slide)), 1)) if slide else (0, 0))
