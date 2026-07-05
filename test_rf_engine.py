# -*- coding: utf-8 -*-
"""
test_rf_engine.py
Bağımsız doğrulama testleri. Çalıştırmak için:
    python3 test_rf_engine.py
Herhangi bir bağımlılık gerekmez (pytest bile gerekmiyor).
"""

import math
import rf_engine as eng


def approx(a, b, tol=0.05):
    return abs(a - b) <= tol


def test_fspl():
    # 868 MHz, 1 km -> yaklaşık 91.2 dB (yaygın referans hesaplayıcılarla uyumlu)
    val = eng.fspl_db(1, 868)
    assert approx(val, 91.21, 0.1), f"FSPL hatalı: {val}"
    print("test_fspl OK ->", val)


def test_lora_toa_sf7():
    # Semtech / yaygın LoRa hesap araçlarıyla doğrulanmış referans değer:
    # SF7, BW125, CR4/5, PL=20B, explicit header, CRC on, preamble 8 -> ToA ~56.576 ms
    r = eng.lora_time_on_air(7, 125, "4/5", 20)
    assert approx(r["toa_ms"], 56.576, 0.01), f"ToA hatalı: {r['toa_ms']}"
    assert r["n_payload_symbols"] == 43
    print("test_lora_toa_sf7 OK ->", r["toa_ms"], "ms")


def test_lora_toa_sf12_low_data_rate_optimize():
    r = eng.lora_time_on_air(12, 125, "4/5", 20)
    # SF12/BW125 -> Ts=32.768ms >= 16ms eşiği -> DE otomatik aktif olmalı
    assert r["low_data_rate_optimize"] is True
    assert r["toa_ms"] > 1000  # SF12'de paket süresi saniyeler mertebesinde
    print("test_lora_toa_sf12 OK ->", r["toa_ms"], "ms, DE=", r["low_data_rate_optimize"])


def test_lora_sensitivity_improves_with_sf():
    # SF arttıkça (7->12) işleme kazancı artar, hassasiyet daha negatif (daha iyi) olmalı
    s7 = eng.lora_sensitivity_dbm(7, 125)
    s12 = eng.lora_sensitivity_dbm(12, 125)
    assert s12 < s7, "SF12 hassasiyeti SF7'den daha iyi (daha negatif) olmalı"
    print("test_lora_sensitivity OK -> SF7:", s7, "SF12:", s12)


def test_link_budget_margin_sign():
    # Çok uzak mesafede link başarısız olmalı (negatif margin)
    far = eng.calculate_link_budget(
        tx_power_dbm=14, tx_cable_loss_db=0.5, tx_antenna_gain_dbi=2.15,
        distance_km=500, freq_mhz=868, extra_path_loss_db=0,
        rx_antenna_gain_dbi=2.15, rx_cable_loss_db=0.5,
        rx_sensitivity_dbm=-124.5, fade_margin_db=10,
    )
    assert far["net_margin_db"] < 0
    assert "BAŞARISIZ" in far["status"]

    near = eng.calculate_link_budget(
        tx_power_dbm=14, tx_cable_loss_db=0.5, tx_antenna_gain_dbi=2.15,
        distance_km=1, freq_mhz=868, extra_path_loss_db=0,
        rx_antenna_gain_dbi=2.15, rx_cable_loss_db=0.5,
        rx_sensitivity_dbm=-124.5, fade_margin_db=10,
    )
    assert near["net_margin_db"] > 0
    print("test_link_budget_margin_sign OK -> far:", far["net_margin_db"], "near:", near["net_margin_db"])


def test_duty_cycle_capacity():
    cap = eng.duty_cycle_capacity(56.576, 0.01)  # EU868 %1
    assert cap["max_packets_per_hour"] > 0
    assert approx(cap["min_interval_s"], 5.6576, 0.01)
    print("test_duty_cycle_capacity OK ->", cap)


if __name__ == "__main__":
    tests = [
        test_fspl,
        test_lora_toa_sf7,
        test_lora_toa_sf12_low_data_rate_optimize,
        test_lora_sensitivity_improves_with_sf,
        test_link_budget_margin_sign,
        test_duty_cycle_capacity,
    ]
    failed = 0
    for t in tests:
        try:
            t()
        except AssertionError as e:
            failed += 1
            print(f"[BAŞARISIZ] {t.__name__}: {e}")
    if failed:
        print(f"\n{failed} test başarısız oldu.")
        raise SystemExit(1)
    print("\nTüm testler başarılı.")
