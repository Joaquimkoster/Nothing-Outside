import os,bpy; TF=globals().get('TF') or os.environ.get('THOMAS_SCRIPTS') or bpy.path.abspath('//Scripts/')      # this folder: next to Thomas.blend
# Painel "Thomas" na barra lateral da Viewport 3D (tecla N): animacoes, roupas, ziper e capuz.
# Se reabrir o arquivo e o painel nao aparecer: aba Scripting > texto "Painel_Thomas" > Executar.
import bpy
_NS={'TF':TF}
exec(open(TF+"tf_view.py").read(),_NS)
ANIMS=[('Idle','Parado'),('Walk_Forward','Andar para frente'),('Walk_Backward','Andar para trás'),('Run_Forward','Correr'),
 ('Crouch_Enter','Agachar'),('Crouch_Idle','Agachado parado'),('Crouch_Walk','Agachado andando'),('Crouch_Exit','Levantar do agachamento'),('Jump_Start','Pulo: início'),('Jump_Airborne','Pulo: no ar'),('Jump_Land','Pulo: pouso'),
 ('Fall_Loop','Cair')]
ANIMS+=[(k+'_'+d,v+' '+n) for k,v in(('Walk','Andar'),('Run','Correr'),('Crouch','Agachado')) for d,n in(('ForwardLeft','frente-esquerda'),('ForwardRight','frente-direita'),('StrafeLeft','esquerda'),('StrafeRight','direita'),('Backward','trás'),('BackwardLeft','trás-esquerda'),('BackwardRight','trás-direita')) if k+'_'+d!='Walk_Backward']
OUT=[('Exploration','Exploração'),('Indoor','Em casa'),('Sleeping','Dormir'),('Summer','Verão'),('Base','Só cueca')]
SLOTS=[('under','Roupa de baixo',[('Underwear_Boxers','Cueca boxer')]),
 ('upper','Camiseta',[('TankTop_White','Regata branca'),('Tshirt_Gray','Camiseta cinza'),('LongSleeve_Dark','Manga longa')]),
 ('outer','Jaqueta',[('Jacket_Olive','Jaqueta verde'),('Jacket_Brown','Jaqueta marrom')]),
 ('lower','Calça',[('Trousers_Cargo','Calça cargo'),('Sweatpants_Gray','Moletom cinza'),('Pajama_Trousers','Calça de pijama'),('Shorts_Dark','Bermuda')]),
 ('feet','Calçado',[('Boots_Leather','Botas'),('Sneakers_Worn','Tênis'),('Slippers_Indoor','Chinelos')]),
 ('hands','Mãos',[('Gloves_Work','Luvas')]),('headw','Cabeça',[('Beanie_Dark','Gorro')]),('waist','Cintura',[('Belt_Leather','Cinto'),('Waist_Pack','Pochete')]),('backp','Costas',[('Backpack_Small','Mochila'),('Bag_Crossbody','Bolsa transversal')])]
_busy=[False]
def wear(self,ctx):
    if _busy[0]: return
    s=ctx.scene.thomas_view; items=[getattr(s,k) for k,_,_ in SLOTS if getattr(s,k)!='NONE']
    _NS['equip'](items,s.zipped,s.hood)
def watch():
    """eye icon in the Outliner = put on / take off: keeps body, slots and hood in step"""
    try:
        old=bpy.app.driver_namespace.get('thomas_eyes'); s=bpy.context.scene.thomas_view; objs=bpy.context.view_layer.objects
        if old and bpy.context.mode in('OBJECT','POSE'):
            ch={n:not objs[n].hide_get() for n in old if n in objs and (not objs[n].hide_get())!=old[n]}
            if ch:
                _busy[0]=True
                for n,on in ch.items():
                    i=n[7:]
                    if i.startswith('Jacket_Olive_Hood'):
                        if on: s.outer='Jacket_Olive'; s.hood=i.endswith('Up')
                        continue
                    k=next((k for k,_,it in SLOTS if i in [q for q,_ in it]),None)
                    if k and on: setattr(s,k,i)
                    elif k and getattr(s,k)==i: setattr(s,k,'NONE')
                _busy[0]=False; wear(None,bpy.context)
    except Exception as e: _busy[0]=False; print('Thomas:',e)
    return .2
