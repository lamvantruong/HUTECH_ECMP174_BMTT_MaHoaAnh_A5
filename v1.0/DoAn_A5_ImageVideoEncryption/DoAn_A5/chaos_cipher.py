"""
Module: chaos_cipher.py
Phu trach: Nguyen Vu Huu Nhien (MSSV: 2410060125)
Mo ta:
  1. Ma hoa anh bang Logistic Map thuan (co ban).
  2. Xao tron anh bang Arnold Cat Map (tong quat cho moi kich thuoc H x W, kha nghich 100%).
  3. De xuat cai tien: Hybrid Chaos (Arnold Cat Map + Logistic-Sine Coupled Map +
     Khoi tao khoa phu thuoc ban ro + Khuech tan 2D hai chieu theo hang va cot).
"""

import hashlib
import math
import os
import numpy as np


def _derive_chaos_params(password: str, salt: bytes = b"") -> tuple:
    """
    Sinh bo tham so hon loan (x0, y0, r, a, b) tu mat khau va salt bang SHA-512.
    Dam bao do nhay khoa cao (thay doi 1 bit khoa -> thay doi toan bo trang thai khoi tao).
    """
    if not isinstance(password, str) or len(password) == 0:
        raise ValueError("Mat khau khong duoc de trong.")
    h = hashlib.sha512(password.encode("utf-8") + salt).digest()
    # Lay 4 so nguyen 64-bit khong dau de chuan hoa vao khoang (0, 1)
    v1 = int.from_bytes(h[0:8], "big")
    v2 = int.from_bytes(h[8:16], "big")
    v3 = int.from_bytes(h[16:24], "big")
    v4 = int.from_bytes(h[24:32], "big")
    max64 = float(1 << 64)

    x0 = 0.05 + 0.90 * (v1 / max64)          # (0.05, 0.95) tranh diem co dinh 0, 0.5, 1
    y0 = 0.05 + 0.90 * (v2 / max64)
    r = 3.85 + 0.149999 * (v3 / max64)       # (3.85, 3.999999) nam trong vung hon loan manh
    p = 1 + (v4 % 17)                        # tham so Arnold Cat Map
    q = 1 + ((v4 >> 8) % 17)
    return x0, y0, r, p, q


def generate_logistic_keystream(length: int, x0: float, r: float = 3.9999, burn_in: int = 500) -> np.ndarray:
    """
    Sinh chuoi khoa byte bang anh xa Logistic Map: x_{n+1} = r * x_n * (1 - x_n).
    De tang toc do tren Python, khoi tao 256 nhanh song song tu 256 gia tri sau burn_in
    va vector hoa bang NumPy.
    """
    if length <= 0:
        return np.empty(0, dtype=np.uint8)
    x = float(x0)
    for _ in range(burn_in):
        x = r * x * (1.0 - x)

    # Khoi tao 256 trang thai song song de vector hoa tinh toan
    lanes = 256
    seeds = np.empty(lanes, dtype=np.float64)
    for i in range(lanes):
        x = r * x * (1.0 - x)
        seeds[i] = x

    steps = (length + lanes - 1) // lanes
    out = np.empty((steps, lanes), dtype=np.uint8)
    state = seeds.copy()
    for s in range(steps):
        state = r * state * (1.0 - state)
        # Trich 8 bit tu phan thap phan sau de tang tinh ngau nhien
        out[s] = (np.floor(state * 1e14).astype(np.uint64) & 0xFF).astype(np.uint8)

    return out.ravel()[:length]


def generate_logistic_sine_keystream(length: int, x0: float, r: float, burn_in: int = 500) -> np.ndarray:
    """
    He hon loan ghep Logistic-Sine Map (LSM):
        x_{n+1} = (r * x_n * (1 - x_n) + (4 - r) * sin(pi * x_n) / 4) mod 1
    Uu diem: khac phuc cua so tuan hoan (periodic windows) cua Logistic Map thuan,
    lyapunov exponent duong on dinh tren toan mien tham so.
    """
    if length <= 0:
        return np.empty(0, dtype=np.uint8)
    x = float(x0)
    c = (4.0 - r) / 4.0
    for _ in range(burn_in):
        x = (r * x * (1.0 - x) + c * math.sin(math.pi * x)) % 1.0

    lanes = 256
    seeds = np.empty(lanes, dtype=np.float64)
    for i in range(lanes):
        x = (r * x * (1.0 - x) + c * math.sin(math.pi * x)) % 1.0
        seeds[i] = x

    steps = (length + lanes - 1) // lanes
    out = np.empty((steps, lanes), dtype=np.uint8)
    state = seeds.copy()
    for s in range(steps):
        state = np.mod(r * state * (1.0 - state) + c * np.sin(np.pi * state), 1.0)
        out[s] = (np.floor(state * 1e14).astype(np.uint64) & 0xFF).astype(np.uint8)

    return out.ravel()[:length]


