"""
chaos_main.py - Mã hóa / giải mã ảnh bằng Logistic Map, ghi khóa vào sổ khóa CSV.
Đồ án A5 - Thành viên 2.

Cách chạy (đứng ở thư mục gốc DoAn_A5/):
    python chaos_main.py encrypt images/original/anh.png
        -> sinh khóa ngẫu nhiên riêng cho ảnh này,
           lưu ảnh mã thành images/encrypt/<uuid>.png,
           ghi uuid + khóa vào keys/chaos_keys.csv

    python chaos_main.py decrypt images/encrypt/<uuid>.png --x0 <x0> --r <r>
        -> giải mã bằng khóa người dùng nhập (tra trong keys/chaos_keys.csv),
           lưu ảnh giải mã thành images/decrypt/<uuid>.png

Ảnh xám được giữ nguyên là ảnh xám; mọi loại ảnh khác (có nền trong suốt,
ảnh bảng màu...) được chuyển sang ảnh màu RGB trước khi mã hóa.
Các hàm encrypt_file, decrypt_file có thể gọi lại từ giao diện của TV4.
"""

import argparse
import csv
import os
import sys
import uuid
from datetime import datetime

import numpy as np
from PIL import Image

import chaos_cipher as cc

# ---------------------------------------------------------------------------
# Thư mục và sổ khóa - muốn đổi thì sửa ở đây
# ---------------------------------------------------------------------------
ORIGINAL_DIR = os.path.join("images", "original")    # ảnh gốc
ENCRYPT_DIR = os.path.join("images", "encrypt")      # ảnh đã mã hóa, tên <uuid>.png
DECRYPT_DIR = os.path.join("images", "decrypt")      # ảnh đã giải mã, tên <uuid>.png
KEYS_CSV = os.path.join("keys", "chaos_keys.csv")    # sổ khóa: mỗi ảnh mã một dòng
CSV_COLUMNS = ["uuid", "original_file", "mode", "width", "height", "x0", "r", "encrypted_at"]


# ---------------------------------------------------------------------------
# Sổ khóa CSV
# ---------------------------------------------------------------------------

def append_key_row(keys_csv, row):
    """Ghi thêm 1 dòng vào sổ khóa. Chưa có file thì tạo mới kèm dòng tiêu đề."""
    is_new = not os.path.exists(keys_csv)
    os.makedirs(os.path.dirname(keys_csv) or ".", exist_ok=True)
    # utf-8-sig: mở bằng Excel không lỗi font tiếng Việt (chỉ ghi ở đầu file khi tạo mới)
    with open(keys_csv, "a", newline="", encoding="utf-8-sig" if is_new else "utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


# ---------------------------------------------------------------------------
# Mã hóa và giải mã theo file
# ---------------------------------------------------------------------------

def load_image(path):
    """Đọc ảnh thành bảng số. Ảnh xám giữ là "L", còn lại chuyển sang "RGB"."""
    img = Image.open(path)
    if img.mode not in ("L", "RGB"):
        img = img.convert("RGB")
    return np.array(img), img.mode


def encrypt_file(src, encrypt_dir=ENCRYPT_DIR, keys_csv=KEYS_CSV):
    """Mã hóa ảnh src bằng khóa ngẫu nhiên mới. Trả về (uuid, đường dẫn ảnh mã)."""
    if not os.path.isfile(src):
        raise FileNotFoundError(f"Không thấy ảnh: {src}")
    img, mode = load_image(src)
    key = cc.generate_key()                       # mỗi ảnh một khóa riêng
    cipher = cc.encrypt(img, key)

    image_id = str(uuid.uuid4())
    os.makedirs(encrypt_dir, exist_ok=True)
    out_path = os.path.join(encrypt_dir, image_id + ".png")
    Image.fromarray(cipher).save(out_path)        # PNG: không làm thay đổi các con số

    append_key_row(keys_csv, {
        "uuid": image_id,
        "original_file": os.path.basename(src),
        "mode": mode,
        "width": img.shape[1],
        "height": img.shape[0],
        "x0": repr(key[0]),                       # repr: ghi đủ mọi chữ số, đọc lại ra đúng số cũ
        "r": repr(key[1]),
        "encrypted_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })
    return image_id, out_path


def decrypt_file(src, key, decrypt_dir=DECRYPT_DIR):
    """Giải mã ảnh mã src (tên file phải là <uuid>.png) bằng khóa key = (x0, r) do người dùng nhập.
    Trả về đường dẫn ảnh giải mã. Khóa sai thì vẫn chạy nhưng ảnh giải mã ra toàn nhiễu."""
    if not os.path.isfile(src):
        raise FileNotFoundError(f"Không thấy ảnh mã: {src}")
    image_id = os.path.splitext(os.path.basename(src))[0]
    try:
        uuid.UUID(image_id)
    except ValueError:
        raise ValueError(f"Tên ảnh mã phải có dạng <uuid>.png, nhận được: {os.path.basename(src)}")
    cc.check_key(key)                             # khóa ngoài khoảng cho phép thì báo lỗi ngay

    cipher = np.array(Image.open(src))
    plain = cc.decrypt(cipher, key)
    os.makedirs(decrypt_dir, exist_ok=True)
    out_path = os.path.join(decrypt_dir, image_id + ".png")
    Image.fromarray(plain).save(out_path)
    return out_path


# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Mã hóa / giải mã ảnh bằng Logistic Map")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("encrypt", help="mã hóa ảnh gốc").add_argument("path", help="ví dụ images/original/anh.png")
    dec = sub.add_parser("decrypt", help="giải mã ảnh mã bằng khóa nhập vào")
    dec.add_argument("path", help="ví dụ images/encrypt/<uuid>.png")
    dec.add_argument("--x0", type=float, required=True, help="x0 của khóa, chép đủ mọi chữ số từ sổ khóa")
    dec.add_argument("--r", type=float, required=True, help="r của khóa, chép đủ mọi chữ số từ sổ khóa")
    args = parser.parse_args()

    for folder in (ORIGINAL_DIR, ENCRYPT_DIR, DECRYPT_DIR, os.path.dirname(KEYS_CSV)):
        os.makedirs(folder, exist_ok=True)       # tạo sẵn cấu trúc thư mục nếu chưa có
    try:
        if args.command == "encrypt":
            image_id, out_path = encrypt_file(args.path)
            print(f"Đã mã hóa {args.path}")
            print(f"  uuid   : {image_id}")
            print(f"  ảnh mã : {out_path}")
            print(f"  khóa đã ghi vào {KEYS_CSV}")
        else:
            out_path = decrypt_file(args.path, (args.x0, args.r))
            print(f"Đã giải mã {args.path}")
            print(f"  ảnh giải mã: {out_path}")
            print("  (nếu ảnh giải mã toàn nhiễu là khóa nhập chưa đúng, kiểm tra lại x0, r)")
    except (FileNotFoundError, ValueError) as e:
        print(f"Lỗi: {e.args[0] if e.args else e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
