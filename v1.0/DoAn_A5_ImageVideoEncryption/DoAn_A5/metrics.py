"""
Module: metrics.py
Phu trach: Tran Minh Khanh (MSSV: 2410060417)
Mo ta: Tinh toan cac chi so dinh luong danh gia do an toan va chat luong khoi phuc anh:
  - MSE (Mean Squared Error) & PSNR (Peak Signal-to-Noise Ratio)
  - Shannon Information Entropy (ly tuong ~ 8.0 cho anh 8-bit)
  - Adjacent Pixel Correlation theo 3 phuong: Ngang (H), Doc (V), Cheo (D) (ly tuong ~ 0.0)
  - NPCR (Number of Pixels Change Rate, ly tuong ~ 99.6094%)
  - UACI (Unified Average Changing Intensity, ly tuong ~ 33.4635%)
  - Histogram Chi-Square (kiem dinh do dong deu histogram)
  - Ham mo phong tan cong: dao 1 bit khoa, nhieu Salt & Pepper, nhieu Gaussian, cat anh (Cropping).
"""

import math
import numpy as np


def compute_mse(img1: np.ndarray, img2: np.ndarray) -> float:
    """Tinh sai so binh phuong trung binh (MSE). MSE = 0 nghia la khoi phuc chinh xac tuyet doi."""
    if img1.shape != img2.shape:
        raise ValueError(f"Kich thuoc anh khong khop: {img1.shape} vs {img2.shape}")
    diff = img1.astype(np.float64) - img2.astype(np.float64)
    return float(np.mean(diff * diff))


def compute_psnr(img1: np.ndarray, img2: np.ndarray) -> float:
    """Tinh ty so tin hieu tren nhieu dinh (PSNR, don vi dB). Tra ve inf neu MSE = 0."""
    mse = compute_mse(img1, img2)
    if mse == 0.0:
        return float("inf")
    return float(10.0 * math.log10((255.0 ** 2) / mse))


def compute_entropy(image: np.ndarray) -> float:
    """
    Tinh Entropy thong tin Shannon:
        H = -sum_{i=0}^{255} p_i * log2(p_i)
    Gia tri ly tuong cho anh ma hoa ngau nhien 8-bit la 8.0 bit.
    """
    if image is None or image.size == 0:
        return 0.0
    counts = np.bincount(image.ravel().astype(np.uint8), minlength=256)
    probs = counts[counts > 0] / float(image.size)
    return float(-np.sum(probs * np.log2(probs)))


def compute_histogram_chi_square(image: np.ndarray) -> float:
    """
    Kiem dinh Chi-Square cho tinh dong deu cua histogram 256 muc xam.
    Voi bac tu do df = 255, muc y nghia alpha = 0.05, nguong toi han la ~ 293.25.
    Gia tri cang nho hon 293.25 chung to histogram cang phang deu.
    """
    counts = np.bincount(image.ravel().astype(np.uint8), minlength=256).astype(np.float64)
    expected = image.size / 256.0
    if expected == 0:
        return 0.0
    return float(np.sum(((counts - expected) ** 2) / expected))


def _pearson_corr(x: np.ndarray, y: np.ndarray) -> float:
    x = x.astype(np.float64)
    y = y.astype(np.float64)
    x_mean = np.mean(x)
    y_mean = np.mean(y)
    dx = x - x_mean
    dy = y - y_mean
    denom = math.sqrt(float(np.sum(dx * dx) * np.sum(dy * dy)))
    if denom == 0.0:
        return 0.0
    return float(np.sum(dx * dy) / denom)


def compute_adjacent_correlation(image: np.ndarray, sample_size: int = 5000, seed: int = 42) -> dict:
    """
    Tinh he so tuong quan Pearson giua cac cap diem anh ke nhau theo 3 phuong:
      - horizontal: (x, y) va (x, y+1)
      - vertical:   (x, y) va (x+1, y)
      - diagonal:   (x, y) va (x+1, y+1)
    Neu anh mau (3 kenh), chuyen sang kenh dau hoac tinh trung binh tren anh xam.
    """
    if image.ndim == 3:
        gray = image[:, :, 0]
    else:
        gray = image

    h, w = gray.shape
    if h < 2 or w < 2:
        return {"horizontal": 0.0, "vertical": 0.0, "diagonal": 0.0}

    rng = np.random.default_rng(seed)
    n_h = min(sample_size, h * (w - 1))
    n_v = min(sample_size, (h - 1) * w)
    n_d = min(sample_size, (h - 1) * (w - 1))

    # Ngang
    hy = rng.integers(0, h, size=n_h)
    hx = rng.integers(0, w - 1, size=n_h)
    corr_h = _pearson_corr(gray[hy, hx], gray[hy, hx + 1])

    # Doc
    vy = rng.integers(0, h - 1, size=n_v)
    vx = rng.integers(0, w, size=n_v)
    corr_v = _pearson_corr(gray[vy, vx], gray[vy + 1, vx])

    # Cheo
    dy = rng.integers(0, h - 1, size=n_d)
    dx = rng.integers(0, w - 1, size=n_d)
    corr_d = _pearson_corr(gray[dy, dx], gray[dy + 1, dx + 1])

    return {
        "horizontal": corr_h,
        "vertical": corr_v,
        "diagonal": corr_d,
    }


