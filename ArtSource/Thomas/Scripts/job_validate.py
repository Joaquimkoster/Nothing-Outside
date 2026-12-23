# blender -b --factory-startup -P job_validate.py -- meshes | anims
import bpy,sys,os,json,glob,math
sys.argv; R=os.path.dirname(os.path.abspath(os.environ['THOMAS_SCRIPTS']))+'/.build'; mode=sys.argv[-1]; out=[]; rep={}
def clean(): bpy.ops.wm.read_factory_settings(use_empty=True)
def imp(p): clean(); bpy.ops.import_scene.fbx(filepath=p); return next(o for o in bpy.data.objects if o.type=='ARMATURE')
def sig(a): return {b.name:(b.parent.name if b.parent else None,tuple(round(x,4) for r in (a.matrix_world@b.matrix_local) for x in r)) for b in a.data.bones}
def diff(s,t): return (set(s)^set(t), max(max(abs(x-y) for x,y in zip(s[k][1],t[k][1])) for k in s if k in t), all(s[k][0]==t[k][0] for k in s if k in t))
if mode=='meshes':
    ref=None
    for p in [R+'/FBX/Thomas_Modular.fbx',R+'/FBX/Thomas_Base.fbx']+sorted(glob.glob(R+'/FBX/Clothing/*/*.fbx')):
        a=imp(p); s=sig(a); ref=ref or s; d=diff(ref,s); n=os.path.relpath(p,R); ms=[o for o in bpy.data.objects if o.type=='MESH']; r={}
        for o in ms:
            me=o.data; inf=[[g.weight for g in v.groups if g.weight>0] for v in me.vertices]
            tex=[x.image.filepath and os.path.exists(bpy.path.abspath(x.image.filepath)) for m in me.materials for x in m.node_tree.nodes if x.type=='TEX_IMAGE' and x.image]
            r[o.name]=dict(tris=sum(len(q.vertices)-2 for q in me.polygons),mats=len(me.materials),uv=[u.name for u in me.uv_layers],keys=[k.name for k in me.shape_keys.key_blocks][1:] if me.shape_keys else [],maxinf=max(map(len,inf)),unw=sum(1 for i in inf if not i),norm=max(abs(sum(i)-1) for i in inf) <.01,tex=bool(tex) and all(tex),scale=[round(x,3) for x in o.scale])
        zs=[(o.matrix_world@v.co).z for o in ms for v in o.data.vertices]
        rep[n]=dict(bones=len(s),bone_set_diff=len(d[0]),rest_max_diff=round(d[1],5),hierarchy_ok=d[2],z=[round(min(zs),3),round(max(zs),3)],arm_scale=[round(x,3) for x in a.scale],meshes=r)
        print(n,len(s),'restdiff',round(d[1],5),d[2],'z',rep[n]['z'],'meshes',len(ms),'bad',[k for k,v in r.items() if v['mats']!=1 or v['maxinf']>4 or v['unw'] or not v['norm'] or not v['tex']])
else:
    clean(); bpy.ops.wm.open_mainfile(filepath=R+'/export_src.blend'); A=bpy.data.objects['Thomas_Armature']; names=[b.name for b in A.data.bones if b.use_deform]; T={}
    acts=[os.path.basename(p)[:-4] for p in sorted(glob.glob(R+'/FBX/Animations/*.fbx'))]
    for c in acts:
        ac=bpy.data.actions[c]; A.animation_data.action=ac; A.animation_data.action_slot=ac.slots[0]; N=int(ac.frame_range[1]); T[c]=(N,{})
        for f in (1,1+N//3,N): bpy.context.scene.frame_set(f); T[c][1][f]={b:(A.matrix_world@A.pose.bones[b].head)[:] for b in names}
    for c in acts:
        a=imp(R+f'/FBX/Animations/{c}.fbx'); ac=a.animation_data.action; fr=ac.frame_range; e=0; rt=0
        for f,P in T[c][1].items():
            bpy.context.scene.frame_set(int(round(fr[0]))+f-1); bpy.context.view_layer.update()
            for b,h in P.items(): e=max(e,(a.matrix_world@a.pose.bones[b].head-__import__('mathutils').Vector(h)).length)
            rt=max(rt,(a.matrix_world@a.pose.bones['Root'].head).length)
        rep[c]=dict(frames=int(round(fr[1]-fr[0]))+1,expected=T[c][0],max_joint_error_mm=round(e*1000,2),root_travel_mm=round(rt*1000,3),meshes=sum(o.type=='MESH' for o in bpy.data.objects),bones=len(a.data.bones))
        print(c,rep[c])
json.dump(rep,open(R+f'/val_{mode}.json','w'),indent=1); print('VALID DONE')
