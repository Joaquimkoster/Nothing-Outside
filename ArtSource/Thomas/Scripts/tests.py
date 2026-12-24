"""python3 tests.py        quick tests of metadata, processes and installation, in a temporary folder (no Blender, no Unity)
python3 tests.py extensao   adds a temporary garment and a temporary clip to a COPY of the source and runs the real pipeline on it"""
import copy, hashlib, json, os, shutil, signal, subprocess, sys, tempfile, time, unittest
sys.dont_write_bytecode = True
import tf_meta, deploy, pipeline
S = os.path.dirname(os.path.abspath(__file__)); META = os.path.join(os.path.dirname(S), 'Metadata')
SCHEMA = tf_meta.read_json(META + '/schema.json')


class Metadata(unittest.TestCase):
    def setUp(self): self.src = tf_meta.load(META)
    def garment(self, i): return next(g for g in self.src['garments']['garments'] if g['id'] == i)
    def refuse(self, part): E = tf_meta.check(self.src, SCHEMA); self.assertTrue(any(part in e for e in E), E)

    def test_source_is_valid(self): self.assertEqual(tf_meta.check(self.src, SCHEMA), [])
    def test_duplicate_id(self): G = self.src['garments']['garments']; G.append(copy.deepcopy(G[0])); self.refuse('peca repetido')
    def test_unknown_slot(self): self.src['garments']['garments'][0]['slot'] = 'Tail'; self.refuse('slot desconhecido')
    def test_unknown_field(self): self.src['garments']['garments'][0]['colour'] = 'x'; self.refuse('campo desconhecido')
    def test_wrong_schema_version(self): self.src['garments']['schemaVersion'] = 1; self.refuse('deveria ser 2')
    def test_unknown_region(self): self.garment('Boots_Leather')['hides'][0]['regions'] = ['Tail']; self.refuse('regiao desconhecida')
    def test_state_without_capability(self): del self.garment('Jacket_Olive')['capabilities']['zipper']; self.refuse('nao tem essa capacidade')
    def test_hood_needs_both_meshes(self): self.garment('Jacket_Olive')['variants'].pop(); self.refuse('capuz precisa')
    def test_preset_same_slot(self): self.src['outfits']['presets'][0]['items'].append('Jacket_Brown'); self.refuse('duas pecas no slot')
    def test_preset_required_slot(self): self.src['outfits']['presets'][0]['items'].remove('Trousers_Cargo'); self.refuse('precisa de algo em LowerBody')
    def test_preset_incompatible(self): self.garment('Tshirt_Gray')['compatibility'] = dict(incompatibleWith=['Boots_Leather']); self.refuse('nao combina')
    def test_unknown_export_bone(self): self.src['animations']['animations'][0]['export'] = dict(scale=['Tail']); self.refuse('osso desconhecido')
    def test_missing_threshold(self): del self.src['validation']['limits']['boneScale']; self.refuse('falta "boneScale"')

    def test_repeated_key(self):
        with tempfile.NamedTemporaryFile('w', suffix='.json') as f:
            f.write('{"a": 1, "a": 2}'); f.flush(); self.assertRaises(tf_meta.MetadataError, tf_meta.read_json, f.name)

    def test_new_garment_needs_no_code(self):
        """a second hooded zip jacket and new trousers get every rule from their own entry and their slot"""
        G = self.src['garments']['garments']; j = json.loads(json.dumps(self.garment('Jacket_Olive')).replace('Jacket_Olive', 'Raincoat')); G.append(j)
        t = copy.deepcopy(self.garment('Trousers_Cargo')); t.update(id='Jeans', mesh='Thomas_Jeans', material='M_Thomas_Jeans'); G.append(t); self.assertEqual(tf_meta.check(self.src, SCHEMA), [])
        vis, hid, sh, flat = tf_meta.resolve(tf_meta.expand(self.src), ['Raincoat', 'Jeans', 'Boots_Leather', 'Backpack_Small'], zipped=False, hood=True)
        self.assertIn('Thomas_Raincoat_HoodUp', vis); self.assertNotIn('Thomas_Raincoat_HoodDown', vis); self.assertEqual(hid['Thomas_Jeans'], {'Waist', 'Cuff'}); self.assertTrue(flat)
        self.assertEqual((sh['Thomas_Raincoat']['Jacket_Open'], sh['Thomas_Backpack_Small']['Hood_Up']), (1, 1))

    def test_channels_default_and_extra(self):
        bones = list(self.src['skeleton']); self.assertTrue(all(tf_meta.channels(self.src, a['id'], bones) == ({'Root', 'Hips'}, set()) for a in self.src['animations']['animations'] if 'export' not in a))
        self.src['animations']['animations'][0]['export'] = dict(translation=['Hand_L'], scale=['*']); self.assertEqual(tf_meta.channels(self.src, self.src['animations']['animations'][0]['id'], bones), ({'Root', 'Hips', 'Hand_L'}, set(bones)))