def compute_npcr_uaci(cipher1: np.ndarray, cipher2: np.ndarray) -> tuple:
    """
    Tinh NPCR (%) va UACI (%) giua hai ban ma cipher1 va cipher2:
      - NPCR = (so phan tu khac nhau / tong so phan tu) * 100%  (ly tuong ~ 99.6094%)
      - UACI = mean(|C1 - C2| / 255) * 100%                    (ly tuong ~ 33.4635%)
    """
    if cipher1.shape != cipher2.shape:
        raise ValueError("Hai anh ma hoa phai cung kich thuoc.")
    c1 = cipher1.astype(np.float64)
    c2 = cipher2.astype(np.float64)
    diff_mask = (c1 != c2)
    npcr = float(np.mean(diff_mask) * 100.0)
    uaci = float(np.mean(np.abs(c1 - c2) / 255.0) * 100.0)
    return npcr, uaci


# =====================================================================
# CAC HAM MO PHONG TAN CONG (ATTACK SIMULATION)
# =====================================================================
def flip_one_bit_bytes(data: bytes, bit_index: int = 0) -> bytes:
    """Dao dung 1 bit tai vi tri bit_index trong chuoi byte (dung cho thu do nhay khoa AES)."""
    arr = bytearray(data)
    byte_pos = (bit_index // 8) % len(arr)
    bit_pos = bit_index % 8
    arr[byte_pos] ^= (1 << bit_pos)
    return bytes(arr)


def flip_one_bit_password(password: str) -> str:
    """Dao 1 bit o ky tu cuoi cua mat khau ASCII (dung cho thu do nhay khoa Chaos)."""
    b = bytearray(password.encode("utf-8"))
    b[-1] ^= 0x01
    return b.decode("latin-1")


def flip_one_bit_image(image: np.ndarray, row: int = 0, col: int = 0) -> np.ndarray:
    """Thay doi dung 1 bit o diem anh (row, col) de kiem thu tan cong vi sai (NPCR/UACI)."""
    out = image.copy()
    if out.ndim == 3:
        out[row, col, 0] ^= np.uint8(1)
    else:
        out[row, col] ^= np.uint8(1)
    return out


def apply_salt_and_pepper(image: np.ndarray, density: float = 0.05, seed: int = 42) -> np.ndarray:
    """Them nhieu muoi tieu (Salt & Pepper) voi mat do density (mac dinh 5%)."""
    rng = np.random.default_rng(seed)
    out = image.copy()
    probs = rng.random(image.shape[:2])
    salt_mask = probs < (density / 2.0)
    pepper_mask = (probs >= (density / 2.0)) & (probs < density)
    out[salt_mask] = 255
    out[pepper_mask] = 0
    return out


def apply_gaussian_noise(image: np.ndarray, sigma: float = 15.0, seed: int = 42) -> np.ndarray:
    """Them nhieu Gaussian (mean=0, std=sigma) vao anh ma hoa."""
    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, sigma, size=image.shape)
    noisy = np.clip(image.astype(np.float64) + noise, 0, 255)
    return noisy.astype(np.uint8)


def apply_cropping_attack(image: np.ndarray, ratio: float = 0.25) -> np.ndarray:
    """
    Tan cong cat mat du lieu (Occlusion/Cropping): xoa trang/den mot vung hinh chu nhat
    o giua anh chiem ty le dien tich `ratio` (vi du 0.0625 = 1/16, 0.25 = 1/4).
    """
    out = image.copy()
    h, w = out.shape[:2]
    scale = math.sqrt(ratio)
    ch, cw = int(h * scale), int(w * scale)
    y0 = (h - ch) // 2
    x0 = (w - cw) // 2
    out[y0:y0 + ch, x0:x0 + cw] = 0
    return out
