"""Perhitungan skor: hasil prediksi dibandingkan dengan gold label."""
import pandas as pd

VITAL = ["td_sistolik", "td_diastolik", "nadi", "rr", "suhu", "spo2", "gcs"]
FIELDS = [*VITAL, "durasi_jam"]
CLASSES = ["merah", "kuning", "hijau"]


def num(x):
    if x is None or pd.isna(x) or str(x).strip() == "":
        return None
    try:
        return float(str(x).replace(",", "."))
    except ValueError:
        return None


def same(a, b, tol):
    a, b = num(a), num(b)
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(a - b) <= tol


def keluhan_set(x):
    if pd.isna(x) or str(x).strip() == "":
        return set()
    return {k.strip().lower() for k in str(x).split("|") if k.strip()}


def muat(path, gold_path):
    """Baca hasil dan gold, disejajarkan per id. Id yang hilang jadi baris kosong."""
    gold = pd.read_csv(gold_path, dtype=str).set_index("id")
    pred = pd.read_csv(path, dtype=str).set_index("id")
    return pred.reindex(gold.index), gold, len(gold.index.difference(pred.index))


def akurasi_kolom(pred, gold, kolom):
    tol = 0.05 if kolom in ("suhu", "durasi_jam") else 0
    return sum(same(g, p, tol) for g, p in zip(gold[kolom], pred[kolom])) / len(gold)


def skor_keluhan(pred, gold):
    tp = fp = fn = 0
    for g, p in zip(gold["keluhan"], pred["keluhan"]):
        gs, ps = keluhan_set(g), keluhan_set(p)
        tp += len(gs & ps)
        fp += len(ps - gs)
        fn += len(gs - ps)
    prec = tp / (tp + fp) if tp + fp else 0
    rec = tp / (tp + fn) if tp + fn else 0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
    return {"precision": prec, "recall": rec, "f1": f1}


def _label(pred, gold):
    return gold["triase"].str.lower(), pred["triase"].fillna("").str.lower()


def matriks_triase(pred, gold):
    """Confusion matrix: baris = label benar, kolom = prediksi."""
    g, p = _label(pred, gold)
    return pd.DataFrame([[int(((g == c) & (p == c2)).sum()) for c2 in CLASSES] for c in CLASSES],
                        index=CLASSES, columns=CLASSES)


def skor_kelas(pred, gold):
    g, p = _label(pred, gold)
    return pd.DataFrame([{"recall": ((g == c) & (p == c)).sum() / max((g == c).sum(), 1),
                          "precision": ((g == c) & (p == c)).sum() / max((p == c).sum(), 1)}
                         for c in CLASSES], index=CLASSES)


def under_triage(pred, gold):
    """Jumlah pasien yang dinilai kurang gawat dari seharusnya."""
    g, p = _label(pred, gold)
    order = {c: i for i, c in enumerate(CLASSES)}
    return sum(1 for a, b in zip(g, p) if b in order and order[b] > order[a])


def akurasi_gcs_tertulis(pred, gold, catatan):
    """Akurasi GCS hanya pada catatan yang memuat GCS.

    gold.csv mengisi 15 saat GCS tidak dicatat, gold_uji.csv membiarkannya kosong,
    jadi akurasi GCS biasa tidak sebanding antara data latih dan uji.
    `catatan`: Series teks berindeks id.
    """
    ada = catatan.reindex(gold.index).str.contains("gcs", case=False)
    return akurasi_kolom(pred[ada], gold[ada], "gcs")


def sisa_identitas(teks):
    """Tandai catatan yang masih memuat sapaan di awal atau nomor RM (hanya untuk pemeriksaan)."""
    return teks.str.contains(r"^(?:tn|ny|an|sdr|nn)\.\s|\brm\b", case=False, regex=True)


def cetak_laporan(path, gold_path):
    pred, gold, hilang = muat(path, gold_path)
    if hilang:
        print(f"Peringatan: {hilang} id tidak ada di hasil, dihitung salah.")

    print(f"Jumlah catatan: {len(gold)}\n")
    print("Ekstraksi tanda vital dan durasi (akurasi per kolom)")
    for f in FIELDS:
        if f not in pred.columns:
            print(f"  {f:<13} -  (kolom tidak ada)")
            continue
        print(f"  {f:<13} {akurasi_kolom(pred, gold, f):6.1%}")

    if "keluhan" in pred.columns:
        k = skor_keluhan(pred, gold)
        print(f"\nKeluhan (normalisasi ke kategori baku)\n  precision {k['precision']:.3f}"
              f"  recall {k['recall']:.3f}  F1 {k['f1']:.3f}")

    if "triase" in pred.columns:
        cm, kelas = matriks_triase(pred, gold), skor_kelas(pred, gold)
        print("\nTriase: confusion matrix (baris = label benar, kolom = prediksi)")
        print("            " + "".join(f"{c:>8}" for c in CLASSES))
        for c in CLASSES:
            print(f"  {c:<10}" + "".join(f"{cm.loc[c, c2]:>8}" for c2 in CLASSES))
        print("\n  kelas      recall  precision")
        for c in CLASSES:
            print(f"  {c:<10} {kelas.loc[c, 'recall']:6.1%}  {kelas.loc[c, 'precision']:8.1%}")
        print(f"\n  Under-triage (pasien dinilai kurang gawat dari seharusnya): {under_triage(pred, gold)} kasus")
