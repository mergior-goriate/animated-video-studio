#!/usr/bin/env python3
"""Build an editable Blender scene and object-level animation controls from GLB."""
import argparse, json, math, sys
from pathlib import Path
import bpy
from mathutils import Matrix

def args_after_separator():
    argv=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    p=argparse.ArgumentParser()
    p.add_argument("--input",required=True);p.add_argument("--config",required=True);p.add_argument("--output",required=True)
    return p.parse_args(argv)

def make_material(name, colour, roughness=.7, metallic=0):
    import re
    vals=[int(colour[i:i+2],16)/255 for i in (1,3,5)] if re.fullmatch(r"#[0-9a-fA-F]{6}",colour or "") else [.5,.5,.5]
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color=(*vals,1);m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value=(*vals,1);bs.inputs["Roughness"].default_value=float(roughness);bs.inputs["Metallic"].default_value=float(metallic)
    return m

def main():
    a=args_after_separator();cfg=json.loads(Path(a.config).read_text(encoding="utf-8"))
    bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
    for c in list(bpy.data.collections):
        if c.name=="AVS Environment": bpy.data.collections.remove(c)
    collection=bpy.data.collections.new("AVS Environment");bpy.context.scene.collection.children.link(collection)
    bpy.ops.import_scene.gltf(filepath=a.input)
    imported=[o for o in bpy.context.scene.objects if o.type in {"MESH","EMPTY","CURVE","LIGHT","CAMERA"}]
    # Move imported assets into a dedicated collection without changing world transforms.
    for obj in imported:
        for c in list(obj.users_collection): c.objects.unlink(obj)
        collection.objects.link(obj)
    root=bpy.data.objects.new("AVS_SCENE_ROOT",None);collection.objects.link(root);root.empty_display_type="CIRCLE";root.empty_display_size=1.0
    rig=cfg.get("rig",{});mode=rig.get("mode","object");motion=rig.get("motion","none")
    controls=[]
    # A separate controller is created for each imported mesh. The original
    # parent chain is retained, so doors, props and set pieces stay independently
    # transformable rather than being collapsed under one scene-level control.
    mesh_objects=[o for o in imported if o.type=="MESH"]
    for obj in mesh_objects:
        original_parent=obj.parent
        world_matrix=obj.matrix_world.copy()
        ctrl=bpy.data.objects.new("CTRL_"+obj.name,None);collection.objects.link(ctrl)
        ctrl.empty_display_type="ARROWS";ctrl.empty_display_size=.45
        ctrl.matrix_world=world_matrix
        if original_parent: ctrl.parent=original_parent
        else: ctrl.parent=root
        obj.parent=ctrl;obj.matrix_world=world_matrix
        controls.append(ctrl)
    # Add individual controls for named wheels/doors, keeping mesh transforms intact.
    for obj in imported:
        low=obj.name.lower()
        if mode in ("hinge","wheel") and ("door" in low or "hinge" in low):
            pivot=bpy.data.objects.new("HINGE_"+obj.name,None);collection.objects.link(pivot);pivot.empty_display_type="SPHERE";pivot.empty_display_size=.22
            world=obj.matrix_world.copy();pivot.matrix_world=world;obj.parent=pivot;obj.matrix_world=world
        if mode=="wheel" and any(k in low for k in ("wheel","tyre","tire")):
            pivot=bpy.data.objects.new("WHEEL_CTRL_"+obj.name,None);collection.objects.link(pivot);pivot.empty_display_type="CIRCLE";pivot.empty_display_size=.3
            world=obj.matrix_world.copy();pivot.matrix_world=world;obj.parent=pivot;obj.matrix_world=world
            if motion=="turntable":
                pivot.rotation_euler[1]=0;pivot.keyframe_insert(data_path="rotation_euler",frame=1)
                pivot.rotation_euler[1]=math.tau;pivot.keyframe_insert(data_path="rotation_euler",frame=121)
    # Create animation at the object-control level, never fake skinning weights.
    scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=120;scene.render.fps=24
    if motion=="turntable":
        for ctrl in controls:
            ctrl.rotation_euler.z=0;ctrl.keyframe_insert(data_path="rotation_euler",frame=1)
            ctrl.rotation_euler.z=math.tau;ctrl.keyframe_insert(data_path="rotation_euler",frame=121)
    elif motion=="idle":
        for ctrl in controls:
            ctrl.location.z-=.04;ctrl.keyframe_insert(data_path="location",frame=1)
            ctrl.location.z+=.08;ctrl.keyframe_insert(data_path="location",frame=61)
            ctrl.location.z-=.04;ctrl.keyframe_insert(data_path="location",frame=121)
    # Apply authored material values where a matching object name exists.
    meta={x.get("name"):x for x in cfg.get("objects",[]) if isinstance(x,dict)}
    for obj in imported:
        item=meta.get(obj.name,{})
        m=item.get("material") or {}
        if obj.type=="MESH" and m:
            material=make_material("AVS_"+obj.name,m.get("color","#808080"),m.get("roughness",.7),m.get("metalness",0))
            if obj.data.materials: obj.data.materials[0]=material
            else: obj.data.materials.append(material)
    # Studio lighting, camera and world.
    world=bpy.data.worlds.new("AVS World") if not bpy.data.worlds else bpy.data.worlds[0]
    scene.world=world;world.use_nodes=True;world.node_tree.nodes["Background"].inputs[0].default_value=(.34,.38,.45,1)
    bpy.ops.object.light_add(type="AREA", location=(7,-7,10));key=bpy.context.object;key.name="AVS_Key_Light";key.data.energy=float(cfg.get("lighting",{}).get("key_intensity",2.5))*700;key.data.color=tuple(int(cfg.get("lighting",{}).get("key_color","#fff1d6")[i:i+2],16)/255 for i in (1,3,5));key.data.shape="DISK";key.data.size=8;collection.objects.link(key)
    bpy.ops.object.camera_add(location=(12,-15,10));cam=bpy.context.object;cam.name="AVS_Camera";cam.data.lens=42;cam.rotation_euler=(math.radians(58),0,math.radians(38));collection.objects.link(cam);scene.camera=cam
    scene.render.engine="BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items else "BLENDER_EEVEE"
    scene.render.resolution_x=1920;scene.render.resolution_y=1080;scene.render.resolution_percentage=100
    # Select controller objects for immediate rig inspection.
    bpy.ops.object.select_all(action="DESELECT")
    for ctrl in controls: ctrl.select_set(True)
    if controls: bpy.context.view_layer.objects.active=controls[0]
    Path(a.output).parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=a.output)
    print("AVS_BLEND_CREATED",a.output,"controls",len(controls),"imported",len(imported))
if __name__=="__main__":main()
