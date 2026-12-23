import os,bpy; TF=globals().get('TF') or os.environ.get('THOMAS_SCRIPTS') or bpy.path.abspath('//Scripts/')      # this folder: next to Thomas.blend
# blender -b Thomas.blend -P job_export.py -- meshes|anims[:i/n]
import sys
exec(open(TF+"tf_check.py").read())
mode=sys.argv[sys.argv.index('--')+1]; FB=BUILD+"/FBX/"; TX=BUILD+"/Textures/"
A=ARM(); sc=bpy.context.scene; unhide_collections()
SLOT={i:O('Thomas_'+i)['slot'] for i in ITEMS}
ACC={'Beanie_Dark','Belt_Leather','Gloves_Work','Backpack_Small','Bag_Crossbody','Waist_Pack'}
tdir=lambda n:'Body' if n=='Body' else 'Head' if n in('Head','Hair') else 'Accessories' if n in ACC else 'Clothing'
BASEALL=BASE+sorted(o.name for o in bpy.data.objects if o.type=='MESH' and o.name.startswith(('Thomas_Hair_','Thomas_Beard_','Thomas_Eyebrows_','Thomas_Eyes_')))   # with future variants
ATT=[o for o in bpy.data.objects if o.name.startswith('Attach_')]
def tex():
    done=set()
    for n in BASEALL+['Thomas_'+i for i in ITEMS]:     # one file per material; parts that share a material share the file
        m=O(n).data.materials[0]; im=next(x for x in m.node_tree.nodes if x.type=='TEX_IMAGE').image; n=m.name[9:]
        if n in done: continue
        done.add(n); p=f"{TX}{'Head' if m.name.startswith(('M_Thomas_Hair','M_Thomas_Beard','M_Thomas_Eye')) else tdir(n)}/T_Thomas_{n}.png"
        c=bpy.data.images.new('x',*im.size,alpha=n.startswith(('Hair','Beard','Eyebrows'))); c.pixels[:]=im.pixels[:]; c.filepath_raw=p; c.file_format='PNG'; c.save(); bpy.data.images.remove(c)
        im.unpack(method='REMOVE') if im.packed_file else None; im.source='FILE'; im.filepath=p; im.reload()
def runtime_rig():
    """strip control bones/constraints from the (background, never saved) copy; the deform skeleton stays under Root"""
    bpy.context.view_layer.objects.active=A; show(A,True)
    for p in A.pose.bones:
        for c in list(p.constraints): p.constraints.remove(c)
    bpy.ops.object.mode_set(mode='EDIT')
    for b in list(A.data.edit_bones):
        if b.name.startswith('IK_'): A.data.edit_bones.remove(b)
    bpy.ops.object.mode_set(mode='OBJECT')
KW=dict(use_selection=True,object_types={'ARMATURE','MESH','EMPTY'},apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',axis_forward='-Z',axis_up='Y',
  use_space_transform=True,bake_space_transform=False,add_leaf_bones=False,primary_bone_axis='Y',secondary_bone_axis='X',mesh_smooth_type='FACE',use_mesh_modifiers=False,path_mode='RELATIVE',armature_nodetype='NULL')
def sel(objs):
    for o in bpy.context.selected_objects: o.select_set(False)
    for o in objs: show(o,True); o.select_set(True)
    bpy.context.view_layer.objects.active=A
J='Thomas_Jacket_Olive'
def parts(i): return [O('Thomas_'+i)]+([O(J+'_HoodDown'),O(J+'_HoodUp')] if i=='Jacket_Olive' else [])
if mode in('meshes','tex'):
    tex()
    if mode=='tex': sys.exit()
    A.animation_data_clear(); runtime_rig()
    for p in A.pose.bones: p.matrix_basis.identity()
    nb=len(BASEALL); ms=[O(n) for n in BASEALL]+[o for i in ITEMS for o in parts(i)]
    for o in ms:
        for m in list(o.modifiers):
            if m.type!='ARMATURE': o.modifiers.remove(m)
        if o.data.shape_keys:
            for k in o.data.shape_keys.key_blocks: k.value=0
        for k in list(o.keys()): del o[k]
    allm=ms
    sel([A]+allm+ATT); bpy.ops.export_scene.fbx(filepath=FB+"Thomas_Modular.fbx",bake_anim=False,**KW)
    sel([A]+ms[:nb]+ATT); bpy.ops.export_scene.fbx(filepath=FB+"Thomas_Base.fbx",bake_anim=False,**KW)
    for i in ITEMS:
        d=f"{FB}Clothing/{SLOT[i]}"; os.makedirs(d,exist_ok=True); sel([A]+parts(i)); bpy.ops.export_scene.fbx(filepath=f"{d}/Thomas_{i}.fbx",bake_anim=False,**KW)
else:
    k,n=map(int,mode.split(':')[1].split('/')); mine=CLIPS[k::n]; show(A,True); B={}
    names=[b.name for b in A.data.bones if not b.name.startswith('IK_')]
    for c in mine:   # sample the evaluated rig (IK included)
        play(c); N=int(bpy.data.actions[c].frame_range[1]); L=[]
        for f in range(1,N+1):
            sc.frame_set(f); L.append({b:A.pose.bones[b].matrix.copy() for b in names})
        B[c]=L
    runtime_rig(); rest={b:A.data.bones[b].matrix_local.copy() for b in names}; par={b:(A.data.bones[b].parent.name if A.data.bones[b].parent else None) for b in names}
    for c in mine:
        old=bpy.data.actions[c]; old.name='SRC_'+c; act=bpy.data.actions.new(c); A.animation_data.action=act; prev={}
        for f,M in enumerate(B[c],1):
            for b in names:
                q=par[b]; L=rest[b] if q is None else M[q]@rest[q].inverted()@rest[b]; m=L.inverted()@M[b]; pb=A.pose.bones[b]
                r=m.to_quaternion(); r=-r if b in prev and prev[b].dot(r)<0 else r; prev[b]=r; pb.rotation_quaternion=r; pb.keyframe_insert('rotation_quaternion',frame=f)
                pb.location=m.translation if b=='Hips' else (0,0,0)
                if b in('Hips','Root'): pb.keyframe_insert('location',frame=f)
        sc.frame_start=1; sc.frame_end=len(B[c]); sc.frame_set(1); sel([A])
        kw=dict(KW,object_types={'ARMATURE'})
        bpy.ops.export_scene.fbx(filepath=f"{FB}Animations/{c}.fbx",bake_anim=True,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_use_all_bones=True,bake_anim_force_startend_keying=True,bake_anim_step=1,bake_anim_simplify_factor=0.0,**kw)
print('EXPORT OK',mode)
