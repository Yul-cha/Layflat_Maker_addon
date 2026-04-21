bl_info = {
    "name": "Layflat Setup",
    "author": "Chief Developer",
    "version": (4, 8),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > 🚗Layflat",
    "description": "균등 분배(Even Distribution) 원형 정렬 및 펀치홀 해상도 제어 탑재",
    "category": "Object",
}

import bpy
import bmesh
import math
import os
from mathutils import Vector

# --- [Phase 1.1] Convert to SVG ---
class OBJECT_OT_convert_to_svg(bpy.types.Operator):
    bl_idname = "object.convert_to_svg"
    bl_label = "Convert to SVG"
    directory: bpy.props.StringProperty(subtype='DIR_PATH')

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        try:
            import fitz
            import svgwrite
        except ImportError:
            self.report({'ERROR'}, "PyMuPDF(fitz) or svgwrite module not found.")
            return {'CANCELLED'}

        root_dir = self.directory
        input_dir = os.path.join(root_dir, "support_assets", "pfc_shellpatterns")
        output_dir = os.path.join(root_dir, "support_assets", "misc")

        if not os.path.exists(input_dir): return {'CANCELLED'}
        if not os.path.exists(output_dir): os.makedirs(output_dir)

        context.scene.layflat_output_dir = output_dir
        all_files = os.listdir(input_dir)
        target_files = [f for f in all_files if f.lower().endswith('.pdf') and "PFC" not in f.upper()]
        
        processed_count = 0
        for pdf_file in target_files:
            pdf_path = os.path.join(input_dir, pdf_file)
            base_name = os.path.splitext(pdf_file)[0]
            try:
                doc = fitz.open(pdf_path)
                if len(doc) == 0: continue
                page = doc[0] 
                page_width, page_height = page.rect.width, page.rect.height
                save_name = f"{base_name}_full.svg"
                save_path = os.path.join(output_dir, save_name)
                dwg = svgwrite.Drawing(save_path, profile='tiny')
                drawings = page.get_drawings()
                valid_paths_count = 0

                for d in drawings:
                    rect = d["rect"]
                    w, h = rect.width, rect.height
                    if w > page_width * 0.8 or h > page_height * 0.8: continue
                    if w < 1.0 and h < 1.0: continue
                        
                    path_data = []
                    current_point = None
                    for item in d["items"]:
                        if item[0] == "l":
                            p1, p2 = item[1], item[2]
                            if current_point != p1: path_data.append(f"M {p1.x} {p1.y}")
                            path_data.append(f"L {p2.x} {p2.y}")
                            current_point = p2
                        elif item[0] == "c":
                            p1, p2, p3, p4 = item[1], item[2], item[3], item[4]
                            if current_point != p1: path_data.append(f"M {p1.x} {p1.y}")
                            path_data.append(f"C {p2.x} {p2.y}, {p3.x} {p3.y}, {p4.x} {p4.y}")
                            current_point = p4
                    if path_data:
                        d_string = " ".join(path_data)
                        dwg.add(dwg.path(d=d_string, stroke="#38a6a7", fill='none', stroke_width=0.5))
                        valid_paths_count += 1
                
                if valid_paths_count > 0:
                    dwg.save()
                    processed_count += 1
                doc.close()
            except Exception as e:
                print(f">> Error processing ({pdf_file}): {str(e)}")

        self.report({'INFO'}, f"Process Complete: {processed_count} PDF converted.")
        return {'FINISHED'}

# --- [Phase 1.2] Auto Import SVG ---
class IMPORT_OT_svg_auto(bpy.types.Operator):
    bl_idname = "import_scene.svg_auto"
    bl_label = "Auto Import"
    def execute(self, context):
        out_dir = context.scene.layflat_output_dir
        if not out_dir or not os.path.exists(out_dir): return {'CANCELLED'}
        svg_files = [f for f in os.listdir(out_dir) if f.lower().endswith('.svg')]
        for svg in svg_files:
            try: bpy.ops.import_curve.svg(filepath=os.path.join(out_dir, svg))
            except Exception: pass
        return {'FINISHED'}

