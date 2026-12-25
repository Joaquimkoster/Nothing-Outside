"""Rules of clothes and appearance: what can be worn together and what an outfit shows. Pure Python, no garment or character named here.

The same rules run in the game (Assets/Scripts/Characters/WardrobeRules.cs); the Unity test replays the cases made by job_meta.py and compares both.
Garments are the expanded items of meta.expand(); every list keeps the order things were put on.
"""
KINDS = dict(garment=lambda i: i['id'], slot=lambda i: i['slot'], category=lambda i: i['category'], layer=lambda i: str(i['layer']))


def matches(target, item):
    """'slot:LowerBody', 'category:belt', 'layer:3' or 'garment:Belt_Woven' against one garment"""
    kind, _, name = target.partition(':'); return kind in KINDS and KINDS[kind](item) == name


def clash(a, b):
    """same slot, or one of them refuses the other"""
    return a['id'] != b['id'] and (a['slot'] == b['slot'] or refuses(a, b))


def refuses(a, b): return any(matches(t, b) for t in a['incompatible']) or any(matches(t, a) for t in b['incompatible'])


def met(rule, others, points=()):
    return any(t[11:] in points if t.startswith('attachment:') else any(matches(t, o) for o in others) for t in rule['anyOf'])


def supported(worn, points=()):
    """garments whose needs are met, starting from the ones that need nothing: two garments that only hold each other do not count"""
    good = []; more = True
    while more:
        more = False
        for i in worn:
            if i not in good and all(met(r, good, points) for r in i['requires']): good.append(i); more = True
    return [i for i in worn if i in good]


def accepts(look, item):
    """compatibleAccessories of a hair or beard only judges what goes on the head"""
    return not item['onHead'] or not look['compatibleAccessories'] or any(matches(t, item) for t in look['compatibleAccessories'])


def finish(good, lost, points):
    """the answer of one operation: refused when a garment that would fall says so"""
    for i in lost:
        if any(r['onLoss'] == 'reject' and not met(r, good, points) for r in i['requires']): return f'{i["id"]} impede'
    return ''


def equip(by, worn, new, points=(), looks=()):
    """(refusal or '', worn afterwards)"""
    if new not in by: return 'peca desconhecida ' + new, worn
    it = by[new]; now = [by[i] for i in worn if i != new]; out = [x for x in now if clash(it, x)]
    if any(refuses(it, x) and 'reject' in (it['onConflict'], x['onConflict']) for x in out): return f'{new} nao combina com o que esta vestido', worn
    if not all(accepts(l, it) for l in looks): return f'{new} nao combina com a aparencia', worn
    want = [x for x in now if x not in out] + [it]; good = supported(want, points)
    if it not in good: return f'{new} precisa de outra peca', worn
    why = finish(good, [x for x in want if x not in good], points); return why, worn if why else [x['id'] for x in good]


def unequip(by, worn, name, points=()):
    """name: garment or slot"""
    want = [by[i] for i in worn if i != name and by[i]['slot'] != name]; good = supported(want, points)
    why = finish(good, [x for x in want if x not in good], points); return why, worn if why else [x['id'] for x in good]


def problems(by, ids, points=()):
    """why a complete outfit is not valid; [] = ok"""
    E = [f'peca desconhecida {i}' for i in ids if i not in by] + [f'peca repetida {i}' for i in sorted({i for i in ids if ids.count(i) > 1})]
    got = [by[i] for i in ids if i in by]
    for n, a in enumerate(got):
        for b in got[n + 1:]:
            if a['id'] != b['id'] and a['slot'] == b['slot']: E.append(f'duas pecas no slot {a["slot"]}: {a["id"]}, {b["id"]}')
            elif a['id'] != b['id'] and refuses(a, b): E.append(f'{a["id"]} nao combina com {b["id"]}')
    good = supported(got, points)
    for i in got:
        if i not in good: E.append(f'{i["id"]} precisa de algo em ' + ' e '.join(' ou '.join(t.partition(':')[2] for t in r['anyOf']) for r in i['requires'] if not met(r, good, points)))
    return E


def repair(by, ids, points=()):
    """a saved outfit that may be old or wrong: the first garment of a conflict stays, what has no support comes off"""
    got = []
    for i in ids:
        if i in by and by[i] not in got and not any(clash(by[i], x) for x in got): got.append(by[i])
    return [i['id'] for i in supported(got, points)]


