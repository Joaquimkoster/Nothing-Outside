"""Thomas metadata: load, validate and resolve. Pure Python (no bpy), shared by Blender, the pipeline and the tests.

Metadata/*.json is the only place where clothes, outfits, clips and character parts are declared.
Everything Unity reads (Assets/Thomas/Metadata) is generated from it by job_meta.py.
"""
import json, os, re
import tf_rules
from tf_rules import resolve

SCHEMA_VERSION = 3
SOURCES = ('character', 'appearance', 'garments', 'outfits', 'animations', 'validation')
RUNTIME = ('CharacterFoundation', 'ClothingCatalog', 'OutfitPresets', 'Animations', 'AppearanceCatalog')
# the states behind each short capability: id, name on screen, values (the first one is the default). Others are declared in capabilities.states
KNOWN_STATES = dict(zipper=('Zíper', dict(closed='Fechado', open='Aberto')), buttons=('Botões', dict(closed='Fechados', open='Abertos')), hood=('Capuz', dict(down='Abaixado', up='Levantado')))


class MetadataError(Exception):
    pass


def read_json(path):
    def unique(pairs):
        d = {}
        for k, v in pairs:
            if k in d: raise MetadataError(f'{os.path.basename(path)}: chave repetida "{k}"')
            d[k] = v
        return d
    try:
        with open(path, encoding='utf-8') as f: return json.load(f, object_pairs_hook=unique)
    except (OSError, ValueError) as e:
        raise MetadataError(f'{os.path.basename(path)}: {e}')


def write_json(path, data):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent=1, ensure_ascii=False); f.write('\n')


# ---------------------------------------------------------------- schema (the subset of JSON Schema used by schema.json)
TYPES = dict(object=dict, array=list, string=str, boolean=bool)


def schema_errors(value, rule, root, at):
    if '$ref' in rule: rule = root['$defs'][rule['$ref'].rsplit('/', 1)[1]]
    t = rule.get('type')
    if t:
        number = isinstance(value, (int, float)) and not isinstance(value, bool)
        ok = number if t == 'number' else number and float(value).is_integer() if t == 'integer' else isinstance(value, TYPES[t])
        if not ok: return [f'{at}: esperado {t}']
    E = []
    if 'const' in rule and value != rule['const']: E.append(f'{at}: deveria ser {rule["const"]}')
    if 'enum' in rule and value not in rule['enum']: E.append(f'{at}: "{value}" nao e um de {rule["enum"]}')
    if 'pattern' in rule and not re.search(rule['pattern'], value): E.append(f'{at}: "{value}" fora do formato {rule["pattern"]}')
    if 'minimum' in rule and value < rule['minimum']: E.append(f'{at}: menor que {rule["minimum"]}')
    if isinstance(value, dict):
        props = rule.get('properties', {})
        E += [f'{at}: falta "{k}"' for k in rule.get('required', []) if k not in value]
        for k, v in value.items():
            if k in props: E += schema_errors(v, props[k], root, f'{at}.{k}')
            elif rule.get('additionalProperties') is False: E.append(f'{at}: campo desconhecido "{k}"')
            elif isinstance(rule.get('additionalProperties'), dict): E += schema_errors(v, rule['additionalProperties'], root, f'{at}.{k}')
    if isinstance(value, list):
        if len(value) < rule.get('minItems', 0): E.append(f'{at}: lista vazia')
        if rule.get('uniqueItems') and len({json.dumps(v, sort_keys=True) for v in value}) < len(value): E.append(f'{at}: item repetido')
        for i, v in enumerate(value):
            name = v['id'] if isinstance(v, dict) and isinstance(v.get('id'), str) else i
            E += schema_errors(v, rule.get('items', {}), root, f'{at}[{name}]')
    return E


# ---------------------------------------------------------------- load and cross-check
def load(folder):
    src = {n: read_json(os.path.join(folder, n + '.json')) for n in SOURCES}
    src['skeleton'] = read_json(os.path.join(folder, 'skeleton_lock.json'))
    E = check(src, read_json(os.path.join(folder, 'schema.json')))
    if E: raise MetadataError('\n'.join(E))
    return src


