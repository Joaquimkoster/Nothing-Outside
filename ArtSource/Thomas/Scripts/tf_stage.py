import os,bpy; TF=globals().get('TF') or os.environ.get('THOMAS_SCRIPTS') or bpy.path.abspath('//Scripts/')      # this folder: next to Thomas.blend
import sys
exec(open(TF+"tf_view.py").read())
WORK=BUILD+"/"; os.makedirs(WORK,exist_ok=True)
import numpy as np
def stage():
    sc=bpy.context.scene
    unhide_collections()
    for o in list(bpy.data.objects):
        if o.type in('LIGHT','CAMERA','EMPTY'): show(o,False)
    me=bpy.data.meshes.new('floor'); me.from_pydata([(-9,-9,0),(9,-9,0),(9,9,0),(-9,9,0)],[],[(0,1,2,3)]); fl=bpy.data.objects.new('STAGE_floor',me); sc.collection.objects.link(fl)
    m=bpy.data.materials.new('STAGE'); m.use_nodes=True; nt=m.node_tree; b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Roughness'].default_value=1
    ch=nt.nodes.new('ShaderNodeTexChecker'); ch.inputs['Scale'].default_value=36; ch.inputs['Color1'].default_value=(.20,.20,.21,1); ch.inputs['Color2'].default_value=(.16,.16,.17,1); nt.links.new(ch.outputs[0],b.inputs['Base Color'])
    tc=nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Generated'],ch.inputs['Vector']); me.materials.append(m)
    w=bpy.data.worlds.new('STAGE'); sc.world=w; w.use_nodes=True; bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(.24,.25,.27,1); bg.inputs[1].default_value=1.6
    for nm,rot,e in(('k',(48,0,-25),2.2),('f',(62,0,75),1.7),('r',(55,0,170),1.4)):
        l=bpy.data.lights.new('STAGE_'+nm,'SUN'); l.energy=e; l.angle=.1; o=bpy.data.objects.new('STAGE_'+nm,l); o.rotation_euler=[math.radians(a) for a in rot]; sc.collection.objects.link(o)
    c=bpy.data.cameras.new('STAGE_cam'); cam=bpy.data.objects.new('STAGE_cam',c); sc.collection.objects.link(cam); sc.camera=cam
    sc.render.film_transparent=False; sc.view_settings.view_transform='Standard'; sc.view_settings.exposure=0
    sc.render.image_settings.file_format='PNG'
    try: sc.eevee.taa_render_samples=8
    except Exception as e: print(e)
def cam(d,tgt=(0,0,.92),dist=5.2,lens=70,res=(480,600)):
    c=O('STAGE_cam'); d=Vector(d).normalized(); t=Vector(tgt); c.location=t+d*dist; c.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); c.data.lens=lens
    r=bpy.context.scene.render; r.resolution_x,r.resolution_y=res; r.resolution_percentage=100
VIEW=dict(front=(0,-1,.05),side=(1,0,.05),back=(0,1,.05),q=(.75,-1,.18),bq=(.6,1,.35))
_n=[0]
def shot(path=None):
    """render to png, return array top-down"""
    _n[0]+=1; p=path or f"{WORK}s{os.getpid()}.png"; bpy.context.scene.render.filepath=p; bpy.ops.render.render(write_still=True)
    im=bpy.data.images.load(p,check_existing=False); a=np.empty(len(im.pixels),dtype=np.float32); im.pixels.foreach_get(a); a=a.reshape(im.size[1],im.size[0],4)[::-1].copy(); bpy.data.images.remove(im); return a
def save(a,path):
    h,w=a.shape[:2]; im=bpy.data.images.new('o',w,h); im.pixels.foreach_set(a[::-1].astype(np.float32).ravel()); im.filepath_raw=path; im.file_format='PNG'; im.save(); bpy.data.images.remove(im)
def grid(L,cols):
    while len(L)%cols: L.append(np.ones_like(L[0])*.1)
    return np.concatenate([np.concatenate(L[i:i+cols],1) for i in range(0,len(L),cols)],0)