def catalog_problems(items, points=()):
    """references that lead nowhere and garments that could never be put on (alone in a circle, or always refused)"""
    E = []
    for i in items:
        for where, targets in [('incompatibleWith', i['incompatible']), ('visibleWith', i['visibleWith'])] + [('requires', r['anyOf']) for r in i['requires']]:
            for t in targets:
                if t.startswith('attachment:'):
                    if where != 'requires' or t[11:] not in points: E.append(f'peca {i["id"]}: {where}: {t} nao existe')
                elif not any(matches(t, x) for x in items if x is not i): E.append(f'peca {i["id"]}: {where}: {t} nao existe')
    if E: return E
    good = []; more = True
    while more:
        more = False
        for i in items:
            if i not in good and all(met(r, [x for x in good if not clash(i, x)], points) for r in i['requires']): good.append(i); more = True
    for i in items:
        if i in good: continue
        if any(not met(r, [x for x in items if x is not i and not clash(i, x)], points) for r in i['requires']): E.append(f'peca {i["id"]}: requires: so e atendido por pecas que ela recusa')
        else: E.append(f'peca {i["id"]}: dependencia circular')
    return E


# ---------------------------------------------------------------- states and looks
def state_of(item, states, name):
    """states: {garment: {state: value}}; what is not there is at its default"""
    s = next((s for s in item['states'] if s['id'] == name), None); v = states.get(item['id'], {}).get(name)
    return s and (v if any(x['id'] == v for x in s['values']) else s['default'])


def active(item, states, when):
    if when in ('', 'always'): return True
    name, _, value = when.partition('.'); return state_of(item, states, name) == value


def resolve(items, worn, states, looks, fixed):
    """what a (valid) outfit shows: visible meshes, hidden regions per mesh, shapes (0 to 1) per mesh, hair compressed
    looks: chosen appearance items; fixed: meshes that are always there"""
    by = {i['id']: i for i in items}; worn = [by[i] for i in worn]; visible = set(fixed); hidden = {}; shapes = {}
    for i in worn:
        if i['visibleWith'] and not any(matches(t, o) for t in i['visibleWith'] for o in worn if o is not i): continue
        visible.add(i['meshName']); visible |= {v['mesh'] for v in i['variants'] if active(i, states, v['when'])}
        for h in i['hides']:
            if active(i, states, h['when']): hidden.setdefault(h['mesh'], set()).update(h['regions'])
    flat = any(active(i, states, w) for i in worn for w in i['compressesHairWhen'])
    for l in looks:
        if not any(matches(h['target'], i) and active(i, states, h['when']) for h in l['hiddenBy'] for i in worn): visible.add(l['meshName'])
        for s in l['compressionShapes']: shapes.setdefault(l['meshName'], {})[s] = int(flat)
    visible -= {m for m, r in hidden.items() if '*' in r}
    top = max((i for i in worn if i['fitSurface']), key=lambda i: i['layer'], default=None)
    surface = 'Bare' if top is None else next((s['surface'] for s in top['fitSurfaceStates'] if active(top, states, s['when'])), top['fitSurface'])
    for l in looks:         # hair that lies over a collar or a thick sweater
        for s in l['fitShapes']: shapes.setdefault(l['meshName'], {})[s] = int(s == (surface if surface in l['fitShapes'] else next((f['shape'] for f in l['fitFallbacks'] if f['surface'] == surface), '')))
    for i in items:
        for s in i['states']:
            now = state_of(i, states, s['id']); w = {x['shape']: 0 for v in s['values'] for x in v['shapes']}; w.update({x['shape']: x['weight'] for v in s['values'] if v['id'] == now for x in v['shapes']})
            for m in [i['meshName']] + [v['mesh'] for v in i['variants']] if w else []: shapes.setdefault(m, {}).update(w)
        if i['fitShapes']:
            use = surface if surface in i['fitShapes'] else next((f['shape'] for f in i['fitFallbacks'] if f['surface'] == surface), '')
            for s in i['fitShapes']: shapes.setdefault(i['meshName'], {})[s] = int(s == use)
    return visible, hidden, shapes, flat
