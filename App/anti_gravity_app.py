import os
import fitz  # PyMuPDF
import logging
import tkinter as tk
from tkinter import filedialog, messagebox
import svgwrite

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler()]
)

class AntiGravityApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ANTI GRAVITY - Auto-Path Intelligence v3.1")
        self.root.geometry("800x600")
        
        # --- UI 테마 설정 ---
        self.bg_color = "#f2e6d0"
        self.main_blue = "#93babf"
        self.point_blue = "#38a6a7"
        self.text_color = "#4194a6"
        self.main_font = ("NanumGothic", 10)
        self.title_font = ("NanumGothic", 12, "bold")
        self.btn_font = ("NanumGothic", 10, "bold")
        
        self.root.configure(bg=self.bg_color)
        self.setup_ui()

    def setup_ui(self):
        # 헤더
        tk.Label(self.root, text="[COMMAND] NIKE PATTERN AUTO-PATH SYSTEM", 
                 font=self.title_font, bg=self.bg_color, fg=self.point_blue).pack(pady=20)

        # 설명 가이드
        guide_text = (
            "1. 프로젝트 최상위 폴더를 선택하십시오.\n"
            "2. 입력: \\support_assets\\pfc_shellpatterns 폴더 탐색\n"
            "3. 필터: 'PFC' 포함 파일 제외\n"
            "4. 저장: \\support_assets\\misc 폴더로 자동 배출"
        )
        tk.Label(self.root, text=guide_text, font=self.main_font, bg=self.bg_color, 
                 fg=self.text_color, justify="left").pack(pady=10)

        # 프로젝트 선택 버튼
        self.proj_btn = tk.Button(self.root, text="프로젝트 폴더 선택 및 작업 시작", command=self.run_automated_task,
                                  bg=self.point_blue, fg="white", font=self.title_font, 
                                  relief="flat", width=40, height=2)
        self.proj_btn.pack(pady=20)

        # 실시간 로그 영역
        self.log_area = tk.Text(self.root, height=18, width=95, font=("Consolas", 9), bg="#ffffff", relief="flat")
        self.log_area.pack(pady=10, padx=30)

    def log(self, message):
        self.log_area.insert(tk.END, f">> {message}\n")
        self.log_area.see(tk.END)
        logging.info(message)

    def run_automated_task(self):
        # 1. 최상위 폴더 선택
        root_dir = filedialog.askdirectory(title="프로젝트 최상위 폴더를 선택하십시오.")
        if not root_dir:
            return

        # 2. 하위 경로 자동 정의
        input_dir = os.path.join(root_dir, "support_assets", "pfc_shellpatterns")
        output_dir = os.path.join(root_dir, "support_assets", "misc")

        # 경로 유효성 검사
        if not os.path.exists(input_dir):
            messagebox.showerror("오류", f"경로를 찾을 수 없습니다:\n{input_dir}")
            return

        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            self.log(f"출력 폴더 생성됨: {output_dir}")

        # 3. PDF 파일 리스트 확보 및 필터링
        all_files = os.listdir(input_dir)
        target_files = [f for f in all_files if f.lower().endswith('.pdf') and "PFC" not in f.upper()]
        
        skipped_files = [f for f in all_files if f.lower().endswith('.pdf') and "PFC" in f.upper()]
        for sf in skipped_files:
            self.log(f"필터링(제외): {sf}")

        if not target_files:
            self.log("작업할 대상 PDF 파일이 없습니다.")
            return

        self.log(f"총 {len(target_files)}개의 파일을 처리합니다...")

        # 4. 변환 로직 (Native Path v3.0 엔진)
        for pdf_file in target_files:
            pdf_path = os.path.join(input_dir, pdf_file)
            base_name = os.path.splitext(pdf_file)[0]
            
            try:
                doc = fitz.open(pdf_path)
                if len(doc) == 0: continue
                
                page = doc[0] # 첫 페이지만
                page_width, page_height = page.rect.width, page.rect.height
                
                save_name = f"{base_name}_full.svg"
                save_path = os.path.join(output_dir, save_name)
                dwg = svgwrite.Drawing(save_path, profile='tiny')
                
                drawings = page.get_drawings()
                valid_paths_count = 0

                for d in drawings:
                    rect = d["rect"]
                    w, h = rect.width, rect.height
                    
                    # 지휘부 필터링 조건 (테두리, 펀치홀, 식별선 제거)
                    if w > page_width * 0.8 or h > page_height * 0.8: continue
                    if w < 5.0 and h < 5.0: continue
                    if (w < 1.0 and h > 30.0) or (h < 1.0 and w > 30.0): continue
                        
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
                        dwg.add(dwg.path(d=d_string, stroke=self.point_blue, fill='none', stroke_width=0.5))
                        valid_paths_count += 1
                
                if valid_paths_count > 0:
                    dwg.save()
                    self.log(f"추출 완료: {save_name}")
                
                doc.close()
                
            except Exception as e:
                self.log(f"오류 발생 ({pdf_file}): {str(e)}")

        self.log("--- 모든 자동화 공정 완료 ---")
        messagebox.showinfo("완료", "자동 경로 탐색 및 변환이 완료되었습니다.")

if __name__ == "__main__":
    root = tk.Tk()
    app = AntiGravityApp(root)
    root.mainloop()