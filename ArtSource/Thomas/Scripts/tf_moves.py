import os,bpy; TF=globals().get('TF') or os.environ.get('THOMAS_SCRIPTS') or bpy.path.abspath('//Scripts/')      # this folder: next to Thomas.blend
# locomotion in 8 directions for walking, running and crouching, plus the fall. build_moves() rewrites these actions in the open file.
# Every clip stores its true ground speed (action['naturalSpeed']); Unity plays it at  controller speed / naturalSpeed, so planted feet stay still.
exec(open(TF+"tf_clips.py").read())
def warp(T,old,new):
    """tables were drawn for one stance share; stretch them to another"""
    return [(p*new/old if p<=old else new+(p-old)*(1-new)/(1-old),v) for p,v in T]
F_PIT=[(0,-19),(.07,-4),(.12,0),(.33,0),(.44,13),(.60,50),(.68,53),(.80,14),(.90,-12),(1,-19)]
F_LIFT=[(0,0),(.12,0),(.4,0),(.60,0),(.70,.035),(.80,.034),(.90,.018),(1,0)]
F_TOE=[(0,0),(.55,0),(.66,.6),(.8,1),(.95,1),(1,0)]
B_PIT=[(0,30),(.08,17),(.18,0),(.40,0),(.56,-3),(.64,-8),(.72,2),(.86,20),(1,30)]
B_LIFT=[(0,0),(.2,0),(.5,0),(.64,0),(.76,.050),(.88,.036),(1,0)]
B_TOE=[(0,0),(.2,0),(.6,0),(.8,.6),(1,0)]
def m_walk(N=28,speed=2.0,duty=.52):
    G=gait(N,speed,duty,.41,warp(F_PIT,.6,duty),warp(F_LIFT,.6,duty),warp(F_TOE,.6,duty),.032,5); out=[]
    for i in range(N+1):
        x=i/N
        out.append(mk(hip=(.018*C(x-.28),0.004*C(2*x-.1),.02*C(2*x-.58)),hrot=(4,-6*C(x-.01),-2.4*C(x-.17)),
          sp=(4.5+.8*C(2*x-.1),11*C(x-.05),2.2*C(x-.19)),hd=(4,0.8*C(x-.05),0),fL=G[i]['L'],fR=G[i]['R'],kL=(1,),kR=(1,),
          aL=(1-21*C(x-.05),12,24+10*max(0,-C(x-.10)),13,14),aR=(1+21*C(x-.05),12,25+10*max(0,C(x-.10)),13,14),
          sh=(-2,-2,3-2.5*C(x),3+2.5*C(x)),cL=(32,),cR=(34,),wL=(5+3*C(x-.2),),wR=(5-3*C(x-.2),)))
    return fitbob(out,.992,.024)
def m_walkback(N=26,speed=1.9,duty=.52,lean=0,lift=1.0,arm=9):
    G=gait(N,speed,duty,.44,warp(B_PIT,.64,duty),[(p,v*lift) for p,v in warp(B_LIFT,.64,duty)],warp(B_TOE,.64,duty),.026,6,sgn=-1); out=[]
    for i in range(N+1):
        x=i/N
        out.append(mk(hip=(.020*C(x-.32),.018,.010*C(2*x-.62)),hrot=(6+lean,3.5*C(x),-2*C(x-.18)),sp=(7+lean,-6.5*C(x-.04),2*C(x-.2)),
          hd=(5,-.6*C(x),0),fL=G[i]['L'],fR=G[i]['R'],kL=(3,),kR=(3,),
          aL=(2+arm*C(x-.06),14,32+lean*3+4*C(x-.1),18,10),aR=(3-arm*C(x-.06),14,34+lean*3-4*C(x-.1),18,10),sh=(-1,-1,3,3),cL=(32,),cR=(34,),wL=(3,),wR=(3,)))
    return fitbob(out,.985,.018)
R_PIT=[(0,-9),(.05,0),(.15,0),(.24,18),(.36,56),(.46,80),(.60,68),(.76,16),(.90,-10),(1,-9)]
R_LIFT=[(0,0),(.1,0),(.3,0),(.36,.0),(.46,.12),(.58,.215),(.72,.155),(.86,.065),(1,0)]
R_TOE=[(0,0),(.3,0),(.42,.7),(.6,1),(.9,1),(1,0)]
def m_run(N=20,speed=4.1,duty=.32):
    G=gait(N,speed,duty,.37,warp(R_PIT,.36,duty),warp(R_LIFT,.36,duty),warp(R_TOE,.36,duty),.045,3); out=[]
    for i in range(N+1):
        x=i/N; c=C(x-.04)
        out.append(mk(hip=(.012*C(x-.18),0,.030*C(2*x-.82)),hrot=(8,-7*C(x-.02),-3*C(x-.14)),sp=(8+1.2*C(2*x-.2),13*C(x-.05),2.5*C(x-.16)),
          hd=(6,1.2*C(x),0),fL=G[i]['L'],fR=G[i]['R'],kL=(1,),kR=(1,),
          aL=(-4-33*c,RUNARM[0]+2+RUNARM[1]*c,78-12*c,RUNARM[2]-RUNARM[3]*c,12),aR=(-4+33*c,RUNARM[0]+3-RUNARM[1]*c,80+12*c,RUNARM[2]+RUNARM[3]*c,12),sh=(1,1,2-4*c,2+4*c),cL=(48,),cR=(50,),wL=(2,),wR=(2,)))
    return fit(out,.988)[0]
