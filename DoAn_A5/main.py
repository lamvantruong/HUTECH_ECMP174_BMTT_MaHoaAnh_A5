"""
Module: main.py
Phu trach: Tran Lai Gia Khanh (MSSV: 2410060403) & Lam Van Truong (MSSV: 2410060447)
Mo ta: Giao dien do hoa (Desktop GUI) bang Tkinter tich hop day du:
  - Chon anh, chon thuat toan (AES-ECB, AES-CBC, AES-CTR, Logistic-Map, Arnold+Logistic, Hybrid-Chaos)
  - Ma hoa, giai ma, hien thi truc quan anh goc / ma hoa / giai ma
  - Tinh va hien thi bang chi so: MSE, PSNR, Entropy, Tuong quan H/V/D, NPCR, UACI, Thoi gian
  - Mo phong tan cong (1-bit key, Salt & Pepper, Gaussian, Cropping 1/16 & 1/4)
  - Ma hoa chon loc vung ROI (Selective Encryption) va chay bo thuc nghiem toan dien.
"""

import os
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import cv2
import numpy as np
from PIL import Image, ImageTk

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
    compute_adjacent_correlation,
    compute_npcr_uaci,
    flip_one_bit_image,
    flip_one_bit_bytes,
    flip_one_bit_password,
    apply_salt_and_pepper,
    apply_gaussian_noise,
    apply_cropping_attack,
)
from video_selective import encrypt_selective_roi, decrypt_selective_roi
from experiments import run_all_experiments, create_ecb_penguin_image, create_natural_scene_image


ALGORITHMS = [
    "AES-ECB",
    "AES-CBC",
    "AES-CTR",
    "Logistic-Map",
    "Arnold+Logistic",
    "Hybrid-Chaos (De xuat)",
]


class ImageCryptoApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("ECMP174 - Cong cu Ma hoa Anh & Video (AES vs Chaos) - Nhom A5 HUTECH")
        self.root.geometry("1220x780")
        self.root.configure(bg="#F4F6F9")

        self.orig_img = None
        self.enc_img = None
        self.dec_img = None
        self.current_meta = None
        self.current_algo = None
        self._photo_refs = {}

        self._build_ui()

    def _build_ui(self):
        # Header
        header = tk.Frame(self.root, bg="#1D3557", height=58)
        header.pack(fill=tk.X)
        tk.Label(
            header,
            text="HE THONG MA HOA ANH & VIDEO: SO SANH AES (ECB, CBC, CTR) VA HE HON LOAN (CHAOS)",
            bg="#1D3557", fg="white", font=("Segoe UI", 13, "bold"),
        ).pack(pady=14)

        # Control bar
        ctrl = tk.LabelFrame(self.root, text="Dieu khien & Cau hinh", bg="#F4F6F9", font=("Segoe UI", 10, "bold"))
        ctrl.pack(fill=tk.X, padx=12, pady=8)

        tk.Button(ctrl, text="Chon anh...", command=self.load_image, bg="#457B9D", fg="white", width=13).grid(row=0, column=0, padx=6, pady=6)
        tk.Button(ctrl, text="Anh Penguin mau", command=self.load_penguin_sample, bg="#2A9D8F", fg="white", width=15).grid(row=0, column=1, padx=6, pady=6)

        tk.Label(ctrl, text="Thuat toan:", bg="#F4F6F9").grid(row=0, column=2, padx=(12, 4))
        self.algo_var = tk.StringVar(value=ALGORITHMS[5])
        ttk.Combobox(ctrl, textvariable=self.algo_var, values=ALGORITHMS, state="readonly", width=22).grid(row=0, column=3, padx=4)

        tk.Label(ctrl, text="Mat khau:", bg="#F4F6F9").grid(row=0, column=4, padx=(12, 4))
        self.pass_var = tk.StringVar(value="HUTECH_ECMP174_GroupA5")
        tk.Entry(ctrl, textvariable=self.pass_var, width=22).grid(row=0, column=5, padx=4)

        tk.Button(ctrl, text="Ma hoa", command=self.do_encrypt, bg="#1D3557", fg="white", width=11).grid(row=0, column=6, padx=6)
        tk.Button(ctrl, text="Giai ma", command=self.do_decrypt, bg="#2A9D8F", fg="white", width=11).grid(row=0, column=7, padx=6)
        tk.Button(ctrl, text="Ma hoa ROI", command=self.do_selective_roi, bg="#E76F51", fg="white", width=12).grid(row=0, column=8, padx=6)

        # Row 2: Attack & Benchmark
        tk.Label(ctrl, text="Mo phong tan cong:", bg="#F4F6F9").grid(row=1, column=0, padx=6, pady=6, sticky="w")
        self.attack_var = tk.StringVar(value="Dao 1 bit khoa")
        attacks = ["Dao 1 bit khoa", "Nhieu Salt & Pepper (5%)", "Nhieu Gaussian (s=15)", "Cat anh 1/16", "Cat anh 1/4"]
        ttk.Combobox(ctrl, textvariable=self.attack_var, values=attacks, state="readonly", width=24).grid(row=1, column=1, columnspan=2, padx=4, sticky="w")
        tk.Button(ctrl, text="Chay tan cong & Giai ma", command=self.do_attack, bg="#C1121F", fg="white", width=22).grid(row=1, column=3, columnspan=2, padx=6)
        tk.Button(ctrl, text="Chay Full Benchmark + Xuat CSV/PNG", command=self.do_full_benchmark, bg="#264653", fg="white", width=32).grid(row=1, column=5, columnspan=3, padx=6)
        tk.Button(ctrl, text="Luu anh ket qua", command=self.save_result, bg="#6C757D", fg="white", width=14).grid(row=1, column=8, padx=6)

        # Image display panels
        img_frame = tk.Frame(self.root, bg="#F4F6F9")
        img_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=6)

        self.panels = {}
        for idx, (key, title) in enumerate([("orig", "1. Anh goc"), ("enc", "2. Anh ma hoa"), ("dec", "3. Anh giai ma / Sau tan cong")]):
            box = tk.LabelFrame(img_frame, text=title, bg="white", font=("Segoe UI", 10, "bold"))
            box.grid(row=0, column=idx, padx=6, sticky="nsew")
            img_frame.columnconfigure(idx, weight=1)
            img_frame.rowconfigure(0, weight=1)
            lbl = tk.Label(box, text="Chua co anh", bg="#ECEFF4", width=42, height=19)
            lbl.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
            self.panels[key] = lbl

        # Metrics log panel
        log_frame = tk.LabelFrame(self.root, text="Ket qua dinh luong (MSE, PSNR, Entropy, Tuong quan, NPCR, UACI, Thoi gian)", bg="#F4F6F9", font=("Segoe UI", 10, "bold"))
        log_frame.pack(fill=tk.X, padx=12, pady=(4, 10))
        self.log_text = tk.Text(log_frame, height=9, font=("Consolas", 10), bg="#FFFFFF", fg="#1D3557")
        self.log_text.pack(fill=tk.X, padx=6, pady=6)

    def _show_image(self, key: str, bgr_img: np.ndarray):
        rgb = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(rgb)
        pil_img.thumbnail((340, 320))
        photo = ImageTk.PhotoImage(pil_img)
        self._photo_refs[key] = photo
        self.panels[key].configure(image=photo, text="")

    def _log(self, msg: str):
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)

    def load_image(self):
        path = filedialog.askopenfilename(filetypes=[("Image files", "*.png *.jpg *.jpeg *.bmp")])
        if not path:
            return
        img = cv2.imread(path)
        if img is None:
            messagebox.showerror("Loi", "Khong the doc tep anh da chon.")
            return
        self.orig_img = img
        self._show_image("orig", img)
        ent = compute_entropy(img)
        corr = compute_adjacent_correlation(img)
        self._log(f"[Tai anh] {os.path.basename(path)} | Kich thuoc: {img.shape} | Entropy={ent:.4f} | Corr_H={corr['horizontal']:.4f}")

    def load_penguin_sample(self):
        os.makedirs("images", exist_ok=True)
        img = create_ecb_penguin_image("images/ecb_penguin.png", size=256)
        self.orig_img = img
        self._show_image("orig", img)
        self._log("[Tai anh mau] ecb_penguin.png (256x256x3) da san sang de minh hoa hieu ung ECB Penguin.")

    def do_encrypt(self):
        if self.orig_img is None:
            messagebox.showwarning("Canh bao", "Vui long chon anh truoc khi ma hoa.")
            return
        algo = self.algo_var.get()
        pwd = self.pass_var.get().strip()
        if not pwd:
            messagebox.showwarning("Canh bao", "Mat khau khong duoc de trong.")
            return

        t0 = time.perf_counter()
        if algo.startswith("AES-"):
            key = derive_aes_key(pwd, 256)
            enc, meta = encrypt_image_aes(self.orig_img, key, mode=algo.split("-")[1])
        elif algo == "Logistic-Map":
            enc, meta = encrypt_image_logistic(self.orig_img, pwd)
        elif algo == "Arnold+Logistic":
            enc, meta = encrypt_image_arnold_logistic(self.orig_img, pwd, arnold_rounds=3)
        else:
            enc, meta = encrypt_image_hybrid_chaos(self.orig_img, pwd, arnold_rounds=3)
        dt_ms = (time.perf_counter() - t0) * 1000.0

        self.enc_img = enc
        self.current_meta = meta
        self.current_algo = algo
        self._show_image("enc", enc)

        # Tinh chi so nhanh
        ent = compute_entropy(enc)
        corr = compute_adjacent_correlation(enc)
        flipped = flip_one_bit_image(self.orig_img, self.orig_img.shape[0] // 2, self.orig_img.shape[1] // 2)
        if algo.startswith("AES-"):
            key = derive_aes_key(pwd, 256)
            enc2, _ = encrypt_image_aes(flipped, key, mode=algo.split("-")[1], iv_or_nonce=meta["iv_or_nonce"])
        elif algo == "Logistic-Map":
            enc2, _ = encrypt_image_logistic(flipped, pwd)
        elif algo == "Arnold+Logistic":
            enc2, _ = encrypt_image_arnold_logistic(flipped, pwd, arnold_rounds=3)
        else:
            enc2, _ = encrypt_image_hybrid_chaos(flipped, pwd, arnold_rounds=3)
        npcr, uaci = compute_npcr_uaci(enc, enc2)

        self._log(
            f"[Ma hoa - {algo}] Time={dt_ms:.2f}ms | Entropy={ent:.5f} | "
            f"Corr(H/V/D)=({corr['horizontal']:.4f}/{corr['vertical']:.4f}/{corr['diagonal']:.4f}) | "
            f"NPCR={npcr:.2f}% | UACI={uaci:.2f}%"
        )

    def do_decrypt(self):
        if self.enc_img is None or self.current_meta is None:
            messagebox.showwarning("Canh bao", "Chua co anh ma hoa de giai ma.")
            return
        algo = self.current_algo
        pwd = self.pass_var.get().strip()
        t0 = time.perf_counter()
        if algo.startswith("AES-"):
            key = derive_aes_key(pwd, 256)
            dec = decrypt_image_aes(self.enc_img, key, self.current_meta, strict_unpad=False)
        elif algo == "Logistic-Map":
            dec = decrypt_image_logistic(self.enc_img, pwd, self.current_meta)
        elif algo == "Arnold+Logistic":
            dec = decrypt_image_arnold_logistic(self.enc_img, pwd, self.current_meta)
        else:
            dec = decrypt_image_hybrid_chaos(self.enc_img, pwd, self.current_meta)
        dt_ms = (time.perf_counter() - t0) * 1000.0

        self.dec_img = dec
        self._show_image("dec", dec)
        mse = compute_mse(self.orig_img, dec)
        psnr = compute_psnr(self.orig_img, dec)
        psnr_str = "inf" if np.isinf(psnr) else f"{psnr:.2f} dB"
        self._log(f"[Giai ma - {algo}] Time={dt_ms:.2f}ms | MSE={mse:.6f} | PSNR={psnr_str}")

    def do_selective_roi(self):
        if self.orig_img is None:
            messagebox.showwarning("Canh bao", "Vui long chon anh truoc.")
            return
        pwd = self.pass_var.get().strip()
        t0 = time.perf_counter()
        enc, meta = encrypt_selective_roi(self.orig_img, pwd, algorithm="HYBRID_CHAOS")
        dt_ms = (time.perf_counter() - t0) * 1000.0
        dec = decrypt_selective_roi(enc, pwd, meta)
        mse = compute_mse(self.orig_img, dec)
        self.enc_img = enc
        self.dec_img = dec
        self._show_image("enc", enc)
        self._show_image("dec", dec)
        self._log(
            f"[Selective ROI - Hybrid-Chaos] Dien tich ma hoa={meta['encrypted_area_ratio']*100:.1f}% | "
            f"Time={dt_ms:.2f}ms | Giai ma MSE={mse:.6f}"
        )

    def do_attack(self):
        if self.enc_img is None or self.current_meta is None:
            messagebox.showwarning("Canh bao", "Vui long ma hoa anh truoc khi mo phong tan cong.")
            return
        atk = self.attack_var.get()
        algo = self.current_algo
        pwd = self.pass_var.get().strip()

        target = self.enc_img.copy()
        use_pwd = pwd
        raw_key_override = None

        if atk == "Dao 1 bit khoa":
            if algo.startswith("AES-"):
                raw_key_override = flip_one_bit_bytes(derive_aes_key(pwd, 256), 0)
            else:
                use_pwd = flip_one_bit_password(pwd)
        elif atk == "Nhieu Salt & Pepper (5%)":
            target = apply_salt_and_pepper(target, density=0.05)
        elif atk == "Nhieu Gaussian (s=15)":
            target = apply_gaussian_noise(target, sigma=15.0)
        elif atk == "Cat anh 1/16":
            target = apply_cropping_attack(target, ratio=0.0625)
        elif atk == "Cat anh 1/4":
            target = apply_cropping_attack(target, ratio=0.25)

        if algo.startswith("AES-"):
            key = raw_key_override if raw_key_override is not None else derive_aes_key(use_pwd, 256)
            dec = decrypt_image_aes(target, key, self.current_meta, strict_unpad=False)
        elif algo == "Logistic-Map":
            dec = decrypt_image_logistic(target, use_pwd, self.current_meta)
        elif algo == "Arnold+Logistic":
            dec = decrypt_image_arnold_logistic(target, use_pwd, self.current_meta)
        else:
            dec = decrypt_image_hybrid_chaos(target, use_pwd, self.current_meta)

        self.dec_img = dec
        self._show_image("dec", dec)
        psnr = compute_psnr(self.orig_img, dec)
        mse = compute_mse(self.orig_img, dec)
        self._log(f"[Tan cong: {atk} | {algo}] Sau giai ma: MSE={mse:.2f} | PSNR={psnr:.2f} dB")

    def do_full_benchmark(self):
        self._log("[Benchmark] Dang chay toan bo thuc nghiem, xin cho vai giay...")
        self.root.update()
        run_all_experiments(".")
        self._log("[Benchmark] Hoan tat! Da xuat bang CSV va 6 bieu do PNG trong thu muc results/.")
        messagebox.showinfo("Hoan tat", "Da chay xong bo thuc nghiem va luu ket qua trong thu muc results/.")

    def save_result(self):
        if self.enc_img is None:
            messagebox.showwarning("Canh bao", "Chua co anh ma hoa de luu.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG image", "*.png")])
        if path:
            cv2.imwrite(path, self.enc_img)
            self._log(f"[Luu file] Da luu anh ma hoa tai: {path}")


if __name__ == "__main__":
    root = tk.Tk()
    app = ImageCryptoApp(root)
    root.mainloop()
