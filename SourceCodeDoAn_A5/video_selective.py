"""
Module: video_selective.py
Phu trach: Nhom A5 (Tinh nang nang cao - diem cong)
Mo ta:
  1. Ma hoa va giai ma video theo khung hinh (Frame-by-Frame Video Encryption) su dung OpenCV.
     Luu y: De giai ma khong mat du lieu (MSE = 0, PSNR = inf), su dung codec khong nen
     hoac nen khong mat (FFV1 / HFyu / raw .avi hoac luu luong khung hinh).
  2. Ma hoa chon loc vung khuon mat / ROI (Selective Region Encryption):
     Tu dong phat hien khuon mat bang OpenCV Haar Cascade (hoac vung ROI chi dinh),
     chi ma hoa vung nhay cam nham giam tai tinh toan va giu nguyen boi canh anh.
"""

import os
import pickle
import time
import cv2
import numpy as np

from aes_cipher import derive_aes_key, encrypt_image_aes, decrypt_image_aes
from chaos_cipher import (
    encrypt_image_logistic,
    decrypt_image_logistic,
    encrypt_image_hybrid_chaos,
    decrypt_image_hybrid_chaos,
)


def _encrypt_frame(frame: np.ndarray, algorithm: str, password: str) -> tuple:
    algo = algorithm.upper()
    if algo.startswith("AES-"):
        mode = algo.split("-")[1]
        key = derive_aes_key(password, 256)
        return encrypt_image_aes(frame, key, mode=mode)
    elif algo == "LOGISTIC":
        return encrypt_image_logistic(frame, password)
    elif algo == "HYBRID_CHAOS":
        return encrypt_image_hybrid_chaos(frame, password, arnold_rounds=2)
    raise ValueError(f"Thuat toan khong ho tro cho video: {algorithm}")


def _decrypt_frame(frame: np.ndarray, algorithm: str, password: str, meta: dict) -> np.ndarray:
    algo = algorithm.upper()
    if algo.startswith("AES-"):
        key = derive_aes_key(password, 256)
        return decrypt_image_aes(frame, key, meta, strict_unpad=False)
    elif algo == "LOGISTIC":
        return decrypt_image_logistic(frame, password, meta)
    elif algo == "HYBRID_CHAOS":
        return decrypt_image_hybrid_chaos(frame, password, meta)
    raise ValueError(f"Thuat toan khong ho tro cho video: {algorithm}")


