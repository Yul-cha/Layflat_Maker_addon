import bpy
import os

def import_and_remesh_svg(svg_dir, target_polygon_count=2000):
    print("=== [2단계] 블렌더 자동 임포트 및 쿼드리메셔 시작 ===")
    
    # 1. 뷰포트의 기존 객체들을 모두 선택 해제합니다.
    bpy.ops.object.select_all(action='DESELECT')
    
    if not os.path.exists(svg_dir):
        print(f"[오류] SVG 폴더를 찾을 수 없습니다: {svg_dir}")
        return

    # 2. 지정된 폴더에서 정제된 SVG 파일만 찾아 불러옵니다.
    for file_name in os.listdir(svg_dir):
        if file_name.startswith("clean_part_") and file_name.endswith(".svg"):
            file_path = os.path.join(svg_dir, file_name)
            
            # SVG 임포트
            bpy.ops.import_curve.svg(filepath=file_path)
            
            # 방금 임포트한 커브(선) 객체들만 골라냅니다.
            imported_objects = [obj for obj in bpy.context.selected_objects if obj.type == 'CURVE']
            
            for obj in imported_objects:
                bpy.context.view_layer.objects.active = obj
                
                # 3. 선(Curve)을 2D로 변경하고 속을 채워 면(Face)을 만듭니다.
                obj.data.dimensions = '2D'
                obj.data.fill_mode = 'BOTH'
                
                # 4. 면을 메쉬(Mesh) 덩어리로 변환합니다.
                bpy.ops.object.convert(target='MESH')
                
                # 5. Quad Remesher 애드온 자동 실행
                # 쿼드리메셔의 목표 폴리곤 수를 사령관님이 원하는 수치로 맞춥니다.
                if hasattr(bpy.context.scene, "qremesher"):
                    bpy.context.scene.qremesher.target_count = target_polygon_count
                    try:
                        # 쿼드리메셔 실행!
                        bpy.ops.qremesher.remesh()
                        print(f"[성공] {obj.name} 메쉬 생성 완료")
                    except Exception as e:
                        print(f"[오류 발생] 쿼드리메셔 실행 실패 ({obj.name}): {e}")
                else:
                    print(f"[경고] Quad Remesher 애드온이 설치되어 있지 않거나 활성화되지 않았습니다: {obj.name}")
                    
    print("=== 작전 완료: 모든 패턴이 3D 메쉬로 변환되었습니다. ===")

# --- 실행 부분 ---
# 작전 1에서 SVG 파일들이 저장된 폴더 경로를 정확히 입력하십시오.
# 절대 경로를 사용하면 블렌더에서 실행할 때 더 정확합니다.
SVG_FOLDER_PATH = "D:/ai/quad/ready_for_blender" 
POLYGON_COUNT = 1500 # 원하는 폴리곤 개수

if __name__ == "__main__":
    import_and_remesh_svg(SVG_FOLDER_PATH, POLYGON_COUNT)