class Limits(unittest.TestCase):
    def test_levels(self):
        r = tf_meta.Report('t', dict(x=dict(warn=1, fail=2, why=''))); r.limit('x', 1, 'a'); r.limit('x', 1.5, 'b'); self.assertEqual((len(r.fails), len(r.warns)), (0, 1))
        r.limit('x', 2.1, 'c'); r.limit('x', float('nan'), 'd'); self.assertEqual(len(r.fails), 2)
    def test_exit_code(self):
        for good, code in ((True, 0), (False, 2)):
            r = tf_meta.Report('t'); r.ok(good, 'x')
            with tempfile.TemporaryDirectory() as d, self.assertRaises(SystemExit) as e, open(os.devnull, 'w') as n:
                old, sys.stdout = sys.stdout, n
                try: r.finish(d + '/r.json')
                finally: sys.stdout = old
            self.assertEqual(e.exception.code, code)


def tree(root): return {os.path.relpath(os.path.join(d, f), root): deploy.sha(os.path.join(d, f)) for d, _, fs in os.walk(root) for f in fs}


class Deploy(unittest.TestCase):
    """a small package in the real layout, installed over a fake game folder"""
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.tmp); self.game, self.bak = self.tmp + '/Assets/Thomas', self.tmp + '/backup'; self.stage = self.package('v1')
        self.put(self.game + '/Scripts/ThomasOutfit.cs', 'mine'); self.put(self.game + '/Prefabs/MyVariant.prefab', 'mine'); self.put(self.game + '/Animations/MyOwn.controller', 'mine')
    def put(self, p, t): os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w').write(t)
    def package(self, build, clips=('Idle', 'Run'), body='body'):
        D = f'{self.tmp}/stage_{build}'; shutil.rmtree(D, ignore_errors=True); w = lambda r, t: (self.put(f'{D}/{r}', t), self.put(f'{D}/{r}.meta', f'fileFormatVersion: 2\nguid: {hashlib.md5(r.encode()).hexdigest()}\n'))
        h = dict(schemaVersion=tf_meta.SCHEMA_VERSION, buildId=build); w('Models/Thomas_Modular.fbx', body)
        for c in clips: w(f'Animations/{c}.fbx', c + build)
        w('Animations/Thomas_Animator.controller', 'c' + build); w('Prefabs/Thomas.prefab', 'p'); w('Materials/M_Thomas_Body.mat', 'm'); w('Textures/Body/T_Thomas_Body.png', 't')
        J = lambda n, **d: w(f'Metadata/{n}.json', json.dumps({**h, **d}))
        J('CharacterFoundation', baseParts=[dict(mesh='Thomas_Body')], materials=[dict(name='M_Thomas_Body', texture='Textures/Body/T_Thomas_Body.png')]); J('ClothingCatalog', items=[], slots=[], meshRegions=[], headMeshes=[]); J('OutfitPresets', defaultPreset='Base', presets=[dict(id='Base', items=[])])
        J('Animations', animations=[dict(id=c) for c in clips]); deploy.write_manifest(D, build, 'fp' + build, 'test'); self.put(f'{D}/{deploy.MANIFEST}.meta', 'fileFormatVersion: 2\nguid: ' + 'a' * 32 + '\n'); return D
    def go(self, stage=None, **k): return deploy.deploy(stage or self.stage, self.game, self.bak, say=lambda t: None, **k)

    def test_install_update_and_repeat(self):
        self.go(); self.assertEqual(self.go(), ([], [])); g = deploy.guid(self.game + '/Models/Thomas_Modular.fbx.meta'); keep = os.stat(self.game + '/Models/Thomas_Modular.fbx').st_mtime_ns
        put, drop = self.go(self.package('v2', clips=('Idle',))); self.assertEqual(drop, ['Animations/Run.fbx', 'Animations/Run.fbx.meta']); self.assertNotIn('Models/Thomas_Modular.fbx', put)
        self.assertEqual((deploy.guid(self.game + '/Models/Thomas_Modular.fbx.meta'), os.stat(self.game + '/Models/Thomas_Modular.fbx').st_mtime_ns), (g, keep))
        for f in ('Scripts/ThomasOutfit.cs', 'Prefabs/MyVariant.prefab', 'Animations/MyOwn.controller'): self.assertEqual(open(f'{self.game}/{f}').read(), 'mine')
        self.assertFalse(os.path.exists(self.bak))

    def test_rollback_at_every_step(self):
        self.go(); before = tree(self.game); new = self.package('v2', clips=('Idle', 'Walk'), body='new'); steps = []; probe = self.tmp + '/probe'; shutil.copytree(self.game, probe)
        deploy.deploy(new, probe, self.tmp + '/b2', say=lambda t: None, fault=lambda i, r: steps.append(r)); self.assertGreater(len(steps), 8)
        for n in range(len(steps)):
            def fault(i, r):
                if i == n: raise OSError('disco cheio (simulado)')
            with self.assertRaises(deploy.DeployError): self.go(new, fault=fault)
            self.assertEqual(tree(self.game), before, f'passo {n}'); self.assertFalse(os.path.exists(self.bak))

    def test_killed_in_the_middle_is_undone_next_time(self):
        self.go(); before = tree(self.game); new = self.package('v2', body='new')
        code = f"import sys,os,signal; sys.path.insert(0,{S!r}); import deploy; deploy.deploy({new!r},{self.game!r},{self.bak!r},fault=lambda i,r: i==4 and os.kill(os.getpid(),signal.SIGKILL))"
        self.assertEqual(subprocess.run([sys.executable, '-c', code]).returncode, -signal.SIGKILL); self.assertNotEqual(tree(self.game), before)
        self.assertTrue(deploy.recover(self.game, self.bak, say=lambda t: None)); self.assertEqual(tree(self.game), before)

    def test_conflict_is_reported_and_nothing_changes(self):
        self.go(); self.put(self.game + '/Prefabs/Thomas.prefab', 'edited by hand'); before = tree(self.game); new = self.package('v2'); self.assertRaisesRegex(deploy.DeployError, 'Prefabs/Thomas.prefab: alterado a mao', self.go, new); self.assertEqual(tree(self.game), before)
        self.go(new, accept_conflicts=True); self.assertEqual(open(self.game + '/Prefabs/Thomas.prefab').read(), 'p')

    def test_unregistered_files_are_a_conflict(self): self.put(self.game + '/Models/Thomas_Modular.fbx', 'unknown'); self.assertRaisesRegex(deploy.DeployError, 'conflito', self.go)
    def test_damaged_package(self): self.put(self.stage + '/Models/Thomas_Modular.fbx', 'x'); self.assertRaisesRegex(deploy.DeployError, 'corrompido', self.go)
    def test_old_metadata_with_new_assets(self): shutil.copy(self.package('v0') + '/Metadata/Animations.json', self.stage + '/Metadata/'); deploy.write_manifest(self.stage, 'v1', 'x', 't'); self.assertRaisesRegex(deploy.DeployError, 'exportacoes diferentes', self.go)
    def test_missing_clip(self): os.remove(self.stage + '/Animations/Run.fbx'); deploy.write_manifest(self.stage, 'v1', 'x', 't'); self.assertRaisesRegex(deploy.DeployError, 'clipe Animations/Run.fbx', self.go)
    def test_guid_change_is_refused(self): self.go(); p = self.game + '/Models/Thomas_Modular.fbx.meta'; self.put(p, 'fileFormatVersion: 2\nguid: ' + 'b' * 32 + '\n'); self.assertRaisesRegex(deploy.DeployError, 'GUID mudaria', self.go, self.package('v2'))


