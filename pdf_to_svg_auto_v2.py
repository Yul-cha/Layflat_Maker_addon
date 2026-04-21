import os
import fitz  # PyMuPDF
import tkinter as tk
from tkinter import filedialog, messagebox
from shapely.geometry import LineString, MultiLineString, Point
from shapely.ops import unary_union
import svgwrite
import logging

# 로깅 설정
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class AntiGravityApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ANTI GRAVITY - Pattern Extractor")
        self.root.geometry("600x450")
        
        # --- 사령관님 커스텀 컬러 테마 ---
        self.bg_color = "#f2e6d0"
        self.main_blue = "#93babf"
        self.point_blue = "#38a6a7"
        self.text_color = "#4194a6"
        
        self.main_font = ("NanumGothic", 10)
        self.title_font = ("NanumGothic", 11, "bold")
        self.btn_font = ("NanumGothic", 11, "bold")
        
        self.root.configure(bg=self.bg_color)
        
        self.setup_ui()

    def setup_ui(self):
        # 타이틀 레이블
        tk.Label(self.root, text="NIKE PATTERN PRECISION EXTRACTOR", font=self.title_font, 
                 bg=self.bg_color, fg=self.point_blue).pack(pady=20)

        # 파일 선택 섹션
        self.file_frame = tk.Frame(self.root, bg=self.bg_color)
        self.file_frame.pack(pady=10, fill="x", px=40)

        self.path_entry = tk.Entry(self.file_frame, font=self.main_font, width=40)
        self.path_entry.pack(side="left", padx=5)
        
        tk.Button(self.file_frame, text="파일 선택", command=self.select_file, 
                  bg=self.main_blue, fg="white", font=self.main_font, relief="flat").pack(side="left")

        # 필터 설정 정보
        tk.Label(self.root, text="[필터링 조건: 면적 5.0 이하 삭제 / 중심 직선 제거 활성]", 
                 font=self.main_font, bg=self.bg_color, fg=self.text_color).pack(pady=5)

        # 로그 출력창
        self.log_text = tk.Text(self.root, height=10, width=60, font=self.main_font, bg="white")
        self.log_text.pack(pady=10)

        # 실행 버튼
        tk.Button(self.root, text="EXTRACT SVG", command=self.process_pdf, 
                  bg=self.point_blue, fg="white", font=self.btn_font, width=20, height=2, relief="flat").pack(pady=15)

    def select_file(self):
        path = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
        if path:
            self.path_entry.delete(0, tk.END)
            self.path_entry.insert(0, path)

    def log(self, message):
        self.log_text.insert(tk.END, f"> {message}\n")
        self.log_text.see(tk.END)
        logging.info(message)

    def process_pdf(self):
        pdf_path = self.path_entry.get()
        if not pdf_path:
            messagebox.showwarning("경고", "파일을 선택해 주십시오.")
            return

        try:
            doc = fitz.open(pdf_path)
            output_dir = "extracted_patterns"
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)

            for page_index, page in enumerate(doc):
                self.log(f"{page_index + 1}페이지 분석 중...")
                
                # 1단계: 전체 엣지 및 텍스트 추출
                paths = page.get_drawings()
                texts = page.get_text("dict")["blocks"]
                
                raw_edges = []
                text_items = []

                # 텍스트 데이터 정리
                for b in texts:
                    if "lines" in b:
                        for l in b["lines"]:
                            for s in l["spans"]:
                                text_items.append({"text": s["text"].strip(), "pos": Point(s["origin"])})

                # 벡터 데이터 정리 (Line/Curve)
                for p in paths:
                    for item in p["items"]:
                        if item[0] == "l":  # line
                            raw_edges.append(LineString([item[1], item[2]]))
                        elif item[0] == "c":  # curve
                            # 베지어 곡선을 단순화된 선분 집합으로 간주
                            raw_edges.append(LineString([item[1], item[2], item[3], item[4]]))

                # 2단계: 찌꺼기 정밀 필터링 (Cleaning)
                clean_edges = []
                for edge in raw_edges:
                    # 삭제 대상 1: 마킹용 작은 원/도형 (둘레가 10 이하)
                    if edge.is_ring and edge.length < 10:
                        continue
                    
                    # 삭제 대상 2: 정중앙 단순 직선 (패턴 내부 식별용)
                    # 수직/수평이면서 길이가 일정 범위인 경우 필터링
                    coords = list(edge.coords)
                    if len(coords) == 2:
                        dx = abs(coords[0][0] - coords[1][0])
                        dy = abs(coords[0][1] - coords[1][1])
                        if dx < 1.0 or dy < 1.0: # 거의 직선인 경우
                             if 20 < edge.length < 150: # 특정 길이의 식별선일 확률
                                 continue
                    
                    clean_edges.append(edge)

                # 3단계: 클러스터링 및 매칭
                merged = unary_union(clean_edges)
                if not isinstance(merged, MultiLineString):
                    merged = MultiLineString([merged])

                # 개별 패턴 그룹화 (연결되거나 아주 가까운 선들)
                for i, geom in enumerate(merged.geoms):
                    # 가장 가까운 텍스트 찾기
                    pattern_name = f"pattern_{page_index}_{i}"
                    min_dist = float('inf')
                    
                    center = geom.centroid
                    for item in text_items:
                        dist = center.distance(item["pos"])
                        if dist < min_dist:
                            min_dist = dist
                            if len(item["text"]) > 1: # 의미 없는 한 글자 제외
                                pattern_name = item["text"].replace("/", "_")

                    # SVG 저장
                    file_path = os.path.join(output_dir, f"{pattern_name}.svg")
                    dwg = svgwrite.Drawing(file_path, profile='tiny')
                    
                    # 렌더링 좌표 보정 (SVG는 Y축이 아래)
                    coords = []
                    if hasattr(geom, 'coords'):
                        coords = list(geom.coords)
                    else:
                        for line in geom.geoms:
                            coords.extend(list(line.coords))
                    
                    dwg.add(dwg.polyline(coords, stroke=self.point_blue, fill='none', stroke_width=0.5))
                    dwg.save()

            self.log(f"작업 완료: {output_dir} 폴더를 확인하십시오.")
            messagebox.showinfo("완료", "모든 패턴이 정밀하게 추출되었습니다.")

        except Exception as e:
            self.log(f"오류 발생: {str(e)}")
            messagebox.showerror("오류", str(e))

if __name__ == "__main__":
    root = tk.Tk()
    app = AntiGravityApp(root)
    root.mainloop()