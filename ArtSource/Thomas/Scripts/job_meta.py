import os,bpy; TF=globals().get('TF') or os.environ.get('THOMAS_SCRIPTS') or bpy.path.abspath('//Scripts/')      # this folder: next to Thomas.blend
# blender -b Thomas.blend -P job_meta.py  -> Metadata/*.json from the live geometry and rules
exec(open(TF+"tf_check.py").read())
R=json.load(open(TF+"visibility_rules.json")); M=BUILD+"/Metadata/"; J='Thomas_Jacket_Olive'
ACC={'Beanie_Dark','Belt_Leather','Gloves_Work','Backpack_Small','Bag_Crossbody','Waist_Pack'}
LAYER=dict(Underwear=1,LowerBody=2,UpperBody=3,Footwear=4,Waist=5,Outerwear=6,Hands=7,Back=8,Headwear=9)
tris=lambda n:sum(len(p.vertices)-2 for p in O(n).data.polygons)
def hides(i):
    out=[]
    for st in(('closed','open') if i=='Jacket_Olive' else ('',)):
        for m,rs in R.get(i+(':'+st if st else ''),{}).items(): out.append(dict(state=st,mesh=m,regions=rs))
    return out
items=[]
for i in ITEMS:
    o=O('Thomas_'+i); j=i=='Jacket_Olive'; h=hides(i); d=o['slot']; kb=o.data.shape_keys
    items.append(dict(id=i,displayName=o['display'],slot=d,layer=LAYER[d],meshName='Thomas_'+i,meshVariants=[J+'_HoodDown',J+'_HoodUp'] if j else [],
      assetPath=f'FBX/Clothing/{d}/Thomas_{i}.fbx',material='M_Thomas_'+i,texture=f"Textures/{'Accessories' if i in ACC else 'Clothing'}/T_Thomas_{i}.png",triangles=tris('Thomas_'+i),
      boneAttachment='skinned',hides=h,coveredBodyRegions=sorted({r for q in h if q['mesh']=='Thomas_Body' for r in q['regions']}),coveredGarments=sorted({q['mesh'][7:] for q in h if q['mesh']!='Thomas_Body'}),
      incompatibleItems=[k for k in ITEMS if k!=i and O('Thomas_'+k)['slot']==d],blendShapes=[k.name for k in kb.key_blocks[1:]] if kb else [],
      supportsZipper=j,supportsHood=j,defaultZipped=j,defaultHoodUp=False,zipperBlendShape='Jacket_Open' if j else '',hoodBlendShape=''))
MESH=['Thomas_Body']+['Thomas_'+i for i in ITEMS]
cat=dict(character='Thomas',units='meters',slots=list(LAYER),slotRule='one item per slot; equipping replaces the previous one',
  regionMethod='UV channel UVRegion (second UV set): region index = floor(u*16); hide a region by dropping its triangles from the index buffer; regions ["*"] hides the whole mesh',
  jacketRule='zip open = blend shape Jacket_Open 100 on the jacket and both hood meshes; hood = show HoodUp or HoodDown, never both; hair shape Hat_Compress 100 with the beanie or the raised hood',
  bagRule='exactly one fit shape at 100 on Backpack_Small, Bag_Crossbody, Waist_Pack. Olive jacket: Hood_Down or Hood_Up. Brown jacket: none. Tank top: Tank_Top. T-shirt or long sleeve: No_Jacket. No top: Bare. If the mesh has no such shape: No_Jacket for Bare, otherwise none.',
  meshRegions=[dict(mesh=m,regions=O(m)['regions'].split(',')) for m in MESH if O(m).get('regions')],bodyTriangles=tris('Thomas_Body'),headTriangles=sum(tris(n) for n in BASE[1:]),items=items)
