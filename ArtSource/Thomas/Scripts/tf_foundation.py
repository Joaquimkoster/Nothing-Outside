"""Character foundation: contracts every current and future Thomas mesh must follow, with the tools to apply and check them.
In Blender's Python console:
  import sys, bpy; sys.path.insert(0, bpy.path.abspath('//Scripts')); from tf_foundation import *
  prepare_mesh('Thomas_Hair_Long')                          UV channels + body-part ids for a new mesh
  transfer_shape('Thomas_Body', 'Body_WeightLoss', garments())   copy a body shape key to the clothes (same for head -> beard)
  validate()                                                prints the problems; True = ok
"""
import bmesh, json
from collections import defaultdict
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from tf_core import *
UV=[c['name'] for c in CHAR['uvChannels']]          # Unity: uv0, uv1, uv2
PARTS=CHAR['bodyParts']      # ids are permanent: append only, never renumber (max 32). Stored in UVRegion.v = (id+0.5)/32
CONTROL=('IK_',)
def garments(): return [O(n) for n in CLOTHES if n in bpy.data.objects]
def meshes(): return [o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('Thomas_')]

def body_part(o,p,names):
    """id from the bone that moves the face most, plus front/back or face/scalp"""
    me=o.data; w=defaultdict(float)
    for i in p.vertices:
        for g in me.vertices[i].groups: w[names[g.group]]+=g.weight
    b=max(w,key=w.get) if w else ''; s=b[-2:] if b[-2:] in('_L','_R') else ''; c=p.center; k=b[:-2] if s else b
    if k=='Head' and o.name=='Thomas_Body': n='Neck'
    elif k=='Head':
        a=me.attributes.get('TH_part')
        if a and a.data[p.index].value==3: n='Mouth_Inside'
        elif o.name=='Thomas_Head' and all(abs(q.x)>.0765 and -.001<q.y<.0285 and 1.632<q.z<1.684 for q in (me.vertices[i].co for i in p.vertices)): n='Ear_L' if c.x>0 else 'Ear_R'
        else: n='Face' if c.y<-.012 and c.z<1.735 else 'Scalp'
    elif k=='Neck': n='Neck'
    elif k in('UpperChest','Chest','Shoulder','Spine','Hips'):   # torso by height in the rest pose
        n=('Back_Upper' if p.normal.y>0 else 'Chest') if c.z>1.18 else ('Back_Lower' if p.normal.y>0 else 'Abdomen') if c.z>1.0 else 'Pelvis'
    elif k in('UpperArm','LowerArm','UpperLeg','LowerLeg'): n=k+s
    elif k in('Foot','Toes'): n='Foot'+s
    elif s: n='Hand'+s
    else: n='None'
    return PARTS.index(n)

def uv_overlap(me,layer,W=256):
    """share of the used texels claimed by more than one face"""
    uv=me.uv_layers[layer].data; me.calc_loop_triangles(); own=np.full((W,W),-1); bad=used=0
    for t in me.loop_triangles:
        a,b,c=(np.array(uv[l].uv)*W for l in t.loops); d=(b-a)[0]*(c-a)[1]-(b-a)[1]*(c-a)[0]
        if abs(d)<1e-7: continue
        lo=np.maximum(np.floor(np.minimum(np.minimum(a,b),c)),0).astype(int); hi=np.minimum(np.ceil(np.maximum(np.maximum(a,b),c)),W).astype(int)
        if (hi<=lo).any(): continue
        X,Y=np.meshgrid(np.arange(lo[0],hi[0]),np.arange(lo[1],hi[1])); q0=X+.5-a[0]; q1=Y+.5-a[1]; u=(q0*(c-a)[1]-q1*(c-a)[0])/d; v=((b-a)[0]*q1-(b-a)[1]*q0)/d; k=(u>1e-3)&(v>1e-3)&(u+v<1-1e-3)
        o=own[Y[k],X[k]]; bad+=int(((o>=0)&(o!=t.polygon_index)).sum()); used+=int((o<0).sum()); own[Y[k],X[k]]=t.polygon_index
    return bad/max(used,1)

