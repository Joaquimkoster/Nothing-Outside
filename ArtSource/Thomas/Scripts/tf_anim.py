import os,bpy; TF=globals().get('TF') or os.environ.get('THOMAS_SCRIPTS') or bpy.path.abspath('//Scripts/')      # this folder: next to Thomas.blend
exec(open(TF+"tf_core.py").read())
import numpy as np
from math import radians as rad, pi, sin, cos
V=Vector
def Rx(a): return Matrix.Rotation(rad(a),3,'X')
def Ry(a): return Matrix.Rotation(rad(a),3,'Y')
def Rz(a): return Matrix.Rotation(rad(a),3,'Z')
_a=ARM(); BN=[b.name for b in _a.data.bones]
REST={b.name:b.matrix_local.copy() for b in _a.data.bones}; PAR={b.name:(b.parent.name if b.parent else None) for b in _a.data.bones}
HEAD={b.name:b.head_local.copy() for b in _a.data.bones}; TAIL={b.name:b.tail_local.copy() for b in _a.data.bones}
SG={'L':1,'R':-1}
# ---------- pose parameters (degrees / metres; world axes; -Y is forward) ----------
P0=dict(hip=(0,0,0), hrot=(0,0,0),       # hip offset, hip pitch(+fwd)/yaw/roll
  sp=(0,0,0),                            # spine pitch/yaw/roll, spread over 3 bones
  hd=(0,0,0),                            # head WORLD pitch/yaw/roll (stabilised)
  fL=(0,0,0,0,0,0), fR=(0,0,0,0,0,0),    # foot x,y,z(lift), pitch(+heel up), yaw out, toe bend release 0..1
  kL=(0,), kR=(0,),                      # knee out, degrees
  aL=(2,9,14,14,0), aR=(2,9,14,14,0),    # arm swing fwd, abduct, elbow flex, hinge inward, pronation
  sh=(0,0,0,0),                          # shoulder up L,R / forward L,R
  cL=(24,), cR=(24,),                    # finger curl
  wL=(0,), wR=(0,),                      # wrist flex
  iL=(0,.3,-.2,1,0,0), iR=(0,-.3,-.2,1,0,0)) # hand IK weight, x,y,z, hand pitch, elbow out
KEYS=sorted(P0); LEN={k:len(P0[k]) for k in KEYS}
def mk(base=None,**kw):
    d=dict(P0 if base is None else base); d.update(kw); return d
def vec(p): return np.array([x for k in KEYS for x in p[k]],float)
def unvec(v):
    d={};i=0
    for k in KEYS: d[k]=tuple(v[i:i+LEN[k]]); i+=LEN[k]
    return d
def mirror(p):
    q=dict(p); n=lambda t,idx:tuple(-x if i in idx else x for i,x in enumerate(t))
    q['hip']=n(p['hip'],(0,)); 
    for k in('hrot','sp','hd'): q[k]=n(p[k],(1,2))
    for a in 'fkacw': q[a+'L'],q[a+'R']=p[a+'R'],p[a+'L']
    q['fL']=n(p['fR'],(0,)); q['fR']=n(p['fL'],(0,))
    q['iL']=n(p['iR'],(1,)); q['iR']=n(p['iL'],(1,)); s=p['sh']; q['sh']=(s[1],s[0],s[3],s[2]); return q
def frame(y,f):
    y=y.normalized(); x=f.cross(y).normalized(); z=x.cross(y); return Matrix((x,y,z)).transposed()
def framex(y,x):
    y=y.normalized(); x=(x-y*x.dot(y)).normalized(); return Matrix((x,y,x.cross(y))).transposed()
FWD=V((0,-1,0))
def twobone(H,T,l1,l2,pole):
    d=T-H; D=min(d.length,(l1+l2)*0.9995); u=d.normalized(); T=H+u*D
    a=(l1*l1-l2*l2+D*D)/(2*D); h=math.sqrt(max(0,l1*l1-a*a)); p=(pole-u*pole.dot(u)).normalized()
    return H+u*a+p*h, T
