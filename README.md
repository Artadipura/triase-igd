# Laporan Miniproject Triase IGD

Project ini replika kecil dari alur Topik 5 Magang BRIN. Saya mengolah catatan IGD berbahasa Indonesia jadi dataset terstruktur, lalu membandingkan ekstraksi pakai aturan (regex dan kamus) dengan LLM (Gemini). Semua datanya sintetis, tidak ada yang berasal dari pasien sungguhan.

## Struktur folder

```
data/raw/           catatan IGD mentah: catatan_igd.csv (latih), catatan_igd_uji.csv (uji)
data/labels/        gold label: gold.csv (latih), gold_uji.csv (uji)
data/interim/       hasil antar tahap, dipisah per split (latih/ dan uji/)
data/processed/     dataset_lengkap.csv, semua catatan dengan kolom split
src/pipeline.py     semua aturan: de-identifikasi, tanda vital, keluhan, durasi, triase
src/evaluate.py     perhitungan skor
notebooks/          00 sampai 08
results/            hasil prediksi per skenario
reports/figures/    grafik
evaluasi.py         CLI untuk src/evaluate.py
```

## Data

| Split | Jumlah | Kegunaan |
|---|---|---|
| Latih | 300 catatan | Menyusun dan menilai regex, kamus keluhan, dan aturan triase |
| Uji | 100 catatan | Mengukur performa pada gaya tulis yang belum pernah dilihat |

Datanya saya bagi berdasarkan gaya tulis, bukan acak. Kalau diacak, semua gaya tulis muncul di kedua sisi dan skor uji cuma menunjukkan regex cocok dengan contoh yang sudah dikenal. Yang mau saya ukur adalah apa yang terjadi kalau cara menulisnya berubah. Dari 100 catatan uji, 97 memuat minimal satu variasi yang tidak ada di data latih.

Aturan saya susun dari data latih saja, lalu saya bekukan sebelum dipakai di data uji. Label di `data/labels/` hanya saya pakai untuk evaluasi.

## Dasar parameter dan label

Kolom tanda vital saya ambil dari parameter NEWS2 (*National Early Warning Score 2*, Royal College of Physicians, 2017): laju napas, saturasi oksigen, tekanan darah sistolik, nadi, tingkat kesadaran, dan suhu. Tingkat kesadaran saya catat sebagai GCS, bukan ACVPU, karena GCS lebih lazim ditulis di catatan IGD di Indonesia.

Untuk label triase saya pakai ambang per parameter yang diadaptasi dari NEWS2 dan ESI, bukan skor total NEWS2:

| Kategori | Cukup satu kondisi terpenuhi |
|---|---|
| Merah | SpO₂ < 90, RR > 30, TD sistolik < 90, nadi > 140, GCS ≤ 8 |
| Kuning | SpO₂ ≤ 94, RR ≥ 25, nadi > 110, suhu ≥ 39, TD sistolik ≥ 180, GCS < 15 |
| Hijau | tidak ada kondisi di atas |

Aturannya sengaja saya sederhanakan. Tujuan saya memahami alur pemrosesan data, bukan membuat alat triase klinis. Ambangnya tidak sama persis dengan NEWS2 (misalnya RR 25–30 di NEWS2 sudah bernilai tertinggi). Suhu, nadi, dan RR juga baru dicek satu arah, padahal nilai yang terlalu rendah (hipotermia, bradikardia) sama berbahayanya.

## Alur

| Notebook | Data | Isi |
|---|---|---|
| `00_split` | latih + uji | Menggabungkan catatan, komposisi split, distribusi label, variasi penulisan |
| `01_inventarisasi` | latih | Struktur data, masalah kualitas, dan *data dictionary* |
| `02_deidentifikasi` | latih | Menghapus nama dan nomor rekam medis, lalu menghitung sisa identitas |
| `03_ekstraksi_tanda_vital` | latih | TD, nadi, RR, suhu, SpO₂, dan GCS dengan regex. Nilai yang tidak dicatat dibiarkan kosong, nadi mustahil (>250, berakhiran 0) dikoreksi dan ditandai |
| `04_keluhan_durasi` | latih | Keluhan ke 11 kategori baku lewat kamus sinonim, durasi ke jam |
| `05_label_triase` | latih | Label merah, kuning, hijau dari ambang tanda vital |
| `06_uji_regex` | uji | Pipeline yang sudah dibekukan dijalankan ke data uji |
| `07_llm_zeroshot` | uji | Gemini (`gemini-3.5-flash-lite`, zero-shot, output JSON, temperature 0) dengan aturan triase yang sama |
| `08_evaluasi` | latih + uji | Perbandingan tiga skenario |

Di akhir notebook 02 sampai 05 ada skor tahap itu di data latih. Aturannya saya simpan di `src/pipeline.py` saja, notebook tinggal mengimpor.

## Menjalankan

Saya pakai `pandas`, `matplotlib`, dan `jupyter`. Notebook dijalankan urut dari 00 sampai 08:

```
jupyter nbconvert --to notebook --execute --inplace notebooks/*.ipynb
```

Untuk melihat skor satu file hasil:

```
python evaluasi.py results/hasil_regex_latih.csv --gold data/labels/gold.csv
python evaluasi.py results/hasil_regex_uji.csv --gold data/labels/gold_uji.csv
python evaluasi.py results/hasil_llm_zeroshot.csv --gold data/labels/gold_uji.csv
```

Notebook 07 membaca hasil Gemini yang sudah saya simpan, jadi tidak butuh API key. Kalau API mau dipanggil lagi, `RUN_API` diubah ke `True`, `google-genai` dan `python-dotenv` dipasang, dan `GEMINI_API_KEY` diisi di `.env`. Hasil yang tersimpan akan tertimpa.

