"""Exports a character from Blender, validates, tests in a separate Unity project and updates Assets/<Name>.

  bash Tools/CharacterPipeline/make_unity.sh Kate [options]        any folder of ArtSource with Metadata/character.json

  so-testar          everything, but the game is not changed          so-exportar   stop after validating the FBX (no Unity)
  so-unity           reuse the last validated export
  -j N               Blender processes at the same time (default: 1 with less than 12 GB of RAM, up to 4 otherwise; or CHARACTER_WORKERS=N)
  --sequencial       the same as -j 1
  --pouca-memoria    one process, animations in small groups, low priority, waits for free memory
  --recursos         time and peak memory of each step
  --aceitar-conflitos   replace managed files that were edited by hand
  --destino PASTA    update PASTA/<Name> instead of Assets/<Name> of this project
  --limpar           delete .build at the end (the next run takes longer)

Exit codes: 0 ok | 1 a tool failed | 2 critical validation | 3 conflict in the game | 4 Unity test | 5 installation undone | 130 interrupted
"""
import argparse, fcntl, fnmatch, glob, hashlib, json, math, os, re, shutil, signal, subprocess, sys, time
sys.dont_write_bytecode = True
import meta, deploy

S = os.path.dirname(os.path.abspath(__file__)); PROJECT = os.path.dirname(os.path.dirname(S))
OK, TOOL, INVALID, CONFLICT, UNITY, UNDONE = 0, 1, 2, 3, 4, 5
GROUP = 8                   # clips per process with --pouca-memoria
BLENDER_MB = 700            # free memory wanted before starting one more Blender (measured peak: 400 MB)


class Stop(Exception):
    def __init__(self, code, text): super().__init__(text); self.code = code


