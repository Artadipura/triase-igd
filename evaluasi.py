import argparse

from src.evaluate import cetak_laporan

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("hasil", nargs="?", default="results/hasil_regex_latih.csv")
    ap.add_argument("--gold", default="data/labels/gold.csv")
    a = ap.parse_args()
    cetak_laporan(a.hasil, a.gold)
