"""blender -b export_src.blend -P job_meta.py     checks the .blend against Metadata/ and writes the files Unity reads"""
import os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cc_core import *
import cc_foundation as F
from cc_meta import write_json, SCHEMA_VERSION
M = BUILD + '/Metadata/'; os.makedirs(M, exist_ok=True)
rep = cc_meta.Report('fonte', LIMITS); F.inspect(rep)
if rep.fails: rep.finish(BUILD + '/report_source.json')
head = dict(schemaVersion=SCHEMA_VERSION, buildId=os.environ.get('CHARACTER_BUILD_ID', 'manual'), character=CHAR['character'])
tris = lambda n: sum(len(p.vertices) - 2 for p in O(n).data.polygons)
def height():
    z = [v.co.z for n in DEFAULT_BASE for v in O(n).data.vertices]; return max(z) - min(z)
save = lambda n, d: write_json(M + n + '.json', {**head, **d})

defaults = {g['id']: g.get('capabilities', {}) for g in GARMENTS}
items = [{**i, 'triangles': tris(i['meshName']), 'defaultZipped': defaults[i['id']].get('zipper', {}).get('default') == 'closed', 'defaultHoodUp': defaults[i['id']].get('hood', {}).get('default') == 'up'} for i in ITEMS]
save('ClothingCatalog', dict(
    units='meters', slotRule='one item per slot; equipping replaces the previous one',
    regionMethod='UV channel UVRegion (second UV set): region index = floor(u*16); hide a region by dropping its triangles from the index buffer; regions ["*"] hides the whole mesh',
    slots=[dict(id=s['id'], displayName=s['displayName'], layer=s['layer'], menuOrder=s['menuOrder'], keepable=bool(s.get('keepable'))) for s in SRC['garments']['slots']],
    headMeshes=cc_meta.head_meshes(SRC), meshRegions=[dict(mesh=m, regions=r) for m, r in REGIONS.items()],
    bodyTriangles=tris(BODY), headTriangles=sum(tris(n) for n in DEFAULT_BASE if n != BODY), items=items))
by = {i['id']: i for i in items}
def worn_triangles(p):
    return sum(by[i]['triangles'] + sum(tris(v['mesh']) for v in by[i]['variants'] if cc_rules.active(by[i], p.get('states', {}), v['when'])) for i in p['items'])
flat = lambda st: [dict(item=i, state=k, value=v) for i, d in st.items() for k, v in d.items()]
old = lambda p, k, v: any(d.get(k) == v for d in p.get('states', {}).values())          # what the fields of version 2 meant, still written for old readers
save('OutfitPresets', dict(defaultPreset=SRC['outfits']['defaultPreset'],
    presets=[dict(id=p['id'], displayName=p['displayName'], items=p['items'], states=flat(p.get('states', {})), jacketZipped=not old(p, 'zipper', 'open'), jacketHoodUp=old(p, 'hood', 'up'), garmentTriangles=worn_triangles(p)) for p in PRESETS.values()]))
ap = SRC['appearance']; save('AppearanceCatalog', dict(bodyMesh=next(p['mesh'] for p in CHAR['baseParts'] if p['part'] == 'Body'), fixedMeshes=FIXED,
    parts=[dict(id=p['id'], displayName=p['displayName'], menuOrder=p.get('menuOrder', 0), optional=p['optional'], defaultItem=p['default']) for p in ap['parts']], items=[{**l, 'triangles': tris(l['meshName'])} for l in LOOKS]))
fps = SRC['animations']['fps']; clips = []; deform = [b.name for b in ARM().data.bones if not b.name.startswith(F.CONTROL)]
for a in SRC['animations']['animations']:
    n = frames(a['id']); moves, scales = cc_meta.channels(SRC, a['id'], deform)
    clips.append(dict(id=a['id'], path=f'Animations/{a["id"]}.fbx', frames=n, duration=round((n - 1) / fps, 4), fps=fps, loop=a['loop'], rootMotion=a.get('rootMotion', False), naturalSpeed=a.get('naturalSpeed', 0), direction=a.get('direction', 0),
                      transitionDuration=a.get('transitionDuration', .12), purpose=a.get('purpose', a['displayName']), translationBones=[b for b in deform if b in moves], scaleBones=[b for b in deform if b in scales]))
