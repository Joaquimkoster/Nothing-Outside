import os,bpy; TF=globals().get('TF') or os.environ.get('THOMAS_SCRIPTS') or bpy.path.abspath('//Scripts/')      # this folder: next to Thomas.blend
exec(open(TF+"tf_anim.py").read())
INFO={}
HIPZ=lambda: None
# ---- reference stances -------------------------------------------------------
STAND=mk(hip=(0.014,0.004,-0.0085),hrot=(1,2,1.6),sp=(3,-1,-2.0),hd=(3,0,0),
  fL=(-0.012,0.012,0,0,6,0),fR=(0.0,-0.035,0,0,10,0),kL=(1,),kR=(4,),
  aL=(1,8,13,18,12),aR=(4,9,17,20,14),sh=(-3,-4,3,3),cL=(24,),cR=(28,),wL=(4,),wR=(6,))
CROUCH=mk(hip=(0.004,0.215,-0.405),hrot=(17,3,0),sp=(20,-3,0),hd=(7,0,0),
  fL=(-0.012,0.012,0,0,6,0),fR=(-0.005,0.255,0,24,9,0),kL=(3,),kR=(5,),
  aL=(20,9,48,24,14),aR=(12,10,42,24,14),sh=(-2,-2,6,6),cL=(30,),cR=(32,),wL=(4,),wR=(4,))
AIR=mk(hip=(0,0.0,-0.01),hrot=(3,0,0),sp=(5,0,0),hd=(4,0,0),
  fL=(-0.015,-0.045,0.085,12,5,.6),fR=(0.0,0.05,0.045,22,8,.6),kL=(2,),kR=(3,),
  aL=(12,18,34,14,8),aR=(6,20,32,14,8),sh=(2,2,1,1),cL=(20,),cR=(20,))
add=lambda p,**k: mk(p,**{n:tuple(a+b for a,b in zip(p[n],v)) for n,v in k.items()})
def keyed(ks,N,loop=False):
    xs=[f-1 for f,_ in ks]; ys=[vec(p) for _,p in ks]
    return [unvec(pchip(xs,ys,i,loop)) for i in range(N)]
def lag(v,ph): return v
# ---- idles: breathing + slow weight drift, all periodic ----------------------
def idle(base,N,breaths,amp=1.0,sway=1.0,look=1.0):
    out=[]
    for i in range(N+1):
        t=2*pi*i/N; b=lambda d=0:(1-cos(breaths*t-d))/2   # 0..1 inhale
        w=sin(t); w2=sin(2*t)*0.35
        p=add(base,hip=(0.007*sway*(cos(t)-1)/1,0.003*sway*w,-0.0025*b(.5)*amp),hrot=(0,0.5*sway*w,0.5*sway*(cos(t)-1)),
          sp=(-1.5*amp*b(),-0.6*sway*w,-0.55*sway*(cos(t)-1)),hd=(-0.5*amp*b(.6)+0.5*look*sin(t+.8)-0.5*look*sin(.8),1.6*look*(w+w2),0),
          sh=(1.7*amp*b(.25),1.6*amp*b(.35),.5*amp*b(),.5*amp*b()),
          aL=(0.7*(w)-.4*b(),.8*amp*b(.3),1.2*b(.6),0,0),aR=(-0.5*w-.3*b(),.7*amp*b(.4),1.0*b(.8),0,0),cL=(1.5*b(1),),cR=(1.2*b(1.3),))
        out.append(p)
    # remove the t=0 offset so frame 1 is exactly the base stance
    v0=vec(out[0])-vec(base); return [unvec(vec(q)-v0) for q in out]
# ---- locomotion ----------------------------------------------------------------
def swing_y(u,A,B,vel,dur):
    """from A to B while matching ground speed at both ends (u 0..1)"""
    m=vel*dur; m0=m*0.55; m1=m*0.35
    return (2*u**3-3*u*u+1)*A+(u**3-2*u*u+u)*m0+(-2*u**3+3*u*u)*B+(u**3-u*u)*m1