# --- [Phase 2.1] Clean-up Topology (해상도 파라미터 개방) ---
class OBJECT_OT_layflat_cleanup(bpy.types.Operator):
    bl_idname = "object.layflat_cleanup"
    bl_label = "Clean-up"
    bl_options = {'REGISTER', 'UNDO'}

    curve_resolution: bpy.props.IntProperty(
        name="Main Curve Res", default=4, min=1, max=64,
        description="메인 패턴 외곽선의 해상도를 결정합니다."
    )
    
    # 사령관님 요청 대응: 8각 고정을 풀고 파라미터로 개방
    punch_hole_resolution: bpy.props.IntProperty(
        name="Punch Hole Res", default=8, min=4, max=32,
        description="원형 구멍의 해상도입니다. 8이면 8각형, 16 이상이면 더 둥글어집니다."
    )

    def execute(self, context):
        selected_objs = context.selected_objects
        if not selected_objs: 
            self.report({'WARNING'}, "Select patterns to clean up.")
            return {'CANCELLED'}

        cleaned_count = 0
        for obj in selected_objs:
            context.view_layer.objects.active = obj
            if obj.type == 'CURVE':
                is_detail_obj = False
                if max(obj.dimensions) < 0.1: 
                    is_detail_obj = True

                bpy.ops.object.mode_set(mode='EDIT')
                bpy.ops.curve.select_all(action='SELECT')
                if is_detail_obj:
                    bpy.ops.curve.remove_doubles(threshold=0.0001)
                else:
                    bpy.ops.curve.remove_doubles(threshold=0.05)
                bpy.ops.object.mode_set(mode='OBJECT')

                for spline in obj.data.splines:
                    is_punch_hole = False
                    pts = spline.bezier_points if spline.type == 'BEZIER' else spline.points
                    
                    if spline.use_cyclic_u and len(pts) > 0 and len(pts) < 20: 
                        center = sum((p.co.xyz for p in pts), Vector()) / len(pts)
                        radius = sum((p.co.xyz - center).length for p in pts) / len(pts)
                        if radius < 0.02:
                            spline.resolution_u = self.punch_hole_resolution # 파라미터 연동
                            is_punch_hole = True
                    
                    if not is_punch_hole:
                        if is_detail_obj:
                            spline.resolution_u = 12
                        else:
                            spline.resolution_u = self.curve_resolution
                            
                bpy.ops.object.convert(target='MESH')
                
                bpy.ops.object.mode_set(mode='EDIT')
                bpy.ops.mesh.select_all(action='SELECT')
                if is_detail_obj:
                    bpy.ops.mesh.remove_doubles(threshold=0.0001)
                else:
                    bpy.ops.mesh.remove_doubles(threshold=0.001)
                bpy.ops.object.mode_set(mode='OBJECT')
                
                cleaned_count += 1

        self.report({'INFO'}, f"Clean-up Complete: {cleaned_count} patterns processed.")
        return {'FINISHED'}

# --- [Phase 2.2] Set-up Transform ---
class OBJECT_OT_setup_transform(bpy.types.Operator):
    bl_idname = "object.setup_transform"
    bl_label = "Set-up"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        selected_objs = context.selected_objects
        if not selected_objs: return {'CANCELLED'}
        for obj in selected_objs:
            obj.rotation_euler[0] = math.radians(90)
            obj.rotation_euler[1] = math.radians(-90)
            obj.scale = (2.0, 2.0, 2.0)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            
        min_x, min_y, min_z = float('inf'), float('inf'), float('inf')
        for obj in selected_objs:
            for corner in obj.bound_box:
                world_co = obj.matrix_world @ Vector(corner)
                if world_co.x < min_x: min_x = world_co.x
                if world_co.y < min_y: min_y = world_co.y
                if world_co.z < min_z: min_z = world_co.z
                
        for obj in selected_objs:
            obj.location.x -= min_x
            obj.location.y -= min_y
            obj.location.z -= min_z
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
        return {'FINISHED'}