def m_crouch(N=36,speed=.9,duty=.64):
    PIT=[(0,-7),(.08,0),(.30,0),(.48,18),(.66,40),(.76,40),(.88,8),(1,-7)]; LIFT=[(0,0),(.1,0),(.5,0),(.66,0),(.78,.055),(.90,.034),(1,0)]; TOE=[(0,0),(.6,0),(.78,.6),(.95,.6),(1,0)]
    return crouched(N,gait(N,speed,duty,.36,warp(PIT,.66,duty),warp(LIFT,.66,duty),warp(TOE,.66,duty),.018,6,yoff=.05),1)
def m_crouchback(N=36,speed=.85,duty=.64):
    PIT=[(0,34),(.08,22),(.20,8),(.42,4),(.56,2),(.64,0),(.74,10),(.86,26),(1,34)]; LIFT=[(0,0),(.5,0),(.64,0),(.76,.050),(.88,.036),(1,0)]; TOE=[(0,0),(.6,0),(.8,.5),(1,0)]
    return crouched(N,gait(N,speed,duty,.36,PIT,LIFT,TOE,.018,6,sgn=-1,yoff=.09),-1)
def crouched(N,G,d):
    out=[]
    for i in range(N+1):
        x=i/N
        out.append(mk(CROUCH,hip=(.020*C(x-.33),CROUCH['hip'][1]-.070,CROUCH['hip'][2]+.007*C(2*x-.62)),hrot=(17,-5*d*C(x-.02),-2*C(x-.2)),
          sp=(20,8*d*C(x-.05),1.8*C(x-.2)),hd=(7,.6*C(x),0),fL=G[i]['L'],fR=G[i]['R'],kL=(3,),kR=(3,),
          aL=(1-6*d*C(x-.06),15,101-4*C(x-.1),15+5*C(x-.05),14),aR=(1+6*d*C(x-.06),15,102+4*C(x-.1),15-5*C(x-.05),14),cL=(46,),cR=(48,),wL=(4,),wR=(4,)))
    return out
def turned(poses,travel,hips,chest,toes=None,mx=.99):
    """same steps in another direction: legs and pelvis turn, the chest turns less, the head keeps looking ahead (degrees, + = left)"""
    toes=travel if toes is None else toes; Z=Rz(travel); c=V((0,HEAD['Hips'].y,0)); out=[]
    for p in poses:
        q=dict(p); h=Z@V(p['hip']); q['hip']=tuple(h); a,b,r=p['hrot']; q['hrot']=(a,b+hips,r); a,b,r=p['sp']; q['sp']=(a,b+chest-hips,r)
        for s in 'LR':
            x,y,z,pit,yaw,tb=p['f'+s]; an=HEAD['Foot_'+s]; R=V((an.x,an.y,0)); o=Z@(R+V((x,y,0))-c)+c-R; q['f'+s]=(o.x,o.y,z,pit,yaw+toes*SG[s],tb)
        out.append(q)
    e=max(max(solve(p)[1].values()) for p in out)
    if e>mx:
        for _ in range(60):
            out=[add(p,hip=(0,0,-.003)) for p in out]
            if max(max(solve(p)[1].values()) for p in out)<=mx: break
    return out
def other_side(P):
    """mirrored, half a cycle later: the left foot still lands at frame 1, so clips blend in step"""
    N=len(P)-1; h=N//2; M=[mirror(p) for p in P[:-1]]; M=M[h:]+M[:h]; return M+[M[0]]
def fall(N=30):
    base=mk(AIR,hip=(0,0,-.01),hrot=(7,0,0),sp=(9,0,0),hd=(12,0,0),fL=(.03,-.14,.24,14,8,.5),fR=(-.02,.13,.12,34,10,.5),aL=(22,52,48,6,6),aR=(16,56,44,6,6),sh=(7,7,2,2),cL=(12,),cR=(12,)); out=[]
    for i in range(N+1):
        a=2*pi*i/N; s,c=sin(a),cos(a)
        out.append(add(base,fL=(0,.06*s,.025*c,6*s,0,0),fR=(0,-.06*s,-.025*c,-6*s,0,0),aL=(16*c,9*s,8*s,0,0),aR=(-16*c,-9*s,8*c,0,0),sp=(1.5*s,3*c,2*s),hrot=(0,-2*c,0)))
    return out
MOVES={}
def build_moves(only=None):
    KIND=dict(Walk=(m_walk(),2.0,m_walkback(),1.9),Run=(m_run(),4.1,m_walkback(18,3.5,.38,lean=5,lift=1.7,arm=16),3.5),Crouch=(m_crouch(),.9,m_crouchback(),.85))
    PT=dict(Walk='Andar',Run='Correr',Crouch='Andar agachado'); res=[]
    for k,(f,vf,b,vb) in KIND.items():
        t=.8 if k=='Crouch' else 1; r=lambda p,tr,h,c,toe=None:turned(p,tr,h*t,c*t,toe,.99)
        L=[('Forward',f,vf,0,'para frente'),('Backward',b,vb,180,'para trás'),('ForwardLeft',r(f,45,36,12),vf,45,'na diagonal, frente e esquerda'),('StrafeLeft',r(f,90,58,20,78),vf,90,'para a esquerda'),('BackwardLeft',r(b,-45,-34,-10),vb,135,'na diagonal, trás e esquerda')]
        for n,p,v,d,pu in list(L):
            if n.endswith('Left'): L.append((n[:-4]+'Right',other_side(p),v,-d,pu.replace('esquerda','direita')))
        for n,p,v,d,pu in L:
            name='Crouch_Walk' if (k,n)==('Crouch','Forward') else k+'_'+n; i=write(name,p,True,1); a=bpy.data.actions[name]; a['naturalSpeed']=v; a['direction']=d; a['purpose']=PT[k]+' '+pu; res.append(i)
    i=write('Fall_Loop',fall(),True,1); bpy.data.actions['Fall_Loop']['purpose']='Cair (sem pulo ou de muito alto)'; res.append(i); return res