BALL={s:V((TAIL['Foot_'+s].x,TAIL['Foot_'+s].y,0.0)) for s in 'LR'}
HEEL={s:V((HEAD['Foot_'+s].x,HEAD['Foot_'+s].y+0.052,0.0)) for s in 'LR'}
def foot_mat(s,f):
    x,y,z,pit,yaw,tb=f; an=HEAD['Foot_'+s]; piv=BALL[s] if pit>0 else HEEL[s]
    Z=Rz(yaw*SG[s]); R=Z@Rx(pit); ank=Rx(pit)@(an-piv)+piv
    ank=an*0+Z@(ank-an)+an if False else (Z@(ank-V((an.x,an.y,0)))+V((an.x,an.y,0)))
    return ank+V((x,y,z)),R,Z
def solve(p):
    """returns {bone: armature-space 4x4}"""
    M={'Root':REST['Root'].copy()}; D={}
    def put(n,R,h=None):
        if h is None:
            q=PAR[n]; h=M[q]@(REST[q].inverted()@HEAD[n])
        M[n]=Matrix.Translation(h)@(R@REST[n].to_3x3()).to_4x4(); D[n]=R
    hp,hy,hr=p['hrot']; RH=Rz(hy)@Ry(hr)@Rx(hp)
    put('Hips',RH,HEAD['Hips']+V(p['hip']))
    a,b,c=p['sp']; R=RH
    for n,f in(('Spine',.34),('Chest',.36),('UpperChest',.30)):
        R=Rz(b*f)@Ry(c*f)@R@Rx(a*f); put(n,R)
    RC=R; a,b,c=p['hd']; RHd=Rz(b)@Ry(c)@Rx(a)
    qn=RC.to_quaternion().slerp(RHd.to_quaternion(),0.45); put('Neck',qn.to_matrix()); put('Head',RHd)
    foot={}
    for s in 'LR':
        ank,RF,Z=foot_mat(s,p['f'+s]); q=PAR['UpperLeg_'+s]; H=M[q]@(REST[q].inverted()@HEAD['UpperLeg_'+s])
        l1=(TAIL['UpperLeg_'+s]-HEAD['UpperLeg_'+s]).length; l2=(TAIL['LowerLeg_'+s]-HEAD['LowerLeg_'+s]).length
        yaw=(p['f'+s][4]*0.7+p['k'+s][0])*SG[s]+hy*0.4; pole=Rz(yaw)@FWD
        # when the thigh is lifted the pole must not become parallel to it
        pole=(pole+V((0,0,0.35))).normalized() if (ank-H).normalized().dot(pole)>0.75 else pole
        K,T=twobone(H,ank,l1,l2,pole); hinge=pole.cross((ank-H).normalized()).normalized()   # knee axis: never flips, also with the knee above the hip
        for n,A,B in(('UpperLeg_'+s,H,K),('LowerLeg_'+s,K,T)):
            put(n,framex(B-A,hinge)@frame(TAIL[n]-HEAD[n],FWD).transposed(),A)
        put('Foot_'+s,RF,T); pit=p['f'+s][3]
        toe=max(0,pit)*(1-p['f'+s][5]); put('Toes_'+s,Z@Rx(pit-toe))
        foot[s]=(ank,RF,K,pole,(ank-H).length/(l1+l2))
    ctl={}
    for s in 'LR':
        g=SG[s]; up,fw=(p['sh'][0],p['sh'][2]) if s=='L' else (p['sh'][1],p['sh'][3])
        put('Shoulder_'+s,RC@Rz(-fw*g)@Ry(-up*g))
        q='Shoulder_'+s; H=M[q]@(REST[q].inverted()@HEAD['UpperArm_'+s])
        sw,ab,el,inn,pro=p['a'+s]
        # arms hang with gravity: only part of the torso lean is inherited
        RA=RC.to_quaternion().slerp(Rz(RC.to_euler('XYZ').z*180/pi).to_quaternion(),0.75).to_matrix()
        d=RA@Rx(-sw)@V((g*sin(rad(ab)),0,-cos(rad(ab))))
        f=(RA@Rx(-sw)@FWD); f=(f-d*f.dot(d)).normalized(); f=Matrix.Rotation(rad(-inn*g),3,-d)@f if False else (Matrix.Rotation(rad(inn*g),3,d)@f)
        l1=(TAIL['UpperArm_'+s]-HEAD['UpperArm_'+s]).length; l2=(TAIL['LowerArm_'+s]-HEAD['LowerArm_'+s]).length
        E_=H+d*l1; ld=d*cos(rad(el))+f*sin(rad(el)); W=E_+ld*l2
        w,ix,iy,iz,ipit,iel=p['i'+s]
        if w>1e-4:
            T=W.lerp(V((ix,iy,iz)),w); pol=(-f).lerp((V((g*(0.25+iel/60),0.55,-0.9))).normalized(),w)
            E_,W=twobone(H,T,l1,l2,pol); d=(E_-H).normalized(); ld=(W-E_).normalized()
            f2=(ld-d*ld.dot(d)); f=f2.normalized() if f2.length>1e-3 else f
        put('UpperArm_'+s,frame(d,f)@frame(TAIL['UpperArm_'+s]-HEAD['UpperArm_'+s],FWD).transposed(),H)
        fl=(f*ld.dot(d)-d*ld.dot(f)).normalized()     # stays on the same side when the elbow bends past 90 degrees
        put('LowerArm_'+s,frame(ld,Matrix.Rotation(rad(-pro*0.5*g),3,ld)@fl)@frame(TAIL['LowerArm_'+s]-HEAD['LowerArm_'+s],FWD).transposed(),E_)
        fh=Matrix.Rotation(rad(-pro*g),3,ld)@fl; hx=fh.cross(ld)
        hd=Matrix.Rotation(rad(p['w'+s][0]),3,hx)@ld; hf=Matrix.Rotation(rad(p['w'+s][0]),3,hx)@fh
        if w>1e-4 and abs(ipit)>0: hd=(hd.lerp(V((0,-cos(rad(ipit)),-sin(rad(ipit)))),w*0.75)).normalized()
        put('Hand_'+s,frame(hd,hf)@frame(TAIL['Hand_'+s]-HEAD['Hand_'+s],FWD).transposed(),W)
        # fingers
        n_rest=(Matrix.Rotation(rad(-43*g),3,'Y')@V((-g,0,0))).normalized(); RHn=D['Hand_'+s]; c=p['c'+s][0]
        for fi,(fg,k) in enumerate((('Index',.82),('Middle',1.0),('Ring',1.1),('Little',1.2))):
            ax=(TAIL[f'{fg}_01_{s}']-HEAD[f'{fg}_01_{s}']).normalized().cross(n_rest).normalized(); t=0
            for i,m in((1,.75),(2,1.1),(3,.7)):
                t+=c*k*m; put(f'{fg}_0{i}_{s}',RHn@Matrix.Rotation(rad(t),3,ax))
        ax=(TAIL[f'Thumb_01_{s}']-HEAD[f'Thumb_01_{s}']).normalized().cross(n_rest).normalized(); t=0
        for i,m in((1,.15),(2,.45),(3,.5)):
            t+=c*m; put(f'Thumb_0{i}_{s}',RHn@Matrix.Rotation(rad(t),3,ax))
        ctl['IK_Hand_'+s]=Matrix.Translation(W)@(D['Hand_'+s]@REST['IK_Hand_'+s].to_3x3()).to_4x4()
        eo=f*-1; ctl['IK_Elbow_'+s]=Matrix.Translation(E_+eo*0.30)@REST['IK_Elbow_'+s].to_3x3().to_4x4()
        ank,RF,K,pole,_=foot[s]
        ctl['IK_Foot_'+s]=Matrix.Translation(ank)@(RF@REST['IK_Foot_'+s].to_3x3()).to_4x4()
        ctl['IK_Knee_'+s]=Matrix.Translation(K+pole*0.30)@REST['IK_Knee_'+s].to_3x3().to_4x4()
    M.update(ctl); return M,{s:foot[s][4] for s in 'LR'}