json.dump(cat,open(M+'ClothingCatalog.json','w'),indent=1,ensure_ascii=False)
PT=dict(Exploration='Exploração',Indoor='Dentro de casa',Sleeping='Dormir',Summer='Verão',Base='Base')
json.dump(dict(character='Thomas',defaultPreset='Exploration',presets=[dict(id=k,displayName=PT[k],items=v,jacketZipped=True,jacketHoodUp=False,garmentTriangles=sum(tris('Thomas_'+i) for i in v)+(tris(J+'_HoodDown') if 'Jacket_Olive' in v else 0)) for k,v in PRESETS.items()]),open(M+'OutfitPresets.json','w'),indent=1,ensure_ascii=False)
SP=dict(Walk_Forward=1.4,Walk_Backward=.85,Run_Forward=3.4,Crouch_Walk=.72)
TR={'Idle':.2,'Walk_Forward':.15,'Walk_Backward':.15,'Run_Forward':.15,'Crouch_Idle':.15,'Crouch_Walk':.15,'Jump_Start':.05,'Jump_Airborne':.08,'Jump_Land':.06}
PU=dict(Idle='Parado',Walk_Forward='Andar para frente',Walk_Backward='Andar para trás',Run_Forward='Correr',Crouch_Enter='Agachar',Crouch_Idle='Agachado parado',Crouch_Walk='Andar agachado',Crouch_Exit='Levantar do agachamento',Jump_Start='Pulo: impulso',Jump_Airborne='Pulo: no ar',Jump_Land='Pulo: aterrissagem')
an=[]
for c in CLIPS:
    N=int(bpy.data.actions[c].frame_range[1]); an.append(dict(id=c,path=f'Animations/{c}.fbx',frames=N,duration=round((N-1)/30,4),fps=30,loop=bool(bpy.data.actions[c].get('loop')),rootMotion=False,naturalSpeed=round(bpy.data.actions[c].get('naturalSpeed',SP.get(c,0)),3),direction=round(bpy.data.actions[c].get('direction',0)),transitionDuration=TR.get(c,.12),purpose=bpy.data.actions[c].get('purpose',PU.get(c,c))))
json.dump(dict(character='Thomas',count=len(an),note='in place; naturalSpeed in m/s at playback speed 1; direction in degrees, 0 = forward, + = left',animations=an),open(M+'Animations.json','w'),indent=1,ensure_ascii=False)
old=[n for n,k in(('Backpack_Small','bagfit'),('Bag_Crossbody','bagfit'),('TankTop_White','jacketfit'),('Underwear_Boxers','waistlip'),('Jacket_Olive','cufflip')) if not O('Thomas_'+n).get(k)]; assert not old,('Thomas.blend antigo, sem as correcoes de',old)
F={'TF':TF}; exec(open(TF+'tf_foundation.py').read(),F); E=F['validate'](); assert not E,E
from collections import Counter
part=lambda n:Counter(F['PARTS'][int(O(n).data.uv_layers['UVRegion'].data[p.loop_start].uv.y*32)] for p in O(n).data.polygons)
json.dump(dict(character='Thomas',version=1,units='meters',
  baseParts=[dict(part=n[7:],mesh=n,material=O(n).data.materials[0].name,triangles=tris(n),blendShapes=[k.name for k in O(n).data.shape_keys.key_blocks[1:]] if O(n).data.shape_keys else []) for n in BASE],
  uvChannels=[dict(index=0,name='UVMap',use='base texture; stable, never re-unwrap'),dict(index=1,name='UVRegion',use='x: garment region floor(x*16); y: body part floor(y*32)'),dict(index=2,name='UVOverlay',use='effect masks; no overlap, no mirroring. Eyes, eyebrows and beard use the layout of the head')],
  bodyParts=[dict(id=i,name=n) for i,n in enumerate(F['PARTS'])],
  attachments=[dict(name=o.name,bone=o.parent_bone,use=o['use']) for o in sorted(bpy.data.objects,key=lambda o:o.name) if o.name.startswith('Attach_')],
  humanoid=[dict(human=h,bone=b) for h,b in F['HUMAN'].items()],
  skeleton=[dict(bone=b,parent=v['parent'] or '') for b,v in F['skeleton']().items()],
  reserved=dict(bones=['Jaw','Eye_L','Eye_R','Attach_*'],headShapes='Face_<Name>, same name on Head, Eyes, Eyebrows and Beard',bodyShapes='Body_<Name>, same name on Body and every garment',variants='Thomas_Hair_<Name>, Thomas_Beard_<Name>, Thomas_Eyebrows_<Name>, Thomas_Eyes_<Name>',
    textures=dict(_OverlayMask='R blood, G dirt, B wetness, A damage; on uv2',_BodyPartMask='32 x 1 strength per body part, sampled with uv1.y'))),
  open(M+'CharacterFoundation.json','w'),indent=1,ensure_ascii=False)
print('META OK',len(items),len(an),[a['id'] for a in an if a['loop']])