## Masalah kualitas data yang ditemukan

Yang saya temukan di data latih: identitas pasien di dalam teks, singkatan ambigu (T/t untuk tekanan darah dan suhu), desimal tidak seragam (37.2 dan 37,2), tanda vital tidak lengkap, pemisah antarnilai beragam, sinonim dan singkatan keluhan (ssk, kjg, cpain), format durasi beragam, dan kesalahan input manusia (salah ketik nadi, gelar tidak sesuai).

## Hasil

Regex sempurna di data latih, tapi turun di data uji. Gemini tetap bertahan di data uji yang sama.

| Metrik | Regex (latih) | Regex (uji) | Gemini zero-shot (uji) |
|---|---|---|---|
| Akurasi tanda vital (rata-rata, tanpa GCS) | 100% | 55,3% | 100% |
| Akurasi GCS, catatan yang memuat GCS | 100% | 69,8% | 100% |
| Durasi | 100% | 96% | 100% |
| Keluhan F1 | 1,000 | 0,884 | 0,982 |
| Recall merah | 100% | 60% | 100% |
| Under-triage | 0 dari 132 | 26 dari 48 | 0 dari 48 |

Under-triage saya hitung terhadap jumlah pasien merah dan kuning.

![Perbandingan skenario](reports/figures/perbandingan_skenario.png)

![Akurasi per kolom](reports/figures/akurasi_per_kolom.png)

## Analisis kesalahan

### Regex di data uji

Aturan saya overfit ke gaya tulis data latih, jadi skor sempurna di sana tidak bertahan di data uji. Yang membuatnya gagal:
- karakter yang mirip tapi berbeda (`SpO₂`, `Sp02` dengan angka nol),
- sebutan baru (`tekanan darah`, `BP`, `respirasi`, `temp`),
- tanda baca baru (`nadi=97`, `Nadi : 88`, `T.D`),
- format GCS per komponen (`E4V5M6`),
- format identitas baru (`Sdr.`, `Nn.`, RM dengan tanda hubung). Akibatnya identitas masih tersisa di 18 dari 36 catatan uji yang memuatnya.

Nilai yang gagal terbaca jadi kosong, dan aturan triase menganggap kosong berarti tidak ada tanda bahaya. Contohnya, pasien dengan `SpO₂ 79%` dilabel hijau. Dari sinilah 26 kasus under-triage itu berasal.

### Gemini di data uji

Semua tanda vital terbaca benar, termasuk variasi yang membuat regex gagal, dan tidak ada angka yang dikarang. Ini tanpa melihat data latih. Salahnya hanya di keluhan (F1 0,982), polanya dua:
- Menyimpulkan di luar keluhan. Gemini menambahkan "demam" dari angka suhu, termasuk suhu 37,8 yang belum tergolong demam.
- Melewatkan sinonim. "Pingsan" tidak dipetakan ke penurunan kesadaran, begitu juga "kepala berat" dan "nyeri ulu hati".

Sebagian besar kesalahan ini muncul karena definisi kategorinya belum saya jelaskan di prompt, bukan semata salah modelnya.

### Kendala operasional

Tiga panggilan API gagal karena server sibuk (error 503). Sebelum saya ulang, ketiganya tersimpan sebagai hasil kosong dan menghasilkan dua kasus under-triage, termasuk pasien dengan TD 70/47.

## Keterbatasan

- Datanya masih sintetis dengan pola terbatas. Catatan IGD sungguhan bisa memuat negasi, beberapa kali pengukuran, dan singkatan khas rumah sakit.
- Data ujinya kecil (20 pasien merah). Saya baru mencoba satu model, satu prompt, satu kali percobaan.
- Label triase hanya dari tanda vital. Triase sungguhan juga melihat keluhan utama dan penilaian klinis.
- Data pasien asli umumnya tidak boleh dikirim ke API eksternal, jadi eksperimen dengan data asli butuh model yang dijalankan secara lokal.

## Kesimpulan

Regex dan kamus bekerja sangat baik selama gaya tulisnya sama dengan yang saya pakai waktu menyusunnya, tapi rapuh begitu gayanya berubah. Di data uji, nilai yang gagal terbaca jadi kosong lalu dianggap normal oleh aturan triase, sehingga 26 pasien dinilai lebih ringan dari seharusnya. Gemini jauh lebih tahan terhadap variasi penulisan dan tidak mengarang angka, tapi kadang menyimpulkan keluhan yang tidak ditulis dan masih melewatkan beberapa sinonim.

Pelajaran terbesar buat saya bukan angka 100%, tapi cara sistem menangani data yang hilang. Nilai yang tidak terbaca atau panggilan API yang gagal harus ditandai untuk diperiksa, jangan diam-diam dianggap aman. Definisi kategori keluhan juga harus ditulis jelas, misalnya keluhan hanya diambil dari yang disampaikan pasien dan tidak disimpulkan dari tanda vital, supaya pelabelan oleh manusia maupun model konsisten.

Angka di data sintetis ini kemungkinan lebih tinggi daripada di data sungguhan. Langkah berikutnya, saya ingin menguji alur yang sama di catatan IGD asli yang sudah ter-de-identifikasi, dengan kunci jawaban dari anotasi tenaga medis, ambang triase yang mengikuti pedoman resmi, dan model yang bisa dijalankan secara lokal supaya data pasien tidak keluar dari lingkungan riset.

## Catatan penggunaan AI

AI membantu menuliskan kode dan menyusun data sintetis sesuai rancangan saya.