def arnold_cat_scramble(image: np.ndarray, p: int = 1, q: int = 1, iterations: int = 3) -> np.ndarray:
    """
    Xao tron vi tri diem anh bang Arnold Cat Map tong quat:
        1) x1 = (x + p * y) mod W
        2) y1 = (y + q * x1) mod H
    Phep bien doi theo 2 buoc shear (lifting) co dinh thuc = 1 nen kha nghich 100%
    cho moi anh chu nhat H x W (khong can vuong, khong mat pixel).
    """
    h, w = image.shape[:2]
    y_idx, x_idx = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
    out = image.copy()
    for _ in range(iterations):
        x1 = (x_idx + p * y_idx) % w
        y1 = (y_idx + q * x1) % h
        nxt = np.empty_like(out)
        nxt[y1, x1] = out[y_idx, x_idx]
        out = nxt
    return out


def arnold_cat_unscramble(image: np.ndarray, p: int = 1, q: int = 1, iterations: int = 3) -> np.ndarray:
    """Phep bien doi nguoc chinh xac cua arnold_cat_scramble."""
    h, w = image.shape[:2]
    y_idx, x_idx = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
    out = image.copy()
    for _ in range(iterations):
        x1 = (x_idx + p * y_idx) % w
        y1 = (y_idx + q * x1) % h
        nxt = np.empty_like(out)
        nxt[y_idx, x_idx] = out[y1, x1]
        out = nxt
    return out


# =====================================================================
# 1. THUAT TOAN HON LOAN CO BAN: LOGISTIC MAP THUAN
# =====================================================================
def encrypt_image_logistic(image: np.ndarray, password: str) -> tuple:
    """Ma hoa anh bang Logistic Map thuan (XOR tung byte voi chuoi khoa hon loan)."""
    if image is None or image.size == 0:
        raise ValueError("Anh dau vao rong.")
    img = image.astype(np.uint8)
    x0, _, r, _, _ = _derive_chaos_params(password, salt=b"LOGISTIC_BASIC")
    keystream = generate_logistic_keystream(img.size, x0, r)
    enc = np.bitwise_xor(img.ravel(), keystream).reshape(img.shape)
    metadata = {"algo": "LOGISTIC", "shape": img.shape}
    return enc, metadata


def decrypt_image_logistic(encrypted_img: np.ndarray, password: str, metadata: dict) -> np.ndarray:
    """Giai ma anh da ma hoa bang Logistic Map thuan."""
    img = encrypted_img.astype(np.uint8)
    x0, _, r, _, _ = _derive_chaos_params(password, salt=b"LOGISTIC_BASIC")
    keystream = generate_logistic_keystream(img.size, x0, r)
    dec = np.bitwise_xor(img.ravel(), keystream).reshape(metadata["shape"])
    return dec


# =====================================================================
# 2. THUAT TOAN ARNOLD CAT MAP + LOGISTIC MAP (CO BAN)
# =====================================================================
def encrypt_image_arnold_logistic(image: np.ndarray, password: str, arnold_rounds: int = 3) -> tuple:
    """Ket hop xao tron Arnold Cat Map va XOR chuoi khoa Logistic Map."""
    if image is None or image.size == 0:
        raise ValueError("Anh dau vao rong.")
    img = image.astype(np.uint8)
    x0, _, r, p, q = _derive_chaos_params(password, salt=b"ARNOLD_LOGISTIC")
    scrambled = arnold_cat_scramble(img, p=p, q=q, iterations=arnold_rounds)
    keystream = generate_logistic_keystream(img.size, x0, r)
    enc = np.bitwise_xor(scrambled.ravel(), keystream).reshape(img.shape)
    metadata = {
        "algo": "ARNOLD_LOGISTIC",
        "shape": img.shape,
        "arnold_rounds": arnold_rounds,
    }
    return enc, metadata


