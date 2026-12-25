"""python3 tests.py        quick tests of metadata, processes and installation, in a temporary folder (no Blender, no Unity)
python3 tests.py extensao   adds a temporary garment, hair and clip to a COPY of the source and runs the real pipeline on it
python3 tests.py animator   on a COPY of the project: puts states, layers and more in the Animator by hand, exports again and installs; everything must still be there"""
import copy, glob, hashlib, itertools, json, os, shutil, signal, subprocess, sys, tempfile, time, unittest
sys.dont_write_bytecode = True
import meta, rules, deploy, pipeline
S = os.path.dirname(os.path.abspath(__file__)); PROJECT = os.path.dirname(os.path.dirname(S)); KATE = PROJECT + '/ArtSource/Kate'; META = KATE + '/Metadata'      # the rules are the same for everybody: Kate's files are the example
SCHEMA = meta.schema('Kate'); deploy.use('Kate')


class Metadata(unittest.TestCase):
    def setUp(self): self.src = meta.load(META)
    def garment(self, i): return next(g for g in self.src['garments']['garments'] if g['id'] == i)
    def refuse(self, part): E = meta.check(self.src, SCHEMA); self.assertTrue(any(part in e for e in E), E)

    def test_every_character_is_valid(self):
        found = glob.glob(PROJECT + '/ArtSource/*/Metadata/character.json'); self.assertGreaterEqual(len(found), 2)
        for p in found:
            with self.subTest(p): meta.load(os.path.dirname(p))
    def test_every_character_has_the_same_skeleton_names(self):
        bones = {p: set(meta.read_json(p)) for p in glob.glob(PROJECT + '/ArtSource/*/Metadata/skeleton_lock.json')}; first = next(iter(bones.values()))
        for p, b in bones.items(): self.assertEqual(b, first, p)
    def test_duplicate_id(self): G = self.src['garments']['garments']; G.append(copy.deepcopy(G[0])); self.refuse('peca repetido')
    def test_unknown_slot(self): self.src['garments']['garments'][0]['slot'] = 'Tail'; self.refuse('slot desconhecido')
    def test_unknown_field(self): self.src['garments']['garments'][0]['colour'] = 'x'; self.refuse('campo desconhecido')
    def test_wrong_schema_version(self): self.src['garments']['schemaVersion'] = 1; self.refuse('deveria ser 3')
    def test_unknown_region(self): self.garment('Boots_Hiking')['hides'][0]['regions'] = ['Tail']; self.refuse('regiao desconhecida')
    def test_state_without_capability(self): del self.garment('Parka_Mustard')['capabilities']['zipper']; self.refuse('nao tem essa capacidade')
    def test_hood_needs_both_meshes(self): self.garment('Parka_Mustard')['variants'].pop(); self.refuse('capuz precisa')
    def test_preset_same_slot(self): self.src['outfits']['presets'][0]['items'].append('Jacket_Denim'); self.refuse('duas pecas no slot')
    def test_preset_required_slot(self): p = self.src['outfits']['presets'][0]; p['items'].remove('Trousers_Cargo'); p['items'].append('Belt_Woven'); self.refuse('precisa de algo em LowerBody')
    def test_preset_incompatible(self): self.garment('Tee_Striped')['compatibility'] = dict(incompatibleWith=['garment:Boots_Hiking']); self.refuse('nao combina')
    def test_unknown_export_bone(self): self.src['animations']['animations'][0]['export'] = dict(scale=['Tail']); self.refuse('osso desconhecido')
    def test_missing_threshold(self): del self.src['validation']['limits']['boneScale']; self.refuse('falta "boneScale"')

    def test_repeated_key(self):
        with tempfile.NamedTemporaryFile('w', suffix='.json') as f:
            f.write('{"a": 1, "a": 2}'); f.flush(); self.assertRaises(meta.MetadataError, meta.read_json, f.name)

    def test_new_garment_needs_no_code(self):
        """a second hooded zip jacket and new trousers get every rule from their own entry and their slot"""
        G = self.src['garments']['garments']; j = json.loads(json.dumps(self.garment('Parka_Mustard')).replace('Parka_Mustard', 'Raincoat')); G.append(j)
        t = copy.deepcopy(self.garment('Trousers_Cargo')); t.update(id='Jeans', mesh='Kate_Jeans', material='M_Kate_Jeans'); G.append(t); self.assertEqual(meta.check(self.src, SCHEMA), [])
        vis, hid, sh, flat = rules.resolve(meta.expand(self.src), ['Raincoat', 'Jeans', 'Boots_Hiking', 'Rucksack_Rolltop'], {'Raincoat': dict(zipper='open', hood='up')}, meta.looks(self.src), ['Kate_Body'])
        self.assertIn('Kate_Raincoat_HoodUp', vis); self.assertNotIn('Kate_Raincoat_HoodDown', vis); self.assertTrue(flat); self.assertEqual(hid['Kate_Hair'], {'Back'})
        closed = rules.resolve(meta.expand(self.src), ['Raincoat', 'Jeans'], {'Raincoat': dict(zipper='closed')}, [], ['Kate_Body']); self.assertEqual(closed[1]['Kate_Jeans'], {'Waist'}); self.assertEqual(closed[2]['Kate_Raincoat']['Jacket_Open'], 0)
        self.assertEqual((sh['Kate_Raincoat']['Jacket_Open'], sum(sh['Kate_Rucksack_Rolltop'].values())), (1, 1))

    def test_channels_default_and_extra(self):
        bones = list(self.src['skeleton']); self.assertTrue(all(meta.channels(self.src, a['id'], bones) == ({'Root', 'Hips'}, set()) for a in self.src['animations']['animations'] if 'export' not in a))
        self.src['animations']['animations'][0]['export'] = dict(translation=['Hand_L'], scale=['*']); self.assertEqual(meta.channels(self.src, self.src['animations']['animations'][0]['id'], bones), ({'Root', 'Hips', 'Hand_L'}, set(bones)))

    # ---- Animator
    def test_controller_references(self):
        c = self.src['animations']['controller']; c['states'][0]['clip'] = 'Nada'; c['transitions'][0]['to'] = 'Longe'; c['transitions'][1]['when'] = ['Falta']; E = meta.check(self.src, SCHEMA)
        for part in ('animacao desconhecida Nada', 'estado desconhecido Longe', 'condicao Falta'): self.assertTrue(any(part in e for e in E), (part, E))

    # ---- hair
    def test_hair_follows_the_collar(self):
        items, looks = meta.expand(self.src), [l for l in meta.looks(self.src) if l['part'] == 'Hair']; see = lambda *w: rules.resolve(items, list(w), {}, looks, [])[2]['Kate_Hair']['Over_Jacket']
        self.assertEqual((see(), see('Parka_Mustard'), see('Sweater_Knit')), (0, *(int(next(i for i in items if i['id'] == n)['fitSurface'] == 'Over_Jacket' or any(s['surface'] == 'Over_Jacket' and s['when'] == 'hood.down' for s in next(i for i in items if i['id'] == n)['fitSurfaceStates'])) for n in ('Parka_Mustard', 'Sweater_Knit'))))
    def test_part_target_must_exist(self): self.garment('Parka_Mustard')['hides'].append(dict(target='part:Tail', regions=['*'])); self.refuse('parte desconhecida Tail')
    def test_part_target_reaches_every_hair(self):
        A = self.src['appearance']; new = {**copy.deepcopy(next(i for i in A['items'] if i['part'] == 'Hair')), 'id': 'kate_hair_short', 'mesh': 'Kate_Hair_Short', 'formerMeshes': []}; A['items'].append(new); R = self.src['character']['regions']; R['Kate_Hair_Short'] = list(R['Kate_Hair']); self.assertEqual(meta.check(self.src, SCHEMA), [])
        p = next(i for i in meta.expand(self.src) if i['id'] == 'Parka_Mustard'); self.assertIn(['Back'], [h['regions'] for h in p['hides'] if h['mesh'] == 'Kate_Hair_Short'])