def _twice(values): return sorted({v for v in values if values.count(v) > 1})


def garment_meshes(g): return [g['mesh']] + [v['mesh'] for v in g.get('variants', [])]


def states_of(g):
    """every state a garment has, with the shapes each value sets (0 to 1)"""
    cap = g.get('capabilities', {}); out = []
    for k, (title, values) in KNOWN_STATES.items():
        if k in cap: out.append(dict(id=k, displayName=title, default=cap[k].get('default', next(iter(values))), values=[dict(id=v, displayName=n, shapes=[dict(shape=cap[k]['shapeKey'], weight=1)] if v == 'open' else []) for v, n in values.items()]))
    for s in cap.get('states', []): out.append(dict(id=s['id'], displayName=s['displayName'], default=s['default'], values=[dict(id=v['id'], displayName=v['displayName'], shapes=[dict(shape=k, weight=w) for k, w in v.get('shapes', {}).items()]) for v in s['values']]))
    return out


def base_parts(src):
    """every mesh that is not a garment: the body and head, then the registered hair, beard, eyebrows and eyes"""
    first = {p['id']: p['default'] for p in src['appearance']['parts']}
    return src['character']['baseParts'] + [dict(part=i['part'], mesh=i['mesh'], material=i['material'], default=first.get(i['part']) == i['id'], shapeKeys=i.get('shapeKeys', [])) for i in src['appearance']['items']]


def looks(src):
    """appearance items in the form Unity and the Blender preview use"""
    return [dict(id=i['id'], displayName=i['displayName'], part=i['part'], meshName=i['mesh'], material=i['material'], formerMeshes=i.get('formerMeshes', []), style=i.get('style', ''), length=i.get('length', ''), growthStage=i.get('growthStage', -1),
                 blendShapes=i.get('shapeKeys', []), compressionShapes=i.get('compressionShapes', []), compatibleAccessories=i.get('compatibleAccessories', []), hiddenBy=[dict(target=h['target'], when=h.get('when', '')) for h in i.get('hiddenBy', [])],
                 materialVariants=i.get('materialVariants', []), effects=i.get('effects', [])) for i in src['appearance']['items']]


def points(src): return {a['name'] for a in src['character']['attachments']}