def decrypt_image_arnold_logistic(encrypted_img: np.ndarray, password: str, metadata: dict) -> np.ndarray:
    """Giai ma nguoc lai cua Arnold Cat Map + Logistic Map."""
    img = encrypted_img.astype(np.uint8)
    x0, _, r, p, q = _derive_chaos_params(password, salt=b"ARNOLD_LOGISTIC")
    keystream = generate_logistic_keystream(img.size, x0, r)
    unxored = np.bitwise_xor(img.ravel(), keystream).reshape(metadata["shape"])
    dec = arnold_cat_unscramble(unxored, p=p, q=q, iterations=metadata.get("arnold_rounds", 3))
    return dec


# =====================================================================
# 3. DE XUAT CAI TIEN: HYBRID CHAOS (ARNOLD + LSM + 2D BIDIRECTIONAL DIFFUSION)
# =====================================================================
def _diffuse_2d_forward(arr: np.ndarray, k1: np.ndarray, k2: np.ndarray) -> np.ndarray:
    """
    Khuech tan 2D xuoi (hang tren xuong duoi, cot trai sang phai) co kha nghich tuyet doi.
    """
    h, w = arr.shape[:2]
    res = arr.astype(np.uint16).copy()
    k1_16 = k1.astype(np.uint16)
    k2_16 = k2.astype(np.uint16)

    # Luot 1: Khuech tan theo hang (tu tren xuong duoi)
    res[0] = ((res[0] + k1_16[0]) & 0xFF) ^ k2_16[0]
    for i in range(1, h):
        res[i] = ((res[i] + res[i - 1] + k1_16[i]) & 0xFF) ^ k2_16[i]

    # Luot 2: Khuech tan theo cot (tu trai sang phai)
    res[:, 0] = ((res[:, 0] + k2_16[:, 0]) & 0xFF) ^ k1_16[:, 0]
    for j in range(1, w):
        res[:, j] = ((res[:, j] + res[:, j - 1] + k2_16[:, j]) & 0xFF) ^ k1_16[:, j]

    return res.astype(np.uint8)


def _diffuse_2d_forward_inv(arr: np.ndarray, k1: np.ndarray, k2: np.ndarray) -> np.ndarray:
    """Giai ma nguoc chinh xac cho _diffuse_2d_forward."""
    h, w = arr.shape[:2]
    res = arr.astype(np.int32).copy()
    k1_32 = k1.astype(np.int32)
    k2_32 = k2.astype(np.int32)

    # Nguoc luot 2: Cot tu phai sang trai
    for j in range(w - 1, 0, -1):
        res[:, j] = ((res[:, j] ^ k1_32[:, j]) - res[:, j - 1] - k2_32[:, j]) & 0xFF
    res[:, 0] = ((res[:, 0] ^ k1_32[:, 0]) - k2_32[:, 0]) & 0xFF

    # Nguoc luot 1: Hang tu duoi len tren
    for i in range(h - 1, 0, -1):
        res[i] = ((res[i] ^ k2_32[i]) - res[i - 1] - k1_32[i]) & 0xFF
    res[0] = ((res[0] ^ k2_32[0]) - k1_32[0]) & 0xFF

    return res.astype(np.uint8)


def _diffuse_2d_backward(arr: np.ndarray, k3: np.ndarray, k4: np.ndarray) -> np.ndarray:
    """
    Khuech tan 2D nguoc (tu duoi len tren, tu phai sang trai) de dam bao
    thay doi 1 bit o goc cuoi cung anh goc van lan ra toan bo 100% anh ma hoa.
    """
    h, w = arr.shape[:2]
    res = arr.astype(np.uint16).copy()
    k3_16 = k3.astype(np.uint16)
    k4_16 = k4.astype(np.uint16)

    # Hang tu duoi len tren
    res[h - 1] = ((res[h - 1] + k3_16[h - 1]) & 0xFF) ^ k4_16[h - 1]
    for i in range(h - 2, -1, -1):
        res[i] = ((res[i] + res[i + 1] + k3_16[i]) & 0xFF) ^ k4_16[i]

    # Cot tu phai sang trai
    res[:, w - 1] = ((res[:, w - 1] + k4_16[:, w - 1]) & 0xFF) ^ k3_16[:, w - 1]
    for j in range(w - 2, -1, -1):
        res[:, j] = ((res[:, j] + res[:, j + 1] + k4_16[:, j]) & 0xFF) ^ k3_16[:, j]

    return res.astype(np.uint8)