def memory():
    """(total, available) in MB"""
    m = {l.split(':')[0]: int(l.split()[1]) // 1024 for l in open('/proc/meminfo')}; return m['MemTotal'], m['MemAvailable']


def workers_default():
    total, free = memory()
    return 1 if total < 12000 else max(1, min(4, (os.cpu_count() or 2) // 2, (free - 2000) // 1000))


def session(sid):
    """pids and resident memory (MB) of everything a step started"""
    pids, rss = [], 0; page = os.sysconf('SC_PAGE_SIZE')
    for p in glob.glob('/proc/[0-9]*'):
        try:
            with open(p + '/stat') as f: st = f.read().rsplit(')', 1)[1].split()
            if int(st[3]) == sid and st[0] != 'Z': pids.append(int(p[6:])); rss += int(st[21]) * page
        except (OSError, IndexError, ValueError): pass
    return pids, rss // (1 << 20)


class Runner:
    def __init__(self, workers, careful, show): self.workers, self.careful, self.show, self.live, self.stats = workers, careful, show, {}, []

    def stop_all(self):
        """ask every process to quit, then insist. Only processes started here"""
        for sig, wait in ((signal.SIGTERM, 8), (signal.SIGKILL, 2)):
            for p in self.live:
                for pid in session(p.pid)[0]:
                    try: os.kill(pid, sig)
                    except OSError: pass
            end = time.time() + wait
            while time.time() < end and any(session(p.pid)[0] for p in self.live): [p.poll() for p in self.live]; time.sleep(.2)
        for p in self.live: p.wait()
        self.live = {}

    def run(self, title, tasks, timeout=900, workers=None):
        """tasks: (name, command, log, extra environment). Returns {name: exit code}. A crash or timeout stops the others"""
        queue, code, total, waited = list(tasks), {}, len(tasks), time.time(); print(f'{title} ({total} tarefa{"s" * (total > 1)}, {min(workers or self.workers, total)} por vez)', flush=True)
        try:
            while queue or self.live:
                while queue and len(self.live) < (workers or self.workers):
                    if (self.live or self.careful) and memory()[1] < BLENDER_MB and (self.live or time.time() - waited < 60): break       # wait for memory, but never forever
                    name, cmd, log, env = queue.pop(0)
                    with open(log, 'w') as f:
                        p = subprocess.Popen((['nice', '-n', '10'] if self.careful else []) + cmd, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, env={**os.environ, **env}, cwd=S)
                    self.live[p] = dict(name=name, t=time.time(), peak=0, log=log)
                time.sleep(.25)
                for p, i in list(self.live.items()):
                    i['peak'] = max(i['peak'], session(p.pid)[1]); r = p.poll(); late = time.time() - i['t'] > timeout
                    if r is None and not late: continue
                    if r is None: self.stop_all(); raise Stop(TOOL, f'{i["name"]}: passou de {timeout} s e foi encerrado (veja {i["log"]})')
                    del self.live[p]; waited = time.time(); code[i['name']] = r; self.stats.append((i['name'], time.time() - i['t'], i['peak']))
                    print(f'  [{len(code)}/{total}] {i["name"]}: {"ok" if r == 0 else "codigo " + str(r)}, {time.time() - i["t"]:.0f} s' + (f', pico {i["peak"]} MB' if self.show else ''), flush=True)
            return code
        except BaseException: self.stop_all(); raise


def tail(log, n=6):
    with open(log, errors='replace') as f: L = [l.rstrip() for l in f if any(k in l for k in ('CRITICO', 'Error', 'error CS', 'FALHA', 'Traceback'))]
    return '\n  '.join(L[:n]) or f'veja {log}'


def digest(paths, base):
    h = hashlib.sha256()
    for p in sorted(paths): h.update(os.path.relpath(p, base).encode() + b'\0' + deploy.sha(p).encode())
    return h.hexdigest()


def copytree(a, b): shutil.copytree(a, b, dirs_exist_ok=True)


def moved(U):
    """a Unity cache copied or moved from another folder keeps old dates and loses the scripts of the prefab: refresh them once"""
    mark = f'{U}/Library/.path'
    if os.path.exists(mark) and open(mark).read() == U: return
    for d, _, fs in os.walk(f'{U}/Library'):
        for f in fs:
            if not os.path.islink(f'{d}/{f}'): os.utime(f'{d}/{f}')
    with open(mark, 'w') as f: f.write(U)


def needs(asset, project):
    """files of the game that an asset points to by GUID, and what those point to (masks, clips, scripts...)"""
    known = {}
    for d, _, fs in os.walk(f'{project}/Assets'): known.update({deploy.guid(f'{d}/{f}'): f'{d}/{f[:-5]}' for f in fs if f.endswith('.meta')})
    out, queue = [], [asset]
    while queue:
        try:
            with open(queue.pop(), encoding='utf-8') as f: text = f.read() if f.read(5) == '%YAML' else ''
        except (OSError, UnicodeDecodeError): continue
        for g in dict.fromkeys(re.findall(r'guid: ([0-9a-f]{32})', text)):
            p = known.get(g)
            if p and os.path.isfile(p) and p not in out: out.append(p); queue.append(p)
    return out


class Pipeline:
    def __init__(self, a):
        self.a = a; self.src_dir = os.path.abspath(os.environ.get('CHARACTER_DIR') or f'{PROJECT}/ArtSource/{a.personagem}'); self.name = meta.read_json(f'{self.src_dir}/Metadata/character.json')['character']; deploy.use(self.name); self.P = os.path.abspath(a.projeto or os.environ.get('GAME') or PROJECT); self.W = os.path.abspath(os.environ.get('CHARACTER_BUILD') or f'{self.src_dir}/.build'); self.assets = os.path.abspath(a.destino or f'{self.P}/Assets'); self.game = f'{self.assets}/{self.name}'; self.backup = f'{self.W}/backup'
        self.low = a.pouca_memoria; self.workers = 1 if self.low or a.sequencial else a.j or int(os.environ.get('CHARACTER_WORKERS') or 0) or workers_default(); self.R = Runner(self.workers, self.low, a.recursos)
        self.src = meta.load(f'{self.src_dir}/Metadata'); self.clips = [c['id'] for c in self.src['animations']['animations']]
        used = [f'{self.src_dir}/{self.name}.blend'] + [p for p in glob.glob(f'{self.src_dir}/Metadata/*.json') if not p.endswith('validation.json')] + [f'{S}/{n}.py' for n in ('meta', 'rules', 'core', 'foundation', 'job_export', 'job_meta')] + [f'{S}/schema.json']
        self.build = digest(used, PROJECT)[:16]; self.env = dict(CHARACTER_DIR=self.src_dir, CHARACTER_BUILD=self.W, CHARACTER_BUILD_ID=self.build, PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1')

    def blender(self, job, mode=None):
        name = f'{job} {mode or ""}'.strip(); log = f'{self.W}/logs/{name.replace(" ", "_").replace(":", "_").replace("/", "de")}.log'
        return name, ['blender', '-b', '--factory-startup', '--python-use-system-env', f'{self.W}/export_src.blend', '--python-exit-code', '1', '-P', f'{S}/job_{job}.py'] + (['--', mode] if mode else []), log, self.env

    def step(self, title, tasks):
        code = self.R.run(title, tasks); bad = [t for t in tasks if code[t[0]] != 0]
        if bad:
            critical = all(code[t[0]] == 2 for t in bad); self.report(False)
            raise Stop(INVALID if critical else TOOL, ('validacao critica' if critical else 'falha ao executar') + ''.join(f'\n {t[0]}:\n  {tail(t[2])}' for t in bad))

    def export(self):
        for d in ('FBX', 'Textures', 'Metadata', 'TestData', 'logs', 'stage'): shutil.rmtree(f'{self.W}/{d}', ignore_errors=True)
        for f in glob.glob(f'{self.W}/report_*.json') + [f'{self.W}/build.json', f'{self.W}/relatorio.md']:
            if os.path.exists(f): os.remove(f)
        os.makedirs(f'{self.W}/logs'); shutil.copyfile(f'{self.src_dir}/{self.name}.blend', f'{self.W}/export_src.blend')
        n = math.ceil(len(self.clips) / GROUP) if self.low else min(self.workers, len(self.clips)); anims = [f'anims:{i}/{n}' for i in range(n)]
        # source first: a wrong .blend or metadata stops before anything is exported
        self.step(f'Conferindo {self.name}.blend e metadados', [self.blender('meta')]); self.step('Exportando', [self.blender('export', m) for m in ['meshes'] + anims]); self.step(f'Validando os FBX contra o {self.name}.blend', [self.blender('validate', m) for m in ['meshes'] + anims])
        want = {'source', 'meshes'} | {m.replace(':', '_').replace('/', 'de') for m in anims}; got = {os.path.basename(p)[7:-5] for p in glob.glob(f'{self.W}/report_*.json')}
        if want != got: raise Stop(TOOL, f'relatorios ausentes: {sorted(want ^ got)}')
        self.report(True); meta.write_json(f'{self.W}/build.json', dict(buildId=self.build, output=self.output())); os.remove(f'{self.W}/export_src.blend')

    def output(self): return digest([p for d in ('FBX', 'Textures', 'Metadata', 'TestData') for p in glob.glob(f'{self.W}/{d}/**/*.*', recursive=True) if os.path.isfile(p)], self.W)

    def report(self, good, unity=None):
        reps = [meta.read_json(p) for p in sorted(glob.glob(f'{self.W}/report_*.json'))]; bad = sum(len(r['critical']) for r in reps); lim = self.src['validation']['limits']; worst = {}
        for r in reps:
            for k, v in r['worst'].items():
                if k not in worst or v['value'] > worst[k]['value']: worst[k] = v
        L = [f'# Validacao: {self.name}\n\nbuildId `{self.build}`: **{"APROVADO" if good and not bad else "REPROVADO"}**, {sum(r["checks"] for r in reps)} checagens, {bad} criticas, {sum(len(r["warnings"]) for r in reps)} avisos.\n', '| Medida | Pior valor | Aviso | Critico | Onde |', '|---|---|---|---|---|']
        L += [f'| {k} | {v["value"]:.4g} | {lim[k].get("warn", "-")} | {lim[k]["fail"]} | {v["where"]} |' for k, v in sorted(worst.items())]
        for kind, t in (('critical', 'Criticos'), ('warnings', 'Avisos')): L += [f'\n## {t}\n'] + ([f'- {r["step"]}: {x}' for r in reps for x in r[kind]] or ['Nenhum.'])
        if unity: L += ['\n## Unity\n'] + [f'- {x}' for x in unity]
        if self.a.recursos: L += ['\n## Recursos\n', '| Etapa | Tempo (s) | Pico de memoria (MB) |', '|---|---|---|'] + [f'| {n} | {t:.0f} | {m} |' for n, t, m in self.R.stats]
        with open(f'{self.W}/relatorio.md', 'w', encoding='utf-8') as f: f.write('\n'.join(L) + '\n')

    def unity(self):
        with open(f'{self.P}/ProjectSettings/ProjectVersion.txt') as f: ver = f.readline().split()[1]
        exe = os.environ.get('UNITY') or os.path.expanduser(f'~/Unity/Hub/Editor/{ver}/Editor/Unity')
        if not os.access(exe, os.X_OK): raise Stop(TOOL, f'Unity {ver} nao encontrado. Use UNITY=/caminho/Unity')
        return ver, exe

    def test(self):
        ver, exe = self.unity(); P, W = self.P, self.W; U = f'{W}/UnityTest'; N = f'{U}/Assets/{self.name}'; T = f'{U}/Assets/TestOnly'
        try: ready = meta.read_json(f'{W}/build.json')
        except meta.MetadataError: raise Stop(INVALID, 'nao ha exportacao validada; rode sem so-unity')
        if ready['buildId'] != self.build or ready['output'] != self.output(): raise Stop(INVALID, 'a exportacao em .build e de outra versao do .blend ou dos metadados; rode sem so-unity')
        shutil.rmtree(f'{U}/Assets', ignore_errors=True)          # nothing left from another run can change the result
        for d in (T, f'{U}/Assets/Editor', f'{U}/Packages', f'{U}/Library'): os.makedirs(d, exist_ok=True)
        moved(U); self.seen = deploy.marks(self.game)
        for f in glob.glob(f'{P}/Packages/*.json'): shutil.copy2(f, f'{U}/Packages/')
        copytree(f'{P}/ProjectSettings', f'{U}/ProjectSettings'); copytree(f'{P}/Assets/Settings', f'{U}/Assets/Settings')
        if not os.path.isdir(f'{U}/Library/PackageCache') and os.path.isdir(f'{P}/Library/PackageCache'): shutil.copytree(f'{P}/Library/PackageCache', f'{U}/Library/PackageCache', symlinks=True)
        copytree(self.game, N); shutil.copy2(self.game + '.meta', N + '.meta')
        for d in sorted(glob.glob(f'{P}/Assets/*')):       # the other characters of the game must keep working beside this one
            if os.path.exists(f'{d}/Metadata/CharacterFoundation.json') and os.path.basename(d) != self.name: copytree(d, f'{U}/Assets/{os.path.basename(d)}'); shutil.copy2(d + '.meta', f'{U}/Assets/{os.path.basename(d)}.meta')
        for r in deploy.scan(N):      # generated files start from the new export; the ones Unity builds keep their identity
            if not deploy.match(r, deploy.BUILT): os.remove(f'{N}/{r}')
        new = {f'Models/{self.name}_Modular.fbx': f'{W}/FBX/{self.name}_Modular.fbx', **{f'Animations/{c}.fbx': f'{W}/FBX/Animations/{c}.fbx' for c in self.clips}, **{f'Metadata/{n}.json': f'{W}/Metadata/{n}.json' for n in meta.RUNTIME},
               **{os.path.relpath(p, W): p for p in glob.glob(f'{W}/Textures/*/*.png')}}
        for r, p in new.items(): os.makedirs(os.path.dirname(f'{N}/{r}'), exist_ok=True); shutil.copyfile(p, f'{N}/{r}')
        G = self.src['garments']['garments']; mats = {f'Materials/{m}.mat' for m in [g['material'] for g in G] + [m['name'] for m in self.src['character']['materials']]}
        for r in deploy.scan(N):
            if r.startswith('Materials/') and r not in mats: os.remove(f'{N}/{r}')
        for d, _, fs in os.walk(N):       # .meta left without its asset
            for f in fs:
                if f.endswith('.meta') and not os.path.exists(f'{d}/{f[:-5]}'): os.remove(f'{d}/{f}')
        shutil.copyfile(f'{S}/unity/{self.name}Test.cs.txt', f'{U}/Assets/Editor/CharacterTest.cs'); shutil.copyfile(f'{W}/TestData/OutfitCases.json', f'{T}/OutfitCases.json')
        # what the Animator uses outside this folder (masks, clips, behaviours), never the character's own files: they would replace the new export. The game scripts go too, all but the map and the tests
        ctl = f'{self.game}/{deploy.MERGED[0]}'; linked = [p for p in needs(ctl, P) if not p.startswith((self.game + '/', f'{P}/Assets/{self.name}/'))]
        scripts = [p for p in glob.glob(f'{P}/Assets/Scripts/**/*.*', recursive=True) if p.endswith(('.cs', '.asmdef')) and '/Tests/' not in p]
        for p in dict.fromkeys(linked + scripts):
            d = f'{U}/{os.path.relpath(p, P)}'; os.makedirs(os.path.dirname(d), exist_ok=True)
            for e in ('', '.meta'):
                if os.path.exists(p + e): shutil.copyfile(p + e, d + e)
        if not any(p.endswith('/TestBehaviour.cs') for p in scripts): shutil.copyfile(f'{S}/unity/TestBehaviour.cs.txt', f'{T}/TestBehaviour.cs')          # tests.py animator brings its own
        one = next((g for g in G if not g.get('shapeKeys') and not g.get('variants') and g['slot'] == 'UpperBody'), G[0]); shutil.copyfile(f'{W}/FBX/Clothing/{one["slot"]}/{one["mesh"]}.fbx', f'{T}/{one["mesh"]}.fbx')
        free = memory()[1]
        if free < 1500: print(f'  aviso: so {free} MB de memoria livre; feche programas se a Unity ficar lenta')
        log = f'{W}/logs/unity.log'; os.makedirs(f'{W}/logs', exist_ok=True); cmd = [exe, '-batchmode', '-projectPath', U, '-executeMethod', 'CharacterTest.Run', '-logFile', log] + (['-job-worker-count', '2'] if self.low else [])
        code = self.R.run('Testando na Unity', [('unity', cmd, f'{W}/logs/unity_out.log', {})], timeout=1800, workers=1)['unity']
        with open(log, errors='replace') as f: lines = [l.strip()[9:] for l in f if l.startswith('CHARTEST ')]
        passed = sum(l.startswith('ok') for l in lines); self.report(True, lines)
        if code or 'FIM falhas=0' not in lines or not passed: raise Stop(UNITY, f'teste na Unity falhou (codigo {code}); nada foi instalado\n  {tail(log, 12)}')
        if os.path.exists(ctl):
            gone = {deploy.guid(f'{self.game}/{r}.meta') for r in deploy.scan(self.game) if r.startswith('Animations/') and not os.path.exists(f'{N}/{r}')}; lost = deploy.animator_losses(ctl, f'{N}/{deploy.MERGED[0]}', gone)
            if lost: raise Stop(INVALID, 'o Animator perderia conteudo; nada foi instalado\n  ' + '\n  '.join(lost[:12]))
        print(f'  {passed} verificacoes da Unity, 0 falhas'); shutil.copyfile(f'{U}/unity_sheet.png', f'{W}/unity_sheet.png'); return ver, N

    def stage(self, ver, N):
        """the exact files that were tested, with a manifest"""
        G, D = self.game, f'{self.W}/stage'; shutil.rmtree(D, ignore_errors=True)
        plain = [r for r in deploy.scan(N) if not deploy.match(r, deploy.BUILT)]; code = [p for f in ('Characters', 'Editor') for p in glob.glob(f'{self.P}/Assets/Scripts/{f}/*.cs') if not os.path.basename(p).startswith(('Map', 'Player'))]
        mark = hashlib.sha256((digest([f'{N}/{r}' for r in plain], N) + digest(code, self.P) + ver).encode()).hexdigest(); old = deploy.read_manifest(G)
        same = old and old['inputFingerprint'] == mark and not deploy.conflicts(G)        # nothing new went in: keep what Unity built last time (its ids are random)
        for r in deploy.scan(N):
            src = G if same and deploy.match(r, deploy.BUILT) and os.path.exists(f'{G}/{r}') else N; os.makedirs(os.path.dirname(f'{D}/{r}'), exist_ok=True)
            for e in ('', '.meta'): shutil.copyfile(f'{src}/{r}{e}', f'{D}/{r}{e}')
        for d in {x for r in deploy.scan(D) for x in (os.path.dirname(r), os.path.dirname(os.path.dirname(r))) if x}: os.path.exists(f'{N}/{d}.meta') and shutil.copyfile(f'{N}/{d}.meta', f'{D}/{d}.meta')
        deploy.write_manifest(D, self.build, mark, ver); g = deploy.guid(f'{G}/{deploy.MANIFEST}.meta') or hashlib.md5(f'{self.name}/{deploy.MANIFEST}'.encode()).hexdigest()
        with open(f'{D}/{deploy.MANIFEST}.meta', 'w') as f: f.write(f'fileFormatVersion: 2\nguid: {g}\nTextScriptImporter:\n  externalObjects: {{}}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n')
        return D

    def main(self):
        a = self.a; print(f'{self.name} {self.build}: {len(self.clips)} animacoes, {len(self.src["garments"]["garments"])} pecas, {self.workers} processo(s), {memory()[1]} MB livres')
        deploy.recover(self.game, self.backup)
        if not a.so_exportar: self.unity()
        if not a.so_unity: self.export()
        if a.so_exportar: return f'EXPORTADO E VALIDADO (sem Unity). Relatorio: {self.W}/relatorio.md'
        D = self.stage(*self.test()); E = deploy.check_stage(D)
        if E: raise Stop(INVALID, 'pacote recusado:\n  ' + '\n  '.join(E))
        if a.so_testar:
            c = deploy.conflicts(self.game, deploy.read_manifest(D)['files']); put, drop = deploy.plan(D, self.game); shutil.rmtree(D)
            return f'TESTADO (nada foi instalado). Uma instalacao mudaria {len(put)} e removeria {len(drop)} arquivos' + ''.join(f'\n  conflito: {r}: {w}' for r, w in c)
        if self.assets == f'{self.P}/Assets' and os.path.exists(f'{self.P}/Temp/UnityLockfile'): print('  a Unity pode estar aberta com o jogo: ela vai importar os arquivos novos quando a janela receber foco')
        try: put, drop = deploy.deploy(D, self.game, self.backup, a.aceitar_conflitos, seen=self.seen)
        except deploy.DeployError as e: raise Stop(CONFLICT if str(e).startswith('conflito') else UNDONE, str(e))
        shutil.rmtree(D); return f'PRONTO: {self.game} atualizado ({len(put)} arquivos gravados, {len(drop)} removidos)' if put or drop else f'PRONTO: nada mudou, {self.game} ja estava em dia'


def main():
    ap = argparse.ArgumentParser(prog='make_unity.sh', formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__, usage='make_unity.sh <Nome> [opcoes]')
    ap.add_argument('personagem'); ap.add_argument('modo', nargs='*', choices=[[], 'so-testar', 'so-unity', 'so-exportar'], help=argparse.SUPPRESS); ap.add_argument('-j', type=int, help=argparse.SUPPRESS); ap.add_argument('--projeto', help=argparse.SUPPRESS); ap.add_argument('--destino', help=argparse.SUPPRESS)
    for f in ('sequencial', 'pouca-memoria', 'recursos', 'aceitar-conflitos', 'limpar'): ap.add_argument('--' + f, action='store_true', help=argparse.SUPPRESS)
    a = ap.parse_args(); a.so_testar, a.so_unity, a.so_exportar = (m in a.modo for m in ('so-testar', 'so-unity', 'so-exportar'))
    if a.j is not None and a.j < 1: ap.error('-j precisa ser 1 ou mais')
    def stop(sig, _): raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGHUP, stop); t = time.time()
    try:
        p = Pipeline(a); os.makedirs(p.W, exist_ok=True); lock = open(f'{p.W}/lock', 'w')
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError: raise Stop(TOOL, 'outra exportacao deste personagem esta em andamento')
        if not shutil.which('blender'): raise Stop(TOOL, 'blender nao encontrado')
        text = p.main()
        if a.limpar: shutil.rmtree(p.W)
        print(f'{text}\n{time.time() - t:.0f} s'); return OK
    except Stop as e: print(f'PAROU (codigo {e.code}): {e}'); return e.code
    except meta.MetadataError as e: print(f'PAROU (codigo {INVALID}): metadados invalidos\n  ' + str(e).replace('\n', '\n  ')); return INVALID
    except deploy.DeployError as e: print(f'PAROU (codigo {UNDONE}): {e}'); return UNDONE
    except KeyboardInterrupt: print('INTERROMPIDO: processos encerrados; nada foi instalado'); return 130


if __name__ == '__main__': sys.exit(main())