def check(src, schema):
    """every problem in the source files; [] = ok"""
    E = []
    for n in SOURCES: E += schema_errors(src[n], schema['$defs'][n], schema, n)
    if E: return E
    ch, G, bones = src['character'], src['garments']['garments'], src['skeleton']
    slots = [s['id'] for s in src['garments']['slots']]; layer_of = {s['id']: s['layer'] for s in src['garments']['slots']}; ids = [g['id'] for g in G]; cats = {g['category'] for g in G}
    parts = base_parts(src); look = src['appearance']; body = ch['regions']; region_of = {**body, **{g['mesh']: g.get('regions', []) for g in G}}
    meshes = [p['mesh'] for p in parts] + [m for g in G for m in garment_meshes(g)]; materials = [m['name'] for m in ch['materials']]
    for what, v in (('slot', slots), ('peca', ids), ('malha', meshes), ('material', materials), ('conjunto', [p['id'] for p in src['outfits']['presets']]),
                    ('animacao', [a['id'] for a in src['animations']['animations']]), ('encaixe', [a['name'] for a in ch['attachments']]), ('parte', [p['id'] for p in look['parts']]), ('aparencia', [i['id'] for i in look['items']]), ('malha antiga', [m for i in look['items'] for m in i.get('formerMeshes', [])])):
        E += [f'{what} repetido: {x}' for x in _twice(v)]
    for p in parts:
        if p['material'] not in materials: E.append(f'{p["mesh"]}: material {p["material"]} nao declarado em character.materials')
    for part in {p['part'] for p in ch['baseParts']}:
        if sum(p['part'] == part and p['default'] for p in parts) != 1: E.append(f'parte {part}: precisa de exatamente uma malha padrao')
    named = {p['id'] for p in look['parts']}
    for p in look['parts']:
        if p['id'] in {q['part'] for q in ch['baseParts']}: E.append(f'parte {p["id"]}: ja existe em character.baseParts')
        if not any(i['id'] == p['default'] and i['part'] == p['id'] for i in look['items']): E.append(f'parte {p["id"]}: o padrao {p["default"]} nao e uma aparencia desta parte')
    for i in look['items']:
        say = lambda t: E.append(f'aparencia {i["id"]}: {t}')
        if i['part'] not in named: say(f'parte desconhecida {i["part"]}')
        for s in i.get('compressionShapes', []):
            if s not in i.get('shapeKeys', []): say(f'compressionShapes: forma {s} nao esta em shapeKeys')
        for m in i.get('formerMeshes', []):
            if m in meshes: say(f'formerMeshes: {m} ainda e uma malha em uso')
        for v in i.get('materialVariants', []):
            if v['material'] not in materials: say(f'materialVariants: {v["material"]} nao declarado em character.materials')
        for t, w in [(t, '') for t in i.get('compatibleAccessories', [])] + [(h['target'], h.get('when', '')) for h in i.get('hiddenBy', [])]:
            hit = [g for g in G if tf_rules.matches(t, dict(g, layer=g.get('layer', layer_of.get(g['slot']))))]
            if not hit and not (t.startswith('slot:') and t[5:] in slots): say(f'{t} nao existe')
            elif w and not any(w in {f'{s["id"]}.{v["id"]}' for s in states_of(g) for v in s['values']} for g in hit): say(f'hiddenBy: nenhuma peca de {t} tem o estado {w}')
    for m, r in region_of.items():
        if len(r) > 16 or _twice(r): E.append(f'{m}: regioes repetidas ou mais de 16')
    for g in G:
        n = g['id']; cap = g.get('capabilities', {}); say = lambda t: E.append(f'peca {n}: {t}')
        if g['slot'] not in slots: say(f'slot desconhecido {g["slot"]}')
        if g['material'] in materials: say('material ja usado pela base do personagem')
        own = states_of(g); values = {f'{s["id"]}.{v["id"]}' for s in own for v in s['values']}
        def state(w, where):
            if w and w not in values: say(f'{where} usa o estado {w}, mas a peca nao tem essa capacidade')
        for x in _twice([s['id'] for s in own]): say(f'estado repetido {x}')
        for s in own:
            if s['default'] not in [v['id'] for v in s['values']] or _twice([v['id'] for v in s['values']]): say(f'estado {s["id"]}: valor padrao ausente ou valor repetido')
            for x in {x['shape'] for v in s['values'] for x in v['shapes']} - set(g.get('shapeKeys', [])): say(f'estado {s["id"]}: forma {x} nao esta em shapeKeys')
        for v in g.get('variants', []): state(v['when'], 'variante ' + v['mesh'])
        if 'hood' in cap and {v['when'] for v in g.get('variants', [])} & {'hood.up', 'hood.down'} != {'hood.up', 'hood.down'}: say('capuz precisa de uma malha hood.up e uma hood.down')
        for w in cap.get('hairCompression', []): state(w if w != 'always' else '', 'hairCompression')
        for w in cap.get('fitSurface', {}).get('states', {}): state(w, 'fitSurface')
        fit = cap.get('adaptiveFit')
        if fit:
            for s in fit['shapes'] + list(fit.get('fallback', {}).values()):
                if s not in g.get('shapeKeys', []): say(f'adaptiveFit: forma {s} nao esta em shapeKeys')
        for h in g.get('hides', []):
            state(h.get('when', ''), 'hides'); kind, _, name = h['target'].partition(':')
            if kind == 'body': bad = [r for r in h['regions'] if r not in body['Thomas_Body']]
            elif kind == 'garment':
                if name not in ids: say(f'hides: peca desconhecida {name}'); continue
                bad = [r for r in h['regions'] if r != '*' and r not in region_of['Thomas_' + name]]
            else:
                known = slots if kind == 'slot' else cats
                if name not in known: say(f'hides: {kind} desconhecido {name}'); continue
                hit = [x for x in G if x[kind] == name and x is not g]; bad = [r for r in h['regions'] if r != '*' and hit and not any(r in x.get('regions', []) for x in hit)]
            if bad: say(f'hides {h["target"]}: regiao desconhecida {bad}')
    if E: return E          # the rules below need sound references
    items = expand(src); by = {i['id']: i for i in items}; E += tf_rules.catalog_problems(items, points(src))
    if not E:
        for p in src['outfits']['presets']:
            E += [f'conjunto {p["id"]}: {t}' for t in tf_rules.problems(by, p['items'], points(src))]
            for i, st in p.get('states', {}).items():
                if i not in p['items']: E.append(f'conjunto {p["id"]}: estado de {i}, que nao esta no conjunto')
                elif i in by: E += [f'conjunto {p["id"]}: {i} nao tem o estado {k}.{v}' for k, v in st.items() if v not in [x['id'] for s in by[i]['states'] if s['id'] == k for x in s['values']]]
    if src['outfits']['defaultPreset'] not in [p['id'] for p in src['outfits']['presets']]: E.append('defaultPreset nao existe')
    for a in ch['attachments']:
        if a['bone'] not in bones: E.append(f'encaixe {a["name"]}: osso {a["bone"]} nao existe')
    for h, b in ch['humanoid'].items():
        if b not in bones: E.append(f'humanoid {h}: osso {b} nao existe')
    for b, v in bones.items():
        if v['parent'] is not None and v['parent'] not in bones: E.append(f'skeleton_lock: pai de {b} nao existe')
    E += controller_errors(src['animations'])
    extra = set(ch.get('extraBones', []))
    for a in src['animations']['animations'] + [dict(id='padrao', export=src['animations']['exportDefaults'])]:
        for k in ('translation', 'scale'):
            E += [f'animacao {a["id"]}: export.{k} cita o osso desconhecido {b}' for b in a.get('export', {}).get(k, []) if b != '*' and b not in bones and b not in extra]
    return E