def basis(M):
    out={}
    for n in BN:
        q=PAR[n]
        L=REST[n] if q is None else M[q]@REST[q].inverted()@REST[n]
        out[n]=L.inverted()@M[n]
    return out
# ---------- curves ----------
def pchip(xs,ys,x,periodic=False):
    xs=list(xs); ys=[np.asarray(y,float) for y in ys]
    if periodic:
        T=xs[-1]-xs[0]; xs=[xs[-3]-T,xs[-2]-T]+xs+[xs[1]+T,xs[2]+T]; ys=[ys[-3],ys[-2]]+ys+[ys[1],ys[2]]
    n=len(xs); h=[xs[i+1]-xs[i] for i in range(n-1)]; d=[(ys[i+1]-ys[i])/h[i] for i in range(n-1)]
    m=[np.zeros_like(ys[0])]*n
    for i in range(1,n-1):
        w1=2*h[i]+h[i-1]; w2=h[i]+2*h[i-1]; ok=(d[i-1]*d[i])>1e-15
        with np.errstate(divide='ignore',invalid='ignore'): v=(w1+w2)/(w1/d[i-1]+w2/d[i])
        m[i]=np.where(ok,v,0.0)
    i=max(0,min(n-2,int(np.searchsorted(xs,x,side='right'))-1)); t=(x-xs[i])/h[i]; t=max(0,min(1,t))
    return (2*t**3-3*t*t+1)*ys[i]+(t**3-2*t*t+t)*h[i]*m[i]+(-2*t**3+3*t*t)*ys[i+1]+(t**3-t*t)*h[i]*m[i+1]
