"""Transactional installation of the tested package into Assets/<Name>.

Only files listed as managed are ever touched. Order: check the package -> look for conflicts -> back up -> replace -> verify -> record.
Any failure (or a crash found on the next run) puts every file back.
  python3 deploy.py status <Assets/Nome>        what is managed and what was changed by hand
  python3 deploy.py recover <Assets/Nome>       undo an installation that was interrupted
"""
import fnmatch, hashlib, json, os, re, shutil, subprocess, sys
import meta

MANIFEST = 'Metadata/Manifest.json'
NAME, MANAGED, BUILT, MERGED = '', (), (), ()


def use(name):
    """which character this process works on: the names of the files it may touch"""
    global NAME, MANAGED, BUILT, MERGED
    NAME = name
    MANAGED = (f'Models/{name}_Modular.fbx', 'Animations/*.fbx', f'Animations/{name}.controller', f'Textures/*/T_{name}_*.png', f'Materials/M_{name}_*.mat', f'Prefabs/{name}.prefab') + tuple(f'Metadata/{n}.json' for n in meta.RUNTIME)
    BUILT = (f'Animations/{name}.controller', 'Materials/*', 'Prefabs/*')          # made by CharacterBuilder inside Unity
    MERGED = (f'Animations/{name}.controller',)          # built on top of what the game already has: hand edits are kept and are not a conflict


class DeployError(Exception):
    pass


def match(rel, patterns): return any(fnmatch.fnmatchcase(rel, p) and rel.count('/') == p.count('/') for p in patterns)
def managed(rel): return match(rel, MANAGED)


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def scan(root):
    """managed files present under root"""
    out = []
    for d, _, fs in os.walk(root): out += [os.path.relpath(os.path.join(d, f), root).replace(os.sep, '/') for f in fs]
    return sorted(r for r in out if managed(r))


def guid(meta):
    try:
        with open(meta, encoding='utf-8') as f: m = re.search(r'^guid: ([0-9a-f]{32})$', f.read(), re.M)
    except OSError: return None
    return m and m.group(1)


def write_manifest(stage, build_id, fingerprint, unity):
    files = {r: dict(sha256=sha(f'{stage}/{r}'), guid=guid(f'{stage}/{r}.meta')) for r in scan(stage)}
    meta.write_json(f'{stage}/{MANIFEST}', dict(schemaVersion=meta.SCHEMA_VERSION, character=NAME, buildId=build_id, inputFingerprint=fingerprint, unity=unity, files=files)); return files


def read_manifest(root):
    p = f'{root}/{MANIFEST}'
    return meta.read_json(p) if os.path.exists(p) else None


def check_stage(stage):
    """the package must be complete and intact before the game is touched"""
    E = []; m = read_manifest(stage)
    if not m: return ['pacote sem Manifest.json']
    have = scan(stage); E += [f'pacote: {r} fora do manifesto ou ausente' for r in sorted(set(have) ^ set(m['files']))]; seen = {}
    for r in have:
        if r not in m['files']: continue
        if sha(f'{stage}/{r}') != m['files'][r]['sha256']: E.append(f'pacote: {r} corrompido')
        g = guid(f'{stage}/{r}.meta')
        if not g or g != m['files'][r]['guid']: E.append(f'pacote: {r} sem .meta valido')
        elif g in seen: E.append(f'pacote: GUID repetido em {r} e {seen[g]}')
        seen[g] = r
    E += meta.runtime_errors(f'{stage}/Metadata', [r for r in have if r.startswith('Textures/')])
    if not E:
        a, c, f = (meta.read_json(f'{stage}/Metadata/{n}.json') for n in ('Animations', 'ClothingCatalog', 'CharacterFoundation'))
        if {a['buildId'], c['buildId']} != {m['buildId']}: E.append('pacote: metadados de outra exportacao')
        E += [f'pacote: clipe {x}' for x in sorted({f'Animations/{i["id"]}.fbx' for i in a['animations']} ^ {r for r in have if r.startswith('Animations/') and r.endswith('.fbx')})]
        E += [f'pacote: material {x}' for x in sorted({f'Materials/{i["material"]}.mat' for i in c['items']} | {f'Materials/{i["name"]}.mat' for i in f['materials']}) if x not in have]
    return E


def git_clean(path):
    """True when git has exactly this content; the fallback when the game has no manifest yet"""
    try:
        d, n = os.path.split(path); r = subprocess.run(['git', '-C', d, 'status', '--porcelain', '--ignored', '--', n], capture_output=True, text=True, timeout=30)
        return r.returncode == 0 and not r.stdout.strip()
    except (OSError, subprocess.SubprocessError): return False