save('Animations', dict(count=len(clips), note='in place unless rootMotion; naturalSpeed in m/s at playback speed 1; direction in degrees, 0 = forward, + = left', controller=SRC['animations']['controller'], animations=clips))
save('CharacterFoundation', dict(units='meters',
    baseParts=[dict(part=p['part'], mesh=p['mesh'], material=p['material'], isDefault=p['default'], triangles=tris(p['mesh']), blendShapes=p.get('shapeKeys', [])) for p in PARTS_ALL],
    materials=CHAR['materials'], uvChannels=CHAR['uvChannels'], bodyParts=[dict(id=i, name=n) for i, n in enumerate(CHAR['bodyParts'])], attachments=CHAR['attachments'],
    humanoid=[dict(human=h, bone=b) for h, b in CHAR['humanoid'].items()], skeleton=[dict(bone=b, parent=v['parent'] or '') for b, v in F.skeleton().items()], reserved=CHAR.get('reserved', {}), core=CHAR['core'], restHeight=round(height(), 4)))

# test only, never deployed: what each outfit must show, so that Unity and Blender are held to the same rules
random = __import__('random').Random(7); ids = [i['id'] for i in ITEMS]; every = lambda i: [dict(zip([s['id'] for s in i['states']], v)) for v in itertools.product(*[[x['id'] for x in s['values']] for s in i['states']])] if i['states'] else []
def options(worn):
    """every combination of the states of what is worn"""
    own = [(i, every(by[i])) for i in worn if by[i]['states']]; return [dict(zip([i for i, _ in own], c)) for c in itertools.product(*[v for _, v in own])]
cases = [dict(items=p['items'], st=s) for p in PRESETS.values() for s in options(p['items'])]
slots = {}
for i in ITEMS: slots.setdefault(i['slot'], [None]).append(i['id'])
combos = list(itertools.product(*slots.values())); step = max(1, len(combos) // 300) | 1
for c in combos[::step]: c = [i for i in c if i]; o = options(c); cases.append(dict(items=c, st=random.choice(o)))
cases += [dict(items=[i], st=s) for i in ids for s in options([i])] + [dict(items=random.sample(ids, 8), st={}) for _ in range(60)]          # the last ones are wrong on purpose: both sides must repair them alike
looks = [l for l in LOOKS if l['meshName'] in DEFAULT_BASE]
for c in cases:
    st = c.pop('st'); c['states'] = flat(st); c['worn'] = cc_rules.repair(by, c['items'], POINTS)
    vis, hid, sh, flat_hair = cc_rules.resolve(ITEMS, c['worn'], st, looks, FIXED)
    c.update(visible=sorted(vis), hidden=[dict(mesh=m, regions=sorted(r)) for m, r in sorted(hid.items()) if m in vis], shapes=[dict(mesh=m, shape=k, weight=v * 100) for m, d in sh.items() if m in vis for k, v in d.items()], hairCompressed=flat_hair)
# a long walk of single operations: what each side wears after every one, and what each side refuses
walk = []; now = []
for _ in range(600):
    on = random.random() < .7; name = random.choice(ids if on else (now or ids) + list(slots)); why, now = cc_rules.equip(by, now, name, POINTS, looks) if on else cc_rules.unequip(by, now, name, POINTS)
    walk.append(dict(equip=on, name=name, ok=not why, worn=now))
os.makedirs(BUILD + '/TestData', exist_ok=True); write_json(BUILD + '/TestData/OutfitCases.json', dict(buildId=head['buildId'], cases=cases, walk=walk))
for t in cc_meta.runtime_errors(M): rep.ok(False, t)
print('META OK', len(items), 'pecas', len(clips), 'animacoes', len(cases), 'casos de roupa', len(walk), 'trocas')
rep.finish(BUILD + '/report_source.json')