def gait(N,speed,duty,front,PIT,LIFT,TOE,wid,yaw,off=0.5,sgn=1,yoff=0):
    """sgn=1: walking forward (stance foot travels +Y). front = |y| at contact"""
    T=N/30; st=speed*T*duty; res=[]
    for i in range(N+1):
        d={}
        for s,o in(('L',0),('R',off)):
            ph=(i/N+o)%1.0
            if ph<duty: y=-front+st*ph/duty
            else: y=swing_y((ph-duty)/(1-duty),-front+st,-front,speed,T*(1-duty))
            pt=tab(PIT,ph); tb=tab(TOE,ph) if ph>duty else 0.0; tb*=min(1,(ph-duty)/.10) if ph>duty else 1
            z=tab(LIFT,ph); need=.130*sin(rad(max(0,pt)*tb))+.010*min(1,max(0,(ph-duty)/.12),(1-ph)/.12) if ph>duty else 0
            d[s]=(-wid,sgn*y+yoff,max(z,need),pt,yaw,tb)
        res.append(d)
    return res
def fit(poses,mx=0.992,drop=None):
    """largest constant hip height that keeps every leg under the extension limit, then smooth residual"""
    lo,hi=-0.35,0.03
    for _ in range(18):
        m=(lo+hi)/2; e=max(max(solve(add(p,hip=(0,0,m)))[1].values()) for p in poses)
        if e>mx: hi=m
        else: lo=m
    return [add(p,hip=(0,0,lo)) for p in poses],lo
C=lambda x:cos(2*pi*x)
def fitbob(poses,mx=.993,amax=.026):
    """replace the vertical bob by the best mean + 2nd harmonic that never overextends a leg"""
    N=len(poses)-1; lim=[]
    ps=[mk(p,hip=(p['hip'][0],p['hip'][1],0)) for p in poses]
    for p in ps:
        lo,hi=-.35,.06
        for _ in range(16):
            m=(lo+hi)/2
            if max(solve(add(p,hip=(0,0,m)))[1].values())>mx: hi=m
            else: lo=m
        lim.append(lo)
    best=None
    for A in [amax*k/10 for k in range(4,11)]:
        for f in range(40):
            m=min(lim[i]-A*C(2*i/N-f/40) for i in range(N))
            m=min(m,-.012-A)
            if best is None or m+.25*A>best[0]: best=(m+.25*A,m,A,f/40)
    _,m,A,f=best; print('bob',round(m,3),round(A,3),round(f/2,2))
    return [add(p,hip=(0,0,m+A*C(2*i/N-f))) for i,p in enumerate(ps)]
def walk_forward(N=30,speed=1.4,duty=.60):
    PIT=[(0,-19),(.07,-4),(.12,0),(.33,0),(.44,13),(.60,50),(.68,53),(.80,14),(.90,-12),(1,-19)]
    LIFT=[(0,0),(.12,0),(.4,0),(.60,0),(.70,.025),(.80,.022),(.90,.014),(1,0)]
    TOE=[(0,0),(.55,0),(.66,.6),(.8,1),(.95,1),(1,0)]
    G=gait(N,speed,duty,.345,PIT,LIFT,TOE,.030,5); out=[]
    for i in range(N+1):
        x=i/N; c=C(x-.03)
        aL=-c; aR=c
        out.append(mk(hip=(.020*C(x-.30),0.004*C(2*x-.1),.017*C(2*x-.58)),hrot=(3,-5*C(x-.01),-2.4*C(x-.17)),
          sp=(3.5+.8*C(2*x-.1),9.0*C(x-.05),2.2*C(x-.19)),hd=(4,0.8*C(x-.05),0),fL=G[i]['L'],fR=G[i]['R'],kL=(1,),kR=(1,),
          aL=(1+15*-C(x-.05),11.5,15+7*max(0,-C(x-.10))+2,13,14),aR=(1+14*C(x-.05),11.5,16+7*max(0,C(x-.10))+2,13,14),
          sh=(-3,-3,3-2*C(x),3+2*C(x)),cL=(28,),cR=(30,),wL=(5+3*C(x-.2),),wR=(5-3*C(x-.2),)))
    return fitbob(out)
