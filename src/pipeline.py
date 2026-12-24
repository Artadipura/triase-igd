"""Aturan ekstraksi catatan IGD: de-identifikasi, tanda vital, keluhan, durasi, triase.

Semua aturan disusun dari data latih. Notebook mengimpor dari sini.
"""
import re

import pandas as pd

# --- 02 De-identifikasi ---
POLA_IDENTITAS = r"^(tn|ny|an)\.\s"
POLA_HAPUS = r"^(?:tn|ny|an)\.\s[^,(]+(?:,\s*rm\s[\d.]+\.?|\s\(no rm\s[\d.]+\)|,)\s*"

# --- 03 Tanda vital ---
POLA_TD = r"\b(?:td|tensi|t)\s*:?\s*(\d{2,3})\s*/\s*(\d{2,3})"
POLA_VITAL = {
    "nadi": r"\b(?:n|nadi|hr)\s*:?\s*(\d{2,4})",
    "rr":   r"\b(?:rr|p)\s*:?\s*(\d{1,2})",
    "spo2": r"\b(?:spo2|sat|saturasi)\s*:?\s*(\d{2,3})",
    "gcs":  r"\bgcs\s*:?\s*(\d{1,2})",
}
POLA_SUHU = r"\b(?:s|suhu|t)\s*:?\s*(\d{2}[.,]\d)"

# --- 04 Keluhan dan durasi ---
KAMUS = {
    "sesak napas":         ["sesak", "ssk", "napas berat", "sulit bernapas"],
    "nyeri dada":          ["nyeri dada", "nyeri dd", "dada terasa ditekan", "cpain"],
    "demam":               ["demam", "panas", "febris", "dmm"],
    "nyeri perut":         ["nyeri perut", "sakit perut", "nyeri ulu hati", "kram perut"],
    "muntah":              ["muntah", "mntah"],
    "diare":               ["diare", "mencret", "bab cair"],
    "pusing":              ["pusing", "sakit kepala", "cephalgia"],
    "penurunan kesadaran": ["penurunan kesadaran", "tdk sadar", "pingsan", "tidak respon", "sulit dibangunkan"],
    "luka/trauma":         ["luka", "kecelakaan", "jatuh", "kll"],
    "kejang":              ["kejang", "kjg"],
    "batuk":               ["batuk", "btk"],
}
SATUAN = {"jam": 1, "hari": 24, "hr": 24, "minggu": 168, "mgg": 168}

KOLOM_VITAL = ["td_sistolik", "td_diastolik", "nadi", "rr", "suhu", "spo2", "gcs"]
KOLOM_HASIL = ["id", "keluhan", "durasi_jam", *KOLOM_VITAL, "triase"]


def deidentifikasi(catatan):
    """Hapus nama dan nomor RM di awal catatan."""
    return catatan.str.replace(POLA_HAPUS, "", case=False, regex=True)


def ekstrak_vital_mentah(catatan_bersih):
    """Ambil angka tanda vital apa adanya. Yang tidak ditemukan dibiarkan kosong."""
    teks = catatan_bersih.str.lower()
    hasil = pd.DataFrame(index=catatan_bersih.index)
    td = teks.str.extract(POLA_TD)
    hasil["td_sistolik"] = td[0].astype(float)
    hasil["td_diastolik"] = td[1].astype(float)
    for kolom, p in POLA_VITAL.items():
        hasil[kolom] = teks.str.extract(p)[0].astype(float)
    hasil["suhu"] = teks.str.extract(POLA_SUHU)[0].str.replace(",", ".").astype(float)
    return hasil[KOLOM_VITAL]


def koreksi_nadi(vital):
    """Nadi > 250 yang berakhiran 0 dianggap kelebihan satu nol, lalu ditandai."""
    vital = vital.copy()
    salah = (vital["nadi"] > 250) & (vital["nadi"] % 10 == 0)
    vital["nadi_dikoreksi"] = salah
    vital.loc[salah, "nadi"] = vital.loc[salah, "nadi"] / 10
    return vital


def ekstrak_vital(catatan_bersih):
    return koreksi_nadi(ekstrak_vital_mentah(catatan_bersih))


def petakan_keluhan(kalimat):
    ketemu = []
    for baku, variasi in KAMUS.items():
        if any(re.search(r"\b" + re.escape(v), kalimat) for v in variasi):
            ketemu.append(baku)
    return "|".join(sorted(ketemu))


def ekstrak_keluhan(catatan_bersih):
    """Petakan keluhan dari bagian kalimat sebelum kata 'sejak'."""
    return catatan_bersih.str.lower().str.split("sejak").str[0].apply(petakan_keluhan)


def ke_jam(kalimat):
    s = kalimat.split("sejak", 1)[1][:20]
    if "kemarin" in s:
        return 24
    if "seminggu" in s:
        return 168
    m = re.search(r"(\d+)\s*(jam|hari|hr|minggu|mgg)", s)
    return int(m.group(1)) * SATUAN[m.group(2)] if m else None


def ekstrak_durasi(catatan_bersih):
    return catatan_bersih.str.lower().apply(ke_jam)


# --- 05 Triase ---
def tentukan_triase(r):
    if r.spo2 < 90 or r.rr > 30 or r.td_sistolik < 90 or r.nadi > 140 or r.gcs <= 8:
        return "merah"
    if r.spo2 <= 94 or r.rr >= 25 or r.nadi > 110 or r.suhu >= 39 or r.td_sistolik >= 180 or r.gcs < 15:
        return "kuning"
    return "hijau"


def jalankan_pipeline(df):
    """Jalankan semua tahap pada tabel berkolom id dan catatan."""
    hasil = df[["id"]].copy()
    hasil["catatan_bersih"] = deidentifikasi(df["catatan"])
    hasil = hasil.join(ekstrak_vital(hasil["catatan_bersih"]))
    hasil["keluhan"] = ekstrak_keluhan(hasil["catatan_bersih"])
    hasil["durasi_jam"] = ekstrak_durasi(hasil["catatan_bersih"])
    hasil["triase"] = hasil.apply(tentukan_triase, axis=1)
    return hasil
