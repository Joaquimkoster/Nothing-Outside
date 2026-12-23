import os,bpy; TF=globals().get('TF') or os.environ.get('THOMAS_SCRIPTS') or bpy.path.abspath('//Scripts/')      # this folder: next to Thomas.blend
exec(open(TF+"tf_core.py").read())
from mathutils.bvhtree import BVHTree
J="Thomas_Jacket_Olive"
def tris(names_keys):
    vs=[];fs=[]
    for n,key in names_keys:
        o=O(n); me=o.data; b=len(vs)
        co=[d.co for d in me.shape_keys.key_blocks[key].data] if key else [v.co for v in me.vertices]
        vs+=co; fs+=[[b+i for i in p.vertices] for p in me.polygons]
    return BVHTree.FromPolygons(vs,fs)
DIRS=[Vector((math.sin(t)*math.cos(p),math.sin(t)*math.sin(p),math.cos(t))) for t in (0,math.radians(30),math.radians(58)) for p in [k*math.pi/4 for k in range(8)]]
def hidden(inner,outer):
    me=O(inner).data; bv=tris(outer); H=set()
    for p in me.polygons:
        q=Vector((0,0,1)).rotation_difference(p.normal); ok=True
        pts=[p.center]+[me.vertices[i].co.lerp(p.center,0.15) for i in p.vertices]
        for c in pts:
            s=c-p.normal*0.006
            if any(bv.ray_cast(s,q@d,0.35)[0] is None for d in DIRS): ok=False;break
        if ok: H.add(p.index)
    return H
def setreg(o,vals):
    me=o.data
    for a in ('TH_region','TH_hide'):
        if a in me.attributes: me.attributes.remove(me.attributes[a])
    a=me.attributes.new('TH_region','INT','FACE'); a.data.foreach_set('value',vals)
    me.attributes.new('TH_hide','BOOLEAN','FACE')
def region_uv(o,names):
    """bake region id to UV channel 1 (u=(id+0.5)/16): survives FBX, read once by Unity to build triangle lists"""
    me=o.data; u=me.uv_layers.get('UVRegion') or me.uv_layers.new(name='UVRegion',do_init=False)
    r=me.attributes['TH_region'].data
    vals=[r[p.index].value for p in me.polygons]
    for p in me.polygons:
        for l in p.loop_indices: me.uv_layers['UVRegion'].data[l].uv=((vals[p.index]+0.5)/16,0.5)
    me.uv_layers.active_index=0; me.uv_layers[0].active_render=True
    o['regions']=','.join(names)
def hide_group():
    g=bpy.data.node_groups.get('TF_HideRegions')
    if g: return g
    g=bpy.data.node_groups.new('TF_HideRegions','GeometryNodeTree')
    g.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    i=g.nodes.new('NodeGroupInput');o=g.nodes.new('NodeGroupOutput');d=g.nodes.new('GeometryNodeDeleteGeometry');n=g.nodes.new('GeometryNodeInputNamedAttribute')
    d.domain='FACE'; n.data_type='BOOLEAN'; n.inputs[0].default_value='TH_hide'
    g.links.new(i.outputs[0],d.inputs[0]); g.links.new(next(s for s in n.outputs if s.enabled),d.inputs[1]); g.links.new(d.outputs[0],o.inputs[0]); return g
