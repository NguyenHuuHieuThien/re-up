import os
import re
import threading
import queue
import subprocess
from dataclasses import dataclass
from typing import List

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import srt
from gtts import gTTS

try:
    import vertexai
    from vertexai.generative_models import GenerativeModel
except Exception:
    vertexai = None
    GenerativeModel = None


LANG_OPTIONS = {
    "Tiếng Việt (vi)": "vi",
    "English (en)": "en",
    "Japanese (ja)": "ja",
    "Korean (ko)": "ko",
    "Chinese Simplified (zh-CN)": "zh-CN",
    "French (fr)": "fr",
    "German (de)": "de",
    "Spanish (es)": "es",
}


@dataclass
class AppConfig:
    output_dir: str = os.path.abspath("./output")


class DesktopSrtToolkit(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Desktop SRT Toolkit")
        self.geometry("980x700")

        self.cfg = AppConfig()
        os.makedirs(self.cfg.output_dir, exist_ok=True)

        self.log_queue = queue.Queue()
        self._build_ui()
        self.after(120, self._drain_log)

    def _build_ui(self):
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)

        common_group = ttk.LabelFrame(root, text="Cấu hình chung", padding=10)
        common_group.pack(fill="x", pady=6)
        ttk.Label(common_group, text="File video:").grid(row=0, column=0, sticky="w")
        self.video_var = tk.StringVar()
        ttk.Entry(common_group, textvariable=self.video_var, width=75).grid(row=0, column=1, columnspan=3, sticky="we", padx=6)
        ttk.Button(common_group, text="Chọn video", command=self.pick_video).grid(row=0, column=4, sticky="w")
        ttk.Button(common_group, text="Xuất SRT từ video", command=self.start_extract_srt).grid(row=1, column=0, pady=6, sticky="w")
        self.output_dir_label = ttk.Label(common_group, text=self.cfg.output_dir)
        self.output_dir_label.grid(row=2, column=1, columnspan=4, sticky="w")
        ttk.Button(common_group, text="Chọn thư mục output", command=self.pick_output_dir).grid(row=2, column=0, pady=6, sticky="w")

        tr_group = ttk.LabelFrame(root, text="1) Dịch SRT bằng Google Vertex AI", padding=10)
        tr_group.pack(fill="x", pady=6)

        ttk.Label(tr_group, text="File SRT nguồn:").grid(row=0, column=0, sticky="w")
        self.src_srt_var = tk.StringVar()
        ttk.Entry(tr_group, textvariable=self.src_srt_var, width=85).grid(row=0, column=1, columnspan=3, sticky="we", padx=6)
        ttk.Button(tr_group, text="Chọn", command=self.pick_source_srt).grid(row=0, column=4, sticky="w")

        ttk.Label(tr_group, text="Project ID:").grid(row=1, column=0, sticky="w", pady=5)
        self.vertex_project_var = tk.StringVar()
        ttk.Entry(tr_group, textvariable=self.vertex_project_var, width=30).grid(row=1, column=1, sticky="w")

        ttk.Label(tr_group, text="Region:").grid(row=1, column=2, sticky="e")
        self.vertex_region_var = tk.StringVar(value="us-central1")
        ttk.Entry(tr_group, textvariable=self.vertex_region_var, width=20).grid(row=1, column=3, sticky="w")

        ttk.Label(tr_group, text="Ngôn ngữ đích:").grid(row=2, column=0, sticky="w")
        self.target_lang_label_var = tk.StringVar(value="Tiếng Việt (vi)")
        ttk.Combobox(
            tr_group,
            values=list(LANG_OPTIONS.keys()),
            textvariable=self.target_lang_label_var,
            width=28,
            state="readonly",
        ).grid(row=2, column=1, sticky="w", pady=5)

        ttk.Label(tr_group, text="Model:").grid(row=2, column=2, sticky="e")
        self.vertex_model_var = tk.StringVar(value="gemini-1.5-flash")
        ttk.Entry(tr_group, textvariable=self.vertex_model_var, width=24).grid(row=2, column=3, sticky="w")

        ttk.Button(tr_group, text="Dịch và xuất SRT mới", command=self.start_translate).grid(row=3, column=0, sticky="w", pady=8)

        tts_group = ttk.LabelFrame(root, text="2) Tạo giọng nói MP3 từ SRT", padding=10)
        tts_group.pack(fill="x", pady=6)

        ttk.Label(tts_group, text="File SRT:").grid(row=0, column=0, sticky="w")
        self.tts_srt_var = tk.StringVar()
        ttk.Entry(tts_group, textvariable=self.tts_srt_var, width=85).grid(row=0, column=1, columnspan=3, sticky="we", padx=6)
        ttk.Button(tts_group, text="Chọn", command=self.pick_tts_srt).grid(row=0, column=4, sticky="w")

        ttk.Label(tts_group, text="Ngôn ngữ giọng đọc:").grid(row=1, column=0, sticky="w", pady=5)
        self.tts_lang_label_var = tk.StringVar(value="Tiếng Việt (vi)")
        ttk.Combobox(
            tts_group,
            values=list(LANG_OPTIONS.keys()),
            textvariable=self.tts_lang_label_var,
            width=28,
            state="readonly",
        ).grid(row=1, column=1, sticky="w")

        ttk.Button(tts_group, text="Tạo MP3", command=self.start_tts).grid(row=1, column=2, sticky="w")

        log_group = ttk.LabelFrame(root, text="Log", padding=10)
        log_group.pack(fill="both", expand=True, pady=6)
        self.log_text = tk.Text(log_group, height=16, wrap="word")
        self.log_text.pack(fill="both", expand=True)

    def log(self, msg: str):
        self.log_queue.put(msg)

    def _drain_log(self):
        while not self.log_queue.empty():
            msg = self.log_queue.get_nowait()
            self.log_text.insert("end", msg + "\n")
            self.log_text.see("end")
        self.after(120, self._drain_log)

    def pick_output_dir(self):
        folder = filedialog.askdirectory()
        if folder:
            self.cfg.output_dir = folder
            self.output_dir_label.config(text=folder)

    def pick_source_srt(self):
        f = filedialog.askopenfilename(filetypes=[("SRT", "*.srt"), ("All files", "*.*")])
        if f:
            self.src_srt_var.set(f)

    def pick_video(self):
        f = filedialog.askopenfilename(
            filetypes=[
                ("Video files", "*.mp4 *.mkv *.mov *.webm *.avi *.m4v"),
                ("All files", "*.*"),
            ]
        )
        if f:
            self.video_var.set(f)

    def pick_tts_srt(self):
        f = filedialog.askopenfilename(filetypes=[("SRT", "*.srt"), ("All files", "*.*")])
        if f:
            self.tts_srt_var.set(f)

    def start_translate(self):
        t = threading.Thread(target=self.translate_srt, daemon=True)
        t.start()

    def start_tts(self):
        t = threading.Thread(target=self.srt_to_tts, daemon=True)
        t.start()

    def start_extract_srt(self):
        t = threading.Thread(target=self.extract_srt_from_video, daemon=True)
        t.start()

    def _read_srt(self, path: str) -> List[srt.Subtitle]:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        return list(srt.parse(content))

    def _write_srt(self, path: str, subs: List[srt.Subtitle]):
        with open(path, "w", encoding="utf-8") as f:
            f.write(srt.compose(subs))

    def extract_srt_from_video(self):
        video_path = self.video_var.get().strip()
        if not video_path or not os.path.exists(video_path):
            messagebox.showerror("Lỗi", "Bạn cần chọn file video hợp lệ.")
            return

        os.makedirs(self.cfg.output_dir, exist_ok=True)
        base = os.path.splitext(os.path.basename(video_path))[0]
        out_srt = os.path.join(self.cfg.output_dir, f"{base}.extracted.srt")
        cmd = ["ffmpeg", "-y", "-i", video_path, "-map", "0:s:0", out_srt]

        self.log("Đang xuất SRT từ video bằng ffmpeg...")
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if proc.returncode != 0:
                err = (proc.stderr or "").strip()
                if "Stream map '0:s:0' matches no streams" in err:
                    messagebox.showerror(
                        "Không có subtitle stream",
                        "Video này không có phụ đề nhúng để trích xuất bằng ffmpeg."
                    )
                    self.log("Không có subtitle stream trong video.")
                    return
                raise RuntimeError(err or "ffmpeg failed")

            self.src_srt_var.set(out_srt)
            self.tts_srt_var.set(out_srt)
            self.log(f"Xuất SRT xong: {out_srt}")
            messagebox.showinfo("Thành công", f"Đã xuất SRT:\n{out_srt}")
        except FileNotFoundError:
            messagebox.showerror("Thiếu ffmpeg", "Không tìm thấy lệnh ffmpeg. Hãy cài ffmpeg trước.")
        except Exception as e:
            self.log(f"Lỗi xuất SRT: {e}")
            messagebox.showerror("Lỗi xuất SRT", str(e))

    def translate_srt(self):
        if vertexai is None or GenerativeModel is None:
            messagebox.showerror("Thiếu thư viện", "Chưa có thư viện vertexai. Hãy cài lại requirements.")
            return

        src = self.src_srt_var.get().strip()
        if not src or not os.path.exists(src):
            messagebox.showerror("Lỗi", "Bạn cần chọn file SRT nguồn hợp lệ.")
            return

        project_id = self.vertex_project_var.get().strip()
        location = self.vertex_region_var.get().strip() or "us-central1"
        model_name = self.vertex_model_var.get().strip() or "gemini-1.5-flash"

        if not project_id:
            messagebox.showerror("Lỗi", "Bạn cần nhập GCP Project ID.")
            return

        target_lang = LANG_OPTIONS[self.target_lang_label_var.get()]

        self.log("Khởi tạo Vertex AI...")
        try:
            vertexai.init(project=project_id, location=location)
            model = GenerativeModel(model_name)
        except Exception as e:
            self.log(f"Lỗi init Vertex: {e}")
            messagebox.showerror("Vertex init lỗi", str(e))
            return

        subs = self._read_srt(src)
        self.log(f"Đang dịch {len(subs)} câu subtitle sang {target_lang}...")

        translated_subs = []
        batch_size = 25
        try:
            for i in range(0, len(subs), batch_size):
                chunk = subs[i:i + batch_size]
                payload = "\n".join([f"[{idx}] {x.content.replace(chr(10), ' ')}" for idx, x in enumerate(chunk, start=1)])

                prompt = (
                    f"Translate each line into target language '{target_lang}'. "
                    "Keep numbering [n] unchanged. Return plain text lines only, one line per input. "
                    "Do not add explanations.\n\n"
                    f"{payload}"
                )

                resp = model.generate_content(prompt)
                text = (resp.text or "").strip()
                out_lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

                mapping = {}
                for ln in out_lines:
                    m = re.match(r"\[(\d+)\]\s*(.*)", ln)
                    if m:
                        mapping[int(m.group(1))] = m.group(2).strip()

                for local_idx, sub in enumerate(chunk, start=1):
                    new_txt = mapping.get(local_idx, sub.content)
                    translated_subs.append(
                        srt.Subtitle(
                            index=sub.index,
                            start=sub.start,
                            end=sub.end,
                            content=new_txt,
                            proprietary=sub.proprietary,
                        )
                    )

                self.log(f"Đã dịch {min(i + batch_size, len(subs))}/{len(subs)}")

            base = os.path.splitext(os.path.basename(src))[0]
            out_path = os.path.join(self.cfg.output_dir, f"{base}.{target_lang}.translated.srt")
            self._write_srt(out_path, translated_subs)
            self.log(f"Dịch xong: {out_path}")
            messagebox.showinfo("Thành công", f"Đã xuất:\n{out_path}")
        except Exception as e:
            self.log(f"Lỗi dịch SRT: {e}")
            messagebox.showerror("Lỗi dịch", str(e))

    def srt_to_tts(self):
        src = self.tts_srt_var.get().strip()
        if not src or not os.path.exists(src):
            messagebox.showerror("Lỗi", "Bạn cần chọn file SRT hợp lệ để tạo giọng nói.")
            return

        tts_lang = LANG_OPTIONS[self.tts_lang_label_var.get()]
        subs = self._read_srt(src)
        text = "\n".join([x.content.replace("\n", " ").strip() for x in subs if x.content.strip()])

        if not text:
            messagebox.showerror("Lỗi", "SRT không có nội dung để tạo giọng nói.")
            return

        self.log(f"Đang tạo giọng nói ({tts_lang})...")

        try:
            tts = gTTS(text=text, lang=tts_lang)
            base = os.path.splitext(os.path.basename(src))[0]
            out_mp3 = os.path.join(self.cfg.output_dir, f"{base}.{tts_lang}.mp3")
            tts.save(out_mp3)
            self.log(f"Tạo MP3 xong: {out_mp3}")
            messagebox.showinfo("Thành công", f"Đã xuất MP3:\n{out_mp3}")
        except Exception as e:
            self.log(f"Lỗi TTS: {e}")
            messagebox.showerror("Lỗi TTS", str(e))


if __name__ == "__main__":
    app = DesktopSrtToolkit()
    app.mainloop()