def pack_overlay(o):
    """unique layout: every uv island of UVMap gets its own place. UVMap itself is not touched"""
    me=o.data; src=np.empty(len(me.loops)*2); me.uv_layers['UVMap'].data.foreach_get('uv',src); lay=me.uv_layers['UVOverlay']; lay.data.foreach_set('uv',src)
    bm=bmesh.new(); bm.from_mesh(me); u=bm.loops.layers.uv['UVOverlay']; bm.faces.ensure_lookup_table(); at=defaultdict(list)
    for f in bm.faces:
        for l in f.loops: at[(l.vert.index,round(l[u].uv.x,5),round(l[u].uv.y,5))].append(f)
    def group(faces):
        ok={f.index for f in faces}; seen=set(); out=[]
        for f in faces:
            if f.index in seen: continue
            g=[]; st=[f]; seen.add(f.index)
            while st:
                a=st.pop(); g.append(a)
                for l in a.loops:
                    for b in at[(l.vert.index,round(l[u].uv.x,5),round(l[u].uv.y,5))]:
                        if b.index in ok and b.index not in seen: seen.add(b.index); st.append(b)
            out.append(g)
        return out
    def unfold(g,R=500):
        """an island folded over itself is cut into flat pieces"""
        P=np.array([l[u].uv[:] for f in g for l in f.loops]); mn=P.min(0); s=R/max((P.max(0)-mn).max(),1e-6); own=np.zeros((R+2,R+2),bool); a,b=[],[]
        for f in g:
            q=[(np.array(l[u].uv[:])-mn)*s for l in f.loops]; hit=[]
            for i in range(1,len(q)-1):
                A,B,C=q[0],q[i],q[i+1]; d=(B-A)[0]*(C-A)[1]-(B-A)[1]*(C-A)[0]
                if abs(d)<1e-6: continue
                lo=np.floor(np.minimum(np.minimum(A,B),C)).astype(int); hi=np.ceil(np.maximum(np.maximum(A,B),C)).astype(int); X,Y=np.meshgrid(np.arange(lo[0],hi[0]),np.arange(lo[1],hi[1])); q0=X+.5-A[0]; q1=Y+.5-A[1]
                x=(q0*(C-A)[1]-q1*(C-A)[0])/d; y=((B-A)[0]*q1-(B-A)[1]*q0)/d; k=(x>.01)&(y>.01)&(x+y<.99); hit.append((Y[k],X[k]))
            n=sum(len(h[0]) for h in hit); c=sum(int(own[h].sum()) for h in hit)
            if n and c>.01*n+1: b.append(f); continue
            for h in hit: own[h]=True
            a.append(f)
        return [g] if not b else group(a)+[z for w in group(b) for z in unfold(w)]
    isl=[z for g in group(list(bm.faces)) for z in unfold(g)]
    # texel density by real size, then shelves; largest scale that fits
    I=[]
    for g in isl:
        P=np.array([l[u].uv[:] for f in g for l in f.loops]); area3=sum(f.calc_area() for f in g); a2=0
        for f in g:
            q=[l[u].uv for l in f.loops]; a2+=abs(sum(q[i].x*q[(i+1)%len(q)].y-q[(i+1)%len(q)].x*q[i].y for i in range(len(q))))/2
        k=math.sqrt(area3/a2) if a2>1e-9 else 0; mn=P.min(0); sz=np.maximum((P.max(0)-mn)*k,1e-6); I.append((g,mn,k,sz,sz[0]>sz[1]))
    I.sort(key=lambda i:-min(i[3])); pad=1.5/128; W=[(i,(i[3][1],i[3][0]) if i[4] else (i[3][0],i[3][1])) for i in I]; W.sort(key=lambda t:-t[1][1])
    def place(s):
        x=y=pad; row=0; out=[]
        for i,(w,h) in W:
            w,h=w*s+pad,h*s+pad
            if x+w>1: x=pad; y+=row; row=0
            if x+w>1 or y+h>1: return None
            out.append((i,x,y)); x+=w; row=max(row,h)
        return out
    lo,hi=0,50
    for _ in range(40):
        m=(lo+hi)/2; lo,hi=(m,hi) if place(m) else (lo,m)
    for (g,mn,k,sz,rot),x,y in place(lo):
        for f in g:
            for l in f.loops:
                a,b=(np.array(l[u].uv[:])-mn)*k*lo
                l[u].uv=(x+b,y+a) if rot else (x+a,y+b)
    bm.to_mesh(me); bm.free()