def encrypt_video(
    input_path: str,
    output_video_path: str,
    meta_path: str,
    algorithm: str = "AES-CTR",
    password: str = "HUTECH_ECMP174",
    max_frames: int = 30,
) -> dict:
    """
    Ma hoa video theo tung khung hinh.
    Su dung codec khong nen (0 / FFV1 fallback MJPG neu can) de dam bao giai ma chinh xac.
    """
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        raise FileNotFoundError(f"Khong the mo video: {input_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    # Thu codec khong mat du lieu (HFYU / FFV1 / raw) de PSNR = inf
    fourcc = cv2.VideoWriter_fourcc(*"FFV1")
    out = cv2.VideoWriter(output_video_path, fourcc, fps, (width, height))
    if not out.isOpened():
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        out = cv2.VideoWriter(output_video_path, fourcc, fps, (width, height))

    metas = []
    frame_count = 0
    t0 = time.perf_counter()

    while frame_count < max_frames:
        ret, frame = cap.read()
        if not ret:
            break
        enc_frame, meta = _encrypt_frame(frame, algorithm, password)
        out.write(enc_frame)
        metas.append(meta)
        frame_count += 1

    elapsed = time.perf_counter() - t0
    cap.release()
    out.release()

    with open(meta_path, "wb") as f:
        pickle.dump({"algorithm": algorithm, "fps": fps, "width": width, "height": height, "metas": metas}, f)

    return {
        "frames_processed": frame_count,
        "elapsed_sec": elapsed,
        "fps_throughput": frame_count / elapsed if elapsed > 0 else 0.0,
        "algorithm": algorithm,
    }


def decrypt_video(
    encrypted_video_path: str,
    meta_path: str,
    output_video_path: str,
    password: str = "HUTECH_ECMP174",
) -> dict:
    """Giai ma video tu file video ma hoa va metadata."""
    with open(meta_path, "rb") as f:
        bundle = pickle.load(f)

    algorithm = bundle["algorithm"]
    fps = bundle["fps"]
    width = bundle["width"]
    height = bundle["height"]
    metas = bundle["metas"]

    cap = cv2.VideoCapture(encrypted_video_path)
    if not cap.isOpened():
        raise FileNotFoundError(f"Khong the mo video ma hoa: {encrypted_video_path}")

    fourcc = cv2.VideoWriter_fourcc(*"FFV1")
    out = cv2.VideoWriter(output_video_path, fourcc, fps, (width, height))
    if not out.isOpened():
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        out = cv2.VideoWriter(output_video_path, fourcc, fps, (width, height))

    t0 = time.perf_counter()
    idx = 0
    while idx < len(metas):
        ret, enc_frame = cap.read()
        if not ret:
            break
        dec_frame = _decrypt_frame(enc_frame, algorithm, password, metas[idx])
        out.write(dec_frame)
        idx += 1

    elapsed = time.perf_counter() - t0
    cap.release()
    out.release()

    return {
        "frames_decrypted": idx,
        "elapsed_sec": elapsed,
        "fps_throughput": idx / elapsed if elapsed > 0 else 0.0,
    }


# =====================================================================
# MA HOA CHON LOC VUNG KHUON MAT / ROI (SELECTIVE ENCRYPTION)
# =====================================================================
def detect_faces_or_roi(image: np.ndarray, fallback_box: tuple = None) -> list:
    """
    Phat hien vung khuon mat bang Haar Cascade cua OpenCV.
    Neu anh khong co khuon mat nguoi that (hoac anh tong hop), dung fallback_box hoac vung trung tam.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    boxes = []
    if os.path.exists(cascade_path):
        clf = cv2.CascadeClassifier(cascade_path)
        detected = clf.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(30, 30))
        for (x, y, w, h) in detected:
            boxes.append((int(x), int(y), int(w), int(h)))

    if not boxes:
        if fallback_box is not None:
            boxes.append(fallback_box)
        else:
            h, w = image.shape[:2]
            boxes.append((w // 4, h // 5, w // 2, h // 2))
    return boxes


def encrypt_selective_roi(
    image: np.ndarray,
    password: str,
    algorithm: str = "HYBRID_CHAOS",
    boxes: list = None,
) -> tuple:
    """
    Chi ma hoa cac vung chon loc (khuon mat / ROI), giu nguyen nen anh.
    Giam dang ke thoi gian xu ly so voi ma hoa toan anh.
    """
    if boxes is None:
        boxes = detect_faces_or_roi(image)

    out = image.copy()
    roi_metas = []
    total_pixels = image.shape[0] * image.shape[1]
    encrypted_pixels = 0

    for (x, y, w, h) in boxes:
        roi = out[y:y + h, x:x + w].copy()
        enc_roi, meta = _encrypt_frame(roi, algorithm, password)
        out[y:y + h, x:x + w] = enc_roi
        roi_metas.append({"box": (x, y, w, h), "meta": meta})
        encrypted_pixels += w * h

    metadata = {
        "algorithm": algorithm,
        "roi_metas": roi_metas,
        "encrypted_area_ratio": min(1.0, encrypted_pixels / float(total_pixels)),
    }
    return out, metadata


def decrypt_selective_roi(encrypted_img: np.ndarray, password: str, metadata: dict) -> np.ndarray:
    """Giai ma chinh xac cac vung ROI da ma hoa chon loc."""
    out = encrypted_img.copy()
    algorithm = metadata["algorithm"]
    for item in metadata["roi_metas"]:
        x, y, w, h = item["box"]
        enc_roi = out[y:y + h, x:x + w].copy()
        dec_roi = _decrypt_frame(enc_roi, algorithm, password, item["meta"])
        out[y:y + h, x:x + w] = dec_roi
    return out