def walk_backward(N=36,speed=.85,duty=.64):
    # contact on the ball of the foot, weight rolls back to the heel, the toe leaves last-but-low
    PIT=[(0,30),(.08,17),(.18,0),(.40,0),(.56,-3),(.64,-8),(.72,2),(.86,20),(1,30)]
    LIFT=[(0,0),(.2,0),(.5,0),(.64,0),(.76,.045),(.88,.030),(1,0)]
    TOE=[(0,0),(.2,0),(.6,0),(.8,.6),(1,0)]
    G=gait(N,speed,duty,.40,PIT,LIFT,TOE,.018,7,sgn=-1); out=[]
    for i in range(N+1):
        x=i/N
        out.append(mk(hip=(.024*C(x-.32),.018,.010*C(2*x-.62)),hrot=(5,3.5*C(x),-2*C(x-.18)),sp=(6,-5.5*C(x-.04),2*C(x-.2)),
          hd=(5,-.6*C(x),0),fL=G[i]['L'],fR=G[i]['R'],kL=(3,),kR=(3,),
          aL=(2+7*C(x-.06),11,22+3*C(x-.1),18,10),aR=(3-7*C(x-.06),12,24-3*C(x-.1),18,10),sh=(-2,-2,3,3),cL=(28,),cR=(30,),wL=(3,),wR=(3,)))
    return fitbob(out,.985,.018)
RUNARM=(15,3,9,13)   # abduction mean/swing, forearm inward mean/swing: the hand clears the hip on the back swing
def run_forward(N=21,speed=3.4,duty=.36):
    PIT=[(0,-9),(.05,0),(.15,0),(.24,18),(.36,56),(.46,80),(.60,68),(.76,16),(.90,-10),(1,-9)]
    LIFT=[(0,0),(.1,0),(.3,0),(.36,.0),(.46,.12),(.58,.215),(.72,.155),(.86,.065),(1,0)]
    TOE=[(0,0),(.3,0),(.42,.7),(.6,1),(.9,1),(1,0)]
    G=gait(N,speed,duty,.335,PIT,LIFT,TOE,.045,3); out=[]
    for i in range(N+1):
        x=i/N; c=C(x-.04)
        out.append(mk(hip=(.012*C(x-.18),0,.030*C(2*x-.86)),hrot=(8,-7*C(x-.02),-3*C(x-.14)),sp=(8+1.2*C(2*x-.2),13*C(x-.05),2.5*C(x-.16)),
          hd=(6,1.2*C(x),0),fL=G[i]['L'],fR=G[i]['R'],kL=(1,),kR=(1,),
          aL=(-4-31*c,RUNARM[0]+RUNARM[1]*c,78-12*c,RUNARM[2]-RUNARM[3]*c,12),aR=(-4+31*c,RUNARM[0]+1-RUNARM[1]*c,80+12*c,RUNARM[2]+RUNARM[3]*c,12),sh=(1,1,2-4*c,2+4*c),cL=(48,),cR=(50,),wL=(2,),wR=(2,)))
    # the airborne swing leg may stay straight-ish, only limit stance extension
    return fit(out,.988)[0]
def crouch_walk(N=40,speed=.72,duty=.66):
    PIT=[(0,-7),(.08,0),(.30,0),(.48,18),(.66,40),(.76,40),(.88,8),(1,-7)]
    LIFT=[(0,0),(.1,0),(.5,0),(.66,0),(.78,.050),(.90,.030),(1,0)]
    TOE=[(0,0),(.6,0),(.78,.6),(.95,.6),(1,0)]
    G=gait(N,speed,duty,.335,PIT,LIFT,TOE,.018,6,yoff=.05); out=[]
    for i in range(N+1):
        x=i/N
        out.append(mk(CROUCH,hip=(.022*C(x-.33),CROUCH['hip'][1]-.070,CROUCH['hip'][2]+.007*C(2*x-.62)),hrot=(17,-5*C(x-.02),-2*C(x-.2)),
          sp=(20,8*C(x-.05),1.8*C(x-.2)),hd=(7,.6*C(x),0),fL=G[i]['L'],fR=G[i]['R'],kL=(3,),kR=(3,),
          aL=(1-6*C(x-.06),15,101-4*C(x-.1),15+5*C(x-.05),14),aR=(1+6*C(x-.06),15,102+4*C(x-.1),15-5*C(x-.05),14),cL=(46,),cR=(48,),wL=(4,),wR=(4,)))
    return out
