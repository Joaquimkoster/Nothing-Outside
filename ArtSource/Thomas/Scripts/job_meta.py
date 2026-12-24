"""blender -b export_src.blend -P job_meta.py     checks the .blend against Metadata/ and writes the files Unity reads"""
import os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tf_core import *
import tf_foundation as F
from tf_meta import write_json, SCHEMA_VERSION
M = BUILD + '/Metadata/'; os.makedirs(M, exist_ok=True)
rep = tf_meta.Report('fonte', LIMITS); F.inspect(rep)
if rep.fails: rep.finish(BUILD + '/report_source.json')
head = dict(schemaVersion=SCHEMA_VERSION, buildId=os.environ.get('THOMAS_BUILD_ID', 'manual'), character=CHAR['character'])
tris = lambda n: sum(len(p.vertices) - 2 for p in O(n).data.polygons)
save = lambda n, d: write_json(M + n + '.json', {**head, **d})

defaults = {g['id']: g.get('capabilities', {}) for g in GARMENTS}
items = [{**i, 'triangles': tris(i['meshName']), 'defaultZipped': defaults[i['id']].get('zipper', {}).get('default') == 'closed', 'defaultHoodUp': defaults[i['id']].get('hood', {}).get('default') == 'up'} for i in ITEMS]
save('ClothingCatalog', dict(
    units='meters', slotRule='one item per slot; equipping replaces the previous one',
    regionMethod='UV channel UVRegion (second UV set): region index = floor(u*16); hide a region by dropping its triangles from the index buffer; regions ["*"] hides the whole mesh',
    slots=[dict(id=s['id'], displayName=s['displayName'], layer=s['layer'], menuOrder=s['menuOrder']) for s in SRC['garments']['slots']],
    headMeshes=tf_meta.head_meshes(SRC), meshRegions=[dict(mesh=m, regions=r) for m, r in REGIONS.items()],
    bodyTriangles=tris('Thomas_Body'), headTriangles=sum(tris(n) for n in DEFAULT_BASE if n != 'Thomas_Body'), items=items))
by = {i['id']: i for i in items}
def worn_triangles(p):
    on = {'zipper.closed' if p.get('jacketZipped', True) else 'zipper.open', 'hood.up' if p.get('jacketHoodUp') else 'hood.down'}
    return sum(by[i]['triangles'] + sum(tris(v['mesh']) for v in by[i]['variants'] if v['when'] in on) for i in p['items'])
save('OutfitPresets', dict(defaultPreset=SRC['outfits']['defaultPreset'],
    presets=[dict(id=p['id'], displayName=p['displayName'], items=p['items'], jacketZipped=p.get('jacketZipped', True), jacketHoodUp=p.get('jacketHoodUp', False), garmentTriangles=worn_triangles(p)) for p in PRESETS.values()]))
fps = SRC['animations']['fps']; clips = []; deform = [b.name for b in ARM().data.bones if not b.name.startswith(F.CONTROL)]
for a in SRC['animations']['animations']:
    n = frames(a['id']); moves, scales = tf_meta.channels(SRC, a['id'], deform)
    clips.append(dict(id=a['id'], path=f'Animations/{a["id"]}.fbx', frames=n, duration=round((n - 1) / fps, 4), fps=fps, loop=a['loop'], rootMotion=a.get('rootMotion', False), naturalSpeed=a.get('naturalSpeed', 0), direction=a.get('direction', 0),
                      transitionDuration=a.get('transitionDuration', .12), purpose=a.get('purpose', a['displayName']), translationBones=[b for b in deform if b in moves], scaleBones=[b for b in deform if b in scales]))
save('Animations', dict(count=len(clips), note='in place unless rootMotion; naturalSpeed in m/s at playback speed 1; direction in degrees, 0 = forward, + = left', animations=clips))
save('CharacterFoundation', dict(units='meters',
    baseParts=[dict(part=p['part'], mesh=p['mesh'], material=p['material'], isDefault=p['default'], triangles=tris(p['mesh']), blendShapes=p.get('shapeKeys', [])) for p in CHAR['baseParts']],
    materials=CHAR['materials'], uvChannels=CHAR['uvChannels'], bodyParts=[dict(id=i, name=n) for i, n in enumerate(CHAR['bodyParts'])], attachments=CHAR['attachments'],
    humanoid=[dict(human=h, bone=b) for h, b in CHAR['humanoid'].items()], skeleton=[dict(bone=b, parent=v['parent'] or '') for b, v in F.skeleton().items()], reserved=CHAR.get('reserved', {})))

# test only, never deployed: what each outfit must show, so that Unity and Blender are held to the same rules
cases = [dict(items=p['items'], zipped=z, hood=h) for p in PRESETS.values() for z in (True, False) for h in (False, True)]
slots = {}
for i in ITEMS: slots.setdefault(i['slot'], [None]).append(i['id'])
combos = list(itertools.product(*slots.values())); step = max(1, len(combos) // 300) | 1
cases += [dict(items=[i for i in c if i], zipped=k % 2 == 0, hood=k % 3 == 0) for k, c in enumerate(combos[::step])] + [dict(items=[i['id']], zipped=z, hood=not z) for i in ITEMS for z in (True, False)]
for c in cases:
    vis, hid, sh, flat = tf_meta.resolve(ITEMS, c['items'], c['zipped'], c['hood'], DEFAULT_BASE)
    c.update(visible=sorted(vis), hidden=[dict(mesh=m, regions=sorted(r)) for m, r in sorted(hid.items()) if m in vis], shapes=[dict(mesh=m, shape=k, weight=v * 100) for m, d in sh.items() if m in vis for k, v in d.items()], hairCompressed=flat)
os.makedirs(BUILD + '/TestData', exist_ok=True); write_json(BUILD + '/TestData/OutfitCases.json', dict(buildId=head['buildId'], cases=cases))
for t in tf_meta.runtime_errors(M): rep.ok(False, t)
print('META OK', len(items), 'pecas', len(clips), 'animacoes', len(cases), 'casos de roupa')
rep.finish(BUILD + '/report_source.json')