def conflicts(target, incoming=None):
    """managed files changed by hand since the last installation"""
    m = read_manifest(target); out = []
    for r in scan(target):
        if match(r, MERGED): continue
        p = f'{target}/{r}'; now = sha(p)
        if incoming and incoming.get(r, {}).get('sha256') == now: continue
        if m and r in m['files']:
            if now != m['files'][r]['sha256']: out.append((r, 'alterado a mao desde a ultima exportacao'))
        elif not git_clean(p): out.append((r, 'nao veio de uma exportacao registrada'))
    if m: out += [(r, 'apagado a mao') for r in m['files'] if not os.path.exists(f'{target}/{r}') and (incoming is None or r in incoming)]
    return out


def plan(stage, target):
    new = read_manifest(stage)['files']; old = scan(target); put, drop = [], []
    for r, v in new.items():
        p = f'{target}/{r}'; exists = os.path.exists(p); g = guid(p + '.meta')
        if exists and g and g != v['guid']: raise DeployError(f'{r}: o GUID mudaria de {g} para {v["guid"]} e quebraria as cenas')
        if not exists or sha(p) != v['sha256']: put.append(r)
        if not g or ((r in put or match(r, MERGED)) and sha(p + '.meta') != sha(f'{stage}/{r}.meta')): put.append(r + '.meta')      # .meta of an unchanged asset is left alone; the one of the Animator holds what the export manages
    for r in old:
        if r not in new: drop += [r] + ([r + '.meta'] if os.path.exists(f'{target}/{r}.meta') else [])
    for d in sorted({os.path.dirname(r) for r in new}):
        if os.path.exists(f'{stage}/{d}.meta') and not os.path.exists(f'{target}/{d}.meta'): put.append(d + '.meta')
    if put or drop or not os.path.exists(f'{target}/{MANIFEST}') or sha(f'{target}/{MANIFEST}') != sha(f'{stage}/{MANIFEST}'):
        put.append(MANIFEST)
        if os.path.exists(f'{stage}/{MANIFEST}.meta') and not os.path.exists(f'{target}/{MANIFEST}.meta'): put.append(MANIFEST + '.meta')
    return put, drop


def marks(root):
    """hash of everything the game can edit by hand and the package is built on: the Animator and the import settings (animation events live there)"""
    return {x: sha(f'{root}/{x}') for r in scan(root) for x in ([r] if match(r, MERGED) else []) + [r + '.meta'] if os.path.exists(f'{root}/{x}')}


def animator_losses(before, after, ours=()):
    """what an Animator file had and a new version of it no longer has: objects (states, transitions, layers, behaviours...) and links to other files.
    ours: GUIDs of clips of this package that were removed on purpose"""
    def read(p):
        with open(p, encoding='utf-8') as f: t = f.read()
        names = {i: (re.search(r'^  m_Name: (.+)$', b, re.M) or [0, k])[1] for k, i, b in re.findall(r'^--- !u!(\d+) &(-?\d+)[^\n]*\n(.*?)(?=^--- |\Z)', t, re.M | re.S)}
        return names, set(re.findall(r'guid: ([0-9a-f]{32})', t)), set(re.findall(r'^  - m_Name: (.+)$', t, re.M))
    (a, ga, pa), (b, gb, pb) = read(before), read(after)
    return [f'objeto {n} ({i})' for i, n in a.items() if i not in b] + [f'ligacao com {g}' for g in sorted(ga - gb - set(ours))] + [f'parametro ou camada {n}' for n in sorted(pa - pb)]


def _replace(src, dst):
    """the reader sees the old file or the new one, never half. Unity ignores names that start with a dot"""
    os.makedirs(os.path.dirname(dst), exist_ok=True); t = os.path.join(os.path.dirname(dst), '.' + os.path.basename(dst) + '.deploy')
    try:
        shutil.copyfile(src, t)
        with open(t, 'rb+') as f: os.fsync(f.fileno())
        os.replace(t, dst)
    finally:
        if os.path.exists(t): os.remove(t)


def rollback(target, backup):
    """put back everything listed in the journal of an unfinished installation"""
    j = meta.read_json(f'{backup}/journal.json')
    if os.path.realpath(j['target']) != os.path.realpath(target): raise DeployError(f'o backup em {backup} e de outra pasta: {j["target"]}')
    for r, h in j['before'].items():
        p = f'{target}/{r}'
        if h is None:
            if os.path.exists(p): os.remove(p)
        elif not os.path.exists(p) or sha(p) != h: _replace(f'{backup}/files/{r}', p)
    for d in reversed(j['newFolders']):
        if os.path.isdir(f'{target}/{d}') and not os.listdir(f'{target}/{d}'): os.rmdir(f'{target}/{d}')
    bad = [r for r, h in j['before'].items() if (sha(f'{target}/{r}') if os.path.exists(f'{target}/{r}') else None) != h]
    if bad: raise DeployError(f'rollback incompleto em {bad}; os originais continuam em {backup}/files')
    shutil.rmtree(backup)