class Rules(unittest.TestCase):
    """the garments of the catalog, plus temporary ones that only exist here"""
    def setUp(self): self.src = meta.load(META); self.points = meta.points(self.src); self.G = self.src['garments']['garments']; self.fresh()
    def fresh(self): self.items = meta.expand(self.src); self.by = {i['id']: i for i in self.items}
    def add(self, i, slot, category='teste', **c): self.G.append(dict(id=i, displayName=i, mesh='Kate_' + i, material='M_Kate_' + i, category=category, slot=slot, **({'compatibility': c} if c else {}))); self.fresh()
    def on(self, worn, i): why, now = rules.equip(self.by, worn, i, self.points); self.assertEqual(why, ''); return now
    def off(self, worn, i): return rules.unequip(self.by, worn, i, self.points)
    def refuse(self, part): E = meta.check(self.src, SCHEMA); self.assertTrue(any(part in e for e in E), E)

    def test_every_valid_combination_is_still_valid(self):
        slots = {}
        for i in self.items: slots.setdefault(i['slot'], [None]).append(i['id'])
        n = ok = 0
        for c in itertools.product(*slots.values()):        # the old rule: one per slot and requiresSlots
            c = [i for i in c if i]; worn = {self.by[i]['slot'] for i in c}; good = all(s in worn for i in c for s in self.by[i]['requiresSlots']); n += 1; ok += good
            left = rules.repair(self.by, c, self.points); self.assertEqual(left == c, good, c); self.assertEqual(not rules.problems(self.by, left, self.points), True)
        self.assertGreater(ok, 1000)

    def test_belt_falls_with_the_trousers(self): self.assertEqual(self.off(['Trousers_Cargo', 'Belt_Woven', 'Boots_Hiking'], 'LowerBody'), ('', ['Boots_Hiking']))
    def test_belt_alone_is_refused(self): why, now = rules.equip(self.by, ['Boots_Hiking'], 'Belt_Woven', self.points); self.assertIn('precisa', why); self.assertEqual(now, ['Boots_Hiking'])
    def test_alternative_keeps_the_belt(self): self.assertEqual(self.on(['Trousers_Cargo', 'Belt_Woven'], 'Shorts_Khaki'), ['Belt_Woven', 'Shorts_Khaki'])
    def test_chain_and_order(self):
        self.add('Pouch', 'Hands', requires=[dict(anyOf=['category:belt'])]); self.add('Charm', 'Back', requires=[dict(anyOf=['garment:Pouch'])]); worn = ['Charm', 'Pouch', 'Belt_Woven', 'Trousers_Cargo', 'Beanie_Pom']
        self.assertEqual(self.off(worn, 'Trousers_Cargo'), ('', ['Beanie_Pom'])); self.assertEqual(rules.repair(self.by, worn, self.points), worn)
    def test_reject_policy(self):
        self.add('Chain', 'Hands', requires=[dict(anyOf=['slot:LowerBody'], onLoss='reject')]); worn = ['Trousers_Cargo', 'Chain']; why, now = self.off(worn, 'LowerBody'); self.assertTrue(why); self.assertEqual(now, worn); self.assertIn('Chain', self.on(worn, 'Shorts_Khaki'))
    def test_circle(self): self.add('A', 'Hands', 'um', requires=[dict(anyOf=['garment:B'])]); self.add('B', 'Back', 'dois', requires=[dict(anyOf=['garment:A'])]); self.refuse('dependencia circular'); self.assertEqual(rules.repair(self.by, ['A', 'B'], self.points), [])
    def test_circle_with_a_way_in_is_fine(self): self.add('A', 'Hands', 'um', requires=[dict(anyOf=['garment:B', 'slot:Footwear'])]); self.add('B', 'Back', 'dois', requires=[dict(anyOf=['garment:A'])]); self.assertEqual(meta.check(self.src, SCHEMA), []); self.assertEqual(self.off(['Boots_Hiking', 'A', 'B'], 'Footwear'), ('', []))
    def test_missing_reference(self):
        for t in ('garment:Nada', 'slot:Rabo', 'category:nada', 'layer:99', 'attachment:Attach_Rabo'): self.setUp(); self.add('A', 'Hands', requires=[dict(anyOf=[t])]); self.refuse(f'{t} nao existe')
    def test_need_that_refuses_itself(self): self.add('A', 'Hands', requires=[dict(anyOf=['garment:Gloves_Knit'])]); self.refuse('pecas que ela recusa')
    def test_preset_states(self): p = self.src['outfits']['presets'][0]; p['states'] = {'Parka_Mustard': dict(zipper='meio')}; self.refuse('nao tem o estado zipper.meio'); p['states'] = {'Jacket_Denim': dict(zipper='open')}; self.refuse('nao esta no conjunto')

    def test_two_garments_do_not_share_states(self):
        j = json.loads(json.dumps(next(g for g in self.G if g['id'] == 'Parka_Mustard')).replace('Parka_Mustard', 'Raincoat')); j['slot'] = 'Back'; self.G.append(j); self.fresh(); worn = ['Parka_Mustard', 'Raincoat']
        vis, _, sh, _ = rules.resolve(self.items, worn, {'Raincoat': dict(zipper='open', hood='up')}, [], []); self.assertEqual((sh['Kate_Raincoat']['Jacket_Open'], sh['Kate_Parka_Mustard']['Jacket_Open']), (1, 0))
        self.assertTrue({'Kate_Raincoat_HoodUp', 'Kate_Parka_Mustard_HoodDown'} <= vis and not {'Kate_Raincoat_HoodDown', 'Kate_Parka_Mustard_HoodUp'} & vis)
    def test_new_kind_of_state(self):
        g = next(g for g in self.G if g['id'] == 'Boots_Hiking'); g['shapeKeys'] = ['Dobrada']; g['capabilities'] = dict(states=[dict(id='cuff', displayName='Barra', default='up', values=[dict(id='up', displayName='Normal'), dict(id='half', displayName='Meia', shapes=dict(Dobrada=.5))])])
        self.assertEqual(meta.check(self.src, SCHEMA), []); self.fresh(); self.assertEqual(rules.resolve(self.items, ['Boots_Hiking'], {'Boots_Hiking': dict(cuff='half')}, [], [])[2]['Kate_Boots_Hiking']['Dobrada'], .5)
        g['capabilities']['states'][0]['default'] = 'nada'; self.refuse('valor padrao ausente')


