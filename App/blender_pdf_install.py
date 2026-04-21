bl_info = {
    "name": "Anti Gravity: Nike Pattern Toolkit",
    "author": "Chief Developer",
    "version": (4, 0),
    "blender": (3, 0, 0),
    "location": "View3D > N-Panel > Nike",
    "description": "Automated PDF to SVG conversion with Auto-Installer",
    "category": "Object",
}

import bpy
import os
import sys
import subprocess

# --- 종속성(라이브러리) 스캔 엔진 ---
def check_dependencies():
    try:
        import fitz
        import svgwrite
        return True
    except ImportError:
        return False

# 현재 설치 상태 전역 변수
DEPENDENCIES_INSTALLED = check_dependencies()

# --- 자동 설치 연산자 (Operator) ---
class OBJECT_OT_InstallDependencies(bpy.types.Operator):
    bl_idname = "object.install_anti_gravity_deps"
    bl_label = "초기 셋업: 필수 라이브러리 자동 설치"
    bl_description = "백그라운드에서 PyMuPDF와 svgwrite를 다운로드합니다 (최초 1회 실행)"
    bl_options = {'REGISTER'}

    def execute(self, context):
        python_exe = sys.executable
        self.report({'INFO'}, "설치를 시작합니다. 블렌더가 잠시 멈출 수 있습니다. 대기해 주십시오...")
        
        try:
            # 블렌더 내장 파이썬을 이용해 강제 설치 수행
            subprocess.call([python_exe, "-m", "ensurepip"])
            subprocess.call([python_exe, "-m", "pip", "install", "--upgrade", "pip"])
            subprocess.call([python_exe, "-m", "pip", "install", "PyMuPDF", "svgwrite"])
            
            # 설치 후 재검사
            global DEPENDENCIES_INSTALLED
            DEPENDENCIES_INSTALLED = check_dependencies()
            
            if DEPENDENCIES_INSTALLED:
                self.report({'INFO'}, "시스템 셋업 완료! 정상 작동을 시작합니다.")
            else:
                self.report({'ERROR'}, "설치 실패. 관리자 권한으로 블렌더를 실행해 보십시오.")
        except Exception as e:
            self.report({'ERROR'}, f"오류 발생: {str(e)}")
            
        return {'FINISHED'}

# --- 경로 설정 및 속성 ---
class AntiGravityProperties(bpy.types.PropertyGroup):
    project_root: bpy.props.StringProperty(
        name="Project Root",
        description="최상위 프로젝트 폴더를 선택하십시오",
        default="",
        subtype='DIR_PATH'
    )

# --- 메인 변환 연산자 ---
class OBJECT_OT_ExtractPdfPatterns(bpy.types.Operator):
    bl_idname = "object.extract_pdf_patterns"
    bl_label = "패턴 자동 변환 실행"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        props = context.scene.anti_gravity_props
        root_dir = bpy.path.abspath(props.project_root)

        if not root_dir or not os.path.exists(root_dir):
            self.report({'ERROR'}, "유효한 프로젝트 폴더를 선택하십시오.")
            return {'CANCELLED'}

        input_dir = os.path.join(root_dir, "support_assets", "pfc_shellpatterns")
        output_dir = os.path.join(root_dir, "support_assets", "misc")

        if not os.path.exists(input_dir):
            self.report({'ERROR'}, f"입력 경로 오류: {input_dir}")
            return {'CANCELLED'}

        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        import fitz
        import svgwrite
        
        pdf_files = [f for f in os.listdir(input_dir) if f.lower().endswith('.pdf') and "PFC" not in f.upper()]
        
        if not pdf_files:
            self.report({'WARNING'}, "변환할 PDF(PFC 제외)가 없습니다.")
            return {'CANCELLED'}

        for pdf_file in pdf_files:
            pdf_path = os.path.join(input_dir, pdf_file)
            base_name = os.path.splitext(pdf_file)[0]
            
            try:
                doc = fitz.open(pdf_path)
                if len(doc) == 0: continue
                
                page = doc[0]
                save_path = os.path.join(output_dir, f"{base_name}_full.svg")
                dwg = svgwrite.Drawing(save_path, profile='tiny')
                
                drawings = page.get_drawings()
                for d in drawings:
                    w, h = d["rect"].width, d["rect"].height
                    if w > page.rect.width * 0.8 or h > page.rect.height * 0.8: continue
                    if w < 5.0 and h < 5.0: continue
                    if (w < 1.0 and h > 30.0) or (h < 1.0 and w > 30.0): continue
                    
                    path_data = []
                    for item in d["items"]:
                        if item[0] == "l":
                            path_data.append(f"M {item[1].x} {item[1].y} L {item[2].x} {item[2].y}")
                        elif item[0] == "c":
                            path_data.append(f"M {item[1].x} {item[1].y} C {item[2].x} {item[2].y}, {item[3].x} {item[3].y}, {item[4].x} {item[4].y}")
                    
                    if path_data:
                        dwg.add(dwg.path(d=" ".join(path_data), stroke="#38a6a7", fill='none', stroke_width=0.5))
                
                dwg.save()
                doc.close()
            except Exception as e:
                self.report({'ERROR'}, f"파일 변환 오류 ({pdf_file}): {str(e)}")

        self.report({'INFO'}, "모든 패턴 추출이 완료되었습니다.")
        return {'FINISHED'}

# --- 블렌더 UI (N-패널) ---
class VIEW3D_PT_AntiGravityPanel(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Nike' 
    bl_label = "Anti Gravity Toolkit"

    def draw(self, context):
        layout = self.layout
        props = context.scene.anti_gravity_props

        if not DEPENDENCIES_INSTALLED:
            box = layout.box()
            box.label(text="[시스템 경고] 코어 엔진 누락", icon='ERROR')
            box.label(text="도면 처리를 위한 라이브러리가 필요합니다.")
            box.operator("object.install_anti_gravity_deps", icon='IMPORT')
        else:
            col = layout.column(align=True)
            col.label(text="프로젝트 경로 설정:")
            col.prop(props, "project_root", text="")
            
            layout.separator()
            
            row = layout.row()
            row.scale_y = 1.5
            row.operator("object.extract_pdf_patterns", icon='FILE_REFRESH', text="패턴 자동 변환 실행")

# --- 모듈 등록 ---
classes = (
    AntiGravityProperties,
    OBJECT_OT_InstallDependencies,
    OBJECT_OT_ExtractPdfPatterns,
    VIEW3D_PT_AntiGravityPanel,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.anti_gravity_props = bpy.props.PointerProperty(type=AntiGravityProperties)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    del bpy.types.Scene.anti_gravity_props

if __name__ == "__main__":
    register()
    