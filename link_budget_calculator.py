# -*- coding: utf-8 -*-
"""
Link Budget & LoRa Bant Genişliği Hesaplayıcı
================================================
RF sistem mühendisleri için iki sekmeli masaüstü aracı:

  Sekme 1 - Link Budget       : EIRP, FSPL, RSL, Link Margin hesabı
  Sekme 2 - LoRa / SF Analizi : Spreading Factor'e göre Time-on-Air,
                                 bit hızı, gerekli bant genişliği,
                                 alıcı hassasiyeti ve duty-cycle kapasitesi

Bağımlılık yok; sadece Python standart kütüphanesi (tkinter) kullanılır.
Hesap motoru rf_engine.py içindedir (GUI'den bağımsız test edilebilir).

Yazar: (repo sahibi)
Lisans: MIT
"""

import tkinter as tk
from tkinter import ttk, messagebox

import rf_engine as eng

APP_TITLE = "Link Budget & LoRa Bant Genişliği Hesaplayıcı"
BG = "#f4f6f8"
ACCENT = "#1f4e79"
OK_COLOR = "#1b7a3d"
WARN_COLOR = "#b8860b"
FAIL_COLOR = "#b02a2a"


def _float(entry: tk.Entry, name: str, default=None) -> float:
    txt = entry.get().strip().replace(",", ".")
    if txt == "" and default is not None:
        return default
    try:
        return float(txt)
    except ValueError:
        raise ValueError(f"'{name}' alanı geçerli bir sayı olmalı. Girilen: '{txt}'")


def _int(entry: tk.Entry, name: str, default=None) -> int:
    txt = entry.get().strip()
    if txt == "" and default is not None:
        return default
    try:
        return int(float(txt))
    except ValueError:
        raise ValueError(f"'{name}' alanı geçerli bir tam sayı olmalı. Girilen: '{txt}'")


class LabeledEntry(ttk.Frame):
    """Etiket + giriş kutusu + birim etiketini bir satırda gruplayan yardımcı widget."""

    def __init__(self, parent, label, default="", unit="", width=12):
        super().__init__(parent)
        ttk.Label(self, text=label, width=30, anchor="w").grid(row=0, column=0, sticky="w", padx=(0, 4), pady=3)
        self.var = tk.StringVar(value=str(default))
        self.entry = ttk.Entry(self, textvariable=self.var, width=width, justify="right")
        self.entry.grid(row=0, column=1, sticky="e", pady=3)
        if unit:
            ttk.Label(self, text=unit, width=8, anchor="w").grid(row=0, column=2, sticky="w", padx=(4, 0), pady=3)

    def get(self):
        return self.entry