class Appearance(unittest.TestCase):
    def setUp(self): self.src = meta.load(META); self.A = self.src['appearance']; self.hair = next(i for i in self.A['items'] if i['part'] == 'Hair')
    def refuse(self, part): E = meta.check(self.src, SCHEMA); self.assertTrue(any(part in e for e in E), E)
    def variant(self, **k): v = {**copy.deepcopy(self.hair), 'id': 'kate_hair_teste', 'mesh': 'Kate_Hair_Teste', 'formerMeshes': [], **k}; R = self.src['character']['regions']; R[v['mesh']] = list(R[self.hair['mesh']]); self.A['items'].append(v); return v
    def test_new_variant(self): self.variant(length='long', growthStage=3, effects=['wetness'], compatibleAccessories=['slot:Headwear'], hiddenBy=[dict(target='category:jacket', when='hood.up')], materialVariants=[dict(id='claro', displayName='Claro', material='M_Kate_Hair')]); self.assertEqual(meta.check(self.src, SCHEMA), [])
    def test_duplicate_id(self): self.variant(id=self.hair['id']); self.refuse('aparencia repetido')
    def test_duplicate_mesh(self): self.variant(mesh=self.hair['mesh']); self.refuse('malha repetido')
    def test_missing_default(self): self.A['parts'][0]['default'] = 'kate_hair_nada'; self.refuse('nao e uma aparencia desta parte')
    def test_unknown_part_and_shape(self): self.variant(part='Tail', compressionShapes=['Nada']); self.refuse('parte desconhecida Tail'); self.refuse('forma Nada')
    def test_old_name_still_in_use(self): self.variant(formerMeshes=['Kate_Eyes']); self.refuse('ainda e uma malha em uso')
    def test_renamed_mesh_keeps_the_id(self):
        R = self.src['character']['regions']; R['Kate_Hair_V2'] = R.pop('Kate_Hair'); self.hair.update(mesh='Kate_Hair_V2', formerMeshes=['Kate_Hair']); self.assertEqual(meta.check(self.src, SCHEMA), []); self.assertEqual(self.hair['id'], self.A['parts'][0]['default'])
    def test_hidden_by_hood(self):
        self.hair['hiddenBy'] = [dict(target='garment:Parka_Mustard', when='hood.up')]; self.assertEqual(meta.check(self.src, SCHEMA), []); items, looks = meta.expand(self.src), meta.looks(self.src); see = lambda h: 'Kate_Hair' in rules.resolve(items, ['Parka_Mustard'], {'Parka_Mustard': dict(hood=h)}, looks, [])[0]
        self.assertEqual((see('down'), see('up')), (True, False)); self.hair['hiddenBy'][0]['when'] = 'hood.sideways'; self.refuse('tem o estado hood.sideways')


