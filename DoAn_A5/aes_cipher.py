"""
Module: aes_cipher.py
Phu trach: Lam Van Truong (MSSV: 2410060447)
Mo ta: Ma hoa va giai ma anh bang chuan AES-128/AES-256 o 3 che do ECB, CBC, CTR.
Ho tro uu tien PyCryptodome (Crypto.Cipher.AES) va tu dong du phong bang cryptography.
"""

import hashlib
import os
import struct
import numpy as np

try:
    from Crypto.Cipher import AES as _PyCryptoAES
    from Crypto.Util import Counter as _PyCryptoCounter
    _BACKEND = "pycryptodome"
except ImportError:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    _BACKEND = "cryptography"


BLOCK_SIZE = 16


def derive_aes_key(password: str, key_bits: int = 256) -> bytes:
    """Chuyen chuoi mat khau thanh khoa AES 16 byte (128-bit) hoac 32 byte (256-bit) bang SHA-256."""
    if not isinstance(password, str) or len(password) == 0:
        raise ValueError("Mat khau khong duoc de trong.")
    digest = hashlib.sha256(password.encode("utf-8")).digest()
    if key_bits == 128:
        return digest[:16]
    if key_bits == 256:
        return digest
    raise ValueError("Chi ho tro do dai khoa 128 hoac 256 bit.")


def pkcs7_pad(data: bytes, block_size: int = BLOCK_SIZE) -> bytes:
    """Them dem PKCS#7 de do dai du lieu chia het cho 16 byte."""
    pad_len = block_size - (len(data) % block_size)
    return data + bytes([pad_len] * pad_len)


def pkcs7_unpad(data: bytes, block_size: int = BLOCK_SIZE) -> bytes:
    """Go bo dem PKCS#7 va kiem tra tinh hop le."""
    if len(data) == 0 or len(data) % block_size != 0:
        raise ValueError("Du lieu dem PKCS#7 khong hop le.")
    pad_len = data[-1]
    if pad_len < 1 or pad_len > block_size:
        raise ValueError("Gia tri byte dem khong hop le.")
    if data[-pad_len:] != bytes([pad_len] * pad_len):
        raise ValueError("Noi dung dem bi sai lech.")
    return data[:-pad_len]


def _raw_aes_encrypt(data: bytes, key: bytes, mode: str, iv_or_nonce: bytes = None) -> bytes:
    mode = mode.upper()
    if _BACKEND == "pycryptodome":
        if mode == "ECB":
            cipher = _PyCryptoAES.new(key, _PyCryptoAES.MODE_ECB)
            return cipher.encrypt(data)
        elif mode == "CBC":
            cipher = _PyCryptoAES.new(key, _PyCryptoAES.MODE_CBC, iv=iv_or_nonce)
            return cipher.encrypt(data)
        elif mode == "CTR":
            # Su dung nonce 8 byte + counter 64-bit big-endian (tong 16 byte)
            ctr = _PyCryptoCounter.new(64, prefix=iv_or_nonce, initial_value=0)
            cipher = _PyCryptoAES.new(key, _PyCryptoAES.MODE_CTR, counter=ctr)
            return cipher.encrypt(data)
    else:
        if mode == "ECB":
            cipher = Cipher(algorithms.AES(key), modes.ECB())
        elif mode == "CBC":
            cipher = Cipher(algorithms.AES(key), modes.CBC(iv_or_nonce))
        elif mode == "CTR":
            # 8 byte nonce + 8 byte counter bat dau tu 0
            initial_ctr = iv_or_nonce + struct.pack(">Q", 0)
            cipher = Cipher(algorithms.AES(key), modes.CTR(initial_ctr))
        else:
            raise ValueError(f"Che do AES khong ho tro: {mode}")
        enc = cipher.encryptor()
        return enc.update(data) + enc.finalize()
    raise ValueError(f"Che do AES khong ho tro: {mode}")


def _raw_aes_decrypt(data: bytes, key: bytes, mode: str, iv_or_nonce: bytes = None) -> bytes:
    mode = mode.upper()
    if _BACKEND == "pycryptodome":
        if mode == "ECB":
            cipher = _PyCryptoAES.new(key, _PyCryptoAES.MODE_ECB)
            return cipher.decrypt(data)
        elif mode == "CBC":
            cipher = _PyCryptoAES.new(key, _PyCryptoAES.MODE_CBC, iv=iv_or_nonce)
            return cipher.decrypt(data)
        elif mode == "CTR":
            ctr = _PyCryptoCounter.new(64, prefix=iv_or_nonce, initial_value=0)
            cipher = _PyCryptoAES.new(key, _PyCryptoAES.MODE_CTR, counter=ctr)
            return cipher.decrypt(data)
    else:
        if mode == "ECB":
            cipher = Cipher(algorithms.AES(key), modes.ECB())
        elif mode == "CBC":
            cipher = Cipher(algorithms.AES(key), modes.CBC(iv_or_nonce))
        elif mode == "CTR":
            initial_ctr = iv_or_nonce + struct.pack(">Q", 0)
            cipher = Cipher(algorithms.AES(key), modes.CTR(initial_ctr))
        else:
            raise ValueError(f"Che do AES khong ho tro: {mode}")
        dec = cipher.decryptor()
        return dec.update(data) + dec.finalize()
    raise ValueError(f"Che do AES khong ho tro: {mode}")


