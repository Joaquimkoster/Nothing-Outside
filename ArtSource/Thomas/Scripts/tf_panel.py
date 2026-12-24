"""Painel "Thomas" na barra lateral da Viewport 3D (tecla N): animacoes, conjuntos, roupas, ziper e capuz.
Tudo vem de Metadata/*.json: peca, conjunto ou animacao registrada la aparece aqui sem mudar este arquivo (botao Recarregar)."""
import importlib, os, sys, zlib
import bpy
_dir = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else bpy.path.abspath('//Scripts')
if _dir not in sys.path: sys.path.insert(0, _dir)
import tf_meta, tf_core as T
importlib.reload(tf_meta); importlib.reload(T)

number = lambda i: zlib.crc32(i.encode()) & 0x7fffffff       # a fixed number per id: registering a garment does not shift the choice saved in the .blend
ANIMS = [(a['id'], a['displayName']) for a in T.SRC['animations']['animations']]
SLOTS = [('slot_' + s['id'], s['displayName'], [i for i in T.ITEMS if i['slot'] == s['id']]) for s in sorted(T.SRC['garments']['slots'], key=lambda s: s['layer'])]
SLOTS = [s for s in SLOTS if s[2]]
BY = {i['id']: i for i in T.ITEMS}
MESH = {m: (i['id'], w) for i in T.ITEMS for m, w in [(i['meshName'], '')] + [(v['mesh'], v['when']) for v in i['variants']]}
_busy = [False]


def worn(s): return [getattr(s, k) for k, _, _ in SLOTS if getattr(s, k) != 'NONE']


def wear(self, ctx):
    if not _busy[0]: s = ctx.scene.thomas_view; T.equip(worn(s), s.zipped, s.hood)


def put(s, i, on=True):
    k = 'slot_' + BY[i]['slot']
    if on: setattr(s, k, i)
    elif getattr(s, k) == i: setattr(s, k, 'NONE')


def watch():
    """eye icon in the Outliner = put on / take off: keeps body, slots and hood in step"""
    try:
        old = bpy.app.driver_namespace.get('thomas_eyes'); s = bpy.context.scene.thomas_view; objs = bpy.context.view_layer.objects
        if old and bpy.context.mode in ('OBJECT', 'POSE'):
            changed = {n: not objs[n].hide_get() for n in old if n in objs and n in MESH and (not objs[n].hide_get()) != old[n]}
            if changed:
                _busy[0] = True
                for n, on in changed.items():
                    i, when = MESH[n]
                    if not when: put(s, i, on)
                    elif on:
                        put(s, i)
                        if when.startswith('hood.'): s.hood = when == 'hood.up'
                        if when.startswith('zipper.'): s.zipped = when == 'zipper.closed'
                _busy[0] = False; wear(None, bpy.context)
    except Exception as e: _busy[0] = False; print('Thomas:', e)
    return .2


def outfit(name, ctx):
    s = ctx.scene.thomas_view; p = T.PRESETS[name]; _busy[0] = True
    for k, _, it in SLOTS: setattr(s, k, next((i['id'] for i in it if i['id'] in p['items']), 'NONE'))
    s.zipped = p.get('jacketZipped', True); s.hood = p.get('jacketHoodUp', False); _busy[0] = False; wear(None, ctx)


def anim(self, ctx): T.play(ctx.scene.thomas_view.anim); ctx.scene.frame_set(1)


class ThomasView(bpy.types.PropertyGroup):
    anim: bpy.props.EnumProperty(name="Animação", items=[(a, b, a, 0, number(a)) for a, b in ANIMS], default=ANIMS[0][0], update=anim)
    zipped: bpy.props.BoolProperty(name="Zíper fechado", default=True, update=wear)
    hood: bpy.props.BoolProperty(name="Capuz levantado", default=False, update=wear)
