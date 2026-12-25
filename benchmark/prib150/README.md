# Reproduksi audit 150 entri · Issue #1

**Data sintetis untuk pengujian. Jangan disitasi.** Sejumlah judul, tahun, jurnal dan nama sengaja direka. Jangan menghubungkan kesalahan uji dengan penulis atau penerbit asli.

Dari akar repo, gunakan Python 3.11+ dan dependensi proyek. Jalankan perintah pertama untuk versi sesudah perbaikan. Untuk pembanding, arahkan argumen ke checkout terpisah dari commit sebelum PR #2. Skrip dan data tetap di checkout ini.

```bash
python benchmark/prib150/replay.py .
python benchmark/prib150/replay.py ../checkout-4a4994d --expect pre_fix
```

Skrip menjalankan audit luring di folder sementara baru per format. Kode keluar 1 menandakan perbedaan status. Lihat ID dan status yang dilaporkan sebelum memutuskan apakah perubahan benar. Skor ini hanya mengukur regresi pada contoh yang diketahui.

| Kategori di key.json | Jumlah | Sebelum perbaikan | Sesudah perbaikan |
|---|---:|---|---|
| real | 30 | 30 VERIFIED | sama |
| real_nodoi | 10 | 10 VERIFIED | sama |
| invented | 30 | 30 METADATA_MISMATCH | sama |
| invented_nodoi | 10 | 9 NOT_FOUND, 1 ACCESS_ERROR | sama |
| synthetic | 10 | 5 NOT_FOUND, 5 UNVERIFIABLE | sama |
| subtitle | 30 | 30 VERIFIED | 30 METADATA_MISMATCH |
| year | 30 | 30 METADATA_MISMATCH | sama |

Target 80 entri terdiri dari invented, invented_nodoi, synthetic dan subtitle. METADATA_MISMATCH dan NOT_FOUND dihitung sebagai tanda tinjau. Hasil 44/80 pada 4a4994d dan 74/80 sesudah perbaikan. Enam entri masih belum pasti. Tidak ditemukan bukan bukti pemalsuan. Kontrol asli dan kesalahan tahun dihitung terpisah. Pengujian ulang tidak mengukur akurasi umum, kemampuan mendeteksi AI, atau kesesuaian klaim dengan isi karya.

## Asal data dan batasan

- input.json, ieee.txt dan vancouver.txt berisi 150 entri yang sama dalam urutan yang sama, bukan 450 sampel independen. R1 adalah baris pertama. key.json memuat kategori dan indeks artikel asal berbasis nol untuk pengelompokan. expected.csv memuat status regresi per baris. Label konstruksi berbeda dari hasil alat. Kolom pre_fix mencatat hasil historis, termasuk kekeliruan. Kolom post_fix mengubah ekspektasi pada 30 subjudul saja.
- Pada 25 Desember 2026 diambil sepuluh rekaman per jurnal dari daftar Crossref /journals/{ISSN}/works untuk Journal of Computational Physics (0021-9991), Computers & Fluids (0045-7930) dan Jurnal Teknik Mesin (1410-9867). Buat varian per artikel serta sepuluh entri rekaan tambahan. manual.json adalah metadata daftar jurnal menurut DOI untuk 120 baris, bukan hasil 120 permintaan individual. Kontrol dan bukti berasal dari indeks yang sama.
- responses.json berisi 65 respons publik yang dipangkas, yaitu enam DOI Crossref, 29 pencarian judul Crossref dan 30 Europe PMC. Arsip tidak lengkap. Gunakan bersama manual.json untuk perbandingan utama. Ketiadaan rekaman tidak menyatakan indeks tidak menemukan artikel. Tidak ada pencarian web atau SciSpace langsung dalam uji ini.
- Enam berkas data asli dipertahankan byte demi byte dari PRIB-reproduksi-150-uji.zip (SHA-256 a393766f2b0aa3cb821cad242dc9c35ebcae0fed9cde512621425a703d47172c). Skrip khusus repo memeriksa status tiap kasus. Hanya metadata publik dan contoh sintetis, tanpa naskah pengguna.
