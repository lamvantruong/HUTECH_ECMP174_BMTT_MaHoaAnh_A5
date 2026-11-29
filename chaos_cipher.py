"""
chaos_cipher.py - Mã hóa / giải mã ảnh bằng hệ hỗn loạn Logistic Map.

Thuật toán gồm 3 bước, bước nào cũng đảo ngược được:
    1. Hoán vị vị trí pixel        (giống hộp P / ShiftRows trong AES)
    2. Khuếch tán lượt xuôi        (cộng dây chuyền kiểu CBC + XOR với dãy khóa)
    3. Khuếch tán lượt ngược       (như bước 2 nhưng chạy từ cuối về đầu)

Khóa: key = (x0, r)
    x0 : điểm xuất phát của dãy hỗn loạn, 0 < x0 < 1
    r  : tham số điều khiển, 3.99 <= r < 4

Cách dùng:
    from chaos_cipher import generate_key, encrypt, decrypt
    key = generate_key()
    cipher = encrypt(img, key)      # img: numpy uint8, dạng (H, W) hoặc (H, W, 3)
    plain = decrypt(cipher, key)    # plain giống hệt img
"""

import secrets
import struct

import numpy as np

SKIP = 1000          # Bỏ 1000 giá trị đầu: hai khóa gần nhau cho dãy gần trùng nhau ~50 bước đầu,
                     # bỏ đoạn này để sai 1 chút khóa là cả dãy khóa đã khác hẳn (và không lộ x0, r)
                     
R_MIN = 3.99         # r nhỏ nhất cho phép
R_MAX = 4.0          # r phải nhỏ hơn số này
SCALE = 1e14         # nhân để lấy các chữ số ở xa sau dấu phẩy


# ---------------------------------------------------------------------------
# 1. Khóa
# ---------------------------------------------------------------------------

def check_key(key):
    """Báo lỗi ValueError nếu khóa không hợp lệ."""
    x0, r = key
    if not (0 < x0 < 1):
        raise ValueError("x0 phải nằm trong khoảng (0, 1)")
    if x0 in (0.25, 0.5, 0.75):
        raise ValueError("Không dùng x0 = 0.25, 0.5, 0.75")
    if not (R_MIN <= r < R_MAX):
        raise ValueError(f"r phải nằm trong khoảng [{R_MIN}, {R_MAX})")


def generate_key():
    """Sinh ngẫu nhiên một khóa (x0, r) hợp lệ."""
    rng = secrets.SystemRandom()   # bộ sinh số ngẫu nhiên
    while True:
        x0 = rng.uniform(0.01, 0.99)
        r = R_MIN + (R_MAX - R_MIN) * rng.random()
        try:
            check_key((x0, r))
            return (x0, r)
        except ValueError:
            continue               # rất hiếm khi xảy ra, sinh lại


def flip_key_bit(key, which="x0", bit=0):
    """Lật đúng 1 bit trong khóa (dùng cho thí nghiệm độ nhạy khóa).

    which : "x0" hoặc "r"
    bit   : vị trí bit từ 0 (bit nhỏ nhất) đến 51 trong 64 bit lưu số thực
    """
    if not (0 <= bit <= 51):
        raise ValueError("bit phải từ 0 đến 51")
    x0, r = key
    value = x0 if which == "x0" else r
    (bits,) = struct.unpack("<Q", struct.pack("<d", value))      # số thực -> 64 bit
    bits ^= 1 << bit                                              # lật 1 bit
    (new_value,) = struct.unpack("<d", struct.pack("<Q", bits))   # 64 bit -> số thực
    new_key = (new_value, r) if which == "x0" else (x0, new_value)
    check_key(new_key)
    return new_key


# ---------------------------------------------------------------------------
# 2. Dãy hỗn loạn và dãy khóa
# ---------------------------------------------------------------------------

def logistic_sequence(x0, r, n, skip=SKIP):
    """Trả về n giá trị của dãy x(k+1) = r * x(k) * (1 - x(k)), đã bỏ skip giá trị đầu."""
    x = x0
    for _ in range(skip):
        x = r * x * (1 - x)
    seq = np.empty(n)
    for i in range(n):
        x = r * x * (1 - x)
        seq[i] = x
    return seq


