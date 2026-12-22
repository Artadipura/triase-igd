# Laporan Miniproject Triase IGD

Replika kecil alur Topik 5 Magang BRIN: pengolahan catatan IGD berbahasa Indonesia menjadi dataset terstruktur, lalu perbandingan ekstraksi berbasis aturan (regex dan kamus) dengan LLM (Gemini). Seluruh data bersifat sintetis dan tidak berasal dari pasien sungguhan.

## Struktur folder

```
data/raw/          catatan IGD mentah (latihan dan uji)
data/processed/    hasil tiap tahap: de-identifikasi, tanda vital, keluhan dan durasi
kunci/             kunci jawaban (gold) untuk evaluasi
notebooks/         01–06, urut sesuai alur di bawah
results/           hasil akhir regex dan Gemini
evaluasi.py        skrip pembanding hasil dengan kunci jawaban
```

## Menjalankan evaluasi

Cukup pandas. Hasil regex dan Gemini sudah tersimpan di `results/`, jadi evaluasi bisa dijalankan tanpa API key:

```
python evaluasi.py results/hasil_uji.csv --gold kunci/gold_uji.csv
python evaluasi.py results/hasil_llm_zeroshot.csv --gold kunci/gold_uji.csv
```

Baris pertama untuk regex, baris kedua untuk Gemini, keduanya pada data uji. Notebook 06 butuh `google-genai` dan `python-dotenv`, serta `GEMINI_API_KEY` di file `.env` (tidak ikut di repo).

## Data

| Set | Jumlah | Kegunaan |
|---|---|---|
| Latihan | 300 catatan | Menyusun regex, kamus keluhan, dan aturan triase |
| Uji | 100 catatan | Mengukur performa pada penulisan yang belum pernah dilihat |

Kunci jawaban (`kunci/`) hanya dipakai untuk evaluasi. Data uji tidak dipakai untuk menyusun atau menyetel aturan maupun prompt.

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

1. **Inventarisasi**: mengenali struktur data, variasi penulisan tanda vital, dan masalah kualitas data, lalu menetapkan kolom target (*data dictionary*).
2. **De-identifikasi**: menghapus nama dan nomor rekam medis, divalidasi dua arah (tidak ada identitas tersisa, tidak ada tanda vital ikut terhapus).
3. **Ekstraksi tanda vital**: TD, nadi, RR, suhu, SpO₂, dan GCS diambil dengan regex. Nilai yang tidak dicatat dibiarkan kosong. Nilai nadi mustahil (>250, berakhiran 0) dikoreksi dan diberi tanda.
4. **Keluhan dan durasi**: keluhan dipetakan ke 11 kategori baku melalui kamus sinonim, durasi dikonversi ke jam.
5. **Label triase**: aturan sederhana berbasis tanda vital (merah, kuning, hijau).
6. **Eksperimen LLM**: Gemini (`gemini-3.5-flash-lite`, zero-shot, output JSON, temperature 0) mengekstrak data uji yang sama. Aturan triase identik dengan versi regex.

## Masalah kualitas data yang ditemukan

Identitas pasien di dalam teks, singkatan ambigu (T/t untuk tekanan darah dan suhu), desimal tidak seragam (37.2 dan 37,2), tanda vital tidak lengkap, pemisah antarnilai beragam, sinonim dan singkatan keluhan (ssk, kjg, cpain), format durasi beragam, dan kesalahan input manusia (salah ketik nadi, gelar tidak sesuai).

## Hasil

| Metrik | Regex (data latihan) | Regex (data uji) | Gemini zero-shot (data uji) |
|---|---|---|---|
| Akurasi tanda vital (rata-rata) | 100% | ±55% | 100% |
| GCS | 100% | 84% | 100% |
| Durasi | 100% | 96% | 100% |
| Keluhan F1 | 1,000 | 0,884 | 0,982 |
| Recall merah | 100% | 60% | 100% |
| Under-triage | 0 | 26 kasus | 0 |
| Halusinasi angka | 0 | 0 | 0 |

## Analisis kesalahan