# --- [Phase 3.1] Make Pattern ---
class OBJECT_OT_make_pattern(bpy.types.Operator):
    bl_idname = "object.make_pattern"
    bl_label = "Make Pattern"
    bl_options = {'REGISTER', 'UNDO'}

    merge_dist: bpy.props.FloatProperty(name="Merge Distance", default=0.001, min=0.0001, max=0.1)

    def execute(self, context):
        selected_objs = context.selected_objects
        if not selected_objs: 
            self.report({'WARNING'}, "Select meshes to combine.")
            return {'CANCELLED'}

        bpy.ops.object.duplicate()
        dupes = context.selected_objects
        if not dupes: return {'CANCELLED'}

        for obj in dupes:
            context.view_layer.objects.active = obj
            if obj.type == 'CURVE':
                bpy.ops.object.convert(target='MESH')

        context.view_layer.objects.active = dupes[0]
        if len(dupes) > 1:
            bpy.ops.object.join()

        joined_obj = context.active_object
        
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.remove_doubles(threshold=self.merge_dist)
        bpy.ops.object.mode_set(mode='OBJECT')

        max_num = 0
        for obj in bpy.data.objects:
            if obj.name.endswith("_Pattern"):
                prefix = obj.name.split('_')[0]
                if prefix.isdigit():
                    max_num = max(max_num, int(prefix))
        
        new_name = f"{max_num + 1:02d}_Pattern"
        joined_obj.name = new_name

        self.report({'INFO'}, f"Pattern Created: {new_name}")
        return {'FINISHED'}

# --- [Phase 3.2] Smart Simplify ---
class OBJECT_OT_layflat_smart_simplify(bpy.types.Operator):
    bl_idname = "object.layflat_smart_simplify"
    bl_label = "Smart Simplify"
    bl_options = {'REGISTER', 'UNDO'}

    simplify_angle: bpy.props.FloatProperty(
        name="Simplify Angle", default=5.0, min=0.0, max=45.0
    )
    max_edge_length: bpy.props.FloatProperty(
        name="Max Edge Length", default=0.01, min=0.001, max=0.1
    )

    def execute(self, context):
        obj = context.active_object
        if not obj or obj.type != 'MESH': 
            return {'CANCELLED'}

        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(obj.data)
        
        simplify_rad = math.radians(self.simplify_angle)
        max_dist = self.max_edge_length
        dissolved_total = 0
        
        while True:
            bm.verts.ensure_lookup_table()
            bm.edges.ensure_lookup_table()
            safe_to_dissolve = []
            protected = set() 
            
            for v in bm.verts:
                if not v.is_valid or v in protected: continue
                if len(v.link_edges) == 2:
                    e1, e2 = v.link_edges
                    v1, v2 = e1.other_vert(v), e2.other_vert(v)
                    
                    if (v1.co - v2.co).length <= max_dist:
                        vec1, vec2 = (v1.co - v.co).normalized(), (v2.co - v.co).normalized()
                        try: angle = vec1.angle(vec2)
                        except ValueError: angle = 0.0
                        deviation = math.pi - angle
                        
                        if deviation < simplify_rad:
                            safe_to_dissolve.append(v)
                            protected.update([v, v1, v2])
            
            if not safe_to_dissolve: break
            bmesh.ops.dissolve_verts(bm, verts=safe_to_dissolve)
            dissolved_total += len(safe_to_dissolve)
            
        bmesh.update_edit_mesh(obj.data)
        bpy.ops.object.mode_set(mode='OBJECT')
        self.report({'INFO'}, f"Smart Simplify: {dissolved_total} verts removed.")
        return {'FINISHED'}