def to_bytes(values):
    """Đổi các số thực trong (0, 1) thành số nguyên 0..255."""
    return (np.floor(values * SCALE) % 256).astype(np.int64)


def make_keystreams(key, n):
    """Từ khóa sinh ra: thứ tự hoán vị perm, dãy khóa k1 (lượt xuôi), k2 (lượt ngược)."""
    x0, r = key
    seq = logistic_sequence(x0, r, 3 * n)
    perm = np.argsort(seq[:n], kind="stable")   # đoạn 1 -> thứ tự hoán vị
    k1 = to_bytes(seq[n:2 * n])                 # đoạn 2 -> dãy khóa lượt xuôi
    k2 = to_bytes(seq[2 * n:])                  # đoạn 3 -> dãy khóa lượt ngược
    return perm, k1, k2


# ---------------------------------------------------------------------------
# 3. Các bước mã hóa và bước ngược tương ứng
# ---------------------------------------------------------------------------

def permute(flat, perm):
    """Bước 1: đổi chỗ các pixel theo thứ tự perm."""
    return flat[perm]


def unpermute(p, perm):
    """Ngược bước 1: đưa từng pixel về chỗ cũ."""
    out = np.empty_like(p)
    out[perm] = p
    return out


def diffuse_forward(p, k1):
    """Bước 2: c[i] = ((p[i] + c[i-1]) mod 256) XOR k1[i], với c[-1] = 0."""
    c = np.empty_like(p)
    prev = 0
    for i in range(len(p)):
        prev = ((int(p[i]) + prev) % 256) ^ int(k1[i])
        c[i] = prev
    return c


def undiffuse_forward(c, k1):
    """Ngược bước 2: p[i] = ((c[i] XOR k1[i]) - c[i-1]) mod 256."""
    p = np.empty_like(c)
    prev = 0
    for i in range(len(c)):
        p[i] = ((int(c[i]) ^ int(k1[i])) - prev) % 256
        prev = int(c[i])
    return p


def diffuse_backward(c, k2):
    """Bước 3: d[i] = ((c[i] + d[i+1]) mod 256) XOR k2[i], chạy từ cuối về đầu."""
    d = np.empty_like(c)
    prev = 0
    for i in range(len(c) - 1, -1, -1):
        prev = ((int(c[i]) + prev) % 256) ^ int(k2[i])
        d[i] = prev
    return d


def undiffuse_backward(d, k2):
    """Ngược bước 3: c[i] = ((d[i] XOR k2[i]) - d[i+1]) mod 256."""
    c = np.empty_like(d)
    prev = 0
    for i in range(len(d) - 1, -1, -1):
        c[i] = ((int(d[i]) ^ int(k2[i])) - prev) % 256
        prev = int(d[i])
    return c


# ---------------------------------------------------------------------------
# 4. Hàm chính: mã hóa và giải mã ảnh
# ---------------------------------------------------------------------------

def _check_image(img):
    if not isinstance(img, np.ndarray) or img.dtype != np.uint8:
        raise ValueError("Ảnh phải là numpy array kiểu uint8")
    if img.ndim not in (2, 3):
        raise ValueError("Ảnh phải có dạng (H, W) hoặc (H, W, số_kênh)")


def encrypt(img, key):
    """Mã hóa ảnh. Trả về ảnh mã cùng kích thước, kiểu uint8."""
    _check_image(img)
    check_key(key)
    flat = img.reshape(-1).astype(np.int64)     # duỗi ảnh thành mảng 1 chiều
    perm, k1, k2 = make_keystreams(key, flat.size)
    p = permute(flat, perm)                     # bước 1
    c = diffuse_forward(p, k1)                  # bước 2
    d = diffuse_backward(c, k2)                 # bước 3
    return d.astype(np.uint8).reshape(img.shape)


def decrypt(cipher, key):
    """Giải mã ảnh: làm ngược lại 3 bước, theo thứ tự ngược."""
    _check_image(cipher)
    check_key(key)
    d = cipher.reshape(-1).astype(np.int64)
    perm, k1, k2 = make_keystreams(key, d.size)
    c = undiffuse_backward(d, k2)               # ngược bước 3
    p = undiffuse_forward(c, k1)                # ngược bước 2
    flat = unpermute(p, perm)                   # ngược bước 1
    return flat.astype(np.uint8).reshape(cipher.shape)
