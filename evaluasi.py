import argparse

import pandas as pd

FIELDS = ["td_sistolik", "td_diastolik", "nadi", "rr", "suhu", "spo2", "gcs", "durasi_jam"]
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


def main(path, gold_path):
    gold = pd.read_csv(gold_path, dtype=str).set_index("id")
    pred = pd.read_csv(path, dtype=str).set_index("id")
    missing = gold.index.difference(pred.index)
    if len(missing):
        print(f"Peringatan: {len(missing)} id tidak ada di hasil, dihitung salah.")
    pred = pred.reindex(gold.index)

    print(f"Jumlah catatan: {len(gold)}\n")
    print("Ekstraksi tanda vital dan durasi (akurasi per kolom)")
    for f in FIELDS:
        if f not in pred.columns:
            print(f"  {f:<13} -  (kolom tidak ada)")
            continue
        tol = 0.05 if f in ("suhu", "durasi_jam") else 0
        acc = sum(same(g, p, tol) for g, p in zip(gold[f], pred[f])) / len(gold)
        print(f"  {f:<13} {acc:6.1%}")

    if "keluhan" in pred.columns:
        tp = fp = fn = 0
        for g, p in zip(gold["keluhan"], pred["keluhan"]):
            gs, ps = keluhan_set(g), keluhan_set(p)
            tp += len(gs & ps)
            fp += len(ps - gs)
            fn += len(gs - ps)
        prec = tp / (tp + fp) if tp + fp else 0
        rec = tp / (tp + fn) if tp + fn else 0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
        print(f"\nKeluhan (normalisasi ke kategori baku)\n  precision {prec:.3f}  recall {rec:.3f}  F1 {f1:.3f}")

    if "triase" in pred.columns:
        g, p = gold["triase"].str.lower(), pred["triase"].fillna("").str.lower()
        print("\nTriase: confusion matrix (baris = label benar, kolom = prediksi)")
        print("            " + "".join(f"{c:>8}" for c in CLASSES))
        for c in CLASSES:
            print(f"  {c:<10}" + "".join(f"{((g == c) & (p == c2)).sum():>8}" for c2 in CLASSES))
        print("\n  kelas      recall  precision")
        for c in CLASSES:
            r = ((g == c) & (p == c)).sum() / max((g == c).sum(), 1)
            pr = ((g == c) & (p == c)).sum() / max((p == c).sum(), 1)
            print(f"  {c:<10} {r:6.1%}  {pr:8.1%}")
        order = {c: i for i, c in enumerate(CLASSES)}
        under = sum(1 for a, b in zip(g, p) if b in order and order[b] > order[a])
        print(f"\n  Under-triage (pasien dinilai kurang gawat dari seharusnya): {under} kasus")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("hasil", nargs="?", default="results/hasil_ekstraksi.csv")
    ap.add_argument("--gold", default="kunci/gold.csv")
    a = ap.parse_args()
    main(a.hasil, a.gold)