def controller_errors(anim):
    """the part of the Animator the export looks after must only name what exists"""
    c = anim['controller']; clips = {a['id'] for a in anim['animations']}; states = [s['name'] for s in c['blendStates'] + c['states']]; types = {p['name']: p['type'] for p in c['parameters']}
    E = [f'controller: estado repetido {s}' for s in _twice(states)] + [f'controller: parametro repetido {p}' for p in _twice([p['name'] for p in c['parameters']])]
    if sum(bool(s.get('default')) for s in c['blendStates'] + c['states']) != 1: E.append('controller: precisa de exatamente um estado inicial (default)')
    E += [f'controller: animacao desconhecida {x}' for x in [s['clip'] for s in c['states']] + [s['idle'] for s in c['blendStates']] if x not in clips]
    for s in c['blendStates']:
        E += [f'controller: {s["name"]}: parametro {p} precisa ser float' for p in (s['parameterX'], s['parameterY']) if types.get(p) != 'float']
        E += [f'controller: {s["name"]}: nenhuma animacao com velocidade comeca com {q["prefix"]}' for q in s['sets'] if not any(a['id'].startswith(q['prefix']) and a.get('naturalSpeed', 0) > 0 for a in anim['animations'])]
    for t in c['transitions']:
        E += [f'controller: transicao cita o estado desconhecido {x}' for x in (t['from'], t['to']) if x not in states]
        for w in t.get('when', []):
            if types.get(re.split('>', w.lstrip('!'))[0]) not in (('float', 'int') if '>' in w else ('bool', 'trigger')): E.append(f'controller: condicao {w}: parametro ausente ou de outro tipo')
        if not t.get('when') and 'exitTime' not in t: E.append(f'controller: {t["from"]} > {t["to"]} sem condicao nem exitTime')
    return E


