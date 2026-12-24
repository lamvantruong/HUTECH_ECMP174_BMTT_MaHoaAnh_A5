# Đồ án Cuối kỳ Bảo mật Thông tin (ECMP174) - Nhóm A5
**Trường Đại học Công nghệ TP.HCM (HUTECH) - Viện Đại học Mở HUTECH**
## Đề tài: Mã hóa ảnh và video: So sánh AES (ECB, CBC, CTR) và mã hóa dựa trên hệ hỗn loạn (Chaos)

### Thông tin nhóm thực hiện
- **Giảng viên hướng dẫn:** Đinh Phương Nam
- **Sinh viên thực hiện:**
  1. **Lâm Văn Trường** (MSSV: 2410060447) — Điều phối mã nguồn, module `aes_cipher.py`, hỗ trợ tích hợp, Báo cáo Chương 1
  2. **Nguyễn Vũ Hữu Nhiên** (MSSV: 2410060125) — Module `chaos_cipher.py` (Logistic Map, Arnold Cat Map, Hybrid-Chaos cải tiến), Báo cáo Chương 2
  3. **Trần Minh Khánh** (MSSV: 2410060417) — Module `metrics.py`, `experiments.py`, phân tích số liệu & biểu đồ, Báo cáo Chương 3
  4. **Trần Lại Gia Khánh** (MSSV: 2410060403) — Giao diện `main.py`, chuẩn bị dữ liệu, kiểm thử `tests/test_suite.py`, Báo cáo Chương 4

### Cấu trúc thư mục
```text
SourceCodeDoAn_A5/
├── main.py                  # Giao diện đồ họa Tkinter (Desktop GUI)
├── aes_cipher.py            # AES-128/256 chế độ ECB, CBC, CTR (PyCryptodome / cryptography)
├── chaos_cipher.py          # Logistic Map, Arnold Cat Map và Hybrid-Chaos cải tiến
├── metrics.py               # MSE, PSNR, Entropy, Chi-Square, Tương quan H/V/D, NPCR, UACI, mô phỏng tấn công
├── video_selective.py       # Nâng cao: Mã hóa video theo khung hình & Mã hóa chọn lọc vùng khuôn mặt/ROI
├── experiments.py           # Chạy toàn bộ thực nghiệm, xuất CSV và 6 biểu đồ PNG
├── images/                  # Ảnh thử nghiệm (ecb_penguin.png, sample_scene.png) và video mẫu
├── results/                 # Bảng số liệu benchmark_summary.csv, attack_summary.csv và biểu đồ
├── tests/
│   └── test_suite.py        # Bộ kiểm thử đơn vị (7 Unit Tests tự động)
├── requirements.txt
└── README.md
```

### Hướng dẫn cài đặt và chạy chương trình
1. Cài đặt Python 3.9+ và các thư viện phụ thuộc:
   ```bash
   pip install -r requirements.txt
   ```
2. Khởi chạy giao diện đồ họa (GUI):
   ```bash
   python main.py
   ```
3. Chạy bộ thực nghiệm định lượng và xuất toàn bộ bảng số liệu/biểu đồ vào thư mục `results/`:
   ```bash
   python experiments.py
   ```
4. Chạy bộ kiểm thử đơn vị (Unit Tests):
   ```bash
   python tests/test_suite.py
   ```

### Kết quả kiểm thử (Release Notes v1.0)
- 7/7 Unit Tests đạt 100% (`MSE = 0.0`, `PSNR = inf` cho mọi chế độ AES, Chaos, ảnh chữ nhật, ảnh xám và Selective ROI).
- Thuật toán cải tiến **Hybrid-Chaos** đạt `Entropy = 7.99916`, `Chi2 = 229.82` (< 293.25), `NPCR = 99.6017%`, `UACI = 33.4921%`, khắc phục hoàn toàn điểm yếu vi sai của Logistic Map thuần (`NPCR = 0.0005%`).
- Tích hợp mã hóa video AES-CTR đạt tốc độ ~119 FPS (256x256) và mã hóa chọn lọc vùng ROI giảm ~75% thời gian xử lý.
