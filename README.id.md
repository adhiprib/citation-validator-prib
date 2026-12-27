# Citation Validator PRIB

> **Terbantu dengan proyek ini?** Dukung pengembangannya di [SociaBuzz](https://sociabuzz.com/adhiprib/tribe).

[English](README.md)

Skill untuk memeriksa referensi berdasarkan bukti: apakah karyanya ada, apakah metadatanya benar, apakah pernah diretraksi,
apakah sitasi cocok dengan daftar pustaka, dan apakah gaya sitasinya konsisten. Skill ini berjalan di Claude, disiapkan
untuk ChatGPT Skills, dan bisa dipakai sebagai program baris perintah biasa.

Model bahasa bisa menulis referensi yang tampak nyata padahal tidak ada. Karena itu alat ini tidak pernah menyatakan
referensi terverifikasi dari ingatan. Setiap hasil positif disertai tautan ke catatan sumber dan tanggal aksesnya.

## Untuk siapa

Ini alat validasi, bukan pencari literatur. Yang diperiksa adalah referensi yang sudah ada di dalam naskah. Alat ini tidak mencari
artikel baru dan tidak menyarankan apa yang perlu disitasi. Alat ini berguna untuk:

- **Dosen, pembimbing, dan reviewer** yang memeriksa referensi pada tesis, artikel, atau proposal orang lain.
- **Siapa pun yang ragu dengan sumber pada teks buatan AI** dan ingin tahu apakah sumbernya ada dan benar mendukung isinya.

Perlakukan hasilnya sebagai bukti yang perlu dilihat, dan buka tautan catatannya sebelum menuduh seseorang mengarang referensi.
Lihat [Tingkat kepercayaan](#tingkat-kepercayaan) dan [Keterbatasan](#keterbatasan).

## Contoh

`examples/demo_references.md` berisi sebelas referensi, tiga di antaranya sengaja dibuat salah. Hasil berikut memakai
jawaban layanan yang direkam pada 25 Desember 2026 (laporan lengkap: [`examples/report_id.md`](examples/report_id.md)):

| Referensi | Hasil | Alasan |
|---|---|---|
| LeCun 2015, "Deep learning" | VERIFIED | semua isian cocok |
| Khakim 2015, jurnal Indonesia, tanpa DOI | VERIFIED | ditemukan lewat judul; DOI-nya diusulkan |
| DOI asli dengan judul karangan | METADATA_MISMATCH | DOI itu milik "Deep learning" |
| Artikel dan DOI karangan | NOT_FOUND | DOI tidak terdaftar di doi.org |
| Wakefield 1998 | VERIFIED, RETRACTED | artikelnya ada dan diretraksi pada 2010 |
| Wolfe-Simon 2011 | VERIFIED, RETRACTED | diretraksi pada 2025 |
| Vaswani 2017, arXiv | VERIFIED | melalui DataCite |
| Incropera 2007, buku teks | ACCESS_ERROR | Open Library tidak dapat diakses saat itu |
| UU No. 10 Tahun 1997 | UNVERIFIABLE | undang-undang tidak ada di indeks ini |
| Dibyo, tahun dan halaman salah | METADATA_MISMATCH | kedua isian disebut beserta nilai yang tercatat |
| Parkevich 2018 | VERIFIED, CORRECTED | koreksinya terbit pada 2019 |

## Tingkat kepercayaan

**Status VERIFIED cukup bisa dipercaya. Status lain berarti "periksa dengan tangan", bukan "palsu".**

Kami menguji audit otomatisnya pada 145 referensi yang jawabannya sudah diketahui, 25 Desember 2026, dengan versi 1.1.0
yang sudah dirilis. Referensi ini belum pernah dipakai untuk memperbaiki kodenya:

| Yang diuji | Hasil | Rentang keyakinan 95% |
|---|---|---|
| Referensi karangan atau yang datanya diubah, tetapi lolos sebagai VERIFIED | 0 dari 73 | 0-5% |
| Hasil VERIFIED yang memang benar | 57 dari 57 | 94-100% |
| Referensi karangan yang tertangkap | 25 dari 30 (83%) | 66-93% |
| Referensi yang datanya diubah, dan isian yang salah disebut dengan tepat | 36 dari 43 (84%) | 70-92% |
| Artikel yang diretraksi dan dilaporkan | 10 dari 10 | 72-100% |
| Referensi asli yang langsung VERIFIED | 49 dari 60 (82%) | 70-89% |

Dua referensi yang seharusnya diubah ternyata lolos sebagai VERIFIED. Setelah dibaca, semua isiannya masih benar karena skrip pembuat
soal kami gagal mengubahnya, sehingga keduanya dikeluarkan setelah pengujian. Karena itu tabel menyebut 73 dan 43, bukan 75 dan 45.
Alasannya tercatat di folder benchmark.

**Angka 0 dari 73 bukan jaminan.** Dalam uji kedua dengan 35 referensi salah yang sengaja dibuat sulit, 9 lolos sebagai VERIFIED: 6
dengan jurnal yang salah dan nama jurnalnya di catatan sumber ditulis dalam aksara lain, serta 3 dengan nama konferensi yang salah. Pada kesembilannya, laporan
menyebut isian yang salah itu sebagai "tidak bisa dipastikan dari catatan sumber". Jadi, baca juga keterangan itu, bukan hanya statusnya.

Arti tiap status bagi Anda:

| Status | Yang perlu dilakukan |
|---|---|
| VERIFIED | Karyanya ada dan metadata yang dibandingkan cocok. Isian yang tidak ada di catatan sumber, sering kali halaman, tidak dibandingkan. Laporan menyebutnya "tidak bisa dipastikan dari catatan sumber", jadi lihat sendiri isian itu. Apakah isinya mendukung klaim perlu diperiksa terpisah. |
| METADATA_MISMATCH | Bandingkan isian yang disebut dengan catatan pada tautannya. Dalam pengujian, 2 dari 60 referensi asli ditandai keliru. Makalah konferensi lebih sering keliru: pada uji yang lebih sulit, 5 dari 9 makalah asli dari seri prosiding ikut ditandai. |
| NOT_FOUND | Cari dulu dengan tangan sebelum menyimpulkan. Bisa jadi karyanya hanya tidak tercatat di indeks ini, seperti 3 dari 60 referensi asli dalam pengujian. |
| AMBIGUOUS, UNVERIFIABLE, ACCESS_ERROR | Belum ada kesimpulan. Periksa sendiri atau ulangi auditnya nanti. |

- **Artikel Indonesia tanpa DOI:** indeks saja sering tidak cukup. Dalam uji terpisah pada 60 referensi, 7 dari 22 referensi asli menjadi
  VERIFIED lewat indeks, dan 15 dari 22 setelah asisten juga mencari di web. Tidak satu pun dari 30 referensi karangan dan 8 referensi
  yang datanya diubah ikut lolos. Tanpa pencarian web, kebanyakan tetap belum bisa dipastikan. Periksa yang seperti itu di GARUDA.
- **Batas pengujian:** jumlah sampelnya kecil dan semua referensi karangan ditulis oleh satu model (Claude). Pemeriksaan klaim, SciSpace,
  dan pengecekan lanjutan dengan tangan tidak termasuk uji utama. Tanpa kunci, OpenAlex dan Semantic Scholar menolak banyak permintaan. Hasil di bidang Anda bisa berbeda.
- **Lama audit:** sekitar 48 referensi memerlukan 3 sampai 16 menit tanpa kunci API, tergantung kecepatan sumber menjawab.

Cara uji, daftar referensi, dan kunci jawaban: [`benchmark/`](https://github.com/adhiprib/citation-validator-prib/tree/benchmark/accuracy/benchmark) (bahasa Inggris).

## Pemasangan

### Claude (web atau aplikasi desktop)

Sekarang skill di Claude ada di menu **Plugins**, jadi skill ini diunggah sebagai plugin.

1. Unduh `citation-validator-prib.zip` dari halaman rilis. Jangan diekstrak.
2. Di Claude, buka **Settings**, lalu pilih **Plugins**.
3. Gulir sampai ke bagian paling bawah daftar, lalu klik **Find and add more plugins**. Bisa juga langsung membuka
   <https://claude.ai/plugins>.
4. Klik **Add**, lalu **Upload plugin**, dan pilih berkas ZIP tadi.
5. Skill akan muncul di **Your plugins**. Mulai percakapan baru dan minta: "Cek referensi di naskah ini."

Skill memerlukan eksekusi kode: **Settings > Capabilities**, "Create and edit files". Jika bilah samping Anda masih menampilkan
**Customize**, pakai **Customize > Skills > + > Create skill > Upload a skill**. Jika pilihan unggah tidak ada pada paket Team atau
Enterprise, mungkin pemilik organisasi mematikannya. Nama menu bisa berubah; yang terbaru ada di
[halaman bantuan Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude) (terakhir diperiksa 25 Desember 2026).

### Claude Code

Salin foldernya ke `~/.claude/skills/citation-validator-prib`.

### ChatGPT

**Lewat percakapan (berhasil di akun Plus, 25 Desember 2026).** Lampirkan `citation-validator-prib.zip` di percakapan baru, lalu minta:
"Periksa skill ini, sesuaikan bila perlu, lalu pasang." ChatGPT menambahkan metadata antarmuka lalu memasangnya. Pastikan skill-nya
muncul di **Installed**.

**Lewat menu (belum kami uji).** Halaman bantuan OpenAI hanya menyebut Business, Enterprise, Healthcare, dan Edu untuk skill, jadi menu
ini mungkin tidak tampil di akun Anda. Di ruang kerja, admin dapat mematikan fitur unggah.

1. Unduh `skill.zip` dari halaman rilis. Isinya sama dengan paket Claude, ditambah `agents/openai.yaml`.
2. Di ChatGPT, buka **Plugins** di bilah sisi, lalu pilih tab **Skills**.
3. Klik **Add**, lalu **Upload from your computer**, dan pilih berkas ZIP-nya.
4. Tunggu pemindaian. **Needs Review** berarti ada informasi yang perlu dibaca dulu. Skill berstatus **Blocked** tidak dapat dipakai.
5. Buka percakapan baru dan coba contoh bawaan: "Pakai Citation Validator PRIB secara luring untuk mengekstrak referensi di
   `tests/fixtures/manuscript_ieee.md` dan memeriksa gayanya." Hasilnya seharusnya 3 referensi, 7 kelompok sitasi, dan gaya IEEE.

Langkah lewat menu mengikuti [halaman bantuan OpenAI](https://help.openai.com/en/articles/20001066-skills-in-chatgpt), dibaca pada 25 Desember 2026.
Nama menu bisa berbeda antarakun. Jika lingkungan ChatGPT tidak punya akses internet, pemeriksaan DOI memerlukan jawaban dari peramban.

### Baris perintah

Python 3.10 atau lebih baru. Keluaran gaya sitasi memerlukan `citeproc-py`, yang membutuhkan Python 3.11.

```bash
pip install -r requirements.txt        # pypdf untuk PDF, citeproc-py untuk gaya sitasi
python scripts/cv.py audit naskah.docx --out hasil --lang id
```

Auditnya sendiri hanya memakai pustaka standar Python.

## Pemakaian

Minta dengan kalimat biasa:

- "Cek apakah referensi di naskah ini benar-benar ada."
- "Ada yang sudah diretraksi tidak?"
- "Cocokkan sitasi dengan daftar pustaka."
- "Ubah dari APA ke IEEE."

Atau jalankan perintah:

| Perintah | Fungsi |
|---|---|
| `cv.py extract BERKAS` | menampilkan referensi dan sitasi yang terbaca |
| `cv.py audit BERKAS --out FOLDER` | audit lengkap; menulis laporan Word ringkas (`report.docx`), `report.md` yang lengkap, `audit.csv`, `audit.json`, dan untuk naskah .docx juga salinan dengan komentar di bagian yang bermasalah |
| `cv.py format BERKAS [--style ieee]` | mendaftar masalah gaya tanpa mengubah apa pun |
| `cv.py render BERKAS --style asme` | mencetak daftar pustaka dalam gaya lain |
| `cv.py convert BERKAS --style ieee --out BARU.md --i-confirm-conversion` | menulis salinan hasil konversi dan pemetaan nomor lama ke baru |

Masukan: `.txt`, `.md`, `.docx`, `.pdf`, `.bib`, `.ris`, CSL `.json`. Gaya: IEEE, Vancouver, numerik Elsevier, ASME, ASCE, APA 7,
Harvard, Chicago, Nature, ACS, AMA, MLA (daftar pustaka saja), atau berkas `.csl` apa pun.

## Akses dan kunci API

Tidak ada kunci yang wajib. Variabel lingkungan berikut membantu untuk daftar yang panjang:

| Variabel | Fungsi |
|---|---|
| `CVP_MAILTO` | alamat email Anda, untuk jalur Crossref yang lebih cepat |
| `OPENALEX_API_KEY` | tanpa kunci, OpenAlex menolak hampir semua pencarian dalam pengujian kami (HTTP 429) |
| `S2_API_KEY` | tanpa kunci, Semantic Scholar menolak semua pencarian dalam pengujian kami (HTTP 429) |
| `NCBI_API_KEY` | batas permintaan PubMed lebih tinggi |

Jika asisten berjalan tanpa akses internet, alat ini mendaftar URL yang dibutuhkan dan menerima jawabannya dari peramban.
Jika [konektor SciSpace](https://claude.com/marketplace/connectors/scispace) terhubung, asisten juga mencari di sana untuk entri yang
belum terselesaikan oleh layanan lain. Konektor ini opsional.
Untuk entri yang masih belum ketemu, terutama artikel tanpa DOI, asisten mencari judulnya di web dengan alat pencariannya sendiri,
membuka laman jurnal, GARUDA, atau repositorinya, lalu skrip mencocokkan isi laman itu dengan sitasi. Anda tidak perlu membuka
tautan satu per satu. Langkah ini membutuhkan asisten yang punya pencarian web, dan artikel yang tidak ada di internet tetap tidak
ketemu. Google Scholar tidak dipakai karena tidak menyediakan API.
Daftar host ada di [README bahasa Inggris](README.md#access-and-keys).

Skrip tidak mengunggah naskah. Yang dikirim ke layanan di atas adalah judul, penulis pertama, tahun, dan pengenal seperti DOI. Entri
yang judulnya tidak terbaca tidak dicari. Judul yang salah terbaca tetap dikirim apa adanya, jadi periksa dulu hasil ekstraksinya
(`cv.py extract`) sebelum mengaudit naskah rahasia. Dengan `--offline`, skrip tidak mengirim apa pun. Jika Anda memakai asisten daring
seperti Claude atau ChatGPT, berkas yang dilampirkan diproses oleh penyedia asisten tersebut.

## Keterbatasan

- NOT_FOUND tidak membuktikan referensi itu karangan, dan NO_NOTICE_FOUND tidak membuktikan artikel bebas dari retraksi.
- Daftar pustaka dari PDF atau gaya yang tidak umum bisa salah terbaca. Periksa hasil pembacaannya.
- Kami tidak menemukan API publik GARUDA. Laman GARUDA hanya terjangkau lewat pencarian web oleh asisten.
- Untuk klaim, alat ini hanya membuktikan bahwa kutipannya ada di sumber. Apakah kutipan itu mendukung klaim tetap dinilai manusia.
- Naskah Word asli tidak pernah diubah. Komentar hanya ditulis di salinannya, dan field Zotero atau Mendeley di salinan itu tetap utuh.

## Pengujian

```bash
pip install pytest && python -m pytest tests          # 335 tes, tanpa jaringan
python tests/live_check.py                            # layanan asli
```

Semua 335 tes luring lulus. Tes langsung dijalankan di GitHub Actions pada 25 Desember 2026: kesepuluh hasil yang diharapkan
cocok. Jawaban pada contoh dibaca lewat peramban. Pada tes langsung, buku teks Incropera 2007 dinilai METADATA_MISMATCH karena
Open Library hanya mencatat dua dari empat penulisnya dan tahun 2006, jadi periksa hasil untuk buku secara manual. OpenAlex menolak
sebagian pencarian tanpa kunci, pada beberapa tes hampir semuanya. Semantic Scholar menolak semuanya. PubMed baru diuji dengan jawaban tiruan. Ulasan tujuh proyek serupa dan keputusan desain ada di
[`docs/AUDIT.md`](docs/AUDIT.md) (bahasa Inggris).

## Kredit

Tidak ada kode yang disalin dari proyek yang diulas di [`docs/AUDIT.md`](docs/AUDIT.md). Meski begitu, proyek ini memakai karya orang lain:

| Karya | Cara dipakai | Lisensi |
|---|---|---|
| [Gaya CSL](https://github.com/citation-style-language/styles), proyek Citation Style Language dan para penulis yang tercantum di tiap berkas | dua belas berkas gaya disertakan tanpa perubahan di `assets/csl` | CC BY-SA 3.0 |
| [citeproc-py](https://github.com/citeproc-py/citeproc-py) | dependensi opsional untuk menyusun format referensi; tidak disertakan | BSD-2-Clause-Views |
| [pypdf](https://github.com/py-pdf/pypdf) | dependensi opsional untuk membaca PDF; tidak disertakan | BSD-3-Clause |
| [ref-verify](https://github.com/Moonweave-Research/ref-verify), Moonweave-Research | gagasan: "belum terkonfirmasi" dipisahkan dari "salah" | MIT |
| [citation_verification](https://github.com/Agents4Academia-AI/citation_verification), Agents4Academia-AI | gagasan: kutipan bukti untuk setiap klaim | MIT |

Lima proyek lain dibaca sebagai pembanding: [CiteCheck](https://github.com/color4-alt/CiteCheck),
[citation-verification-skill](https://github.com/SteadfastAsArt/citation-verification-skill),
[skillz](https://github.com/jkitchin/skillz), [verify-references](https://github.com/leondebeer/verify-references), dan
[refchecker](https://github.com/markrussinovich/refchecker). Terima kasih kepada para pembuatnya, juga kepada layanan terbuka
yang menjawab pencarian: Crossref, DataCite, PubMed, Europe PMC, OpenAlex, Semantic Scholar, arXiv, Open Library, DOAJ, dan SciSpace.

## Lisensi

Kode dan teks: MIT. Gaya CSL di `assets/csl`: CC BY-SA 3.0, dari [proyek Citation Style Language](https://citationstyles.org/).
