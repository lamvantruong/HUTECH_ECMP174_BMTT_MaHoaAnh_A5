"""
Module: experiments.py
Phu trach: Tran Minh Khanh (MSSV: 2410060417)
Mo ta: Tu dong tao du lieu thu nghiem (anh ECB Penguin, anh mau da ket cau, video mau),
       chay danh gia toan dien 6 thuat toan ma hoa, mo phong tan cong,
       luu bang so lieu CSV va ve toan bo bieu do PNG chat luong cao cho bao cao & slide.
"""

import csv
import os
import sys
import time
import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from aes_cipher import derive_aes_key, encrypt_image_aes, decrypt_image_aes
from chaos_cipher import (
    encrypt_image_logistic,
    decrypt_image_logistic,
    encrypt_image_arnold_logistic,
    decrypt_image_arnold_logistic,
    encrypt_image_hybrid_chaos,
    decrypt_image_hybrid_chaos,
)
from metrics import (
    compute_mse,
    compute_psnr,
    compute_entropy,
    compute_histogram_chi_square,
    compute_adjacent_correlation,
    compute_npcr_uaci,
    flip_one_bit_bytes,
    flip_one_bit_password,
    flip_one_bit_image,
    apply_salt_and_pepper,
    apply_gaussian_noise,
    apply_cropping_attack,
)
from video_selective import (
    encrypt_video,
    decrypt_video,
    encrypt_selective_roi,
    decrypt_selective_roi,
)


def create_ecb_penguin_image(path: str, size: int = 256) -> np.ndarray:
    """
    Tao anh chim canh cut (Tux-style) co nhieu mang mau dong nhat lon
    de minh hoa ro net diem yeu lo cau truc cua che do AES-ECB ("ECB Penguin").
    """
    img = np.full((size, size, 3), 245, dtype=np.uint8)  # Nen trang dong nhat
    cx, cy = size // 2, size // 2

    # Than ngoai den
    cv2.ellipse(img, (cx, cy + 20), (72, 92), 0, 0, 360, (25, 25, 30), -1)
    # Dau den
    cv2.circle(img, (cx, cy - 68), 46, (25, 25, 30), -1)
    # Bung trang lon
    cv2.ellipse(img, (cx, cy + 28), (48, 68), 0, 0, 360, (250, 250, 250), -1)
    # Canh trai & phai
    cv2.ellipse(img, (cx - 70, cy + 12), (20, 52), 18, 0, 360, (25, 25, 30), -1)
    cv2.ellipse(img, (cx + 70, cy + 12), (20, 52), -18, 0, 360, (25, 25, 30), -1)
    # Mat trang & con nguoi den
    cv2.circle(img, (cx - 16, cy - 76), 11, (255, 255, 255), -1)
    cv2.circle(img, (cx + 16, cy - 76), 11, (255, 255, 255), -1)
    cv2.circle(img, (cx - 14, cy - 76), 5, (15, 15, 15), -1)
    cv2.circle(img, (cx + 14, cy - 76), 5, (15, 15, 15), -1)
    # Mo cam vang
    pts_beak = np.array([[cx - 14, cy - 58], [cx + 14, cy - 58], [cx, cy - 38]], np.int32)
    cv2.fillPoly(img, [pts_beak], (0, 165, 255))
    # Hai chan cam vang
    cv2.ellipse(img, (cx - 32, cy + 106), (24, 11), -8, 0, 360, (0, 150, 255), -1)
    cv2.ellipse(img, (cx + 32, cy + 106), (24, 11), 8, 0, 360, (0, 150, 255), -1)

    cv2.imwrite(path, img)
    return img