class Processes(unittest.TestCase):
    def setUp(self): self.tmp = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.tmp); self.out = sys.stdout; sys.stdout = open(os.devnull, 'w'); self.addCleanup(lambda: (sys.stdout.close(), setattr(sys, 'stdout', self.out)))
    def task(self, n, code): return n, [sys.executable, '-c', code], f'{self.tmp}/{n}.log', {}
    def test_exit_codes(self): self.assertEqual(pipeline.Runner(2, False, False).run('t', [self.task('a', 'pass'), self.task('b', 'raise SystemExit(7)')]), dict(a=0, b=7))
    def test_never_more_than_the_limit(self):
        code = "import time;t=time.time();time.sleep(.6);print(t,time.time())"
        for w in (1, 2):
            pipeline.Runner(w, False, False).run('t', [self.task(str(i), code) for i in range(4)]); T = [tuple(map(float, open(f'{self.tmp}/{i}.log').read().split())) for i in range(4)]
            self.assertLessEqual(max(sum(a <= t < b for a, b in T) for t, _ in T), w)
    def test_timeout_kills_the_whole_family(self):
        r = pipeline.Runner(1, False, False); code = "import subprocess,time;p=subprocess.Popen(['sleep','60']);print(p.pid,flush=True);time.sleep(60)"
        with self.assertRaises(pipeline.Stop): r.run('t', [self.task('x', code)], timeout=1)
        time.sleep(.2); pid = open(self.tmp + '/x.log').read().strip(); self.assertFalse(os.path.exists('/proc/' + pid) and open(f'/proc/{pid}/stat').read().rsplit(')', 1)[1].split()[0] != 'Z')