def _diffuse_2d_backward_inv(arr: np.ndarray, k3: np.ndarray, k4: np.ndarray) -> np.ndarray:
    """Giai ma nguoc chinh xac cho _diffuse_2d_backward."""
    h, w = arr.shape[:2]
    res = arr.astype(np.int32).copy()
    k3_32 = k3.astype(np.int32)
    k4_32 = k4.astype(np.int32)

    # Nguoc cot: tu trai sang phai
    for j in range(0, w - 1):
        res[:, j] = ((res[:, j] ^ k3_32[:, j]) - res[:, j + 1] - k4_32[:, j]) & 0xFF
    res[:, w - 1] = ((res[:, w - 1] ^ k3_32[:, w - 1]) - k4_32[:, w - 1]) & 0xFF

    # Nguoc hang: tu tren xuong duoi
    for i in range(0, h - 1):
        res[i] = ((res[i] ^ k4_32[i]) - res[i + 1] - k3_32[i]) & 0xFF
    res[h - 1] = ((res[h - 1] ^ k4_32[h - 1]) - k3_32[h - 1]) & 0xFF

    return res.astype(np.uint8)


def encrypt_image_hybrid_chaos(
    image: np.ndarray,
    password: str,
    arnold_rounds: int = 3,
    use_plaintext_salt: bool = True,
) -> tuple:
    """
    Thuat toan hon loan cai tien de xuat (Hybrid Chaos):
    - Sinh khoa dong ket hop SHA-512(password + salt). Neu use_plaintext_salt=True,
      salt duoc dan xuat tu SHA-256 cua anh goc (chong tan cong chosen-plaintext).
    - Confusion: Xao tron 2D bang Arnold Cat Map tong quat.
    - Keystream: He hon loan ghep Logistic-Sine Map (LSM) loai bo cua so tuan hoan.
    - Diffusion: Khuech tan 2D hai chieu (Forward + Backward) theo hang va cot.
    """
    if image is None or image.size == 0:
        raise ValueError("Anh dau vao rong.")
    img = image.astype(np.uint8)
    salt = hashlib.sha256(img.tobytes()).digest()[:16] if use_plaintext_salt else os.urandom(16)

    x0, y0, r, p, q = _derive_chaos_params(password, salt=salt)
    n = img.size
    # Sinh 4 mang khoa doc lap tu 2 quy dao Logistic-Sine Map
    ks_a = generate_logistic_sine_keystream(2 * n, x0, r)
    ks_b = generate_logistic_sine_keystream(2 * n, y0, 3.9999 - (r - 3.85) * 0.5)

    k1 = ks_a[:n].reshape(img.shape)
    k2 = ks_a[n:].reshape(img.shape)
    k3 = ks_b[:n].reshape(img.shape)
    k4 = ks_b[n:].reshape(img.shape)

    # Buoc 1: Confusion (Arnold Cat Map)
    stage1 = arnold_cat_scramble(img, p=p, q=q, iterations=arnold_rounds)
    # Buoc 2: Diffusion xuoi
    stage2 = _diffuse_2d_forward(stage1, k1, k2)
    # Buoc 3: Diffusion nguoc
    enc = _diffuse_2d_backward(stage2, k3, k4)

    metadata = {
        "algo": "HYBRID_CHAOS",
        "shape": img.shape,
        "salt": salt,
        "arnold_rounds": arnold_rounds,
    }
    return enc, metadata


def decrypt_image_hybrid_chaos(encrypted_img: np.ndarray, password: str, metadata: dict) -> np.ndarray:
    """Giai ma chinh xac 100% cho thuat toan Hybrid Chaos cai tien."""
    img = encrypted_img.astype(np.uint8)
    salt = metadata["salt"]
    arnold_rounds = metadata.get("arnold_rounds", 3)

    x0, y0, r, p, q = _derive_chaos_params(password, salt=salt)
    n = img.size
    ks_a = generate_logistic_sine_keystream(2 * n, x0, r)
    ks_b = generate_logistic_sine_keystream(2 * n, y0, 3.9999 - (r - 3.85) * 0.5)

    k1 = ks_a[:n].reshape(img.shape)
    k2 = ks_a[n:].reshape(img.shape)
    k3 = ks_b[:n].reshape(img.shape)
    k4 = ks_b[n:].reshape(img.shape)

    # Giai ma theo thu tu nguoc lai hoan toan
    stage2 = _diffuse_2d_backward_inv(img, k3, k4)
    stage1 = _diffuse_2d_forward_inv(stage2, k1, k2)
    dec = arnold_cat_unscramble(stage1, p=p, q=q, iterations=arnold_rounds)
    return dec
