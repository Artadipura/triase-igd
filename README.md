# Laporan Miniproject Triase IGD

Replika kecil alur Topik 5 Magang BRIN: pengolahan catatan IGD berbahasa Indonesia menjadi dataset terstruktur, lalu perbandingan ekstraksi berbasis aturan (regex dan kamus) dengan LLM (Gemini). Seluruh data bersifat sintetis dan tidak berasal dari pasien sungguhan.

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

Pembagiannya berdasarkan gaya tulis, bukan acak. Kalau diacak, semua gaya tulis muncul di kedua sisi dan skor uji hanya menunjukkan bahwa regex cocok dengan contoh yang sudah dikenal. Yang ingin saya ukur adalah apa yang terjadi saat cara menulisnya berubah. Dari 100 catatan uji, 97 memuat minimal satu variasi yang tidak ada di data latih.

Aturan disusun hanya dari data latih, lalu dibekukan sebelum dipakai di data uji. Label di `data/labels/` hanya dipakai untuk evaluasi.

## Dasar parameter dan label

Kolom tanda vital mengacu pada parameter NEWS2 (*National Early Warning Score 2*, Royal College of Physicians, 2017): laju napas, saturasi oksigen, tekanan darah sistolik, nadi, tingkat kesadaran, dan suhu. Tingkat kesadaran dicatat sebagai GCS, bukan ACVPU, karena GCS lebih lazim ditulis di catatan IGD di Indonesia.

Label triase memakai aturan ambang per parameter yang diadaptasi dari NEWS2 dan ESI, bukan skor total NEWS2:

| Kategori | Cukup satu kondisi terpenuhi |
|---|---|
| Merah | SpO₂ < 90, RR > 30, TD sistolik < 90, nadi > 140, GCS ≤ 8 |
| Kuning | SpO₂ ≤ 94, RR ≥ 25, nadi > 110, suhu ≥ 39, TD sistolik ≥ 180, GCS < 15 |
| Hijau | tidak ada kondisi di atas |

Aturan ini sengaja disederhanakan karena tujuan project adalah memahami alur pemrosesan data, bukan membuat alat triase klinis. Ambangnya tidak identik dengan NEWS2 (misalnya RR 25–30 sudah bernilai tertinggi di NEWS2) dan baru memeriksa satu arah untuk suhu, nadi, dan RR, padahal nilai yang terlalu rendah (hipotermia, bradikardia) juga berbahaya.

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

Notebook 02 sampai 05 masing-masing ditutup dengan skor tahap itu di data latih. Aturannya hanya ada di `src/pipeline.py`, notebook mengimpor dari sana.

## Menjalankan

Butuh `pandas`, `matplotlib`, dan `jupyter`. Notebook dijalankan berurutan dari 00 sampai 08:

```
jupyter nbconvert --to notebook --execute --inplace notebooks/*.ipynb
```

Skor satu file hasil bisa dilihat langsung:

```
python evaluasi.py results/hasil_regex_latih.csv --gold data/labels/gold.csv
python evaluasi.py results/hasil_regex_uji.csv --gold data/labels/gold_uji.csv
python evaluasi.py results/hasil_llm_zeroshot.csv --gold data/labels/gold_uji.csv
```

Notebook 07 membaca hasil Gemini yang sudah tersimpan, jadi tidak perlu API key. Untuk memanggil API lagi, ubah `RUN_API` menjadi `True`, pasang `google-genai` dan `python-dotenv`, dan isi `GEMINI_API_KEY` di `.env`. Hasil yang tersimpan akan tertimpa.

## Masalah kualitas data yang ditemukan

Identitas pasien di dalam teks, singkatan ambigu (T/t untuk tekanan darah dan suhu), desimal tidak seragam (37.2 dan 37,2), tanda vital tidak lengkap, pemisah antarnilai beragam, sinonim dan singkatan keluhan (ssk, kjg, cpain), format durasi beragam, dan kesalahan input manusia (salah ketik nadi, gelar tidak sesuai).

## Hasil

| Metrik | Regex (latih) | Regex (uji) | Gemini zero-shot (uji) |
|---|---|---|---|
| Akurasi tanda vital (rata-rata, tanpa GCS) | 100% | 55,3% | 100% |
| Akurasi GCS, catatan yang memuat GCS | 100% | 69,8% | 100% |
| Akurasi GCS, semua catatan | 55,3%* | 84% | 100% |
| Durasi | 100% | 96% | 100% |
| Keluhan F1 | 1,000 | 0,884 | 0,982 |
| Recall merah | 100% | 60% | 100% |
| Under-triage | 0 dari 132 | 26 dari 48 | 0 dari 48 |

Under-triage dihitung terhadap jumlah pasien merah dan kuning.

\* `gold.csv` mengisi GCS 15 pada 134 catatan latih yang tidak mencantumkan GCS, sedangkan regex membiarkannya kosong. `gold_uji.csv` tidak begitu, jadi yang sebanding antar split adalah baris di atasnya. Label triase tidak terpengaruh.

