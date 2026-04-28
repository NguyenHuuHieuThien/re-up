# Desktop SRT Toolkit (Python)

App desktop Python (Tkinter) gồm:
- Chọn file video local và xuất `.srt` (nếu video có subtitle stream)
- Dịch `.srt` bằng Google Vertex AI và xuất `.srt` mới (chọn ngôn ngữ)
- Tạo giọng nói MP3 từ nội dung `.srt`

## 1) Cài đặt

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 2) Chuẩn bị Vertex AI

Bạn cần service account có quyền Vertex AI, rồi đặt biến môi trường:

```bash
export GOOGLE_APPLICATION_CREDENTIALS="/duong_dan/key.json"
```

## 3) Chạy app

```bash
python app.py
```

## 4) Lưu ý

- Phần dịch Vertex AI cần internet và quota GCP.
- Tạo giọng nói đang dùng `gTTS` (Google Text-to-Speech qua web).
- Chức năng xuất SRT từ video dùng `ffmpeg` cài sẵn trên máy.
