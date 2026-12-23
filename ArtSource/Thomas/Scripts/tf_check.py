import os,bpy; TF=globals().get('TF') or os.environ.get('THOMAS_SCRIPTS') or bpy.path.abspath('//Scripts/')      # this folder: next to Thomas.blend
exec(open(TF+"tf_view.py").read())
import numpy as np
CLIPS=["Idle","Walk_Forward","Walk_Backward","Run_Forward","Crouch_Enter","Crouch_Idle","Crouch_Walk","Crouch_Exit","Jump_Start","Jump_Airborne","Jump_Land"]
# a new clip only needs its action to have the custom property 'loop' (true/false); SRC_ = temporary, made by job_export
CLIPS+=sorted(a.name for a in bpy.data.actions if 'loop' in a.keys() and not a.name.startswith('SRC_') and a.name not in CLIPS)
VEL=dict(Walk_Forward=(0,1.4),Walk_Backward=(0,-.85),Run_Forward=(0,3.4),Crouch_Walk=(0,.72))
for _a in bpy.data.actions:      # clips from tf_moves carry their own speed and direction (degrees, + = left)
    if 'direction' in _a.keys(): _d=math.radians(_a['direction']); VEL[_a.name]=(-_a['naturalSpeed']*math.sin(_d),_a['naturalSpeed']*math.cos(_d))
def boots_z():
    dg=bpy.context.evaluated_depsgraph_get(); o=O('Thomas_Boots_Leather').evaluated_get(dg); me=o.to_mesh(); n=len(me.vertices); a=np.empty(n*3); me.vertices.foreach_get('co',a); o.to_mesh_clear(); return a.reshape(-1,3)
def check(n):
    play(n); N=int(bpy.data.actions[n].frame_range[1]); sc=bpy.context.scene; Z=[];Pp=[]
    for f in range(1,N+1):
        sc.frame_set(f); a=boots_z(); Z.append(a[:,2].min()); Pp.append(a)
    Pp=np.array(Pp); v=np.array(VEL.get(n,(0,0)))/30; sl=[]
    for i in range(1,N):
        low=(Pp[i,:,2]<.006)&(Pp[i-1,:,2]<.006)
        # planted = the lowest patch of each boot
        for side in (Pp[0,:,0]>0,Pp[0,:,0]<0):
            q=low&side
            if q.sum()>3: sl.append(np.median(np.linalg.norm((Pp[i]-Pp[i-1])[q][:,:2]-v,axis=1)))
    b=ARM().pose.bones; h=(ARM().matrix_world@b['Head'].head).z
    return n,N,'minZ mm %.0f..%.0f'%(min(Z)*1000,max(Z)*1000),'slide mm/frame med %.1f max %.1f'%((np.median(sl)*1000,max(sl)*1000) if sl else (0,0))
