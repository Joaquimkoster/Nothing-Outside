import os,bpy; TF=globals().get('TF') or os.environ.get('THOMAS_SCRIPTS') or bpy.path.abspath('//Scripts/')      # this folder: next to Thomas.blend
exec(open(TF+"tf_core.py").read())
def play(n):
    o=ARM(); a=bpy.data.actions[n]; o.animation_data.action=a; o.animation_data.action_slot=a.slots[0]
    bpy.context.scene.frame_start=1; bpy.context.scene.frame_end=int(a.frame_range[1])