**Regex pada data uji.** Skor 100% di data latihan tidak bertahan di data baru. Kegagalan disebabkan oleh:
- karakter mirip tetapi berbeda (`SpO₂`, `Sp02` dengan angka nol),
- sebutan baru (`tekanan darah`, `BP`, `respirasi`, `temp`),
- tanda baca baru (`nadi=97`, `Nadi : 88`, `T.D`),
- format GCS per komponen (`E4V5M6`),
- format identitas baru (`Sdr.`, `Nn.`, RM dengan tanda hubung). Akibatnya ada identitas yang lolos de-identifikasi.

Nilai yang gagal terbaca menjadi kosong, dan aturan triase memperlakukan kosong sebagai tidak ada tanda bahaya. Contohnya, pasien dengan `SpO₂ 79%` dilabel hijau. Inilah sumber 26 kasus under-triage.

**Gemini pada data uji.** Seluruh tanda vital terbaca benar, termasuk variasi yang membuat regex gagal, dan tidak ada angka yang dikarang. Kesalahan hanya pada keluhan (F1 0,982), dengan dua pola:
- *Menyimpulkan di luar keluhan*: menambahkan "demam" dari angka suhu, termasuk suhu 37,8 yang belum tergolong demam.
- *Melewatkan sinonim*: "pingsan" tidak dipetakan ke penurunan kesadaran, juga "kepala berat" dan "nyeri ulu hati".

Sebagian besar kesalahan ini berasal dari definisi kategori yang belum dijelaskan di prompt, bukan semata kesalahan model.

**Kendala operasional.** Tiga panggilan API gagal karena server sibuk (error 503). Sebelum diulang, ketiganya tersimpan sebagai hasil kosong dan menghasilkan dua kasus under-triage, termasuk pasien dengan TD 70/47.

## Keterbatasan

- Data sintetis dengan pola terbatas. Catatan IGD sungguhan bisa memuat negasi, beberapa kali pengukuran, dan singkatan khas rumah sakit.
- Data uji kecil (20 pasien merah), satu model, satu prompt, satu kali percobaan.
- Label triase hanya berbasis tanda vital. Triase sungguhan juga mempertimbangkan keluhan utama dan penilaian klinis.
- Data pasien asli umumnya tidak boleh dikirim ke API eksternal, sehingga eksperimen dengan data asli perlu model yang dijalankan secara lokal.

## Kesimpulan

Regex dan kamus bekerja sangat baik selama gaya penulisan sama dengan yang dipakai saat menyusunnya, tetapi rapuh begitu gaya penulisan berubah. Pada data uji, nilai yang gagal terbaca menjadi kosong, lalu dianggap normal oleh aturan triase, sehingga 26 pasien dinilai lebih ringan dari seharusnya. Gemini jauh lebih tahan terhadap variasi penulisan dan tidak mengarang angka, tetapi kadang menyimpulkan keluhan yang tidak ditulis dan masih melewatkan beberapa sinonim.

Pelajaran terpenting dari project ini bukan angka 100%, melainkan cara sistem menangani data yang hilang. Nilai yang tidak terbaca atau panggilan API yang gagal harus ditandai untuk diperiksa, bukan diam-diam dianggap aman. Selain itu, definisi kategori keluhan perlu dituliskan dengan jelas, misalnya bahwa keluhan hanya diambil dari yang disampaikan pasien dan bukan disimpulkan dari tanda vital, agar pelabelan oleh manusia maupun model konsisten.

Angka pada data sintetis ini kemungkinan lebih tinggi daripada pada data sungguhan. Langkah berikutnya adalah menguji alur yang sama pada catatan IGD asli yang sudah ter-de-identifikasi, dengan kunci jawaban dari anotasi tenaga medis, ambang triase yang mengikuti pedoman resmi, serta model yang dapat dijalankan secara lokal agar data pasien tidak keluar dari lingkungan riset.

## Catatan penggunaan AI

BAGIAN SENDIRI: menentukan rujukan parameter (NEWS2), menyusun alur dan tahapan pipeline, merancang skema pengujian dengan data uji bergaya tulis baru, menjalankan dan memperbaiki error, serta menganalisis hasil. 

AI: membantu menuliskan kode dan membangkitkan data sintetis sesuai rancangan tersebut.