# ---------------------------------------------------------------- derived data
def channels(src, clip, bones):
    """which bones of a clip keep translation and scale; rotation is always kept"""
    d = src['animations']['exportDefaults']; e = next(a for a in src['animations']['animations'] if a['id'] == clip).get('export', {})
    pick = lambda k: {b for b in bones if '*' in d[k] + e.get(k, []) or b in d[k] + e.get(k, [])}
    return pick('translation'), pick('scale')


def texture_of(src, g):
    slot = next(s for s in src['garments']['slots'] if s['id'] == g['slot'])
    return f'Textures/{slot["textureFolder"]}/T_{g["material"][2:]}.png'


def expand(src):
    """garments with every slot/category rule resolved to meshes: the form Unity and the Blender preview use"""
    G = src['garments']['garments']; slots = {s['id']: s for s in src['garments']['slots']}; out = []
    for g in G:
        cap = g.get('capabilities', {}); hides = []; s = slots[g['slot']]
        def add(when, mesh, regions):
            old = next((h for h in hides if h['when'] == when and h['mesh'] == mesh), None)
            if old: old['regions'] += [r for r in regions if r not in old['regions']]
            elif regions: hides.append(dict(when=when, mesh=mesh, regions=list(regions)))
        for h in g.get('hides', []):
            kind, _, name = h['target'].partition(':'); when = h.get('when', '')
            if kind == 'body': add(when, 'Thomas_Body', h['regions']); continue
            for x in G:
                if x is g or not (x['id'] == name if kind == 'garment' else x[kind] == name): continue
                add(when, x['mesh'], [r for r in h['regions'] if r == '*' or r in x.get('regions', [])])
        surface = cap.get('fitSurface', {}); fit = cap.get('adaptiveFit', {}); comp = g.get('compatibility', {}); needs = [dict(anyOf=r['anyOf'], onLoss=r.get('onLoss', 'unequip')) for r in comp.get('requires', [])]
        out.append(dict(
            id=g['id'], displayName=g['displayName'], category=g['category'], slot=g['slot'], layer=g.get('layer', s['layer']),
            meshName=g['mesh'], variants=[dict(mesh=v['mesh'], when=v['when']) for v in g.get('variants', [])],
            material=g['material'], texture=texture_of(src, g), hides=hides,
            coveredBodyRegions=sorted({r for h in hides if h['mesh'] == 'Thomas_Body' for r in h['regions']}),
            coveredGarments=sorted({x['id'] for x in G for h in hides if h['mesh'] == x['mesh']}),
            onHead=bool(s.get('onHead')), states=states_of(g), requires=needs, incompatible=comp.get('incompatibleWith', []), onConflict=comp.get('onConflict', 'replace'), visibleWith=comp.get('visibleWith', []),
            hideRules=[dict(target=h['target'], when=h.get('when', ''), regions=h['regions']) for h in g.get('hides', []) if h['target'] != 'body'],
            requiresSlots=[r['anyOf'][0][5:] for r in needs if len(r['anyOf']) == 1 and r['anyOf'][0].startswith('slot:')],
            blendShapes=g.get('shapeKeys', []), capabilities=sorted(cap),
            supportsZipper='zipper' in cap, supportsHood='hood' in cap,
            zipperBlendShape=cap.get('zipper', {}).get('shapeKey', ''),
            compressesHairWhen=cap.get('hairCompression', []),
            fitSurface=surface.get('default', s.get('fitSurface', '')), fitSurfaceStates=[dict(when=k, surface=v) for k, v in surface.get('states', {}).items()],
            fitShapes=fit.get('shapes', []), fitFallbacks=[dict(surface=k, shape=v) for k, v in fit.get('fallback', {}).items()]))
    for i in out: i['incompatibleItems'] = [x['id'] for x in out if tf_rules.clash(i, x)]
    return out


