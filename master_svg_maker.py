import os
import re
import fitz  # PyMuPDF

# --- [사령관님 고정 경로] ---
SOURCE_DIR = r"D:\4. AI\1_Before_source"
TARGET_DIR = r"D:\4. AI\2_After"

def group_rects(rects, margin=20):
    """선들의 바운딩 박스(네모 상자)가 겹치면 하나의 패턴 덩어리로 묶는 함수"""
    groups = []
    for r in rects:
        # 마진을 줘서 근처에 있는 선들을 하나의 박스로 포섭
        r_expanded = fitz.Rect(r.x0 - margin, r.y0 - margin, r.x1 + margin, r.y1 + margin)
        intersecting_indices = []
        for i, group in enumerate(groups):
            if r_expanded.intersects(group):
                intersecting_indices.append(i)

        if not intersecting_indices:
            groups.append(r_expanded)
        else:
            base_idx = intersecting_indices[0]
            groups[base_idx] |= r_expanded
            for i in reversed(intersecting_indices[1:]):
                groups[base_idx] |= groups[i]
                del groups[i]
    return groups

def process_pdf_native(file_path, output_folder):
    print(f"\n[*] ⚡ V20 순정 크롭 엔진 진입: {os.path.basename(file_path)}")
    
    doc = fitz.open(file_path)
    
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        words = page.get_text("words")
        
        # 1. 도면 내 모든 선(Drawing)의 네모 박스(Rect) 추출
        drawings = page.get_drawings()
        path_rects = []
        for d in drawings:
            r = d["rect"]
            if r.width < 5 and r.height < 5: continue  # 먼지 패스 무시
            if r.width > page.rect.width * 0.9: continue # 전체 페이지 테두리 무시
            path_rects.append(r)
            
        if not path_rects: continue

        # 2. 박스들을 겹쳐서 거대한 패턴 단위의 블록으로 생성
        part_groups = group_rects(path_rects, margin=15)
        print(f"    - {page_num + 1}페이지: {len(part_groups)}개의 패턴 블록 감지 완료")

        unassigned_cnt = 1
        for part_rect in part_groups:
            if part_rect.width < 30 or part_rect.height < 30: continue

            # 3. 블록 주변의 글자들을 모아서 이름표 생성
            search_area = part_rect + (-30, -30, 30, 30)
            valid_words = []
            
            for w in words:
                w_rect = fitz.Rect(w[:4])
                if search_area.intersects(w_rect):
                    clean_text = re.sub(r'[\n\r\/\\:\*\?"<>\|]', '', w[4]).strip()
                    if len(clean_text) >= 2:
                        valid_words.append(clean_text)
            
            if valid_words:
                # 중복 단어 제거 후 이름 결합 (최대 50자 제한)
                unique_words = list(dict.fromkeys(valid_words))
                best_name = "_".join(unique_words)[:50]
            else:
                best_name = f"Unknown_Pattern_{unassigned_cnt}"
                unassigned_cnt += 1

            # 4. [핵심] 파이썬 연산 없이 PDF 원본 구역을 잘라내서(Crop) 순정 SVG로 추출!
            crop_rect = part_rect + (-5, -5, 5, 5) # 약간의 여백
            crop_rect = crop_rect.intersect(page.rect) # 페이지 밖으로 안 나가게 방지
            
            page.set_cropbox(crop_rect)
            svg_data = page.get_svg_image()
            
            # 저장 로직
            save_path = os.path.join(output_folder, f"{best_name}.svg")
            cnt = 1
            while os.path.exists(save_path):
                save_path = os.path.join(output_folder, f"{best_name}_{cnt}.svg")
                cnt += 1
                
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(svg_data)
                
            print(f"      [✔] {os.path.basename(save_path)} 무손실 원본 추출 완료")
            
        # 다음 페이지를 위해 크롭 영역 초기화
        page.set_cropbox(page.rect)

def run_tests():
    if not os.path.exists(TARGET_DIR): os.makedirs(TARGET_DIR)
    
    files = [f for f in os.listdir(SOURCE_DIR) if f.lower().endswith('.pdf')]
    if not files:
        print("[!] 1_Before_source 폴더에 테스트할 .pdf 파일이 없습니다.")
        return

    for f_name in files:
        base, ext = os.path.splitext(f_name)
        out_dir = os.path.join(TARGET_DIR, "pdf", base)
        if not os.path.exists(out_dir): os.makedirs(out_dir)
        
        try:
            process_pdf_native(os.path.join(SOURCE_DIR, f_name), out_dir)
        except Exception as e:
            print(f"    [X] 에러 발생: {e}")

if __name__ == "__main__":
    print("=========================================")
    print("🔥 V20 무손실 순정 크롭 엔진 (PDF 전용) 🔥")
    print("=========================================")
    run_tests()
    print("\n[✨] 2_After 폴더의 결과물을 확인하십시오.") 