RULES_FILE=TF+"visibility_rules.json"
UP=["TankTop_White","Tshirt_Gray","LongSleeve_Dark"]; LOW=["Trousers_Cargo","Sweatpants_Gray","Shorts_Dark","Pajama_Trousers"]
def build():
    jc=[(J,'Basis'),(J+'_HoodDown','Basis')]; jo=[(J,'Jacket_Open'),(J+'_HoodDown','Jacket_Open')]; jb=[('Thomas_Jacket_Brown',None)]
    R={}  # R[item_state][mesh]=[regions]
    def add(st,mesh,reg): R.setdefault(st,{}).setdefault(mesh,[]).append(reg)
    # body: Torso_Tank keeps only skin the tank really covers
    b=O('Thomas_Body'); reg=[d.value for d in b.data.attributes['TH_region'].data]; reg=[{11:1,12:2}.get(r,r) for r in reg]
    ht=hidden('Thomas_Body',[('Thomas_TankTop_White',None)]); reg=[2 if r==1 and i not in ht else r for i,r in enumerate(reg)]; ho=hidden('Thomas_Body',jo)
    reg=[(11 if r==1 else 12) if (r in(1,2) and i in ho) else r for i,r in enumerate(reg)]
    bn=REG+['Torso_Tank_Back','Torso_Shirt_Back']; setreg(b,reg); region_uv(b,bn)
    for it in ITEMS:
        hs=[x for x in O('Thomas_'+it).get('hides_regions','').split(',') if x]
        hs+= [x+'_Back' for x in hs if x in('Torso_Tank','Torso_Shirt')]
        st=it if it!='Jacket_Olive' else 'Jacket_Olive:closed'
        if hs: R.setdefault(st,{})['Thomas_Body']=hs
    R['Jacket_Olive:open']={'Thomas_Body':['Arms_LongSleeve','Torso_Tank_Back','Torso_Shirt_Back']}
    # shirts: Edge / Front / Core
    for s in UP:
        n='Thomas_'+s; hc=hidden(n,jc)&hidden(n,jb); hop=hidden(n,jo)&hc; N=len(O(n).data.polygons)
        setreg(O(n),[2 if i in hop else 1 if i in hc else 0 for i in range(N)]); region_uv(O(n),['Edge','Front','Core'])
        for st,rs in (('Jacket_Olive:closed',['Front','Core']),('Jacket_Brown',['Front','Core']),('Jacket_Olive:open',['Core'])):
            R.setdefault(st,{})[n]=rs
        print(n,N,'closed',len(hc),'open',len(hop))
    # trousers: Leg / Waist / Cuff
    for s in LOW:
        n='Thomas_'+s; w=hidden(n,jc)&hidden(n,jb)&hidden(n,jo)
        for u in UP: w&=hidden(n,[('Thomas_'+u,None)])
        cu=hidden(n,[('Thomas_Boots_Leather',None)]); N=len(O(n).data.polygons)
        setreg(O(n),[1 if i in w else 2 if i in cu else 0 for i in range(N)]); region_uv(O(n),['Leg','Waist','Cuff'])
        for st in('Jacket_Olive:closed','Jacket_Brown','Jacket_Olive:open'): R[st][n]=['Waist']
        R['Boots_Leather'][n]=['Cuff']
        for u in UP: R.setdefault(u,{})[n]=['Waist']
        print(n,N,'waist',len(w),'cuff',len(cu))
    # boxers under each lower garment
    n='Thomas_Underwear_Boxers'; N=len(O(n).data.polygons); hs={s:hidden(n,[('Thomas_'+s,None)]) for s in LOW}
    print('boxers',N,{s:len(h) for s,h in hs.items()})
    # belt under shirts
    print('belt',{s:len(hidden('Thomas_Belt_Leather',[('Thomas_'+s,None)])) for s in UP},len(O('Thomas_Belt_Leather').data.polygons))
    for s in LOW: R.setdefault(s,{})[n]=['*']
    for s in UP: R.setdefault(s,{})['Thomas_Belt_Leather']=['*']
    json.dump(R,open(RULES_FILE,'w'),indent=1)
    for nme in ['Thomas_Body']+['Thomas_'+s for s in UP+LOW]:
        o=O(nme)
        for m in list(o.modifiers):
            if m.type=='NODES': o.modifiers.remove(m)
        m=o.modifiers.new('TF_HideRegions','NODES'); m.node_group=hide_group(); o.modifiers.move(len(o.modifiers)-1,0)
    return R