def head_meshes(src):
    """everything worn on or being the head: hidden from the first person camera"""
    on_head = {s['id'] for s in src['garments']['slots'] if s.get('onHead')}
    return ([p['mesh'] for p in base_parts(src) if p['part'] != 'Body']
            + [g['mesh'] for g in src['garments']['garments'] if g['slot'] in on_head] + [v['mesh'] for g in src['garments']['garments'] for v in g.get('variants', []) if v['when'] == 'hood.up'])


def runtime_errors(folder, textures=None):
    """references between the generated files, and that all came from the same export"""
    E = []
    try: f, c, o, a, l = (read_json(os.path.join(folder, n + '.json')) for n in RUNTIME)
    except MetadataError as e: return [str(e)]
    if len({x.get('buildId') for x in (f, c, o, a, l)}) != 1 or not f.get('buildId'): E.append('metadados de exportacoes diferentes (buildId)')
    E += [f'{n}: schemaVersion {x.get("schemaVersion")}, esperado {SCHEMA_VERSION}' for n, x in zip(RUNTIME, (f, c, o, a, l)) if x.get('schemaVersion') != SCHEMA_VERSION]
    if E: return E
    ids = {i['id'] for i in c['items']}; slots = {s['id'] for s in c['slots']}; meshes = {p['mesh'] for p in f['baseParts']} | {i['meshName'] for i in c['items']} | {v['mesh'] for i in c['items'] for v in i['variants']}
    for i in c['items']:
        if i['slot'] not in slots: E.append(f'{i["id"]}: slot {i["slot"]}')
        E += [f'{i["id"]}: esconde malha desconhecida {h["mesh"]}' for h in i['hides'] if h['mesh'] not in meshes] + [f'{i["id"]}: incompativel com {x}' for x in i['incompatibleItems'] if x not in ids]
    E += [f'conjunto {p["id"]}: {i}' for p in o['presets'] for i in p['items'] if i not in ids] + [f'meshRegions: {m["mesh"]}' for m in c['meshRegions'] if m['mesh'] not in meshes]
    E += [f'headMeshes: {m}' for m in c['headMeshes'] if m not in meshes]
    looked = {i['id']: i for i in l['items']}
    E += [f'aparencia {i["id"]}: malha {i["meshName"]} ausente' for i in l['items'] if i['meshName'] not in meshes] + [f'malha fixa ausente: {m}' for m in l['fixedMeshes'] if m not in meshes]
    E += [f'parte {p["id"]}: padrao {p["defaultItem"]}' for p in l['parts'] if looked.get(p['defaultItem'], {}).get('part') != p['id']]
    if o['defaultPreset'] not in {p['id'] for p in o['presets']}: E.append('defaultPreset')
    if textures is not None:
        want = {i['texture'] for i in c['items']} | {m['texture'] for m in f['materials']}
        E += [f'textura ausente: {t}' for t in sorted(want - set(textures))] + [f'textura sem dono: {t}' for t in sorted(set(textures) - want)]
    return E