def encrypt_image_aes(
    image: np.ndarray,
    key: bytes,
    mode: str = "CBC",
    iv_or_nonce: bytes = None,
) -> tuple:
    """
    Ma hoa anh (grayscale hoac BGR/RGB uint8) bang AES-ECB, AES-CBC hoac AES-CTR.

    Tra ve:
        (encrypted_img, metadata)
        - encrypted_img: mang numpy uint8 cung kich thuoc anh goc de hien thi va tinh chi so.
        - metadata: dict chua thong tin de giai ma chinh xac 100% (mode, shape, iv_or_nonce, raw_cipher_len, pad_tail).
    """
    if image is None or image.size == 0:
        raise ValueError("Anh dau vao rong.")
    if image.dtype != np.uint8:
        image = image.astype(np.uint8)

    mode = mode.upper()
    raw_bytes = image.tobytes()
    orig_len = len(raw_bytes)

    if mode in ("ECB", "CBC"):
        if mode == "CBC":
            if iv_or_nonce is None:
                iv_or_nonce = os.urandom(16)
            elif len(iv_or_nonce) != 16:
                raise ValueError("IV cho AES-CBC phai dung 16 byte.")
        padded = pkcs7_pad(raw_bytes, BLOCK_SIZE)
        cipher_bytes = _raw_aes_encrypt(padded, key, mode, iv_or_nonce)
        # Luu phan byte du (do padding) trong metadata de anh ma hoa co dung kich thuoc HxWxC
        img_bytes = cipher_bytes[:orig_len]
        pad_tail = cipher_bytes[orig_len:]
    elif mode == "CTR":
        if iv_or_nonce is None:
            iv_or_nonce = os.urandom(8)
        elif len(iv_or_nonce) != 8:
            raise ValueError("Nonce cho AES-CTR phai dung 8 byte.")
        cipher_bytes = _raw_aes_encrypt(raw_bytes, key, mode, iv_or_nonce)
        img_bytes = cipher_bytes
        pad_tail = b""
    else:
        raise ValueError(f"Che do khong hop le: {mode}. Chon ECB, CBC hoac CTR.")

    encrypted_img = np.frombuffer(img_bytes, dtype=np.uint8).reshape(image.shape).copy()
    metadata = {
        "mode": mode,
        "shape": image.shape,
        "iv_or_nonce": iv_or_nonce,
        "orig_len": orig_len,
        "pad_tail": pad_tail,
        "backend": _BACKEND,
    }
    return encrypted_img, metadata


def decrypt_image_aes(
    encrypted_img: np.ndarray,
    key: bytes,
    metadata: dict,
    strict_unpad: bool = False,
) -> np.ndarray:
    """
    Giai ma anh da ma hoa bang AES.
    Neu strict_unpad=False (mac dinh khi thu tan cong nhieu/cat anh/sai khoa),
    ham cat dung orig_len byte de van hien thi duoc anh sau giai ma phuc vu phan tich.
    """
    if encrypted_img is None or encrypted_img.size == 0:
        raise ValueError("Anh ma hoa rong.")
    mode = metadata["mode"].upper()
    shape = metadata["shape"]
    iv_or_nonce = metadata.get("iv_or_nonce")
    orig_len = metadata["orig_len"]
    pad_tail = metadata.get("pad_tail", b"")

    cipher_bytes = encrypted_img.astype(np.uint8).tobytes() + pad_tail

    if mode in ("ECB", "CBC"):
        # Dam bao do dai chia het cho 16 byte
        rem = len(cipher_bytes) % BLOCK_SIZE
        if rem != 0:
            cipher_bytes = cipher_bytes + bytes(BLOCK_SIZE - rem)
        plain_padded = _raw_aes_decrypt(cipher_bytes, key, mode, iv_or_nonce)
        if strict_unpad:
            plain_bytes = pkcs7_unpad(plain_padded, BLOCK_SIZE)
        else:
            plain_bytes = plain_padded[:orig_len]
    elif mode == "CTR":
        plain_bytes = _raw_aes_decrypt(cipher_bytes[:orig_len], key, mode, iv_or_nonce)
    else:
        raise ValueError(f"Che do khong hop le: {mode}")

    return np.frombuffer(plain_bytes, dtype=np.uint8).reshape(shape).copy()