# --- [Phase 3.3] Beauty Fill (Alt+F) -> Weight Map ---
class OBJECT_OT_layflat_weight_fill(bpy.types.Operator):
    bl_idname = "object.layflat_weight_fill"
    bl_label = "Fill & Weight"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        obj = context.active_object
        if not obj or obj.type != 'MESH': return {'CANCELLED'}

        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        try: bpy.ops.mesh.fill() 
        except Exception: pass

        bpy.ops.object.mode_set(mode='OBJECT')

        vg_name = "Quas_Remesh_map"
        vg = obj.vertex_groups.get(vg_name) or obj.vertex_groups.new(name=vg_name)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()

        boundary_edges = [e for e in bm.edges if e.is_boundary]
        loops = []
        visited = set()
        for e in boundary_edges:
            if e in visited: continue
            current_loop = []
            queue = [e]
            while queue:
                curr_e = queue.pop(0)
                if curr_e in visited: continue
                visited.add(curr_e)
                current_loop.append(curr_e)
                for v in curr_e.verts:
                    for next_e in v.link_edges:
                        if next_e.is_boundary and next_e not in visited: queue.append(next_e)
            loops.append(current_loop)

        if loops:
            loop_lengths = [sum(e.calc_length() for e in loop) for loop in loops]
            max_idx = loop_lengths.index(max(loop_lengths))
            outer_verts = set(v.index for e in loops[max_idx] for v in e.verts)
            inner_verts = set(v.index for i, loop in enumerate(loops) if i != max_idx for e in loop for v in e.verts)

            for v in bm.verts:
                if not inner_verts: vg.add([v.index], 0.0, 'REPLACE'); continue
                if v.index in outer_verts: vg.add([v.index], 0.0, 'REPLACE'); continue
                if v.index in inner_verts: vg.add([v.index], 1.0, 'REPLACE'); continue
                    
                dist_out = min((v.co - bm.verts[ov].co).length for ov in outer_verts)
                dist_in = min((v.co - bm.verts[iv].co).length for iv in inner_verts)
                weight = dist_out / (dist_in + dist_out) if (dist_in + dist_out) > 0 else 0.0
                vg.add([v.index], weight, 'REPLACE')
        bm.free()
        self.report({'INFO'}, "Fill and Weight assigned successfully.")
        return {'FINISHED'}

# --- [Phase 4] Align Geometry ---
def get_selected_islands(bm):
    selected_verts = [v for v in bm.verts if v.select]
    if not selected_verts: return []

    islands = []
    visited = set()
    for v in selected_verts:
        if v in visited: continue
        
        current_island = []
        queue = [v]
        visited.add(v)
        
        while queue:
            curr_v = queue.pop(0)
            current_island.append(curr_v)
            for edge in curr_v.link_edges:
                other_v = edge.other_vert(curr_v)
                if other_v not in visited and other_v.select: # 선택된 점들 내에서만 섬을 구성
                    visited.add(other_v)
                    queue.append(other_v)
        
        islands.append(current_island)
    return islands

class OBJECT_OT_align_circle(bpy.types.Operator):
    bl_idname = "object.align_circle"
    bl_label = "Circle"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        obj = context.active_object
        if not obj or obj.mode != 'EDIT':
            self.report({'WARNING'}, "Edit Mode에서 버텍스를 선택하십시오.")
            return {'CANCELLED'}

        bm = bmesh.from_edit_mesh(obj.data)
        islands = get_selected_islands(bm)

        if not islands: return {'CANCELLED'}

        processed_islands = 0
        for island_verts in islands:
            if len(island_verts) < 3: continue 

            center = sum([v.co for v in island_verts], Vector()) / len(island_verts)
            radius = sum([(v.co - center).length for v in island_verts]) / len(island_verts)

            # [핵심] 점과 점 사이의 간격을 동일하게 맞추는 수학적 균등 분배(Even Distribution) 로직
            # 각도를 기준으로 버텍스들을 정렬하여 순서대로 360도 원주 상에 재배치
            sorted_verts = sorted(island_verts, key=lambda v: math.atan2(v.co.y - center.y, v.co.x - center.x))
            
            angle_step = (2 * math.pi) / len(sorted_verts)
            start_angle = math.atan2(sorted_verts[0].co.y - center.y, sorted_verts[0].co.x - center.x)

            for i, v in enumerate(sorted_verts):
                curr_angle = start_angle + (i * angle_step)
                v.co.x = center.x + math.cos(curr_angle) * radius
                v.co.y = center.y + math.sin(curr_angle) * radius
                
            processed_islands += 1

        bmesh.update_edit_mesh(obj.data)
        self.report({'INFO'}, f"Align: {processed_islands}개 조각 균등 원형 정렬 완료.")
        return {'FINISHED'}