def prepare_mesh(o,overlay=None):
    """UV channels in fixed order, body-part ids, bone groups. Existing UVMap and region indices are kept"""
    if isinstance(o,str): o=O(o)
    me=o.data; names={g.index:g.name for g in o.vertex_groups}; L=me.uv_layers; act=L.active.name if L.active else 'UVMap'
    assert 'UVMap' in L,o.name+': no UVMap'
    get=lambda n:(lambda a:(L[n].data.foreach_get('uv',a),a)[1])(np.empty(len(me.loops)*2)) if n in L else None
    reg,ov=get('UVRegion'),get('UVOverlay')
    for n in('UVRegion','UVOverlay'):
        if n in L: L.remove(L[n])
    r=L.new(name='UVRegion',do_init=False); v=L.new(name='UVOverlay',do_init=False); r,v=L['UVRegion'],L['UVOverlay']
    reg=np.full(len(me.loops)*2,.5/16) if reg is None else reg
    for p in me.polygons:
        q=(body_part(o,p,names)+.5)/32
        for l in p.loop_indices: reg[2*l+1]=q
    L['UVRegion'].data.foreach_set('uv',reg); how='kept'
    if ov is not None and overlay is None: L['UVOverlay'].data.foreach_set('uv',ov)
    else:
        how='copy'; L['UVOverlay'].data.foreach_set('uv',get('UVMap'))
        if uv_overlap(me,'UVMap')>.02: pack_overlay(o); how='unique'
    L.active=L['UVMap']; L['UVMap'].active_render=True; me.update(); return how

def transfer_shape(src,key,targets):
    """give targets a shape key that follows the same key of src (nearest point of the surface)"""
    s=O(src) if isinstance(src,str) else src; kb=s.data.shape_keys.key_blocks; B=[v.co.copy() for v in kb[0].data]; D=[a.co-b for a,b in zip(kb[key].data,B)]
    s.data.calc_loop_triangles(); T=[tuple(t.vertices) for t in s.data.loop_triangles]; bv=BVHTree.FromPolygons(B,T); n={}
    from mathutils.geometry import barycentric_transform
    for o in targets:
        o=O(o) if isinstance(o,str) else o; k=o.data.shape_keys or o.shape_key_add(name='Basis',from_mix=False) and o.data.shape_keys
        if key in k.key_blocks: o.shape_key_remove(k.key_blocks[key])
        nk=o.shape_key_add(name=key,from_mix=False); nk.value=0; base=o.data.shape_keys.key_blocks[0].data; c=0
        for i,b in enumerate(base):
            p,_,t,_=bv.find_nearest(b.co); a=T[t]; d=barycentric_transform(p,B[a[0]],B[a[1]],B[a[2]],D[a[0]],D[a[1]],D[a[2]]) if D[a[0]].length+D[a[1]].length+D[a[2]].length>1e-9 else Vector()
            nk.data[i].co=b.co+d; c+=d.length>1e-5
        n[o.name]=c
    return n