class Limits(unittest.TestCase):
    def test_levels(self):
        r = meta.Report('t', dict(x=dict(warn=1, fail=2, why=''))); r.limit('x', 1, 'a'); r.limit('x', 1.5, 'b'); self.assertEqual((len(r.fails), len(r.warns)), (0, 1))
        r.limit('x', 2.1, 'c'); r.limit('x', float('nan'), 'd'); self.assertEqual(len(r.fails), 2)
    def test_exit_code(self):
        for good, code in ((True, 0), (False, 2)):
            r = meta.Report('t'); r.ok(good, 'x')
            with tempfile.TemporaryDirectory() as d, self.assertRaises(SystemExit) as e, open(os.devnull, 'w') as n:
                old, sys.stdout = sys.stdout, n
                try: r.finish(d + '/r.json')
                finally: sys.stdout = old
            self.assertEqual(e.exception.code, code)


def tree(root): return {os.path.relpath(os.path.join(d, f), root): deploy.sha(os.path.join(d, f)) for d, _, fs in os.walk(root) for f in fs}


class Deploy(unittest.TestCase):
    """a small package in the real layout, installed over a fake game folder"""
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.tmp); self.game, self.bak = self.tmp + '/Assets/Kate', self.tmp + '/backup'; self.stage = self.package('v1')
        self.put(self.game + '/Scripts/KateOutfit.cs', 'mine'); self.put(self.game + '/Prefabs/MyVariant.prefab', 'mine'); self.put(self.game + '/Animations/MyOwn.controller', 'mine')
    def put(self, p, t): os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w').write(t)
    def package(self, build, clips=('Idle', 'Run'), body='body'):
        D = f'{self.tmp}/stage_{build}'; shutil.rmtree(D, ignore_errors=True); w = lambda r, t: (self.put(f'{D}/{r}', t), self.put(f'{D}/{r}.meta', f'fileFormatVersion: 2\nguid: {hashlib.md5(r.encode()).hexdigest()}\n'))
        h = dict(schemaVersion=meta.SCHEMA_VERSION, buildId=build); w('Models/Kate_Modular.fbx', body)
        for c in clips: w(f'Animations/{c}.fbx', c + build)
        w('Animations/Kate.controller', 'gerado'); w('Prefabs/Kate.prefab', 'p'); w('Materials/M_Kate_Body.mat', 'm'); w('Textures/Body/T_Kate_Body.png', 't')
        J = lambda n, **d: w(f'Metadata/{n}.json', json.dumps({**h, **d}))
        J('CharacterFoundation', baseParts=[dict(mesh='Kate_Body')], materials=[dict(name='M_Kate_Body', texture='Textures/Body/T_Kate_Body.png')]); J('ClothingCatalog', items=[], slots=[], meshRegions=[], headMeshes=[]); J('OutfitPresets', defaultPreset='Base', presets=[dict(id='Base', items=[])])
        J('AppearanceCatalog', bodyMesh='Kate_Body', fixedMeshes=['Kate_Body'], parts=[], items=[]); J('Animations', animations=[dict(id=c) for c in clips]); deploy.write_manifest(D, build, 'fp' + build, 'test'); self.put(f'{D}/{deploy.MANIFEST}.meta', 'fileFormatVersion: 2\nguid: ' + 'a' * 32 + '\n'); return D
    def go(self, stage=None, **k): return deploy.deploy(stage or self.stage, self.game, self.bak, say=lambda t: None, **k)

    def test_install_update_and_repeat(self):
        self.go(); self.assertEqual(self.go(), ([], [])); g = deploy.guid(self.game + '/Models/Kate_Modular.fbx.meta'); keep = os.stat(self.game + '/Models/Kate_Modular.fbx').st_mtime_ns
        put, drop = self.go(self.package('v2', clips=('Idle',))); self.assertEqual(drop, ['Animations/Run.fbx', 'Animations/Run.fbx.meta']); self.assertNotIn('Models/Kate_Modular.fbx', put)
        self.assertEqual((deploy.guid(self.game + '/Models/Kate_Modular.fbx.meta'), os.stat(self.game + '/Models/Kate_Modular.fbx').st_mtime_ns), (g, keep))
        for f in ('Scripts/KateOutfit.cs', 'Prefabs/MyVariant.prefab', 'Animations/MyOwn.controller'): self.assertEqual(open(f'{self.game}/{f}').read(), 'mine')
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
        code = f"import sys,os,signal; sys.dont_write_bytecode=True; sys.path.insert(0,{S!r}); import deploy; deploy.use('Kate'); deploy.deploy({new!r},{self.game!r},{self.bak!r},fault=lambda i,r: i==4 and os.kill(os.getpid(),signal.SIGKILL))"
        self.assertEqual(subprocess.run([sys.executable, '-c', code]).returncode, -signal.SIGKILL); self.assertNotEqual(tree(self.game), before)
        self.assertTrue(deploy.recover(self.game, self.bak, say=lambda t: None)); self.assertEqual(tree(self.game), before)

    def test_conflict_is_reported_and_nothing_changes(self):
        self.go(); self.put(self.game + '/Prefabs/Kate.prefab', 'edited by hand'); before = tree(self.game); new = self.package('v2'); self.assertRaisesRegex(deploy.DeployError, 'Prefabs/Kate.prefab: alterado a mao', self.go, new); self.assertEqual(tree(self.game), before)
        self.go(new, accept_conflicts=True); self.assertEqual(open(self.game + '/Prefabs/Kate.prefab').read(), 'p')

    CTL = 'Animations/Kate.controller'
    def test_animator_edited_by_hand_is_not_a_conflict(self):
        self.go(); self.put(f'{self.game}/{self.CTL}', 'gerado + meu'); self.assertEqual(deploy.conflicts(self.game), []); seen = deploy.marks(self.game); new = self.package('v2', body='new'); self.put(f'{new}/{self.CTL}', 'gerado + meu'); deploy.write_manifest(new, 'v2', 'x', 't')
        put, _ = self.go(new, seen=seen); self.assertNotIn(self.CTL, put); self.assertEqual(open(f'{self.game}/{self.CTL}').read(), 'gerado + meu')
    def test_animator_edited_during_the_test_is_kept(self):
        self.go(); seen = deploy.marks(self.game); new = self.package('v2', body='new')
        for f, text in ((self.CTL, 'mais novo'), ('Animations/Idle.fbx.meta', 'fileFormatVersion: 2\nguid: ' + hashlib.md5(b'Animations/Idle.fbx').hexdigest() + '\nevents: meu\n')):
            old = open(f'{self.game}/{f}').read(); self.put(f'{self.game}/{f}', text); before = tree(self.game); self.assertRaisesRegex(deploy.DeployError, 'mudou enquanto', self.go, new, seen=seen, accept_conflicts=True); self.assertEqual(tree(self.game), before); self.put(f'{self.game}/{f}', old)
    def test_animator_notes_are_installed_alone(self):
        self.go(); new = self.package('v2'); m = f'{new}/{self.CTL}.meta'; self.put(m, open(m).read() + 'userData: anotado\n'); deploy.write_manifest(new, 'v2', 'x', 't'); put, _ = self.go(new); self.assertIn(self.CTL + '.meta', put); self.assertNotIn(self.CTL, put)
    def test_animator_losses(self):
        a = '%YAML 1.1\n--- !u!91 &1\nAnimatorController:\n  m_AnimatorParameters:\n  - m_Name: Speed\n  - m_Name: Meu\n--- !u!1102 &-22\nAnimatorState:\n  m_Name: Aceno\n  m_Motion: {fileID: 7, guid: ' + 'c' * 32 + ', type: 2}\n'; self.put(self.tmp + '/a', a)
        self.put(self.tmp + '/b', a[:a.index('--- !u!1102')].replace('  - m_Name: Meu\n', '')); L = deploy.animator_losses(self.tmp + '/a', self.tmp + '/b'); self.assertEqual(len(L), 3); self.assertIn('objeto Aceno (-22)', L); self.assertEqual(deploy.animator_losses(self.tmp + '/a', self.tmp + '/a'), []); self.assertEqual(len(deploy.animator_losses(self.tmp + '/a', self.tmp + '/b', ['c' * 32])), 2)

    def test_unregistered_files_are_a_conflict(self): self.put(self.game + '/Models/Kate_Modular.fbx', 'unknown'); self.assertRaisesRegex(deploy.DeployError, 'conflito', self.go)
    def test_damaged_package(self): self.put(self.stage + '/Models/Kate_Modular.fbx', 'x'); self.assertRaisesRegex(deploy.DeployError, 'corrompido', self.go)
    def test_old_metadata_with_new_assets(self): shutil.copy(self.package('v0') + '/Metadata/Animations.json', self.stage + '/Metadata/'); deploy.write_manifest(self.stage, 'v1', 'x', 't'); self.assertRaisesRegex(deploy.DeployError, 'exportacoes diferentes', self.go)
    def test_missing_clip(self): os.remove(self.stage + '/Animations/Run.fbx'); deploy.write_manifest(self.stage, 'v1', 'x', 't'); self.assertRaisesRegex(deploy.DeployError, 'clipe Animations/Run.fbx', self.go)
    def test_guid_change_is_refused(self): self.go(); p = self.game + '/Models/Kate_Modular.fbx.meta'; self.put(p, 'fileFormatVersion: 2\nguid: ' + 'b' * 32 + '\n'); self.assertRaisesRegex(deploy.DeployError, 'GUID mudaria', self.go, self.package('v2'))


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
    o = T[old].copy(); o.data = T[old].data.copy(); o.name = o.data.name = new; T[old].users_collection[0].objects.link(o); m = bpy.data.materials.get(mat) or bpy.data.materials['M_Kate_Parka_Mustard'].copy(); m.name = mat; o.data.materials[0] = m