for k, l, it in SLOTS:
    ThomasView.__annotations__[k] = bpy.props.EnumProperty(name=l, items=[('NONE', 'Nada', '', 0, 0)] + [(i['id'], i['displayName'], i['id'], 0, number(i['id'])) for i in it], update=wear)


class THOMAS_OT_outfit(bpy.types.Operator):
    bl_idname = "thomas.outfit"; bl_label = "Vestir conjunto"; name: bpy.props.StringProperty()
    def execute(self, ctx): outfit(self.name, ctx); return {'FINISHED'}


class THOMAS_OT_step(bpy.types.Operator):
    bl_idname = "thomas.step"; bl_label = "Trocar animação"; d: bpy.props.IntProperty()
    def execute(self, ctx): s = ctx.scene.thomas_view; n = [a for a, _ in ANIMS]; s.anim = n[((n.index(s.anim) if s.anim in n else -self.d) + self.d) % len(n)]; return {'FINISHED'}


class THOMAS_OT_reload(bpy.types.Operator):
    """Le de novo Metadata/*.json, depois de registrar uma peca, um conjunto ou uma animacao"""
    bl_idname = "thomas.reload"; bl_label = "Recarregar peças"; path = os.path.join(_dir, 'tf_panel.py')
    def execute(self, ctx):
        try: tf_meta.load(T.META)
        except tf_meta.MetadataError as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        path = self.path; bpy.app.timers.register(lambda: exec(compile(open(path, encoding='utf-8').read(), path, 'exec'), {'__file__': path, '__name__': 'thomas_panel'}), first_interval=.01); return {'FINISHED'}


class THOMAS_PT_view(bpy.types.Panel):
    bl_label = "Thomas"; bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = "Thomas"
    def draw(self, ctx):
        l = self.layout; s = ctx.scene.thomas_view; b = l.box(); b.label(text="Animação", icon='ARMATURE_DATA'); b.prop(s, 'anim', text="")
        r = b.row(align=True); r.operator('thomas.step', text="Anterior", icon='TRIA_LEFT').d = -1; r.operator('thomas.step', text="Próxima", icon='TRIA_RIGHT').d = 1
        on = ctx.screen.is_animation_playing; r = b.row(); r.scale_y = 1.4; r.operator('screen.animation_play', text="Pausar" if on else "Tocar", icon='PAUSE' if on else 'PLAY'); b.prop(ctx.scene, 'frame_current', text="Quadro")
        b = l.box(); b.label(text="Conjuntos prontos", icon='MOD_CLOTH'); g = b.grid_flow(columns=2, align=True)
        for p in T.PRESETS.values(): g.operator('thomas.outfit', text=p['displayName']).name = p['id']
        b = l.box(); b.label(text="Peça por peça", icon='OPTIONS'); b.label(text="(ou use o olho na lista de objetos)")
        for k, _, _ in SLOTS: b.prop(s, k)
        for i in (BY[i] for i in worn(s)):
            if i['supportsZipper'] or i['supportsHood']:
                b = l.box(); b.label(text=i['displayName'])
                if i['supportsZipper']: b.prop(s, 'zipped')
                if i['supportsHood']: b.prop(s, 'hood')
        l.operator('thomas.reload', icon='FILE_REFRESH')


def register():
    for c in (ThomasView, THOMAS_OT_outfit, THOMAS_OT_step, THOMAS_OT_reload, THOMAS_PT_view):
        old = getattr(bpy.types, c.__name__, None)
        if old:
            try: bpy.utils.unregister_class(old)
            except Exception: pass
        bpy.utils.register_class(c)
    bpy.types.Scene.thomas_view = bpy.props.PointerProperty(type=ThomasView)
    D = bpy.app.driver_namespace; f = D.get('thomas_watch')
    if f and bpy.app.timers.is_registered(f): bpy.app.timers.unregister(f)
    D['thomas_watch'] = watch; bpy.app.timers.register(watch, first_interval=.5)
register()