![Perbandingan skenario](reports/figures/perbandingan_skenario.png)

![Akurasi per kolom](reports/figures/akurasi_per_kolom.png)

## Analisis kesalahan

**Regex pada data uji.** Aturannya overfit pada gaya tulis data latih, jadi skor sempurna di sana tidak bertahan di data uji. Kegagalan disebabkan oleh:
- karakter mirip tetapi berbeda (`SpO₂`, `Sp02` dengan angka nol),
- sebutan baru (`tekanan darah`, `BP`, `respirasi`, `temp`),
- tanda baca baru (`nadi=97`, `Nadi : 88`, `T.D`),
- format GCS per komponen (`E4V5M6`),
- format identitas baru (`Sdr.`, `Nn.`, RM dengan tanda hubung). Akibatnya identitas masih tersisa di 18 dari 36 catatan uji yang memuatnya.

Nilai yang gagal terbaca menjadi kosong, dan aturan triase memperlakukan kosong sebagai tidak ada tanda bahaya. Contohnya, pasien dengan `SpO₂ 79%` dilabel hijau. Inilah sumber 26 kasus under-triage.

**Gemini pada data uji.** Seluruh tanda vital terbaca benar, termasuk variasi yang membuat regex gagal, dan tidak ada angka yang dikarang. Semua ini tanpa melihat data latih. Kesalahan hanya pada keluhan (F1 0,982), dengan dua pola:
- *Menyimpulkan di luar keluhan*: menambahkan "demam" dari angka suhu, termasuk suhu 37,8 yang belum tergolong demam.
- *Melewatkan sinonim*: "pingsan" tidak dipetakan ke penurunan kesadaran, juga "kepala berat" dan "nyeri ulu hati".

Sebagian besar kesalahan ini berasal dari definisi kategori yang belum dijelaskan di prompt, bukan semata kesalahan model.

Prompt menyebut contoh GCS `E4V5M6`, format yang hanya muncul di data uji. Untuk GCS, Gemini jadi mendapat petunjuk yang tidak dimiliki regex. Variasi baru lainnya tidak disebut di prompt.

**Kendala operasional.** Tiga panggilan API gagal karena server sibuk (error 503). Sebelum diulang, ketiganya tersimpan sebagai hasil kosong dan menghasilkan dua kasus under-triage, termasuk pasien dengan TD 70/47.

## Keterbatasan

- Data sintetis dengan pola terbatas. Catatan IGD sungguhan bisa memuat negasi, beberapa kali pengukuran, dan singkatan khas rumah sakit.
- Data uji kecil (20 pasien merah), satu model, satu prompt, satu kali percobaan.
- Prompt tidak sepenuhnya bebas dari data uji karena memuat contoh format GCS per komponen.
- Label triase hanya berbasis tanda vital. Triase sungguhan juga mempertimbangkan keluhan utama dan penilaian klinis.
- Data pasien asli umumnya tidak boleh dikirim ke API eksternal, sehingga eksperimen dengan data asli perlu model yang dijalankan secara lokal.

## Kesimpulan

Regex dan kamus bekerja sangat baik selama gaya penulisan sama dengan yang dipakai saat menyusunnya, tetapi rapuh begitu gaya penulisan berubah. Pada data uji, nilai yang gagal terbaca menjadi kosong, lalu dianggap normal oleh aturan triase, sehingga 26 pasien dinilai lebih ringan dari seharusnya. Gemini jauh lebih tahan terhadap variasi penulisan dan tidak mengarang angka, tetapi kadang menyimpulkan keluhan yang tidak ditulis dan masih melewatkan beberapa sinonim.

Pelajaran terpenting dari project ini bukan angka 100%, melainkan cara sistem menangani data yang hilang. Nilai yang tidak terbaca atau panggilan API yang gagal harus ditandai untuk diperiksa, bukan diam-diam dianggap aman. Selain itu, definisi kategori keluhan perlu dituliskan dengan jelas, misalnya bahwa keluhan hanya diambil dari yang disampaikan pasien dan bukan disimpulkan dari tanda vital, agar pelabelan oleh manusia maupun model konsisten.

Angka pada data sintetis ini kemungkinan lebih tinggi daripada pada data sungguhan. Langkah berikutnya adalah menguji alur yang sama pada catatan IGD asli yang sudah ter-de-identifikasi, dengan kunci jawaban dari anotasi tenaga medis, ambang triase yang mengikuti pedoman resmi, serta model yang dapat dijalankan secara lokal agar data pasien tidak keluar dari lingkungan riset.

## Catatan penggunaan AI

BAGIAN SENDIRI: menentukan rujukan parameter (NEWS2), menyusun alur dan tahapan pipeline, merancang skema pengujian dengan data uji bergaya tulis baru, menjalankan dan memperbaiki error, serta menganalisis hasil. 

AI: membantu menuliskan kode dan membangkitkan data sintetis sesuai rancangan tersebut.