class LinkBudgetTab(ttk.Frame):
    """Sekme 1: Genel RF link budget (FSPL tabanlı)."""

    def __init__(self, parent, app):
        super().__init__(parent, padding=14)
        self.app = app
        self._build()

    def _build(self):
        # --- Sol taraf: girişler ---
        left = ttk.Frame(self)
        left.grid(row=0, column=0, sticky="n", padx=(0, 16))

        tx_frame = ttk.LabelFrame(left, text="Verici (TX)", padding=10)
        tx_frame.pack(fill="x", pady=(0, 10))
        self.tx_power = LabeledEntry(tx_frame, "TX Çıkış Gücü", 14, "dBm")
        self.tx_power.pack(fill="x")
        self.tx_cable = LabeledEntry(tx_frame, "TX Kablo/Konektör Kaybı", 0.5, "dB")
        self.tx_cable.pack(fill="x")
        self.tx_gain = LabeledEntry(tx_frame, "TX Anten Kazancı", 2.15, "dBi")
        self.tx_gain.pack(fill="x")

        path_frame = ttk.LabelFrame(left, text="Ortam / Yayılım Yolu", padding=10)
        path_frame.pack(fill="x", pady=(0, 10))
        self.freq = LabeledEntry(path_frame, "Frekans", 868, "MHz")
        self.freq.pack(fill="x")
        self.distance = LabeledEntry(path_frame, "Mesafe", 2.0, "km")
        self.distance.pack(fill="x")
        self.extra_loss = LabeledEntry(path_frame, "Ek Kayıplar (yağmur/bina/NLOS)", 5.0, "dB")
        self.extra_loss.pack(fill="x")
        self.fade_margin = LabeledEntry(path_frame, "İstenen Fade Margin", 10.0, "dB")
        self.fade_margin.pack(fill="x")

        rx_frame = ttk.LabelFrame(left, text="Alıcı (RX)", padding=10)
        rx_frame.pack(fill="x", pady=(0, 10))
        self.rx_gain = LabeledEntry(rx_frame, "RX Anten Kazancı", 2.15, "dBi")
        self.rx_gain.pack(fill="x")
        self.rx_cable = LabeledEntry(rx_frame, "RX Kablo/Konektör Kaybı", 0.5, "dB")
        self.rx_cable.pack(fill="x")
        self.rx_sens = LabeledEntry(rx_frame, "RX Hassasiyeti (Sensitivity)", -124.5, "dBm")
        self.rx_sens.pack(fill="x")

        btn_row = ttk.Frame(left)
        btn_row.pack(fill="x", pady=(4, 0))
        ttk.Button(btn_row, text="Hesapla", command=self.calculate).pack(side="left")
        ttk.Button(
            btn_row, text="LoRa hassasiyetini buraya aktar",
            command=self.import_sensitivity_from_lora
        ).pack(side="left", padx=(8, 0))

        # --- Sağ taraf: sonuçlar ---
        right = ttk.LabelFrame(self, text="Sonuçlar", padding=14)
        right.grid(row=0, column=1, sticky="n")

        self.result_labels = {}
        rows = [
            ("fspl_db", "Free Space Path Loss (FSPL)", "dB"),
            ("total_path_loss_db", "Toplam Yol Kaybı", "dB"),
            ("eirp_dbm", "EIRP", "dBm"),
            ("rsl_dbm", "Alınan Sinyal Seviyesi (RSL)", "dBm"),
            ("raw_margin_db", "Ham Link Margin (RSL - Sens.)", "dB"),
            ("net_margin_db", "Net Link Margin (Fade payı düşülmüş)", "dB"),
        ]
        for i, (key, label, unit) in enumerate(rows):
            ttk.Label(right, text=label + ":", width=34, anchor="w").grid(row=i, column=0, sticky="w", pady=4)
            val_lbl = ttk.Label(right, text="—", width=12, anchor="e", font=("Consolas", 10, "bold"))
            val_lbl.grid(row=i, column=1, sticky="e", pady=4)
            ttk.Label(right, text=unit, width=6, anchor="w").grid(row=i, column=2, sticky="w", pady=4)
            self.result_labels[key] = val_lbl

        ttk.Separator(right, orient="horizontal").grid(row=len(rows), column=0, columnspan=3, sticky="ew", pady=8)

        self.status_label = tk.Label(right, text="Hesaplamak için 'Hesapla' butonuna basın", font=("Segoe UI", 12, "bold"), bg=BG)
        self.status_label.grid(row=len(rows) + 1, column=0, columnspan=3, sticky="w", pady=(4, 0))

        formula_txt = (
            "Formüller:\n"
            "FSPL(dB) = 32.44 + 20·log10(d_km) + 20·log10(f_MHz)\n"
            "EIRP = Ptx − Ltx_kablo + Gtx\n"
            "RSL  = EIRP − (FSPL + Ek Kayıplar) + Grx − Lrx_kablo\n"
            "Net Margin = RSL − Sensitivity − Fade Margin"
        )
        ttk.Label(right, text=formula_txt, foreground="#555", justify="left", font=("Consolas", 8)).grid(
            row=len(rows) + 2, column=0, columnspan=3, sticky="w", pady=(12, 0)
        )

    def calculate(self):
        try:
            result = eng.calculate_link_budget(
                tx_power_dbm=_float(self.tx_power.get(), "TX Gücü"),
                tx_cable_loss_db=_float(self.tx_cable.get(), "TX Kablo Kaybı"),
                tx_antenna_gain_dbi=_float(self.tx_gain.get(), "TX Anten Kazancı"),
                distance_km=_float(self.distance.get(), "Mesafe"),
                freq_mhz=_float(self.freq.get(), "Frekans"),
                extra_path_loss_db=_float(self.extra_loss.get(), "Ek Kayıp"),
                rx_antenna_gain_dbi=_float(self.rx_gain.get(), "RX Anten Kazancı"),
                rx_cable_loss_db=_float(self.rx_cable.get(), "RX Kablo Kaybı"),
                rx_sensitivity_dbm=_float(self.rx_sens.get(), "RX Hassasiyeti"),
                fade_margin_db=_float(self.fade_margin.get(), "Fade Margin"),
            )
        except ValueError as e:
            messagebox.showerror("Girdi Hatası", str(e))
            return

        for key, lbl in self.result_labels.items():
            lbl.config(text=f"{result[key]:.2f}")

        status = result["status"]
        color = OK_COLOR
        if "SINIRDA" in status:
            color = WARN_COLOR
        elif "BAŞARISIZ" in status:
            color = FAIL_COLOR
        self.status_label.config(text=f"Durum: {status}", fg=color)

    def import_sensitivity_from_lora(self):
        val = self.app.get_lora_sensitivity()
        if val is None:
            messagebox.showinfo(
                "Bilgi",
                "Önce 'LoRa / SF Bant Genişliği' sekmesinde bir kez 'Hesapla' butonuna basın."
            )
            return
        self.rx_sens.get().delete(0, tk.END)
        self.rx_sens.get().insert(0, f"{val:.2f}")
        messagebox.showinfo("Aktarıldı", f"RX Hassasiyeti {val:.2f} dBm olarak aktarıldı.")