# attachment points: local +Z = forward / out of the body, +Y = up (same in Unity)
def make_attachments(col):
    A=ARM(); bo=A.data.bones; body=O('Thomas_Body'); out=[]
    def surf(p,d):
        me=body.data; bv=BVHTree.FromPolygons([v.co for v in me.vertices],[tuple(q.vertices) for q in me.polygons]); h=bv.ray_cast(Vector(p),Vector(d)); assert h[0],p; return h[0]
    def add(name,bone,pos,fwd,up):
        z=Vector(fwd).normalized(); y=(Vector(up)-z*Vector(up).dot(z)).normalized(); x=y.cross(z); M=Matrix((x,y,z)).transposed().to_4x4(); M.translation=Vector(pos)
        e=bpy.data.objects.get(name) or bpy.data.objects.new(name,None); e.empty_display_type='ARROWS'; e.empty_display_size=.05; e.show_in_front=True
        for c in list(e.users_collection): c.objects.unlink(e)
        col.objects.link(e); e.parent=A; e.parent_type='BONE'; e.parent_bone=bone; b=bo[bone]; e.matrix_parent_inverse=Matrix(); e.matrix_basis=(b.matrix_local@Matrix.Translation((0,b.length,0))).inverted()@M
        e.hide_render=True; out.append(name)
    for s,q in(('L',1),('R',-1)):
        h=bo['Hand_'+s]; d=(h.tail_local-h.head_local).normalized(); th=(bo['Thumb_02_'+s].head_local-h.head_local); th=(th-d*th.dot(d)).normalized(); palm=d.cross(th)
        if palm.x*q>0: palm=-palm                       # palms face the body in the rest pose
        add('Attach_Hand_'+s,'Hand_'+s,h.head_local.lerp(h.tail_local,.8)+palm*.022,d,th)
        w=bo['LowerArm_'+s]; add('Attach_Wrist_'+s,'LowerArm_'+s,w.head_local.lerp(w.tail_local,.92)-palm*.027,-palm,(w.tail_local-w.head_local))
        add('Attach_Waist_'+s,'Hips',surf((0,.0,1.0),(q,0,0)),(q,0,0),(0,0,1))
    add('Attach_Head','Head',(0,-.088,1.735),(0,-1,0),(0,0,1))
    add('Attach_Chest','UpperChest',surf((0,0,1.33),(0,-1,0)),(0,-1,0),(0,0,1))
    add('Attach_Back','UpperChest',surf((0,0,1.33),(0,1,0)),(0,1,0),(0,0,1))
    return out

def skeleton():
    return {b.name:dict(parent=b.parent.name if b.parent else None,matrix=[round(x,6) for r in b.matrix_local for x in r]) for b in ARM().data.bones if not b.name.startswith(CONTROL)}