# ---- one-shots ------------------------------------------------------------------
def one_shots():
    S=STAND;K=CROUCH;c={}
    lf=lambda p,**k: mk(p,**k)
    mid=lambda a,b,t: unvec(vec(a)*(1-t)+vec(b)*t)
    E1=lf(add(mid(S,K,.30),sp=(3,0,0),aL=(0,3,0,-3,0),aR=(4,8,8,-10,0)),fL=S['fL'],fR=(0,.07,.050,16,10,.3)); E2=lf(add(mid(S,K,.80),sp=(2,0,0)),fL=S['fL'],fR=(-.004,.245,.012,26,9,0))
    c['Crouch_Enter']=(keyed([(1,S),(7,E1),(12,E2),(18,K)],18),False,1)
    X1=lf(add(mid(K,S,.16),hrot=(5,0,0),sp=(3,0,0)),fL=S['fL'],fR=(-.005,.250,.004,34,9,0)); X2=lf(add(mid(K,S,.74),hrot=(4,0,0),sp=(2,0,0),aL=(0,3,0,-3,0),aR=(4,8,8,-10,0)),fL=S['fL'],fR=(0,.05,.045,10,10,.3))
    c['Crouch_Exit']=(keyed([(1,K),(5,X1),(12,X2),(18,S)],18),False,1)
    dip=lf(S,hip=(.004,.055,-.135),hrot=(14,0,0),sp=(12,0,0),hd=(6,0,0),aL=(-24,13,24,14,8),aR=(-22,14,26,14,8),sh=(-2,-2,0,0))
    toe=lf(S,hip=(0,-.03,.045),hrot=(2,0,0),sp=(0,0,0),hd=(1,0,0),fL=(-.012,.012,0,30,6,0),fR=(0,-.03,0,30,9,0),aL=(34,18,48,14,8),aR=(30,19,46,14,8),sh=(4,4,3,3))
    c['Jump_Start']=(keyed([(1,S),(4,dip),(7,toe),(10,AIR)],10),False,1)
    A2=add(AIR,fL=(0,-.012,.018,3,0,0),fR=(0,.010,-.012,-3,0,0),aL=(4,5,-4,0,0),aR=(5,5,-5,0,0),sp=(1.5,0,0))
    c['Jump_Airborne']=(keyed([(1,AIR),(13,A2),(25,AIR)],25,True),True,3)
    pre=lf(AIR,hip=(0,0,-.012),fL=(-.012,.005,.035,6,6,.3),fR=(0,-.025,.030,8,9,.3),aL=(14,22,32,12,8),aR=(10,23,30,12,8))
    hit=lf(S,hip=(.004,.03,-.085),hrot=(8,0,0),sp=(8,0,0),hd=(7,0,0),aL=(8,20,30,14,8),aR=(8,21,30,14,8),fL=S['fL'],fR=S['fR'])
    low=lf(hit,hip=(.006,.085,-.205),hrot=(17,0,0),sp=(15,0,0),hd=(9,0,0),aL=(16,14,36,18,10),aR=(15,15,38,18,10),sh=(-5,-5,3,3))
    rec=lf(hit,hip=(.010,.03,-.065),hrot=(6,0,0),sp=(7,0,0),hd=(4,0,0),aL=(6,10,20,18,12),aR=(8,11,22,20,14),fL=S['fL'],fR=S['fR'])
    c['Jump_Land']=(keyed([(1,AIR),(3,pre),(5,hit),(9,low),(16,rec),(24,S)],24),False,1)
    return c
# hip pitch pushes thigh joints: calibrate crouch/sit so nothing overextends
def build_all():
    res=[]; P={}
    P['Idle']=(idle(STAND,180,2),True,6); P['Crouch_Idle']=(idle(CROUCH,150,2,.9,.6,1.2),True,6)
    P['Walk_Forward']=(walk_forward(),True,1); P['Walk_Backward']=(walk_backward(),True,1)
    P['Run_Forward']=(run_forward(),True,1); P['Crouch_Walk']=(crouch_walk(),True,1); P.update(one_shots())
    for n,(ps,l,st) in P.items(): res.append(write(n,ps,l,st))
    return res,P
SPEED=dict(Walk_Forward=1.4,Walk_Backward=.85,Run_Forward=3.4,Crouch_Walk=.72)
