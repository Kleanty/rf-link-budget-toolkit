# -*- coding: utf-8 -*-
"""
rf_engine.py
============
Link Budget ve LoRa (Spreading Factor) hava-zamanı / bant genişliği hesap
motoru. Bu modül saf Python fonksiyonlarından oluşur (Tkinter'a bağımlı
değildir), böylece GUI olmadan da test edilip GitHub'da bağımsız kullanılabilir.

Referanslar:
- Free Space Path Loss (FSPL): ITU-R P.525 / Friis Transmission Equation
- LoRa Time on Air formülü: Semtech AN1200.13 "LoRa Modem Design Guide"
- LoRa SNR eşik değerleri: Semtech SX1276/78 datasheet, Tablo "Sensitivity"
- Termal gürültü tabanı: Johnson-Nyquist, N0 = -174 dBm/Hz @ 290K
"""

import math

# ---------------------------------------------------------------------------
# 1) LINK BUDGET (genel RF link, mikrodalga / telsiz / uydu vb.)
# ---------------------------------------------------------------------------

C_LIGHT = 299792458.0  # m/s


def fspl_db(distance_km: float, freq_mhz: float) -> float:
    """Serbest uzay yol kaybı (Free Space Path Loss).

    FSPL(dB) = 32.44 + 20*log10(d_km) + 20*log10(f_MHz)
    (Friis denkleminin km / MHz cinsinden pratik formu)
    """
    if distance_km <= 0:
        raise ValueError("Mesafe 0'dan büyük olmalı.")
    if freq_mhz <= 0:
        raise ValueError("Frekans 0'dan büyük olmalı.")
    return 32.44 + 20.0 * math.log10(distance_km) + 20.0 * math.log10(freq_mhz)


def calculate_link_budget(
    tx_power_dbm: float,
    tx_cable_loss_db: float,
    tx_antenna_gain_dbi: float,
    distance_km: float,
    freq_mhz: float,
    extra_path_loss_db: float,
    rx_antenna_gain_dbi: float,
    rx_cable_loss_db: float,
    rx_sensitivity_dbm: float,
    fade_margin_db: float = 0.0,
) -> dict:
    """Uçtan uca link budget hesabı.

    EIRP        = Ptx - Ltx_cable + Gtx
    Path Loss   = FSPL + ekstra kayıplar (yağmur, difraksiyon, bina penetrasyonu...)
    RSL         = EIRP - PathLoss + Grx - Lrx_cable
    Link Margin = RSL - Sensitivity - FadeMargin(ilave güvenlik payı olarak talep edilen)

    Not: fade_margin_db burada "gerekli" bir pay olarak sonuç tablosunda ayrıca
    gösterilir; kullanıcı bunu path loss'a değil, sonuç değerlendirmesine dahil
    edebilsin diye ayrı tutulur.
    """
    fspl = fspl_db(distance_km, freq_mhz)
    total_path_loss = fspl + extra_path_loss_db

    eirp = tx_power_dbm - tx_cable_loss_db + tx_antenna_gain_dbi
    rsl = eirp - total_path_loss + rx_antenna_gain_dbi - rx_cable_loss_db
    raw_margin = rsl - rx_sensitivity_dbm
    net_margin = raw_margin - fade_margin_db

    if net_margin >= 10:
        status = "GÜÇLÜ (Robust)"
    elif net_margin >= 3:
        status = "YETERLİ (Marjinal-üstü)"
    elif net_margin >= 0:
        status = "SINIRDA (Risk var)"
    else:
        status = "BAŞARISIZ (Link kurulamaz)"

    return {
        "fspl_db": fspl,
        "total_path_loss_db": total_path_loss,
        "eirp_dbm": eirp,
        "rsl_dbm": rsl,
        "raw_margin_db": raw_margin,
        "net_margin_db": net_margin,
        "status": status,
    }


# ---------------------------------------------------------------------------
# 2) LoRa / Spreading Factor - Bant genişliği & Time on Air (ToA) analizi
# ---------------------------------------------------------------------------

# Coding Rate -> CR index eşlemesi (4/(4+CR))
CR_INDEX = {"4/5": 1, "4/6": 2, "4/7": 3, "4/8": 4}

# SX127x ailesi için tipik demodülasyon SNR eşikleri (dB), BW'den bağımsız
# yaklaşık kabul edilir (Semtech datasheet, Table "Receiver Sensitivity")
LORA_SNR_THRESHOLD_DB = {
    6: -5.0,
    7: -7.5,
    8: -10.0,
    9: -12.5,
    10: -15.0,
    11: -17.5,
    12: -20.0,
}

# Bölgesel düzenleyici duty-cycle örnekleri (bilgilendirme amaçlı)
REGIONAL_DUTY_CYCLE = {
    "EU868 (%1)": 0.01,
    "EU868 (%0.1, g3 alt bant)": 0.001,
    "EU868 (%10, SF7 alt bant g4)": 0.10,
    "Serbest / Duty-cycle yok (US915 vb.)": 1.0,
}