def anim(self,ctx):
    s=ctx.scene; _NS['play'](s.thomas_view.anim); s.frame_set(1)
def outfit(name,ctx):
    s=ctx.scene.thomas_view; P=_NS['PRESETS'][name]; _busy[0]=True
    for k,_,it in SLOTS: setattr(s,k,next((i for i,_ in it if i in P),'NONE'))
    _busy[0]=False; wear(None,ctx)
class ThomasView(bpy.types.PropertyGroup):
    anim: bpy.props.EnumProperty(name="Animação",items=[(a,b,a) for a,b in ANIMS],update=anim)
    zipped: bpy.props.BoolProperty(name="Zíper fechado",default=True,update=wear)
    hood: bpy.props.BoolProperty(name="Capuz levantado",default=False,update=wear)
for k,l,it in SLOTS: ThomasView.__annotations__[k]=bpy.props.EnumProperty(name=l,items=[('NONE','Nada','')]+[(a,b,a) for a,b in it],update=wear)
class THOMAS_OT_outfit(bpy.types.Operator):
    bl_idname="thomas.outfit"; bl_label="Vestir conjunto"; name: bpy.props.StringProperty()
    def execute(self,ctx): outfit(self.name,ctx); return {'FINISHED'}
class THOMAS_OT_step(bpy.types.Operator):
    bl_idname="thomas.step"; bl_label="Trocar animação"; d: bpy.props.IntProperty()
    def execute(self,ctx):
        s=ctx.scene.thomas_view; n=[a for a,_ in ANIMS]; s.anim=n[(n.index(s.anim)+self.d)%len(n)]; return {'FINISHED'}
class THOMAS_PT_view(bpy.types.Panel):
    bl_label="Thomas"; bl_space_type='VIEW_3D'; bl_region_type='UI'; bl_category="Thomas"
    def draw(self,ctx):
        l=self.layout; s=ctx.scene.thomas_view; b=l.box(); b.label(text="Animação",icon='ARMATURE_DATA'); b.prop(s,'anim',text="")
        r=b.row(align=True); r.operator('thomas.step',text="Anterior",icon='TRIA_LEFT').d=-1; r.operator('thomas.step',text="Próxima",icon='TRIA_RIGHT').d=1
        pl=ctx.screen.is_animation_playing; r=b.row(); r.scale_y=1.4; r.operator('screen.animation_play',text="Pausar" if pl else "Tocar",icon='PAUSE' if pl else 'PLAY'); b.prop(ctx.scene,'frame_current',text="Quadro")
        b=l.box(); b.label(text="Conjuntos prontos",icon='MOD_CLOTH'); g=b.grid_flow(columns=2,align=True)
        for a,n in OUT: g.operator('thomas.outfit',text=n).name=a
        b=l.box(); b.label(text="Peça por peça",icon='OPTIONS'); b.label(text="(ou use o olho na lista de objetos)")
        for k,n,_ in SLOTS: b.prop(s,k)
        b=l.box(); b.label(text="Jaqueta verde"); b.enabled=s.outer=='Jacket_Olive'; b.prop(s,'zipped'); b.prop(s,'hood')
CL=(ThomasView,THOMAS_OT_outfit,THOMAS_OT_step,THOMAS_PT_view)
def register():
    for c in CL:
        old=getattr(bpy.types,c.__name__,None)
        if old:
            try: bpy.utils.unregister_class(old)
            except Exception: pass
        bpy.utils.register_class(c)
    bpy.types.Scene.thomas_view=bpy.props.PointerProperty(type=ThomasView)
    D=bpy.app.driver_namespace; f=D.get('thomas_watch')
    if f and bpy.app.timers.is_registered(f): bpy.app.timers.unregister(f)
    D['thomas_watch']=watch; bpy.app.timers.register(watch,first_interval=.5)
register()