def create_natural_scene_image(path: str, size: int = 256) -> np.ndarray:
    """
    Tao anh mau da sac do, gradient, hoa tiet hinh hoc va nhieu tu nhien
    phuc vu do dac Entropy, Histogram, Tuong quan va NPCR/UACI.
    """
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    b = 127.5 + 85.0 * np.sin(x / 24.0) * np.cos(y / 30.0) + 30.0 * (y / size)
    g = 120.0 + 70.0 * np.cos((x + y) / 35.0) + 40.0 * (x / size)
    r = 135.0 + 75.0 * np.sin((x - y) / 28.0) + 25.0 * np.sin(y / 14.0)

    img = np.stack([np.clip(b, 0, 255), np.clip(g, 0, 255), np.clip(r, 0, 255)], axis=-1).astype(np.uint8)
    # Ve them cac doi tuong co bien sac net
    cv2.circle(img, (size // 2, size // 2), 54, (60, 190, 235), -1)
    cv2.circle(img, (size // 2, size // 2), 32, (220, 90, 50), -1)
    cv2.rectangle(img, (24, 24), (92, 92), (45, 70, 195), -1)
    cv2.putText(img, "HUTECH", (32, size - 24), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    cv2.imwrite(path, img)
    return img


def create_sample_video(path: str, width: int = 256, height: int = 256, frames: int = 24, fps: float = 12.0):
    """Tao video mau chuyen dong de kiem thu ma hoa video theo khung hinh."""
    fourcc = cv2.VideoWriter_fourcc(*"FFV1")
    out = cv2.VideoWriter(path, fourcc, fps, (width, height))
    if not out.isOpened():
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        out = cv2.VideoWriter(path, fourcc, fps, (width, height))

    for idx in range(frames):
        frame = np.full((height, width, 3), 235, dtype=np.uint8)
        cx = int(45 + (width - 90) * (idx / max(1, frames - 1)))
        cy = int(height // 2 + 35 * np.sin(idx * 0.45))
        cv2.circle(frame, (cx, cy), 34, (30, 110, 220), -1)
        cv2.rectangle(frame, (20, 20), (width - 20, 52), (40, 50, 70), -1)
        cv2.putText(frame, f"ECMP174 Frame {idx+1:02d}", (32, 43), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        out.write(frame)
    out.release()


def run_single_algorithm(algo_name: str, image: np.ndarray, password: str, fixed_iv: bytes = None):
    """Ham thong nhat goi ma hoa va giai ma cho 6 thuat toan."""
    if algo_name == "AES-ECB":
        key = derive_aes_key(password, 256)
        t0 = time.perf_counter()
        enc, meta = encrypt_image_aes(image, key, mode="ECB")
        t_enc = (time.perf_counter() - t0) * 1000.0
        t1 = time.perf_counter()
        dec = decrypt_image_aes(enc, key, meta, strict_unpad=True)
        t_dec = (time.perf_counter() - t1) * 1000.0
        return enc, dec, meta, t_enc, t_dec

    elif algo_name == "AES-CBC":
        key = derive_aes_key(password, 256)
        iv = fixed_iv if fixed_iv is not None else b"0123456789ABCDEF"
        t0 = time.perf_counter()
        enc, meta = encrypt_image_aes(image, key, mode="CBC", iv_or_nonce=iv)
        t_enc = (time.perf_counter() - t0) * 1000.0
        t1 = time.perf_counter()
        dec = decrypt_image_aes(enc, key, meta, strict_unpad=True)
        t_dec = (time.perf_counter() - t1) * 1000.0
        return enc, dec, meta, t_enc, t_dec

    elif algo_name == "AES-CTR":
        key = derive_aes_key(password, 256)
        nonce = (fixed_iv[:8] if fixed_iv is not None else b"12345678")
        t0 = time.perf_counter()
        enc, meta = encrypt_image_aes(image, key, mode="CTR", iv_or_nonce=nonce)
        t_enc = (time.perf_counter() - t0) * 1000.0
        t1 = time.perf_counter()
        dec = decrypt_image_aes(enc, key, meta, strict_unpad=True)
        t_dec = (time.perf_counter() - t1) * 1000.0
        return enc, dec, meta, t_enc, t_dec

    elif algo_name == "Logistic-Map":
        t0 = time.perf_counter()
        enc, meta = encrypt_image_logistic(image, password)
        t_enc = (time.perf_counter() - t0) * 1000.0
        t1 = time.perf_counter()
        dec = decrypt_image_logistic(enc, password, meta)
        t_dec = (time.perf_counter() - t1) * 1000.0
        return enc, dec, meta, t_enc, t_dec

    elif algo_name == "Arnold+Logistic":
        t0 = time.perf_counter()
        enc, meta = encrypt_image_arnold_logistic(image, password, arnold_rounds=3)
        t_enc = (time.perf_counter() - t0) * 1000.0
        t1 = time.perf_counter()
        dec = decrypt_image_arnold_logistic(enc, password, meta)
        t_dec = (time.perf_counter() - t1) * 1000.0
        return enc, dec, meta, t_enc, t_dec

    elif algo_name == "Hybrid-Chaos (De xuat)":
        t0 = time.perf_counter()
        enc, meta = encrypt_image_hybrid_chaos(image, password, arnold_rounds=3, use_plaintext_salt=True)
        t_enc = (time.perf_counter() - t0) * 1000.0
        t1 = time.perf_counter()
        dec = decrypt_image_hybrid_chaos(enc, password, meta)
        t_dec = (time.perf_counter() - t1) * 1000.0
        return enc, dec, meta, t_enc, t_dec

    raise ValueError(f"Unknown algorithm: {algo_name}")


def decrypt_with_algo(algo_name: str, enc_img: np.ndarray, password: str, meta: dict, raw_key_override: bytes = None):
    if algo_name.startswith("AES-"):
        key = raw_key_override if raw_key_override is not None else derive_aes_key(password, 256)
        return decrypt_image_aes(enc_img, key, meta, strict_unpad=False)
    elif algo_name == "Logistic-Map":
        return decrypt_image_logistic(enc_img, password, meta)
    elif algo_name == "Arnold+Logistic":
        return decrypt_image_arnold_logistic(enc_img, password, meta)
    elif algo_name == "Hybrid-Chaos (De xuat)":
        return decrypt_image_hybrid_chaos(enc_img, password, meta)
    raise ValueError(algo_name)


def run_all_experiments(base_dir: str = "."):
    img_dir = os.path.join(base_dir, "images")
    res_dir = os.path.join(base_dir, "results")
    os.makedirs(img_dir, exist_ok=True)
    os.makedirs(res_dir, exist_ok=True)

    password = "HUTECH_ECMP174_GroupA5_2026"
    wrong_password = flip_one_bit_password(password)

    # 1. Tao du lieu anh va video mau
    penguin = create_ecb_penguin_image(os.path.join(img_dir, "ecb_penguin.png"), size=256)
    scene = create_natural_scene_image(os.path.join(img_dir, "sample_scene.png"), size=256)
    video_path = os.path.join(img_dir, "sample_video.avi")
    create_sample_video(video_path, width=256, height=256, frames=20, fps=12.0)

    algos = [
        "AES-ECB",
        "AES-CBC",
        "AES-CTR",
        "Logistic-Map",
        "Arnold+Logistic",
        "Hybrid-Chaos (De xuat)",
    ]

    # 2. Chay ECB Penguin Comparison Figure
    fig, axes = plt.subplots(2, 4, figsize=(14, 7.2))
    axes[0, 0].imshow(cv2.cvtColor(penguin, cv2.COLOR_BGR2RGB))
    axes[0, 0].set_title("Anh goc (Penguin 256x256)", fontsize=10, fontweight="bold")
    axes[0, 0].axis("off")

    penguin_enc_map = {}
    plot_positions = [(0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (1, 2)]
    for idx, algo in enumerate(algos):
        enc_p, dec_p, _, _, _ = run_single_algorithm(algo, penguin, password)
        penguin_enc_map[algo] = enc_p
        r_idx, c_idx = plot_positions[idx]
        axes[r_idx, c_idx].imshow(cv2.cvtColor(enc_p, cv2.COLOR_BGR2RGB))
        ent_p = compute_entropy(enc_p)
        axes[r_idx, c_idx].set_title(f"{algo}\nEntropy = {ent_p:.4f}", fontsize=9.5, fontweight="bold")
        axes[r_idx, c_idx].axis("off")

    # O cuoi cung: Anh giai ma khoi phuc tu Hybrid-Chaos
    _, dec_hybrid, _, _, _ = run_single_algorithm("Hybrid-Chaos (De xuat)", penguin, password)
    axes[1, 3].imshow(cv2.cvtColor(dec_hybrid, cv2.COLOR_BGR2RGB))
    axes[1, 3].set_title("Giai ma (MSE = 0, PSNR = inf)", fontsize=9.5, fontweight="bold", color="#0B6E4F")
    axes[1, 3].axis("off")

    plt.suptitle("Minh hoa hieu ung ECB Penguin va so sanh truc quan 6 thuat toan ma hoa", fontsize=12, fontweight="bold")
    plt.tight_layout()
    plt.savefig(os.path.join(res_dir, "fig1_ecb_penguin_comparison.png"), dpi=180, bbox_inches="tight")
    plt.close()

    # 3. Benchmark dinh luong chi tiet tren anh mau (sample_scene 256x256x3)
    scene_flipped = flip_one_bit_image(scene, row=128, col=128)
    orig_ent = compute_entropy(scene)
    orig_corr = compute_adjacent_correlation(scene)
    orig_chi2 = compute_histogram_chi_square(scene)

    summary_rows = []
    scene_enc_map = {}
    scene_meta_map = {}

    for algo in algos:
        # Chay 3 lan lay trung binh thoi gian de on dinh
        enc_times, dec_times = [], []
        for _ in range(3):
            enc, dec, meta, t_enc, t_dec = run_single_algorithm(algo, scene, password)
            enc_times.append(t_enc)
            dec_times.append(t_dec)
        avg_enc_ms = float(np.mean(enc_times))
        avg_dec_ms = float(np.mean(dec_times))

        scene_enc_map[algo] = enc
        scene_meta_map[algo] = meta

        mse_rec = compute_mse(scene, dec)
        psnr_rec = compute_psnr(scene, dec)
        ent = compute_entropy(enc)
        chi2 = compute_histogram_chi_square(enc)
        corr = compute_adjacent_correlation(enc)

        # Do nhay ban ro (Differential attack: thay doi 1 bit anh goc)
        enc_p1, _, _, _, _ = run_single_algorithm(algo, scene_flipped, password)
        npcr_plain, uaci_plain = compute_npcr_uaci(enc, enc_p1)

        # Do nhay khoa (Key sensitivity: thay doi 1 bit khoa)
        if algo.startswith("AES-"):
            wrong_key = flip_one_bit_bytes(derive_aes_key(password, 256), bit_index=0)
            enc_k1, _ = encrypt_image_aes(
                scene, wrong_key, mode=algo.split("-")[1],
                iv_or_nonce=meta["iv_or_nonce"]
            )
            dec_wrong_key = decrypt_with_algo(algo, enc, password, meta, raw_key_override=wrong_key)
        else:
            enc_k1, _, _, _, _ = run_single_algorithm(algo, scene, wrong_password)
            dec_wrong_key = decrypt_with_algo(algo, enc, wrong_password, meta)

        npcr_key, uaci_key = compute_npcr_uaci(enc, enc_k1)
        psnr_wrong_key = compute_psnr(scene, dec_wrong_key)

        throughput_mb_s = (scene.size / (1024.0 * 1024.0)) / (avg_enc_ms / 1000.0)

        summary_rows.append({
            "Algorithm": algo,
            "MSE_Recovery": mse_rec,
            "PSNR_Recovery": "inf" if np.isinf(psnr_rec) else f"{psnr_rec:.2f}",
            "Entropy": round(ent, 5),
            "ChiSquare": round(chi2, 2),
            "Corr_H": round(corr["horizontal"], 5),
            "Corr_V": round(corr["vertical"], 5),
            "Corr_D": round(corr["diagonal"], 5),
            "NPCR_Plaintext_%": round(npcr_plain, 4),
            "UACI_Plaintext_%": round(uaci_plain, 4),
            "NPCR_KeySens_%": round(npcr_key, 4),
            "UACI_KeySens_%": round(uaci_key, 4),
            "PSNR_WrongKey_dB": round(psnr_wrong_key, 2),
            "Enc_Time_ms": round(avg_enc_ms, 3),
            "Dec_Time_ms": round(avg_dec_ms, 3),
            "Throughput_MBs": round(throughput_mb_s, 2),
        })

    # Luu benchmark_summary.csv
    csv_path = os.path.join(res_dir, "benchmark_summary.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(summary_rows)

    # 4. Bieu do Histogram so sanh
    fig, axes = plt.subplots(2, 3, figsize=(13.5, 6.8))
    hist_items = [
        ("Anh goc (Scene)", scene, "#264653"),
        ("AES-ECB (Penguin)", penguin_enc_map["AES-ECB"], "#E76F51"),
        ("AES-CBC", scene_enc_map["AES-CBC"], "#2A9D8F"),
        ("AES-CTR", scene_enc_map["AES-CTR"], "#457B9D"),
        ("Logistic-Map", scene_enc_map["Logistic-Map"], "#F4A261"),
        ("Hybrid-Chaos (De xuat)", scene_enc_map["Hybrid-Chaos (De xuat)"], "#1D3557"),
    ]
    for ax, (title, im, color) in zip(axes.ravel(), hist_items):
        counts = np.bincount(im.ravel(), minlength=256)
        ax.bar(np.arange(256), counts, width=1.0, color=color, alpha=0.85)
        ax.set_title(f"{title} (Chi2={compute_histogram_chi_square(im):.1f})", fontsize=9.5, fontweight="bold")
        ax.set_xlabel("Gia tri muc xam (0-255)", fontsize=8.5)
        ax.set_ylabel("Tan suat", fontsize=8.5)
        ax.grid(axis="y", linestyle="--", alpha=0.35)
    plt.suptitle("Phan bo Histogram muc xam truoc va sau ma hoa", fontsize=12, fontweight="bold")
    plt.tight_layout()
    plt.savefig(os.path.join(res_dir, "fig2_histogram_comparison.png"), dpi=180, bbox_inches="tight")
    plt.close()

    # 5. Bieu do Tuong quan diem anh ke nhau (Scatter plot Ngang)
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.6))
    corr_items = [
        ("Anh goc", scene, "#E63946"),
        ("AES-ECB (Penguin)", penguin_enc_map["AES-ECB"], "#E76F51"),
        ("AES-CBC", scene_enc_map["AES-CBC"], "#2A9D8F"),
        ("Hybrid-Chaos (De xuat)", scene_enc_map["Hybrid-Chaos (De xuat)"], "#1D3557"),
    ]
    rng = np.random.default_rng(42)
    for ax, (title, im, col) in zip(axes, corr_items):
        g = im[:, :, 0]
        h, w = g.shape
        ys = rng.integers(0, h, size=2500)
        xs = rng.integers(0, w - 1, size=2500)
        px = g[ys, xs]
        py = g[ys, xs + 1]
        c_val = compute_adjacent_correlation(im)["horizontal"]
        ax.scatter(px, py, s=2.5, alpha=0.5, color=col)
        ax.set_title(f"{title}\nr_H = {c_val:.4f}", fontsize=9.5, fontweight="bold")
        ax.set_xlim(0, 255)
        ax.set_ylim(0, 255)
        ax.set_xlabel("Pixel (x, y)", fontsize=8.5)
        ax.set_ylabel("Pixel (x, y+1)", fontsize=8.5)
        ax.grid(alpha=0.3)
    plt.suptitle("Tuong quan diem anh ke nhau theo phuong ngang (2500 cap mau)", fontsize=11.5, fontweight="bold")
    plt.tight_layout()
    plt.savefig(os.path.join(res_dir, "fig3_correlation_scatter.png"), dpi=180, bbox_inches="tight")
    plt.close()

    # 6. Bieu do So sanh NPCR, UACI va Toc do ma hoa
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.8))
    names = [r["Algorithm"] for r in summary_rows]
    npcrs = [r["NPCR_Plaintext_%"] for r in summary_rows]
    uacis = [r["UACI_Plaintext_%"] for r in summary_rows]
    times = [r["Enc_Time_ms"] for r in summary_rows]

    x_pos = np.arange(len(names))
    w_bar = 0.36
    b1 = ax1.bar(x_pos - w_bar/2, npcrs, width=w_bar, label="NPCR (%) - Ly tuong 99.61%", color="#1D3557")
    b2 = ax1.bar(x_pos + w_bar/2, uacis, width=w_bar, label="UACI (%) - Ly tuong 33.46%", color="#2A9D8F")
    ax1.axhline(99.6094, color="#1D3557", linestyle="--", linewidth=1, alpha=0.6)
    ax1.axhline(33.4635, color="#2A9D8F", linestyle="--", linewidth=1, alpha=0.6)
    ax1.set_xticks(x_pos)
    ax1.set_xticklabels(names, rotation=22, ha="right", fontsize=8.5)
    ax1.set_ylabel("Gia tri (%)")
    ax1.set_title("Do nhay ban ro (thay doi 1 bit anh goc)", fontweight="bold")
    ax1.legend(fontsize=8.5)
    ax1.grid(axis="y", alpha=0.3)

    bars_t = ax2.bar(x_pos, times, color=["#457B9D", "#457B9D", "#457B9D", "#F4A261", "#E76F51", "#264653"])
    for bar, val in zip(bars_t, times):
        ax2.text(bar.get_x() + bar.get_width()/2, val + 0.3, f"{val:.2f} ms", ha="center", va="bottom", fontsize=8)
    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(names, rotation=22, ha="right", fontsize=8.5)
    ax2.set_ylabel("Thoi gian ma hoa (ms)")
    ax2.set_title("Thoi gian ma hoa trung binh (anh 256x256 RGB)", fontweight="bold")
    ax2.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(os.path.join(res_dir, "fig4_npcr_uaci_speed.png"), dpi=180, bbox_inches="tight")
    plt.close()

    # 7. Thu nghiem Tan cong: Salt & Pepper 5%, Gaussian sigma=15, Cropping 1/16 va 1/4
    attack_algos = ["AES-CBC", "AES-CTR", "Logistic-Map", "Hybrid-Chaos (De xuat)"]
    attack_rows = []
    fig, axes = plt.subplots(len(attack_algos), 4, figsize=(13.5, 11.5))

    for r_i, algo in enumerate(attack_algos):
        enc = scene_enc_map[algo]
        meta = scene_meta_map[algo]

        # 4 kich ban tan cong
        sp_enc = apply_salt_and_pepper(enc, density=0.05)
        gs_enc = apply_gaussian_noise(enc, sigma=15.0)
        cr16_enc = apply_cropping_attack(enc, ratio=0.0625)
        cr4_enc = apply_cropping_attack(enc, ratio=0.25)

        dec_sp = decrypt_with_algo(algo, sp_enc, password, meta)
        dec_gs = decrypt_with_algo(algo, gs_enc, password, meta)
        dec_cr16 = decrypt_with_algo(algo, cr16_enc, password, meta)
        dec_cr4 = decrypt_with_algo(algo, cr4_enc, password, meta)

        p_sp = compute_psnr(scene, dec_sp)
        p_gs = compute_psnr(scene, dec_gs)
        p_cr16 = compute_psnr(scene, dec_cr16)
        p_cr4 = compute_psnr(scene, dec_cr4)

        attack_rows.append({
            "Algorithm": algo,
            "PSNR_SaltPepper_5%_dB": round(p_sp, 2),
            "PSNR_Gaussian_s15_dB": round(p_gs, 2),
            "PSNR_Crop_1_16_dB": round(p_cr16, 2),
            "PSNR_Crop_1_4_dB": round(p_cr4, 2),
        })

        imgs_row = [
            (dec_sp, f"{algo}\nSalt&Pepper 5% ({p_sp:.1f} dB)"),
            (dec_gs, f"{algo}\nGaussian s=15 ({p_gs:.1f} dB)"),
            (dec_cr16, f"{algo}\nCat 1/16 ({p_cr16:.1f} dB)"),
            (dec_cr4, f"{algo}\nCat 1/4 ({p_cr4:.1f} dB)"),
        ]
        for c_i, (im_show, lbl) in enumerate(imgs_row):
            axes[r_i, c_i].imshow(cv2.cvtColor(im_show, cv2.COLOR_BGR2RGB))
            axes[r_i, c_i].set_title(lbl, fontsize=8.5, fontweight="bold")
            axes[r_i, c_i].axis("off")

    plt.suptitle("Kha nang chiu nhieu va cat anh khi giai ma giua cac thuat toan", fontsize=12, fontweight="bold")
    plt.tight_layout()
    plt.savefig(os.path.join(res_dir, "fig5_attack_resilience.png"), dpi=180, bbox_inches="tight")
    plt.close()

    with open(os.path.join(res_dir, "attack_summary.csv"), "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(attack_rows[0].keys()))
        writer.writeheader()
        writer.writerows(attack_rows)

    # 8. Thu nghiem Nang cao: Video Encryption & Selective ROI Encryption
    enc_vid_path = os.path.join(res_dir, "encrypted_video.avi")
    dec_vid_path = os.path.join(res_dir, "decrypted_video.avi")
    vid_meta_path = os.path.join(res_dir, "video_meta.pkl")

    vid_enc_info = encrypt_video(video_path, enc_vid_path, vid_meta_path, algorithm="AES-CTR", password=password, max_frames=20)
    vid_dec_info = decrypt_video(enc_vid_path, vid_meta_path, dec_vid_path, password=password)

    # Selective ROI tren anh Penguin (vung dau + mat)
    t0 = time.perf_counter()
    sel_enc, sel_meta = encrypt_selective_roi(penguin, password, algorithm="Hybrid-Chaos (De xuat)".split()[0].upper().replace("-", "_"), boxes=[(76, 20, 104, 96)])
    t_sel_ms = (time.perf_counter() - t0) * 1000.0
    sel_dec = decrypt_selective_roi(sel_enc, password, sel_meta)
    sel_mse = compute_mse(penguin, sel_dec)

    # Ve minh hoa Selective ROI
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.6))
    axes[0].imshow(cv2.cvtColor(penguin, cv2.COLOR_BGR2RGB))
    axes[0].set_title("Anh goc", fontsize=10, fontweight="bold")
    axes[0].axis("off")
    axes[1].imshow(cv2.cvtColor(sel_enc, cv2.COLOR_BGR2RGB))
    axes[1].set_title(f"Ma hoa chon loc ROI ({sel_meta['encrypted_area_ratio']*100:.1f}% dien tich)\nThoi gian = {t_sel_ms:.2f} ms", fontsize=9.5, fontweight="bold")
    axes[1].axis("off")
    axes[2].imshow(cv2.cvtColor(sel_dec, cv2.COLOR_BGR2RGB))
    axes[2].set_title(f"Giai ma khoi phuc (MSE = {sel_mse:.1f})", fontsize=10, fontweight="bold", color="#0B6E4F")
    axes[2].axis("off")
    plt.suptitle("Minh hoa Ma hoa chon loc vung nhay cam (Selective ROI - Hybrid Chaos)", fontsize=11.5, fontweight="bold")
    plt.tight_layout()
    plt.savefig(os.path.join(res_dir, "fig6_selective_roi.png"), dpi=180, bbox_inches="tight")
    plt.close()

    print("=== HOAN TAT THUC NGHIEM ===")
    print(f"Anh goc Scene: Entropy={orig_ent:.5f}, Chi2={orig_chi2:.2f}, Corr={orig_corr}")
    for r in summary_rows:
        print(r)
    print("--- Attack Summary ---")
    for r in attack_rows:
        print(r)
    print(f"--- Video AES-CTR (20 frames): Enc={vid_enc_info['elapsed_sec']*1000:.1f}ms ({vid_enc_info['fps_throughput']:.1f} FPS), Dec={vid_dec_info['elapsed_sec']*1000:.1f}ms")
    print(f"--- Selective ROI: Area={sel_meta['encrypted_area_ratio']*100:.1f}%, Time={t_sel_ms:.2f}ms, MSE={sel_mse}")
    return summary_rows, attack_rows, vid_enc_info, vid_dec_info, t_sel_ms, sel_meta


if __name__ == "__main__":
    run_all_experiments(".")
