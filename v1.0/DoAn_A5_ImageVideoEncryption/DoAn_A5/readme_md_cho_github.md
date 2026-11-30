# Mã hóa Ảnh và Video: So sánh AES (ECB, CBC, CTR) và Hệ Hỗn Loạn (Chaos)

![Python](https://img.shields.io/badge/Python-3.9%2B-blue?logo=python)
![Course](https://img.shields.io/badge/HUTECH-CMP174%20B%E1%BA%A3o%20m%E1%BA%ADt%20Th%C3%B4ng%20tin-1D3557)
![Tests](https://img.shields.io/badge/Unit%20Tests-7%2F7%20Passed-2A9D8F)
![Lossless](https://img.shields.io/badge/Decryption-MSE%20%3D%200%20%7C%20PSNR%20%3D%20%E2%88%9E-success)

Kho mã nguồn đồ án cuối kỳ môn **Bảo mật Thông tin (CMP174)** – Hệ đào tạo từ xa, Trường Đại học Công nghệ TP.HCM (HUTECH).

Dự án xây dựng công cụ mã hóa và giải mã ảnh/video bằng Python, đối chiếu định lượng giữa chuẩn mã hóa khối **AES-256** (các chế độ ECB, CBC, CTR) và các phương pháp dựa trên **hệ động lực hỗn loạn (Chaos)**, đồng thời đề xuất và chứng minh bằng số liệu thuật toán cải tiến **Hybrid-Chaos**.

---

## 1. Thông tin Nhóm thực hiện (Nhóm A5 – Lớp 24TXTHM1)

* **Giảng viên hướng dẫn:** ThS. Đinh Phương Nam
* **Phân công kỹ thuật và báo cáo:**

| Thành viên | MSSV | Vai trò & Module phụ trách | Báo cáo & Video |
| :--- | :---: | :--- | :--- |
| **Lâm Văn Trường** *(Nhóm trưởng)* | `2410060447` | Điều phối GitHub, lập trình `aes_cipher.py` (AES-ECB/CBC/CTR), hỗ trợ tích hợp | Chương 1 – Đặt vấn đề & AES |
| **Nguyễn Vũ Hữu Nhiên** | `2410060125` | Lập trình `chaos_cipher.py` (Logistic Map, Arnold Cat Map, Hybrid-Chaos cải tiến) | Chương 2 – Lý thuyết Chaos & Cải tiến |
| **Trần Minh Khánh** | `2410060417` | Lập trình `metrics.py`, `experiments.py`, thống kê số liệu CSV và vẽ 6 biểu đồ PNG | Chương 3 – Số liệu thực nghiệm & Tấn công |
| **Trần Lại Gia Khánh** | `2410060403` | Lập trình giao diện `main.py`, `video_selective.py`, chuẩn bị dữ liệu và `tests/test_suite.py` | Chương 4 – Demo GUI & Kết luận |

---

## 2. Tính năng chính

### Thuật toán mã hóa (Khôi phục không mất mát: $MSE = 0$, $PSNR = \infty$)
* **AES-256 (3 chế độ):** `AES-ECB` (minh họa lỗi lộ cấu trúc *ECB Penguin*), `AES-CBC` (IV 16-byte, đệm PKCS#7) và `AES-CTR` (Nonce 8-byte + Counter 64-bit). Ưu tiên thư viện `PyCryptodome` và tự động dự phòng bằng `cryptography`.
* **Hệ hỗn loạn cơ bản:** `Logistic-Map` thuần và `Arnold+Logistic` (dùng Arnold Cat Map tổng quát hỗ trợ mọi kích thước ảnh chữ nhật $H \times W$).
* **Thuật toán cải tiến đề xuất (`Hybrid-Chaos`):** Thiết kế 4 tầng khả nghịch 100%:
  1. **Dẫn xuất khóa phụ thuộc bản rõ:** `salt = SHA-256(Plaintext)[:16]` ghép mật khẩu qua `SHA-512` để sinh bộ tham số $(x_0, y_0, r, p, q)$, chặn tấn công bản rõ chọn trước.
  2. **Xáo trộn 2D (Confusion):** 3 vòng Generalized Arnold Cat Map dạng lifting ($x' = (x + py) \bmod W$, $y' = (y + qx') \bmod H$) giữ định thức bằng 1.
  3. **Hệ hỗn loạn ghép Logistic-Sine Map (LSM):** Loại bỏ cửa sổ tuần hoàn của Logistic Map thuần, vector hóa 256 luồng song song trên NumPy.
  4. **Khuếch tán 2D hai chiều (Forward + Backward):** Quét cộng modulo 256 kết hợp XOR theo hàng và cột cả hai chiều với 4 mảng khóa độc lập $K_1 \dots K_4$.

### Đo lường định lượng, Mô phỏng tấn công & Tính năng nâng cao
* **Chỉ số mật mã học:** MSE, PSNR, Shannon Entropy, Histogram & kiểm định Chi-Square ($df = 255$), hệ số tương quan điểm ảnh kề nhau theo 3 phương (Ngang, Dọc, Chéo), NPCR, UACI, độ nhạy khóa 1-bit và thời gian/thông lượng.
* **5 kịch bản tấn công:** Đảo 1 bit khóa, nhiễu Salt & Pepper (5%), nhiễu Gaussian ($\sigma = 15$), cắt mất 1/16 diện tích ảnh và cắt mất 1/4 diện tích ảnh.
* **Giao diện đồ họa (Desktop GUI):** Xây dựng bằng Tkinter cho phép chọn ảnh, mã hóa/giải mã trực quan, chạy tấn công và xuất toàn bộ kết quả.
* **Nâng cao (điểm cộng):** Mã hóa video theo từng khung hình (`AES-CTR` + codec không mất dữ liệu `FFV1`) và mã hóa chọn lọc vùng khuôn mặt / ROI (`OpenCV Haar Cascade` + `Hybrid-Chaos`).

---

## 3. Cấu trúc thư mục

```text
DoAn_A5/
├── main.py                  # Khởi chạy ứng dụng giao diện đồ họa Desktop GUI (Tkinter)
├── aes_cipher.py            # Cài đặt AES-128/256 chế độ ECB, CBC, CTR
├── chaos_cipher.py          # Cài đặt Logistic Map, Arnold Cat Map và Hybrid-Chaos cải tiến
├── metrics.py               # Tính MSE, PSNR, Entropy, Chi-Square, Correlation, NPCR, UACI & mô phỏng tấn công
├── video_selective.py       # Mã hóa video theo khung hình & Mã hóa chọn lọc vùng khuôn mặt/ROI
├── experiments.py           # Kịch bản chạy thực nghiệm tự động, xuất bảng CSV và 6 biểu đồ PNG
├── images/                  # Dữ liệu thử nghiệm chuẩn (ecb_penguin.png, sample_scene.png, sample_video.avi)
├── results/                 # Kết quả thực nghiệm (benchmark_summary.csv, attack_summary.csv, fig1..fig6.png)
├── tests/
│   └── test_suite.py        # Bộ 7 ca kiểm thử đơn vị (unittest)
├── requirements.txt         # Danh sách thư viện Python phụ thuộc
└── README.md
```

---

## 4. Hướng dẫn cài đặt và chạy chương trình

### Yêu cầu môi trường
* Python **3.9** trở lên (khuyến nghị tạo môi trường ảo `venv`).

### Bước 1: Tải mã nguồn và cài đặt thư viện
```bash
git clone <link-repository-nhom-A5>
cd DoAn_A5

# (Khuyến nghị) Tạo và kích hoạt môi trường ảo
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux / macOS:
source .venv/bin/activate

# Cài đặt các thư viện cần thiết
pip install -r requirements.txt
```

### Bước 2: Chạy bộ kiểm thử đơn vị (Unit Tests)
Kiểm chứng khôi phục chính xác ($MSE = 0, PSNR = \infty$), tính khả nghịch trên ảnh chữ nhật, hiệu ứng tuyết lở góc cuối và xử lý ngoại lệ:
```bash
python tests/test_suite.py
```
Kết quả kỳ vọng: `Ran 7 tests in ~0.24s - OK`.

### Bước 3: Khởi chạy giao diện đồ họa (Desktop GUI)
```bash
python main.py
```
Trên giao diện có thể nạp ảnh `Penguin` mẫu hoặc chọn ảnh bất kỳ, chọn 1 trong 6 thuật toán, bấm **Mã hóa** / **Giải mã**, kích hoạt **Mã hóa ROI**, thử nghiệm **5 kịch bản tấn công** hoặc bấm **Chạy Full Benchmark**.

### Bước 4: Chạy lại toàn bộ thực nghiệm định lượng (CLI)
Tự động tạo lại ảnh/video mẫu, chạy benchmark 6 thuật toán, xuất 2 file `.csv` và 6 biểu đồ `.png` vào thư mục `results/`:
```bash
python experiments.py
```

---

## 5. Tóm tắt kết quả thực nghiệm

### 5.1. So sánh 6 thuật toán trên ảnh màu `sample_scene.png` ($256 \times 256 \times 3$)

| Thuật toán | MSE / PSNR | Entropy (bit) | Chi-Square ($\chi^2$) | Tương quan (H / V / D) | NPCR Bản rõ | UACI Bản rõ | NPCR Khóa | Thời gian (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Ảnh gốc | - | 7.24551 | 306,356.25 | 0.972 / 0.980 / 0.960 | - | - | - | - |
| AES-ECB | $0 / \infty$ | 7.95205 | 14,336.58 | -0.027 / 0.178 / -0.031 | 0.0081% | 0.0029% | 99.5967% | 0.225 |
| AES-CBC | $0 / \infty$ | 7.99918 | **223.29** | -0.008 / 0.007 / 0.000 | 49.6129% | 16.6964% | 99.5895% | 0.382 |
| AES-CTR | $0 / \infty$ | 7.99904 | **261.70** | -0.013 / -0.009 / -0.019 | 0.0005% | 0.0000% | 99.5956% | **0.144** |
| Logistic-Map | $0 / \infty$ | 7.98960 | 2,888.95 | -0.032 / -0.039 / 0.013 | 0.0005% | 0.0000% | 99.5738% | 9.426 |
| Arnold+Logistic | $0 / \infty$ | 7.99534 | 1,272.70 | -0.014 / 0.019 / 0.000 | 0.0005% | 0.0000% | 99.6063% | 21.883 |
| **Hybrid-Chaos (Đề xuất)** | **$0 / \infty$** | **7.99897** | **282.11** | **0.011 / 0.025 / -0.004** | **99.5946%** | **33.5013%** | **99.6282%** | 100.331 |

> *Ghi chú:* Ngưỡng tới hạn kiểm định phẳng Histogram với $df = 255, \alpha = 0.05$ là $\chi^2 < 293.25$. Chỉ có `AES-CBC`, `AES-CTR` và `Hybrid-Chaos` đạt chuẩn này; riêng `Hybrid-Chaos` là thuật toán duy nhất đạt đồng thời ngưỡng lý tưởng cho cả NPCR ($\approx 99.61\%$) và UACI ($\approx 33.46\%$) trước tấn công vi sai 1-bit bản rõ.

### 5.2. Khả năng chống chịu tấn công nhiễu và cắt ảnh (PSNR khôi phục, dB)

| Thuật toán | Salt & Pepper 5% | Gaussian ($\sigma = 15$) | Cắt ảnh 1/16 | Cắt ảnh 1/4 |
| :--- | :---: | :---: | :---: | :---: |
| AES-CBC | 13.85 dB | 8.62 dB | 19.86 dB | 14.83 dB |
| AES-CTR | **21.66 dB** | **16.80 dB** | 19.72 dB | 14.12 dB |
| Logistic-Map | 21.57 dB | 16.69 dB | 19.89 dB | 14.43 dB |
| **Hybrid-Chaos (Đề xuất)** | 13.29 dB | 8.68 dB | **20.25 dB** | **14.46 dB** |

### 5.3. Kết quả tính năng nâng cao
* **Mã hóa Video (`AES-CTR` + `FFV1`):** Xử lý 20 khung hình $256 \times 256$ trong **163.4 ms** (đạt **122.4 FPS**), giải mã trong **129.7 ms**.
* **Mã hóa chọn lọc vùng ROI (`Hybrid-Chaos`):** Mã hóa vùng đầu/mặt chiếm **15.2%** diện tích ảnh giảm thời gian từ `100.33 ms` xuống **24.65 ms** (nhanh gấp **4.07 lần**), giải mã khôi phục $MSE = 0$.

### 5.4. Biểu đồ kết quả trực quan
Toàn bộ 6 biểu đồ sinh tự động từ `experiments.py` được lưu trong thư mục `results/`:
* `results/fig1_ecb_penguin_comparison.png` – Minh họa hiệu ứng *ECB Penguin* và so sánh 6 thuật toán.
* `results/fig2_histogram_comparison.png` – Phân bố Histogram mức xám và giá trị Chi-Square.
* `results/fig3_correlation_scatter.png` – Biểu đồ phân tán tương quan 2.500 cặp điểm ảnh kề nhau.
* `results/fig4_npcr_uaci_speed.png` – So sánh độ nhạy bản rõ (NPCR, UACI) và thời gian mã hóa.
* `results/fig5_attack_resilience.png` – Ảnh giải mã sau 4 kịch bản tấn công nhiễu và cắt ảnh.
* `results/fig6_selective_roi.png` – Minh họa mã hóa chọn lọc vùng nhạy cảm (Selective ROI).

---

## 6. Quy ước đóng góp Git (Nhóm A5)

Mỗi thành viên đẩy commit từ tài khoản cá nhân lên đúng module được phân công theo lộ trình 4 tuần:
* `feat(aes): ...` — Lâm Văn Trường (`aes_cipher.py`)
* `feat(chaos): ...` — Nguyễn Vũ Hữu Nhiên (`chaos_cipher.py`)
* `feat(metrics): ...` — Trần Minh Khánh (`metrics.py`, `experiments.py`)
* `feat(gui): ...` / `test: ...` — Trần Lại Gia Khánh (`main.py`, `video_selective.py`, `tests/test_suite.py`)

---

## 7. Tài liệu tham khảo & Khai báo học thuật

1. NIST, *Advanced Encryption Standard (AES)*, FIPS PUB 197, 2001.
2. M. Dworkin, *Recommendation for Block Cipher Modes of Operation*, NIST SP 800-38A, 2001.
3. J. Fridrich, *Symmetric ciphers based on two-dimensional chaotic maps*, Int. J. Bifurcation and Chaos, 1998.
4. Y. Zhou, L. Bao, and C. L. P. Chen, *A new 1D chaotic system for image encryption*, Signal Processing, 2014.
5. Y. Wu, J. P. Noonan, and S. Agaian, *NPCR and UACI randomness tests for image encryption*, JSAT, 2011.

**Khai báo sử dụng AI hỗ trợ:** Nhóm có sử dụng công cụ AI tạo sinh (Gemini) để tra cứu tài liệu toán học về ánh xạ Logistic-Sine Map, tối ưu hóa phép toán vector NumPy và gợi ý cấu trúc Unit Test. Toàn bộ mã nguồn, số liệu thực nghiệm và kiểm thử trong kho lưu trữ này đều do 4 thành viên Nhóm A5 trực tiếp chạy kiểm chứng và chịu trách nhiệm khi bảo vệ vấn đáp.