def lora_symbol_time_s(sf: int, bw_hz: float) -> float:
    """Sembol süresi: Ts = 2^SF / BW"""
    return (2 ** sf) / bw_hz


def lora_time_on_air(
    sf: int,
    bw_khz: float,
    coding_rate: str,
    payload_bytes: int,
    preamble_symbols: int = 8,
    explicit_header: bool = True,
    crc_enabled: bool = True,
    low_data_rate_optimize: str = "auto",
) -> dict:
    """LoRa paketi için Time-on-Air (havada kalış süresi) hesabı.

    Formül (Semtech AN1200.13):
        Ts = 2^SF / BW
        Rs = 1 / Ts
        DE = 1  (Low Data Rate Optimization) eğer Ts >= 16 ms ise, aksi halde 0
        H  = 0 (explicit header açık) / 1 (implicit header - header kapalı)
        CRC = 1 (açık) / 0 (kapalı)

        n_payload = 8 + max( ceil( (8*PL - 4*SF + 28 + 16*CRC - 20*H) /
                                     (4*(SF - 2*DE)) ) * (CR + 4), 0 )

        T_preamble = (n_preamble + 4.25) * Ts
        T_payload  = n_payload * Ts
        ToA        = T_preamble + T_payload

        Rb (bit rate) = SF * ( 4 / (4+CR) ) * ( BW / 2^SF )
    """
    if sf not in range(6, 13):
        raise ValueError("SF (Spreading Factor) 6 ile 12 arasında olmalı.")
    if coding_rate not in CR_INDEX:
        raise ValueError("Coding rate 4/5, 4/6, 4/7 veya 4/8 olmalı.")
    if payload_bytes < 0:
        raise ValueError("Payload (byte) negatif olamaz.")

    bw_hz = bw_khz * 1000.0
    cr = CR_INDEX[coding_rate]
    ts = lora_symbol_time_s(sf, bw_hz)
    rs = 1.0 / ts

    if low_data_rate_optimize == "auto":
        de = 1 if ts * 1000.0 >= 16.0 else 0
    elif low_data_rate_optimize == "on":
        de = 1
    else:
        de = 0

    h = 0 if explicit_header else 1
    crc = 1 if crc_enabled else 0

    denom = 4.0 * (sf - 2 * de)
    numerator = 8 * payload_bytes - 4 * sf + 28 + 16 * crc - 20 * h
    n_payload_symbols = 8 + max(math.ceil(numerator / denom) * (cr + 4), 0)

    t_preamble = (preamble_symbols + 4.25) * ts
    t_payload = n_payload_symbols * ts
    toa = t_preamble + t_payload

    bit_rate_bps = sf * (4.0 / (4 + cr)) * (bw_hz / (2 ** sf))

    return {
        "symbol_time_ms": ts * 1000.0,
        "symbol_rate_sps": rs,
        "low_data_rate_optimize": bool(de),
        "n_payload_symbols": n_payload_symbols,
        "t_preamble_ms": t_preamble * 1000.0,
        "t_payload_ms": t_payload * 1000.0,
        "toa_ms": toa * 1000.0,
        "bit_rate_bps": bit_rate_bps,
        "effective_throughput_bps": (payload_bytes * 8.0) / toa if toa > 0 else 0.0,
    }


def lora_sensitivity_dbm(sf: int, bw_khz: float, noise_figure_db: float = 6.0) -> float:
    """Alıcı hassasiyeti tahmini.

    Sensitivity = -174 dBm/Hz + 10*log10(BW_Hz) + NF + SNR_gerekli(SF)
    """
    bw_hz = bw_khz * 1000.0
    thermal_noise = -174.0 + 10.0 * math.log10(bw_hz)
    snr_req = LORA_SNR_THRESHOLD_DB.get(sf, -7.5)
    return thermal_noise + noise_figure_db + snr_req


def duty_cycle_capacity(toa_ms: float, duty_cycle_fraction: float):
    """Belirli bir duty-cycle kısıtında saatte gönderilebilecek max paket
    sayısı ve paketler arası zorunlu minimum bekleme süresi.
    """
    if toa_ms <= 0:
        return {"max_packets_per_hour": 0, "min_interval_s": 0.0, "max_airtime_s_per_hour": 0.0}
    max_airtime_s_per_hour = 3600.0 * duty_cycle_fraction
    max_packets_per_hour = math.floor(max_airtime_s_per_hour / (toa_ms / 1000.0))
    min_interval_s = (toa_ms / 1000.0) / duty_cycle_fraction
    return {
        "max_packets_per_hour": max_packets_per_hour,
        "min_interval_s": min_interval_s,
        "max_airtime_s_per_hour": max_airtime_s_per_hour,
    }