def inspect(rep):
    """the .blend against Metadata/: parts, clothes, shapes, regions, weights, skeleton, attachments and clips"""
    A=ARM(); deform={b.name for b in A.data.bones if b.use_deform}; known=BASE+CLOTHES; have={o.name for o in meshes()}
    for n in known: rep.ok(n in have,f'{n}: declarada em Metadata, mas nao existe no Thomas.blend')
    for n in sorted(have-set(known)): rep.ok(False,f'{n}: malha sem registro em Metadata; nao sera exportada',critical=False)
    for n in known:
        if n not in have: continue
        o=O(n); me=o.data; names={g.index:g.name for g in o.vertex_groups}; uvs=[u.name for u in me.uv_layers]
        if rep.ok(uvs==UV,f'{n}: canais UV {uvs}, esperado {UV}'):
            uv=np.empty(len(me.loops)*2); finite=True
            for u in UV: me.uv_layers[u].data.foreach_get('uv',uv); finite&=bool(np.isfinite(uv).all())
            rep.ok(finite,f'{n}: UV com numero invalido'); rep.limit('uvOverlayOverlap',uv_overlap(me,'UVOverlay'),n)
            me.uv_layers['UVRegion'].data.foreach_get('uv',uv); top=int(np.floor(uv[0::2]*16).max()); part=int(np.floor(uv[1::2]*32).max())
            rep.ok(n not in REGIONS or top<len(REGIONS[n]),f'{n}: usa a regiao {top}, mas so {len(REGIONS.get(n,[]))} estao declaradas'); rep.ok(part<len(PARTS),f'{n}: parte do corpo {part} nao declarada')
        mats=[m.name if m else None for m in me.materials]; rep.ok(mats==[MATERIAL[n]],f'{n}: material {mats}, esperado {MATERIAL[n]}')
        rep.ok(all(m and m.node_tree and any(x.type=='TEX_IMAGE' and x.image and x.image.has_data or x.type=='TEX_IMAGE' and x.image and x.image.size[0]>0 for x in m.node_tree.nodes) for m in me.materials),f'{n}: material sem textura')
        rep.ok(o.parent is A and any(m.type=='ARMATURE' and m.object is A for m in o.modifiers),f'{n}: nao esta preso ao Thomas_Armature')
        rep.limit('objectScale',max(abs(x-y) for r,q in zip(o.matrix_world,Matrix()) for x,y in zip(r,q)),n+' (transformacao nao aplicada)')
        most=worst=0; lost=set()
        for v in me.vertices:
            w=[(names[g.group],g.weight) for g in v.groups if g.weight>0]; most=max(most,len(w)); worst=max(worst,abs(sum(q for _,q in w)-1)); lost|={b for b,_ in w}-deform
        rep.limit('boneInfluences',most,n); rep.limit('weightSum',worst,n); rep.ok(not lost,f'{n}: pesos em ossos que nao existem {sorted(lost)}')
        keys=[k.name for k in me.shape_keys.key_blocks] if me.shape_keys else ['Basis']; rep.ok(keys[0]=='Basis',f'{n}: a primeira forma precisa ser Basis')
        if n in SHAPES: rep.ok(keys[1:]==SHAPES[n],f'{n}: formas {keys[1:]}, declaradas {SHAPES[n]}')
    for g in GARMENTS:
        z=g.get('capabilities',{}).get('zipper')
        for v in g.get('variants',[]) if z else []:
            kb=O(v['mesh']).data.shape_keys if v['mesh'] in have else None; rep.ok(kb and z['shapeKey'] in kb.key_blocks,f'{v["mesh"]}: sem a forma {z["shapeKey"]} do ziper')
    for a in CHAR['attachments']:
        e=bpy.data.objects.get(a['name']); rep.ok(e and e.parent is A and e.parent_type=='BONE' and e.parent_bone==a['bone'],f'encaixe {a["name"]}: precisa estar no osso {a["bone"]}')
    for e in bpy.data.objects:
        if e.name.startswith('Attach_'): rep.ok(e.name in {a['name'] for a in CHAR['attachments']},f'encaixe {e.name} sem registro em character.json',critical=False)
    now=skeleton()
    for b,v in LOCK.items():
        if rep.ok(b in now,'osso ausente '+b): rep.ok(now[b]['parent']==v['parent'],f'osso {b}: pai {now[b]["parent"]}, travado em {v["parent"]}'); rep.limit('restMatrix',max(abs(x-y) for x,y in zip(now[b]['matrix'],v['matrix'])),b)
    for b in sorted(set(now)-set(LOCK)): rep.ok(b in CHAR.get('extraBones',[]),f'osso {b} nao esta no skeleton_lock nem em character.extraBones')
    sc=bpy.context.scene; fps=sc.render.fps/sc.render.fps_base; rep.ok(abs(fps-SRC['animations']['fps'])<1e-6,f'cena a {fps} FPS')
    for c in CLIPS:
        a=bpy.data.actions.get(c)
        if rep.ok(a,f'animacao {c}: declarada em animations.json, mas nao existe no Thomas.blend'): rep.ok(a.use_fake_user,f'animacao {c}: ligue o escudo (Fake User)'); rep.ok(abs(a.frame_range[0]-1)<1e-4 and a.frame_range[1]>1,f'animacao {c}: precisa comecar no quadro 1 e ter mais de um quadro')
    for a in bpy.data.actions:
        if a.name not in CLIPS: rep.ok(False,f'animacao {a.name} sem registro em animations.json; nao sera exportada',critical=False)

def validate():
    rep=tf_meta.Report('fonte',LIMITS); inspect(rep)
    for t in rep.fails: print('CRITICO',t)
    for t in rep.warns: print('AVISO',t)
    print(f'{rep.count} checagens, {len(rep.fails)} criticas, {len(rep.warns)} avisos'); return not rep.fails
