"""blender -b export_src.blend -P job_export.py -- meshes | anims:<i>/<n>     (background copy, never saved)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cc_core import *
import datetime, types, io_scene_fbx.export_fbx_bin as fbx
mode = sys.argv[sys.argv.index('--') + 1]; FB = BUILD + '/FBX/'
A = ARM(); sc = bpy.context.scene; unhide_collections()
CONTROL = 'IK_'

# the same source must give the same bytes, so an unchanged asset is not replaced in the game (see also PYTHONHASHSEED in pipeline.py)
class _Clock(datetime.datetime):
    @classmethod
    def now(cls, tz=None): return cls(2000, 1, 1)
_fixed = types.ModuleType('datetime'); _fixed.__dict__.update(datetime.__dict__, datetime=_Clock)
fbx.datetime = _fixed

KW = dict(use_selection=True, object_types={'ARMATURE', 'MESH', 'EMPTY'}, apply_unit_scale=True, apply_scale_options='FBX_SCALE_ALL', axis_forward='-Z', axis_up='Y',
          use_space_transform=True, bake_space_transform=False, add_leaf_bones=False, primary_bone_axis='Y', secondary_bone_axis='X', mesh_smooth_type='FACE',
          use_mesh_modifiers=False, path_mode='RELATIVE', armature_nodetype='NULL')


def textures():
    """one PNG per material"""
    path = {m['name']: (m['texture'], m['alphaClip']) for m in CHAR['materials']}; path.update({g['material']: (cc_meta.texture_of(SRC, g), False) for g in GARMENTS})
    done = set(); original = {n: next(x for x in bpy.data.materials[n].node_tree.nodes if x.type == 'TEX_IMAGE').image.pixels[:] for n in path}
    for name, (rel, alpha) in path.items():
        node = next(x for x in bpy.data.materials[name].node_tree.nodes if x.type == 'TEX_IMAGE')
        if node.image in done: node.image = node.image.copy()       # two materials may start from the same picture
        im = node.image; done.add(im); p = f'{BUILD}/{rel}'; os.makedirs(os.path.dirname(p), exist_ok=True)
        c = bpy.data.images.new('x', *im.size, alpha=alpha); c.pixels[:] = original[name]; c.filepath_raw = p; c.file_format = 'PNG'; c.save(); bpy.data.images.remove(c)
        if im.packed_file: im.unpack(method='REMOVE')
        im.source = 'FILE'; im.filepath = p; im.reload()


def runtime_rig():
    """drop control bones and constraints; the deform skeleton stays under Root"""
    bpy.context.view_layer.objects.active = A; show(A, True)
    for p in A.pose.bones:
        for c in list(p.constraints): p.constraints.remove(c)
    bpy.ops.object.mode_set(mode='EDIT')
    for b in list(A.data.edit_bones):
        if b.name.startswith(CONTROL): A.data.edit_bones.remove(b)
    bpy.ops.object.mode_set(mode='OBJECT')


def select(objs):
    for o in bpy.context.selected_objects: o.select_set(False)
    for o in objs: show(o, True); o.select_set(True)
    bpy.context.view_layer.objects.active = A


def export(path, objs, **kw):
    os.makedirs(os.path.dirname(path), exist_ok=True); select(objs)
    if bpy.ops.export_scene.fbx(filepath=path, **{**KW, 'bake_anim': False, **kw}) != {'FINISHED'} or not os.path.getsize(path): raise RuntimeError('FBX nao foi escrito: ' + path)


def export_meshes():
    textures(); A.animation_data_clear(); runtime_rig(); base = [O(n) for n in BASE]; clothes = [O(n) for n in CLOTHES]
    attach = [O(a['name']) for a in CHAR['attachments']]
    for p in A.pose.bones: p.matrix_basis.identity()
    for o in base + clothes:
        for m in list(o.modifiers):
            if m.type != 'ARMATURE': o.modifiers.remove(m)
        if o.data.shape_keys:
            for k in o.data.shape_keys.key_blocks: k.value = 0
        for k in list(o.keys()): del o[k]
    export(FB + NAME + '_Modular.fbx', [A] + base + clothes + attach); export(FB + NAME + '_Base.fbx', [A] + base + attach)
    for g in GARMENTS: export(f'{FB}Clothing/{g["slot"]}/{g["mesh"]}.fbx', [A] + [O(n) for n in cc_meta.garment_meshes(g)])


def export_clips(mine):
    """sample the evaluated rig (IK included) and key it on the plain skeleton.
    Rotation: every bone. Translation and scale: only the bones listed in animations.json (default: Root and Hips, no scale)"""
    names = [b.name for b in A.data.bones if not b.name.startswith(CONTROL)]; pose = {}
    for o in [o for o in bpy.data.objects if o.type == 'MESH']: bpy.data.objects.remove(o)      # not exported here; sampling gets much faster
    for c in mine:
        play(c); pose[c] = []
        for f in range(1, frames(c) + 1): sc.frame_set(f); pose[c].append({b: A.pose.bones[b].matrix.copy() for b in names})
    runtime_rig(); rest = {b: A.data.bones[b].matrix_local.copy() for b in names}; parent = {b: A.data.bones[b].parent.name if A.data.bones[b].parent else None for b in names}
    for c in mine:
        moves, scales = cc_meta.channels(SRC, c, names); travel = next(a for a in SRC['animations']['animations'] if a['id'] == c).get('rootMotion', False)
        for p in A.pose.bones: p.matrix_basis.identity()
        bpy.data.actions[c].name = 'SRC_' + c; A.animation_data.action = bpy.data.actions.new(c); last = {}
        for f, M in enumerate(pose[c], 1):
            for b in names:
                q = parent[b]; m = (rest[b] if q is None else M[q] @ rest[q].inverted() @ rest[b]).inverted() @ M[b]; pb = A.pose.bones[b]
                r = m.to_quaternion(); r = -r if b in last and last[b].dot(r) < 0 else r; last[b] = r; pb.rotation_quaternion = r; pb.keyframe_insert('rotation_quaternion', frame=f)
                if b in moves: pb.location = m.translation if travel or b != 'Root' else (0, 0, 0); pb.keyframe_insert('location', frame=f)     # in place: Root stays at the origin
                if b in scales: pb.scale = m.to_scale(); pb.keyframe_insert('scale', frame=f)
        sc.frame_start = 1; sc.frame_end = len(pose[c]); sc.frame_set(1)
        export(f'{FB}Animations/{c}.fbx', [A], object_types={'ARMATURE'}, bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False, bake_anim_use_all_bones=True,
               bake_anim_force_startend_keying=True, bake_anim_step=1, bake_anim_simplify_factor=0.0)


if mode == 'meshes': export_meshes()
else: i, n = map(int, mode.split(':')[1].split('/')); export_clips(CLIPS[i::n])
print('EXPORT OK', mode); sys.stdout.flush()