# ---------------------------------------------------------------- migration of the source files
def migrate(folder):
    """rewrites Metadata/ of version 2 in the format of version 3. Returns the names of the changed files"""
    src = {n: read_json(os.path.join(folder, n + '.json')) for n in SOURCES if n != 'appearance'}; old = {n for n, d in src.items() if d.get('schemaVersion') == 2}
    if not old: return []
    if old != set(src) or os.path.exists(os.path.join(folder, 'appearance.json')): raise MetadataError('Metadata/ mistura arquivos de versoes diferentes; nada foi alterado')
    if 'controller' not in src['animations']: raise MetadataError('animations.json: copie a secao "controller" do Thomas atual antes de migrar; nada foi alterado')
    G = src['garments']['garments']; by = {g['id']: g for g in G}
    for g in G:
        c = g.get('compatibility', {})
        if 'requiresSlots' in c: c['requires'] = [dict(anyOf=['slot:' + s], onLoss='unequip') for s in c.pop('requiresSlots')]
        if 'incompatibleWith' in c: c['incompatibleWith'] = ['garment:' + i for i in c['incompatibleWith']]
        for k in [k for k, v in c.items() if not v]: del c[k]
    for p in src['outfits']['presets']:         # the old global jacket state goes to the garments of the outfit that have it
        z, h = p.pop('jacketZipped', True), p.pop('jacketHoodUp', False); st = {}
        for i in p['items']:
            own = {**({'zipper': 'closed' if z else 'open'} if 'zipper' in by[i].get('capabilities', {}) else {}), **({'hood': 'up' if h else 'down'} if 'hood' in by[i].get('capabilities', {}) else {})}
            if own: st[i] = own
        if st: p['states'] = st
    low = src['character']['character'].lower(); parts, items, keep = [], [], []
    for p in src['character']['baseParts']:
        if p['part'] in ('Body', 'Head'): keep.append(p); continue
        name = p['mesh'].split('_', 1)[1].lower(); i = f'{low}_{p["part"].lower()}_default' if p['default'] else f'{low}_{name}'; items.append(dict(id=i, displayName=i, part=p['part'], mesh=p['mesh'], material=p['material']))
        if p.get('shapeKeys'): items[-1].update(shapeKeys=p['shapeKeys'], **({'compressionShapes': ['Hat_Compress']} if 'Hat_Compress' in p['shapeKeys'] else {}))
        if p['default']: parts.append(dict(id=p['part'], displayName=p['part'], menuOrder=len(parts) + 1, optional=p['part'] != 'Eyes', default=i))
    src['character']['baseParts'] = keep; src['appearance'] = dict(parts=parts, items=items)
    for n, d in src.items(): write_json(os.path.join(folder, n + '.json'), {**dict(schemaVersion=SCHEMA_VERSION), **d, 'schemaVersion': SCHEMA_VERSION})
    return sorted(src)


# ---------------------------------------------------------------- reports
class Report:
    """checks of one step. fail = critical (stops the pipeline), warn = passes with a notice"""
    def __init__(self, step, limits=None):
        self.step, self.limits, self.fails, self.warns, self.count, self.worst = step, limits or {}, [], [], 0, {}

    def ok(self, good, text, critical=True):
        self.count += 1
        if not good: (self.fails if critical else self.warns).append(text)
        return bool(good)

    def limit(self, key, value, where):
        """compares a measure with Metadata/validation.json; not-a-number is always a failure"""
        r = self.limits[key]; self.count += 1; bad = value != value
        if bad or value >= self.worst.get(key, (-1, ''))[0]: self.worst[key] = (value, where)
        if bad or value > r['fail']: self.fails.append(f'{where}: {key} {value:.5g} passa do limite {r["fail"]}')
        elif value > r.get('warn', r['fail']): self.warns.append(f'{where}: {key} {value:.5g} acima do normal ({r["warn"]})')

    def save(self, path):
        write_json(path, dict(step=self.step, checks=self.count, critical=self.fails, warnings=self.warns, worst={k: dict(value=v, where=w) for k, (v, w) in self.worst.items()}))

    def finish(self, path):
        """writes the report and ends the process: 0 = no critical failure, 2 = critical failure"""
        import sys
        self.save(path)
        for t in self.fails[:20]: print('CRITICO', t)
        for t in self.warns[:20]: print('AVISO', t)
        print(f'VALIDACAO {self.step}: {self.count} checagens, {len(self.fails)} criticas, {len(self.warns)} avisos'); sys.stdout.flush(); sys.exit(2 if self.fails else 0)


if __name__ == '__main__':      # python3 tf_meta.py  -> checks Metadata/*.json without Blender;  python3 tf_meta.py migrar [pasta]  -> version 2 to 3
    import sys
    folder = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Metadata')
    try:
        if sys.argv[1:2] == ['migrar']: print('migrados:', ', '.join(migrate(folder)) or 'nada a fazer')
        s = load(folder)
    except MetadataError as e: print(e); sys.exit(1)
    print(f'METADADOS OK: {len(s["garments"]["garments"])} pecas, {len(s["outfits"]["presets"])} conjuntos, {len(s["appearance"]["items"])} aparencias, {len(s["animations"]["animations"])} animacoes')