def recover(target, backup, say=print):
    if os.path.exists(f'{backup}/journal.json'): rollback(target, backup); say('  instalacao interrompida encontrada e desfeita'); return True
    if os.path.isdir(backup): shutil.rmtree(backup)          # stopped before the first change
    return False


def deploy(stage, target, backup, accept_conflicts=False, say=print, fault=None, seen=None):
    """returns (files written, files removed). fault(i, path) is called before each change: the tests use it to break the copy.
    seen: marks() of the game when the package was built; a newer hand edit is never overwritten"""
    recover(target, backup, say); E = check_stage(stage)
    if E: raise DeployError('pacote recusado:\n  ' + '\n  '.join(E))
    late = [r for r, h in marks(target).items() if seen is not None and seen.get(r) != h] + [r for r in seen or {} if not os.path.exists(f'{target}/{r}')]
    if late: raise DeployError('conflito, nada foi alterado: ' + ', '.join(sorted(set(late))) + ' mudou enquanto o pacote era testado. Rode de novo')
    clash = conflicts(target, read_manifest(stage)['files'])
    if clash and not accept_conflicts:
        raise DeployError('conflito, nada foi alterado:\n  ' + '\n  '.join(f'{r}: {w}' for r, w in clash) + '\n  Guarde sua mudanca em outro arquivo (ou no .blend / Metadata), ou repita com --aceitar-conflitos para substituir.')
    put, drop = plan(stage, target)
    if not put and not drop: return [], []
    os.makedirs(f'{backup}/files'); before = {}
    for r in put + drop:
        p = f'{target}/{r}'; before[r] = sha(p) if os.path.exists(p) else None
        if before[r]:
            os.makedirs(os.path.dirname(f'{backup}/files/{r}'), exist_ok=True); shutil.copy2(p, f'{backup}/files/{r}')
            if sha(f'{backup}/files/{r}') != before[r]: raise DeployError(f'backup de {r} falhou; nada foi alterado')
    folders = sorted({os.path.dirname(r) for r in put if not os.path.isdir(f'{target}/{os.path.dirname(r)}')})
    meta.write_json(f'{backup}/journal.tmp', dict(target=os.path.abspath(target), before=before, newFolders=folders)); os.replace(f'{backup}/journal.tmp', f'{backup}/journal.json')
    try:
        last = [r for r in put if r.startswith(MANIFEST)]; rest = sorted((r for r in put if r not in last), key=lambda r: not r.endswith('.meta'))
        for i, r in enumerate(rest + drop + last[::-1]):       # .meta before its asset, so an open Unity never invents a GUID; the manifest goes last
            if fault: fault(i, r)
            if r in drop: os.remove(f'{target}/{r}')
            else: _replace(f'{stage}/{r}', f'{target}/{r}')
        m = read_manifest(stage)['files']; bad = [r for r in m if not os.path.exists(f'{target}/{r}') or sha(f'{target}/{r}') != m[r]['sha256'] or guid(f'{target}/{r}.meta') != m[r]['guid']]
        bad += sorted(set(scan(target)) - set(m))
        if bad: raise DeployError(f'verificacao final falhou em {bad}')
    except BaseException as e:
        rollback(target, backup)
        if isinstance(e, (KeyboardInterrupt, SystemExit)): raise
        raise DeployError(f'{e}. Todos os arquivos voltaram ao estado anterior') from e
    shutil.rmtree(backup); return put, drop


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('status', 'recover'): print(__doc__); sys.exit(64)
    t = os.path.abspath(sys.argv[2]); use(os.path.basename(t)); b = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'ArtSource', NAME, '.build', 'backup')
    if sys.argv[1] == 'recover': print('desfeito' if recover(t, b) else 'nada a desfazer'); sys.exit(0)
    m = read_manifest(t); c = conflicts(t); print(f'{len(scan(t))} arquivos gerenciados, buildId {m["buildId"] if m else "sem manifesto"}'); [print(' ', r + ':', w) for r, w in c]; [print(' ', r + ': editado a mao, sera mantido') for r in scan(t) if m and match(r, MERGED) and r in m['files'] and sha(f'{t}/{r}') != m['files'][r]['sha256']]; sys.exit(3 if c else 0)