def tab(pts,x,per=True):
    return float(pchip([a for a,_ in pts],[np.array([b]) for _,b in pts],x%1.0 if per else x,per)[0])
def write(name,poses,loop,step):
    """poses[i] = pose at frame i+1"""
    old=bpy.data.actions.get(name)
    if old: bpy.data.actions.remove(old)
    a=bpy.data.actions.new(name); a.use_fake_user=True; ob=ARM(); ob.animation_data.action=a
    if a.slots: ob.animation_data.action_slot=a.slots[0]
    N=len(poses); fr=sorted(set(list(range(0,N,step))+[N-1])); B=[]
    for i in fr: B.append(basis(solve(poses[i])[0]))
    ext=max(max(solve(q)[1].values()) for q in poses)
    if not a.slots:
        ob.pose.bones['Hips'].keyframe_insert('location',frame=1)
    slot=ob.animation_data.action_slot or a.slots[0]
    from bpy_extras import anim_utils
    cb=anim_utils.action_ensure_channelbag_for_slot(a,slot)
    for fc in list(cb.fcurves): cb.fcurves.remove(fc)
    def curve(path,i,vals,grp):
        fc=cb.fcurves.new(path,index=i,group_name=grp); fc.keyframe_points.add(len(fr))
        for k,(f,v) in enumerate(zip(fr,vals)):
            kp=fc.keyframe_points[k]; kp.co=(f+1,v); kp.interpolation='BEZIER'; kp.handle_left_type=kp.handle_right_type='AUTO_CLAMPED' if not loop else 'AUTO'
        if loop: fc.modifiers.new('CYCLES')
        fc.update()
    for n in BN:
        qs=[];prev=None
        for b in B:
            q=b[n].to_quaternion()
            if prev and prev.dot(q)<0: q=-q
            qs.append(q);prev=q
        for i in range(4): 
            vals=[q[i] for q in qs]
            if n=='Root': vals=[1.0 if i==0 else 0.0]*len(fr)
            curve(f'pose.bones["{n}"].rotation_quaternion',i,vals,n)
        if n=='Hips' or n.startswith('IK_') or n=='Root':
            for i in range(3): curve(f'pose.bones["{n}"].location',i,[b[n].translation[i] for b in B],n)
    a.use_frame_range=True; a.frame_start=1; a.frame_end=N; a.use_cyclic=loop; a['loop']=loop; a['frame_range']=(1,N)
    return dict(name=name,frames=N,ext=round(ext,3),keys=len(fr))