for s in ('', '_HoodDown', '_HoodUp'): clone('Kate_Parka_Mustard' + s, 'Kate_Teste_Parka' + s, 'M_Kate_Teste_Parka')
clone('Kate_Hair', 'Kate_Hair_Teste', 'M_Kate_Hair')
A = T['Kate_Armature']; a = bpy.data.actions['Idle'].copy(); a.name = 'Teste_Canais'; a.use_fake_user = True; A.animation_data.action = a; A.animation_data.action_slot = a.slots[0]
p = A.pose.bones['Head']; q = A.pose.bones['Neck']
e = int(a.frame_range[1])
for f, v in ((1, 0), (e // 2, 1), (e, 0)): p.scale = (1 + .2 * v,) * 3; p.keyframe_insert('scale', frame=f); q.location = (0, .02 * v, 0); q.keyframe_insert('location', frame=f)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1], copy=True, compress=True)
'''


def extension(args):
    """nothing in Python or C# changes: only the .blend copy and its Metadata"""
    root = KATE; real = os.path.abspath(os.environ.get('CHARACTER_BUILD') or root + '/.build'); os.makedirs(real, exist_ok=True); tmp = tempfile.mkdtemp(prefix='extensao_', dir=real); X = tmp + '/Kate'
    shutil.copytree(root, X, ignore=shutil.ignore_patterns('.build', '__pycache__')); open(tmp + '/extend.py', 'w').write(EXTEND)
    subprocess.run(['blender', '-b', '--factory-startup', root + '/Kate.blend', '--python-exit-code', '1', '-P', tmp + '/extend.py', '--', X + '/Kate.blend'], check=True, stdout=subprocess.DEVNULL)
    def edit(n, f): p = f'{X}/Metadata/{n}.json'; d = meta.read_json(p); f(d); meta.write_json(p, d)
    def parka(d): d['garments'].append({**json.loads(json.dumps(next(g for g in d['garments'] if g['id'] == 'Parka_Mustard')).replace('Parka_Mustard', 'Teste_Parka')), 'displayName': 'Parka de teste', 'compatibility': dict(requires=[dict(anyOf=['slot:LowerBody'])])})
    edit('garments', parka); edit('outfits', lambda d: d['presets'].append(dict(id='Teste', displayName='Teste', items=['Underwear_Set', 'Teste_Parka', 'Trousers_Cargo'], states={'Teste_Parka': dict(hood='up')})))
    edit('animations', lambda d: d['animations'].append(dict(id='Teste_Canais', displayName='Teste', loop=True, export=dict(translation=['Neck'], scale=['Head']))))
    edit('appearance', lambda d: d['items'].append(dict(id='kate_hair_teste', displayName='Teste', part='Hair', mesh='Kate_Hair_Teste', material='M_Kate_Hair', shapeKeys=['Hat_Compress', 'Over_Jacket'], compressionShapes=['Hat_Compress'], adaptiveFit=dict(shapes=['Over_Jacket']))))
    if '--sem-registro' in args: edit('animations', lambda d: d['animations'][-1].pop('export'))       # the same clip without its channels must be refused
    r = subprocess.run([sys.executable, S + '/pipeline.py', 'Kate', '--projeto', os.path.abspath(os.environ.get('GAME') or PROJECT), *[a for a in args if a != '--sem-registro']], env={**os.environ, 'CHARACTER_DIR': X, 'CHARACTER_BUILD': tmp + '/build' if 'so-exportar' in args else real}); shutil.rmtree(tmp); return r.returncode


def animator(args):
    """the whole way, twice: install, edit the Animator by hand in Unity, change the source, export, test, install"""
    root = KATE; game = os.path.abspath(os.environ.get('GAME') or PROJECT); real = os.path.abspath(os.environ.get('CHARACTER_BUILD') or root + '/.build'); os.makedirs(real, exist_ok=True); tmp = tempfile.mkdtemp(prefix='animator_', dir=real); X = tmp + '/Kate'; bad = []
    def ok(good, text): print('  ok   ' if good else '  FALHA', text, flush=True); bad.extend([] if good else [text])
    try:
        shutil.copytree(root, X, ignore=shutil.ignore_patterns('.build', '__pycache__'))
        for d in ('Assets', 'Packages', 'ProjectSettings'): shutil.copytree(f'{game}/{d}', f'{tmp}/{d}')
        env = {**os.environ, 'CHARACTER_DIR': X, 'CHARACTER_BUILD': real}; run = lambda *a: subprocess.run([sys.executable, S + '/pipeline.py', 'Kate', '--projeto', tmp, '--destino', tmp + '/Assets', *a, *args], env=env).returncode
        A, U = tmp + '/Assets/Kate', real + '/UnityTest'; ctl = f'{A}/{deploy.MERGED[0]}'; g0 = {f: deploy.guid(f) for f in glob.glob(A + '/**/*.meta', recursive=True)}
        if run(): return 1
        with open(f'{game}/ProjectSettings/ProjectVersion.txt') as f: exe = os.environ.get('UNITY') or os.path.expanduser(f'~/Unity/Hub/Editor/{f.readline().split()[1]}/Editor/Unity')
        # the custom things point to a mask, a clip and a behaviour outside Assets/Kate
        shutil.copytree(f'{U}/Assets/TestOnly', f'{U}/Assets/Manual', ignore=lambda d, n: [x for x in n if not x.startswith('TestBehaviour')]); shutil.rmtree(f'{U}/Assets/TestOnly')
        for m in glob.glob(f'{U}/Assets/Manual/*.meta'): os.remove(m)
        if subprocess.run([exe, '-batchmode', '-projectPath', U, '-executeMethod', 'CharacterTest.EditByHand', '-logFile', f'{real}/logs/unity_manual.log']).returncode: print('  a Unity nao fez a edicao de teste; veja logs/unity_manual.log'); return 1
        shutil.copytree(f'{U}/Assets/Manual', f'{tmp}/Assets/Scripts/Manual')
        for e in ('', '.meta'): shutil.copyfile(f'{U}/Assets/Kate/{deploy.MERGED[0]}{e}', ctl + e)
        want = open(ctl).read(); m = f'{X}/Metadata/animations.json'; d = meta.read_json(m); d['controller']['states'].append(dict(name='Teste_Novo', clip='Idle', speed=1)); meta.write_json(m, d)
        if run(): return 1
        now = open(ctl).read(); lost = deploy.animator_losses(f'{U}/Assets/Kate/{deploy.MERGED[0]}', ctl); blocks = lambda t: {b.split('\n', 1)[0]: b for b in t.split('--- !u!')[1:]}; a, b = blocks(want), blocks(now)
        changed = [k for k in a if b.get(k) != a[k]]; ok(not [k for k in a if k not in b], f'{len(a)} objetos do Animator continuam; {len(b) - len(a)} novo(s)'); ok(len(changed) == 1 and changed[0].startswith('1107 '), f'so a lista de estados da camada mudou, para receber o novo ({changed})'); ok(not lost, 'nenhuma ligacao perdida')
        for n in ('Manual_Aceno', 'Manual_Camada', 'Manual_Dentro', 'Teste_Novo'): ok('m_Name: ' + n in now, n)
        ok(all(deploy.guid(f) == g for f, g in g0.items()), f'{len(g0)} GUIDs iguais'); before = tree(A); ok(run() == 0 and tree(A) == before, 'exportar de novo sem mudancas nao altera nenhum arquivo')
    finally: shutil.rmtree(tmp)
    print(f'ANIMATOR: {len(bad)} falhas'); return 1 if bad else 0


if __name__ == '__main__':
    if sys.argv[1:2] == ['animator']: sys.exit(animator(sys.argv[2:]))
    if sys.argv[1:2] == ['extensao']: sys.exit(extension(sys.argv[2:] + ([] if {'so-testar', 'so-exportar'} & set(sys.argv) else ['so-testar'])))        # never installs
    unittest.main(verbosity=1, warnings='ignore')