class OBJECT_OT_align_rectangle(bpy.types.Operator):
    bl_idname = "object.align_rectangle"
    bl_label = "Rectangle"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        obj = context.active_object
        if not obj or obj.mode != 'EDIT': return {'CANCELLED'}

        bm = bmesh.from_edit_mesh(obj.data)
        islands = get_selected_islands(bm)

        processed_islands = 0
        for island_verts in islands:
            if len(island_verts) < 4: continue 

            min_x = min([v.co.x for v in island_verts])
            max_x = max([v.co.x for v in island_verts])
            min_y = min([v.co.y for v in island_verts])
            max_y = max([v.co.y for v in island_verts])

            for v in island_verts:
                dx1, dx2 = abs(v.co.x - min_x), abs(v.co.x - max_x)
                dy1, dy2 = abs(v.co.y - min_y), abs(v.co.y - max_y)
                
                min_d = min(dx1, dx2, dy1, dy2)
                if min_d == dx1: v.co.x = min_x
                elif min_d == dx2: v.co.x = max_x
                elif min_d == dy1: v.co.y = min_y
                elif min_d == dy2: v.co.y = max_y
            processed_islands += 1

        bmesh.update_edit_mesh(obj.data)
        return {'FINISHED'}

class OBJECT_OT_align_line(bpy.types.Operator):
    bl_idname = "object.align_line"
    bl_label = "Line"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        obj = context.active_object
        if not obj or obj.mode != 'EDIT': return {'CANCELLED'}

        bm = bmesh.from_edit_mesh(obj.data)
        islands = get_selected_islands(bm)

        processed_islands = 0
        for island_verts in islands:
            if len(island_verts) < 3: continue 

            max_dist = 0
            p1, p2 = None, None
            for v1 in island_verts:
                for v2 in island_verts:
                    dist = (v1.co - v2.co).length
                    if dist > max_dist:
                        max_dist = dist
                        p1, p2 = v1, v2

            if p1 and p2 and max_dist > 0:
                line_vec = (p2.co - p1.co).normalized()
                for v in island_verts:
                    v_vec = v.co - p1.co
                    proj_dist = v_vec.dot(line_vec)
                    v.co = p1.co + line_vec * proj_dist
            processed_islands += 1

        bmesh.update_edit_mesh(obj.data)
        return {'FINISHED'}

# --- UI Panel ---
class VIEW3D_PT_layflat_setup(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = '🚗Layflat'
    bl_label = "Layflat Setup (V4.8)"
    
    def draw(self, context):
        layout = self.layout
        
        col = layout.column(align=True)
        col.label(text="1. Shell pattern to SVG")
        col.operator("object.convert_to_svg", text="Convert to SVG", icon='FILE_REFRESH')
        col.operator("import_scene.svg_auto", text="Auto Import", icon='IMPORT')
        
        layout.separator()
        col = layout.column(align=True)
        col.label(text="2. Topology Preparation")
        col.operator("object.layflat_cleanup", text="Clean-up", icon='MESH_DATA')
        col.operator("object.setup_transform", text="Set-up", icon='CON_TRANSLIKE')
        
        layout.separator()
        col = layout.column(align=True)
        col.label(text="3. Surface & Weights")
        col.operator("object.make_pattern", text="Make Pattern", icon='GROUP')
        col.operator("object.layflat_smart_simplify", text="Smart Simplify", icon='MOD_DECIM')
        col.operator("object.layflat_weight_fill", text="Fill & Weight", icon='MOD_VERTEX_WEIGHT')

        layout.separator()
        col = layout.column(align=True)
        col.label(text="4. Align")
        row = col.row(align=True)
        row.operator("object.align_circle", text="Circle", icon='REC')
        row.operator("object.align_rectangle", text="Rectangle", icon='MESH_PLANE')
        row.operator("object.align_line", text="Line", icon='EDGESEL')

# --- Registration ---
classes = (
    OBJECT_OT_convert_to_svg, 
    IMPORT_OT_svg_auto, 
    OBJECT_OT_layflat_cleanup, 
    OBJECT_OT_setup_transform, 
    OBJECT_OT_make_pattern,
    OBJECT_OT_layflat_smart_simplify,
    OBJECT_OT_layflat_weight_fill, 
    OBJECT_OT_align_circle,     
    OBJECT_OT_align_rectangle,  
    OBJECT_OT_align_line,       
    VIEW3D_PT_layflat_setup
)

def register():
    bpy.types.Scene.layflat_output_dir = bpy.props.StringProperty(name="Layflat Output Directory", default="")
    for cls in classes: bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes): bpy.utils.unregister_class(cls)
    del bpy.types.Scene.layflat_output_dir

if __name__ == "__main__":
    register()