"""
Module: tests/test_suite.py
Kiem thu tu dong (Unit Tests & QC) cho toan bo du an DoAn_A5.
"""

import os
import sys
import unittest
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from aes_cipher import derive_aes_key, encrypt_image_aes, decrypt_image_aes
from chaos_cipher import (
    arnold_cat_scramble,
    arnold_cat_unscramble,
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
    compute_npcr_uaci,
    flip_one_bit_image,
    flip_one_bit_password,
    flip_one_bit_bytes,
    apply_salt_and_pepper,
    apply_cropping_attack,
)
from video_selective import encrypt_selective_roi, decrypt_selective_roi


class TestImageVideoEncryption(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(123)
        # Anh chu nhat khong vuong (de kiem thu tinh tong quat cua Arnold Cat Map va Padding AES)
        self.rect_img = rng.integers(0, 256, size=(96, 128, 3), dtype=np.uint8)
        self.gray_img = rng.integers(0, 256, size=(64, 64), dtype=np.uint8)
        self.password = "HUTECH_ECMP174_TestKey!"

    def test_aes_ecb_cbc_ctr_lossless(self):
        key = derive_aes_key(self.password, 256)
        for mode in ("ECB", "CBC", "CTR"):
            for img in (self.rect_img, self.gray_img):
                enc, meta = encrypt_image_aes(img, key, mode=mode)
                dec = decrypt_image_aes(enc, key, meta, strict_unpad=True)
                self.assertEqual(compute_mse(img, dec), 0.0, f"AES-{mode} MSE phai bang 0")
                self.assertTrue(np.isinf(compute_psnr(img, dec)), f"AES-{mode} PSNR phai bang inf")

    def test_arnold_cat_map_rectangular_invertible(self):
        scrambled = arnold_cat_scramble(self.rect_img, p=5, q=7, iterations=4)
        recovered = arnold_cat_unscramble(scrambled, p=5, q=7, iterations=4)
        self.assertEqual(compute_mse(self.rect_img, recovered), 0.0)

    def test_chaos_algorithms_lossless(self):
        # Logistic Map
        enc1, m1 = encrypt_image_logistic(self.rect_img, self.password)
        dec1 = decrypt_image_logistic(enc1, self.password, m1)
        self.assertEqual(compute_mse(self.rect_img, dec1), 0.0)

        # Arnold + Logistic
        enc2, m2 = encrypt_image_arnold_logistic(self.rect_img, self.password, arnold_rounds=3)
        dec2 = decrypt_image_arnold_logistic(enc2, self.password, m2)
        self.assertEqual(compute_mse(self.rect_img, dec2), 0.0)

        # Hybrid Chaos (De xuat)
        enc3, m3 = encrypt_image_hybrid_chaos(self.rect_img, self.password, arnold_rounds=3)
        dec3 = decrypt_image_hybrid_chaos(enc3, self.password, m3)
        self.assertEqual(compute_mse(self.rect_img, dec3), 0.0)
        self.assertTrue(np.isinf(compute_psnr(self.rect_img, dec3)))

    def test_hybrid_chaos_differential_avalanche(self):
        """Kiem chung Hybrid Chaos dat NPCR > 99% va UACI trong [32%, 35%] khi thay doi 1 bit anh goc."""
        img_mod = flip_one_bit_image(self.rect_img, row=95, col=127)  # doi 1 bit o goc cuoi cung
        c1, _ = encrypt_image_hybrid_chaos(self.rect_img, self.password)
        c2, _ = encrypt_image_hybrid_chaos(img_mod, self.password)
        npcr, uaci = compute_npcr_uaci(c1, c2)
        self.assertGreater(npcr, 99.0, f"NPCR qua thap: {npcr}")
        self.assertGreater(uaci, 32.0, f"UACI qua thap: {uaci}")
        self.assertLess(uaci, 35.0, f"UACI qua cao: {uaci}")

    def test_key_sensitivity_wrong_key_fails(self):
        enc, meta = encrypt_image_hybrid_chaos(self.rect_img, self.password)
        wrong_pwd = flip_one_bit_password(self.password)
        dec_wrong = decrypt_image_hybrid_chaos(enc, wrong_pwd, meta)
        self.assertGreater(compute_mse(self.rect_img, dec_wrong), 5000.0)
        self.assertGreater(compute_entropy(enc), 7.95)

    def test_selective_roi_lossless(self):
        enc, meta = encrypt_selective_roi(self.rect_img, self.password, algorithm="HYBRID_CHAOS", boxes=[(10, 10, 40, 40)])
        dec = decrypt_selective_roi(enc, self.password, meta)
        self.assertEqual(compute_mse(self.rect_img, dec), 0.0)

    def test_edge_cases(self):
        with self.assertRaises(ValueError):
            derive_aes_key("")
        with self.assertRaises(ValueError):
            encrypt_image_aes(np.array([], dtype=np.uint8), derive_aes_key("abc"), mode="CBC")
        with self.assertRaises(ValueError):
            encrypt_image_hybrid_chaos(np.array([], dtype=np.uint8), "abc")


if __name__ == "__main__":
    unittest.main(verbosity=2)