class LoraTab(ttk.Frame):
    """Sekme 2: LoRa / Spreading Factor bant genişliği & Time-on-Air analizi."""

    def __init__(self, parent, app):
        super().__init__(parent, padding=14)
        self.app = app
        self._last_sensitivity = None
        self._build()

    def _build(self):
        left = ttk.Frame(self)
        left.grid(row=0, column=0, sticky="n", padx=(0, 16))

        radio_frame = ttk.LabelFrame(left, text="Radyo Parametreleri", padding=10)
        radio_frame.pack(fill="x", pady=(0, 10))

        ttk.Label(radio_frame, text="Spreading Factor (SF)", width=30, anchor="w").grid(row=0, column=0, sticky="w", pady=3)
        self.sf_var = tk.StringVar(value="7")
        ttk.Combobox(
            radio_frame, textvariable=self.sf_var, width=10, state="readonly",
            values=[str(x) for x in range(6, 13)]
        ).grid(row=0, column=1, sticky="e", pady=3)

        ttk.Label(radio_frame, text="Bant Genişliği (BW)", width=30, anchor="w").grid(row=1, column=0, sticky="w", pady=3)
        self.bw_var = tk.StringVar(value="125")
        ttk.Combobox(
            radio_frame, textvariable=self.bw_var, width=10, state="readonly",
            values=["7.8", "10.4", "15.6", "20.8", "31.25", "41.7", "62.5", "125", "250", "500"]
        ).grid(row=1, column=1, sticky="e", pady=3)
        ttk.Label(radio_frame, text="kHz", width=8, anchor="w").grid(row=1, column=2, sticky="w")

        ttk.Label(radio_frame, text="Coding Rate (CR)", width=30, anchor="w").grid(row=2, column=0, sticky="w", pady=3)
        self.cr_var = tk.StringVar(value="4/5")
        ttk.Combobox(
            radio_frame, textvariable=self.cr_var, width=10, state="readonly",
            values=["4/5", "4/6", "4/7", "4/8"]
        ).grid(row=2, column=1, sticky="e", pady=3)

        pkt_frame = ttk.LabelFrame(left, text="Paket / Payload", padding=10)
        pkt_frame.pack(fill="x", pady=(0, 10))
        self.payload = LabeledEntry(pkt_frame, "Payload Boyutu", 20, "byte")
        self.payload.pack(fill="x")
        self.preamble = LabeledEntry(pkt_frame, "Preamble Uzunluğu", 8, "sembol")
        self.preamble.pack(fill="x")

        self.header_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(pkt_frame, text="Explicit Header (kapalıysa Implicit Header)", variable=self.header_var).pack(anchor="w", pady=(4, 0))
        self.crc_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(pkt_frame, text="CRC Aktif", variable=self.crc_var).pack(anchor="w")

        ttk.Label(pkt_frame, text="Low Data Rate Optimize (DE)", anchor="w").pack(anchor="w", pady=(6, 0))
        self.de_var = tk.StringVar(value="auto")
        ttk.Combobox(
            pkt_frame, textvariable=self.de_var, width=10, state="readonly",
            values=["auto", "on", "off"]
        ).pack(anchor="w")

        env_frame = ttk.LabelFrame(left, text="Alıcı / Regülasyon", padding=10)
        env_frame.pack(fill="x", pady=(0, 10))
        self.nf = LabeledEntry(env_frame, "Alıcı Gürültü Rakamı (NF)", 6.0, "dB")
        self.nf.pack(fill="x")

        ttk.Label(env_frame, text="Duty-Cycle Bölgesi", anchor="w").pack(anchor="w", pady=(6, 0))
        self.region_var = tk.StringVar(value="EU868 (%1)")
        ttk.Combobox(
            env_frame, textvariable=self.region_var, width=28, state="readonly",
            values=list(eng.REGIONAL_DUTY_CYCLE.keys())
        ).pack(anchor="w")

        ttk.Button(left, text="Hesapla", command=self.calculate).pack(anchor="w", pady=(8, 0))

        # --- Sağ: sonuçlar ---
        right = ttk.LabelFrame(self, text="Sonuçlar", padding=14)
        right.grid(row=0, column=1, sticky="n")

        rows = [
            ("symbol_time_ms", "Sembol Süresi (Ts)", "ms"),
            ("symbol_rate_sps", "Sembol Hızı (Rs)", "sym/s"),
            ("bit_rate_bps", "Fiziksel Katman Bit Hızı (Rb)", "bps"),
            ("n_payload_symbols", "Payload Sembol Sayısı", "sembol"),
            ("t_preamble_ms", "Preamble Süresi", "ms"),
            ("t_payload_ms", "Payload Süresi", "ms"),
            ("toa_ms", "Time on Air (ToA)", "ms"),
            ("effective_throughput_bps", "Efektif Verim (payload/ToA)", "bps"),
        ]
        self.result_labels = {}
        for i, (key, label, unit) in enumerate(rows):
            ttk.Label(right, text=label + ":", width=34, anchor="w").grid(row=i, column=0, sticky="w", pady=3)
            val_lbl = ttk.Label(right, text="—", width=14, anchor="e", font=("Consolas", 10, "bold"))
            val_lbl.grid(row=i, column=1, sticky="e", pady=3)
            ttk.Label(right, text=unit, width=8, anchor="w").grid(row=i, column=2, sticky="w", pady=3)
            self.result_labels[key] = val_lbl

        r2 = len(rows)
        ttk.Separator(right, orient="horizontal").grid(row=r2, column=0, columnspan=3, sticky="ew", pady=8)

        self.sens_label = ttk.Label(right, text="Tahmini RX Hassasiyeti: —", font=("Segoe UI", 10, "bold"))
        self.sens_label.grid(row=r2 + 1, column=0, columnspan=3, sticky="w", pady=2)

        self.de_status_label = ttk.Label(right, text="", foreground="#555")
        self.de_status_label.grid(row=r2 + 2, column=0, columnspan=3, sticky="w", pady=2)

        ttk.Separator(right, orient="horizontal").grid(row=r2 + 3, column=0, columnspan=3, sticky="ew", pady=8)

        ttk.Label(right, text="Duty-Cycle Kapasitesi", font=("Segoe UI", 10, "bold")).grid(
            row=r2 + 4, column=0, columnspan=3, sticky="w"
        )
        self.max_pkt_label = ttk.Label(right, text="Saatte max. paket: —")
        self.max_pkt_label.grid(row=r2 + 5, column=0, columnspan=3, sticky="w", pady=2)
        self.min_interval_label = ttk.Label(right, text="Min. paketler arası süre: —")
        self.min_interval_label.grid(row=r2 + 6, column=0, columnspan=3, sticky="w", pady=2)

        formula_txt = (
            "Formüller (Semtech AN1200.13):\n"
            "Ts = 2^SF / BW        Rs = 1/Ts\n"
            "n_payload = 8 + max(ceil((8·PL−4·SF+28+16·CRC−20·H)/(4·(SF−2·DE)))·(CR+4), 0)\n"
            "ToA = (n_preamble+4.25)·Ts + n_payload·Ts\n"
            "Sensitivity = −174 + 10·log10(BW_Hz) + NF + SNR_gerekli(SF)"
        )
        ttk.Label(right, text=formula_txt, foreground="#555", justify="left", font=("Consolas", 8)).grid(
            row=r2 + 7, column=0, columnspan=3, sticky="w", pady=(12, 0)
        )

    def calculate(self):
        try:
            sf = int(self.sf_var.get())
            bw = float(self.bw_var.get())
            cr = self.cr_var.get()
            payload = _int(self.payload.get(), "Payload")
            preamble = _int(self.preamble.get(), "Preamble")
            nf = _float(self.nf.get(), "Noise Figure")

            result = eng.lora_time_on_air(
                sf=sf, bw_khz=bw, coding_rate=cr, payload_bytes=payload,
                preamble_symbols=preamble,
                explicit_header=self.header_var.get(),
                crc_enabled=self.crc_var.get(),
                low_data_rate_optimize=self.de_var.get(),
            )
        except ValueError as e:
            messagebox.showerror("Girdi Hatası", str(e))
            return

        for key, lbl in self.result_labels.items():
            v = result[key]
            if key in ("n_payload_symbols",):
                lbl.config(text=f"{int(v)}")
            elif key in ("symbol_rate_sps", "bit_rate_bps", "effective_throughput_bps"):
                lbl.config(text=f"{v:,.1f}")
            else:
                lbl.config(text=f"{v:.3f}")

        sens = eng.lora_sensitivity_dbm(sf, bw, noise_figure_db=nf)
        self._last_sensitivity = sens
        self.sens_label.config(text=f"Tahmini RX Hassasiyeti: {sens:.2f} dBm")

        de_txt = "AKTİF (Ts ≥ 16 ms eşiği aşıldı)" if result["low_data_rate_optimize"] else "PASİF"
        self.de_status_label.config(text=f"Low Data Rate Optimization: {de_txt}")

        region = self.region_var.get()
        duty = eng.REGIONAL_DUTY_CYCLE.get(region, 1.0)
        cap = eng.duty_cycle_capacity(result["toa_ms"], duty)
        self.max_pkt_label.config(text=f"Saatte max. paket ({region}): {cap['max_packets_per_hour']}")
        self.min_interval_label.config(text=f"Min. paketler arası süre: {cap['min_interval_s']:.2f} s")

    def get_last_sensitivity(self):
        return self._last_sensitivity


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1180x760")
        self.configure(bg=BG)
        self.minsize(1000, 650)

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TLabelframe.Label", font=("Segoe UI", 10, "bold"), foreground=ACCENT)
        style.configure("TButton", padding=6)

        header = tk.Label(
            self, text=APP_TITLE, font=("Segoe UI", 16, "bold"),
            bg=ACCENT, fg="white", pady=10
        )
        header.pack(fill="x")

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.lora_tab = LoraTab(notebook, self)
        self.link_tab = LinkBudgetTab(notebook, self)

        notebook.add(self.link_tab, text="  1) Link Budget  ")
        notebook.add(self.lora_tab, text="  2) LoRa / SF Bant Genişliği  ")

        footer = tk.Label(
            self,
            text="RF mühendislik referans aracı — sonuçlar teorik modellerdir, saha ölçümüyle doğrulayın.",
            bg=BG, fg="#666", font=("Segoe UI", 8)
        )
        footer.pack(fill="x", pady=(0, 6))

    def get_lora_sensitivity(self):
        return self.lora_tab.get_last_sensitivity()


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
