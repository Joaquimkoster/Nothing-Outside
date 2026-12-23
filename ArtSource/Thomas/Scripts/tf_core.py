import os,bpy; TF=globals().get('TF') or os.environ.get('THOMAS_SCRIPTS') or bpy.path.abspath('//Scripts/')      # this folder: next to Thomas.blend
import bpy, bmesh, math, os, json
from mathutils import Vector, Matrix, Quaternion
ROOT=os.path.dirname(os.path.abspath(TF)); BUILD=ROOT+"/.build"      # BUILD: exports and tests, not in git
ARM=lambda: bpy.data.objects["Thomas_Armature"]
O=lambda n: bpy.data.objects[n]
REG=['Base','Torso_Tank','Torso_Shirt','Arms_LongSleeve','Pelvis_Underwear','Legs_Shorts','Legs_Long','Feet_Slipper','Feet_Shoe','Feet_Boot','Hands_Glove']
ITEMS=["Backpack_Small","Beanie_Dark","Belt_Leather","Boots_Leather","Gloves_Work","Jacket_Brown","Jacket_Olive","LongSleeve_Dark","Pajama_Trousers","Shorts_Dark","Slippers_Indoor","Sneakers_Worn","Sweatpants_Gray","TankTop_White","Trousers_Cargo","Tshirt_Gray","Underwear_Boxers","Bag_Crossbody","Waist_Pack"]
# a new garment only needs the custom property 'slot' on its object to join the list
ITEMS+=sorted(o.name[7:] for o in bpy.data.objects if o.type=='MESH' and o.get('slot') and o.name.startswith('Thomas_') and o.name[7:] not in ITEMS)
BASE=["Thomas_Body","Thomas_Head","Thomas_Eyes","Thomas_Eyebrows","Thomas_Hair","Thomas_Beard"]
def base_now(): return [n for n in str(ARM().get('base_parts',','.join(BASE))).split(',') if n in bpy.data.objects]
PRESETS=dict(Exploration="Underwear_Boxers,Tshirt_Gray,Jacket_Olive,Trousers_Cargo,Belt_Leather,Boots_Leather,Backpack_Small".split(','),
 Indoor="Underwear_Boxers,LongSleeve_Dark,Sweatpants_Gray,Slippers_Indoor".split(','),
 Sleeping="Underwear_Boxers,TankTop_White,Pajama_Trousers".split(','),
 Summer="Underwear_Boxers,Tshirt_Gray,Shorts_Dark,Sneakers_Worn".split(','),
 Base=["Underwear_Boxers"])
def show(o,v):
    o.hide_set(not v) if o.name in bpy.context.view_layer.objects else None
    o.hide_viewport=not v; o.hide_render=not v
def unhide_collections():
    def rec(lc):
        lc.exclude=False if not lc.name.startswith('Legacy') else lc.exclude
        lc.hide_viewport=False; lc.collection.hide_viewport=False; lc.collection.hide_render=False
        for c in lc.children: rec(c)
    rec(bpy.context.view_layer.layer_collection)
GARMENT_REG={}
def equip(items,zipped=True,hood=False):
    """preview-side copy of the runtime rules; genital mesh and legacy objects are never shown"""
    R=json.load(open(TF+"visibility_rules.json")); items=list(items)
    hide={}
    for it in items:
        st=it+(':closed' if zipped else ':open') if it=='Jacket_Olive' else it
        for m,rs in R.get(st,{}).items(): hide.setdefault(m,set()).update(rs)
    vis=set(base_now())|{'Thomas_'+i for i in items}
    if 'Jacket_Olive' in items: vis.add('Thomas_Jacket_Olive_Hood'+('Up' if hood else 'Down'))
    vis-={m for m,r in hide.items() if '*' in r}
    for o in bpy.data.objects:
        if o.type in('MESH','EMPTY') and not o.name.startswith(('STAGE','Attach_')): show(o,o.name in vis)
    # a closed eye on a collection would keep a worn garment invisible: reopen it
    def reopen(l):
        hit=any(o.name in vis for o in l.collection.objects)
        for c in l.children: hit=reopen(c) or hit
        if hit and l.hide_viewport: l.hide_viewport=False
        return hit
    reopen(bpy.context.view_layer.layer_collection)
    for n in vis:
        me=O(n).data; a=me.attributes.get('TH_hide'); r=me.attributes.get('TH_region')
        if not a or not r: continue
        names=O(n)['regions'].split(','); h=hide.get(n,set())
        a.data.foreach_set('value',[names[d.value] in h for d in r.data]); me.update()
    for n in('','_HoodUp','_HoodDown'): O('Thomas_Jacket_Olive'+n).data.shape_keys.key_blocks['Jacket_Open'].value=0 if zipped else 1
    for n in base_now():     # any hair that has the shape is flattened under a hat or hood
        kb=O(n).data.shape_keys
        if kb and 'Hat_Compress' in kb.key_blocks: kb.key_blocks['Hat_Compress'].value=1 if (any(O('Thomas_'+i).get('slot')=='Headwear' for i in items) or ('Jacket_Olive' in items and hood)) else 0
    # bags: one fit per kind of top; the hood shapes take the strap over the hood
    top='' if any(i.startswith('Jacket_') for i in items) else 'Tank_Top' if 'TankTop_White' in items else 'No_Jacket' if {'Tshirt_Gray','LongSleeve_Dark'}&set(items) else 'Bare'
    if 'Jacket_Olive' in items: top='Hood_Up' if hood else 'Hood_Down'
    for i in('Backpack_Small','Bag_Crossbody','Waist_Pack'):
        kb=O('Thomas_'+i).data.shape_keys.key_blocks; use=top if top in kb else 'No_Jacket' if top=='Bare' else ''
        for q in kb[1:]: q.value=1 if q.name==use else 0
    # the eye icon must be enough to show a garment again: keep the monitor switch on for every item
    G=['Thomas_'+i for i in ITEMS]+['Thomas_Jacket_Olive_HoodDown','Thomas_Jacket_Olive_HoodUp']
    for n in G:
        o=bpy.data.objects.get(n)
        if o and o.name in bpy.context.view_layer.objects: o.hide_viewport=False; o.hide_set(n not in vis)
    bpy.app.driver_namespace['thomas_eyes']={n:not O(n).hide_get() for n in G if n in bpy.context.view_layer.objects}
    return vis