EXTEND = '''
import bpy, sys, math
T = bpy.data.objects
def clone(old, new, mat):
    o = T[old].copy(); o.data = T[old].data.copy(); o.name = o.data.name = new; T[old].users_collection[0].objects.link(o); m = bpy.data.materials.get(mat) or bpy.data.materials['M_Thomas_Jacket_Olive'].copy(); m.name = mat; o.data.materials[0] = m
    for x in o.modifiers: x.object = T['Thomas_Armature'] if x.type == 'ARMATURE' else getattr(x, 'object', None)
for s in ('', '_HoodDown', '_HoodUp'): clone('Thomas_Jacket_Olive' + s, 'Thomas_Teste_Parka' + s, 'M_Thomas_Teste_Parka')
clone('Thomas_Hair', 'Thomas_Hair_Teste', 'M_Thomas_Hair')
A = T['Thomas_Armature']; a = bpy.data.actions['Idle'].copy(); a.name = 'Teste_Canais'; a.use_fake_user = True; A.animation_data.action = a; A.animation_data.action_slot = a.slots[0]
p = A.pose.bones['Head']; q = A.pose.bones['Neck']
for f, v in ((1, 0), (90, 1), (181, 0)): p.scale = (1 + .2 * v,) * 3; p.keyframe_insert('scale', frame=f); q.location = (0, .02 * v, 0); q.keyframe_insert('location', frame=f)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1], copy=True, compress=True)
'''


def extension(args):
    """nothing in Python or C# changes: only the .blend copy and its Metadata"""
    root = os.path.dirname(S); real = os.path.abspath(os.environ.get('THOMAS_BUILD') or root + '/.build'); os.makedirs(real, exist_ok=True); tmp = tempfile.mkdtemp(prefix='extensao_', dir=real); X = tmp + '/ArtSource/Thomas'
    shutil.copytree(root, X, ignore=shutil.ignore_patterns('.build', '__pycache__')); open(tmp + '/extend.py', 'w').write(EXTEND)
    subprocess.run(['blender', '-b', '--factory-startup', root + '/Thomas.blend', '--python-exit-code', '1', '-P', tmp + '/extend.py', '--', X + '/Thomas.blend'], check=True, stdout=subprocess.DEVNULL)
    def edit(n, f): p = f'{X}/Metadata/{n}.json'; d = tf_meta.read_json(p); f(d); tf_meta.write_json(p, d)
    def parka(d): d['garments'].append({**json.loads(json.dumps(next(g for g in d['garments'] if g['id'] == 'Jacket_Olive')).replace('Jacket_Olive', 'Teste_Parka')), 'displayName': 'Parka de teste'})
    edit('garments', parka); edit('outfits', lambda d: d['presets'].append(dict(id='Teste', displayName='Teste', items=['Underwear_Boxers', 'Teste_Parka', 'Trousers_Cargo'], jacketHoodUp=True)))
    edit('animations', lambda d: d['animations'].append(dict(id='Teste_Canais', displayName='Teste', loop=True, export=dict(translation=['Neck'], scale=['Head']))))
    edit('character', lambda d: d['baseParts'].append(dict(part='Hair', mesh='Thomas_Hair_Teste', material='M_Thomas_Hair', default=False, shapeKeys=['Hat_Compress'])))
    if '--sem-registro' in args: edit('animations', lambda d: d['animations'][-1].pop('export'))       # the same clip without its channels must be refused
    project = os.path.abspath(root + '/../..'); r = subprocess.run([sys.executable, X + '/Scripts/pipeline.py', '--projeto', project, *[a for a in args if a != '--sem-registro']], env={**os.environ, 'THOMAS_BUILD': tmp + '/build' if 'so-exportar' in args else real}); shutil.rmtree(tmp); return r.returncode


if __name__ == '__main__':
    if sys.argv[1:2] == ['extensao']: sys.exit(extension(sys.argv[2:] + ([] if {'so-testar', 'so-exportar'} & set(sys.argv) else ['so-testar'])))        # never installs
    unittest.main(verbosity=1, warnings='ignore')
