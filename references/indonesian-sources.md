# Sumber Indonesia / Indonesian sources

Banyak jurnal, skripsi, dan peraturan Indonesia tidak ada di Crossref atau OpenAlex. Karena itu hasil negatif ditandai
UNVERIFIABLE, bukan NOT_FOUND, sampai sumber di bawah ini diperiksa.

Many Indonesian journals, theses and regulations are missing from Crossref and OpenAlex. A negative result is therefore
UNVERIFIABLE, not NOT_FOUND, until these sources have been checked.

| Jenis / Kind | Periksa / Check |
|---|---|
| Artikel jurnal / article | DOAJ (otomatis / automatic), SciSpace (jika konektornya ada / if its connector is available), pencarian web oleh asisten / web search by the assistant, GARUDA `https://garuda.kemdiktisaintek.go.id/`, laman jurnal (OJS), DOI pada halaman artikel |
| Akreditasi jurnal / accreditation | SINTA. Akreditasi menilai jurnal, bukan membuktikan artikelnya ada / it rates the journal and does not prove that an article exists |
| Skripsi, tesis, disertasi / thesis | Repositori perguruan tinggi / the university's repository |
| Buku / book | Katalog Perpustakaan Nasional, ISBN, laman penerbit |
| Peraturan / regulation | JDIH lembaga penerbit, basis data peraturan BPK |

No public GARUDA API was found when this skill was written (December 2026), so
there is no adapter. GARUDA pages do turn up in an ordinary web search for the title. Open such a page as a normal reader, do not scrape
the site, and record it in a `--web` file (see "Web search" in `verification-policy.md`).

## Hal yang sering keliru / Common traps

- **Nama tanpa marga.** "Suharto Budi Santoso" dapat diindeks sebagai Santoso, Suharto, atau nama lengkap. Urutan nama
  yang berbeda bukan bukti salah. / Names without a family name are split in different ways.
- **Judul dua bahasa.** Crossref kadang hanya memuat judul Inggris. Cocokkan penulis, tahun, volume, dan halaman, lalu
  buka halaman artikelnya. / Crossref may hold only the English title.
- **Nama jurnal berubah** atau memuat singkatan (misalnya "TDM"). / Journal names change.
- **Tahun terbit dan tahun unggah** pada OJS dapat berbeda. / Issue year and upload year can differ.
- **DOI tercetak tetapi tidak aktif.** Sebagian jurnal mencetak DOI yang belum didaftarkan. Laporkan sebagai
  DOI_NOT_REGISTERED; artikelnya sendiri mungkin nyata. / Some journals print DOIs that were never registered.
- **Peraturan** dikutip dengan jenis, nomor, tahun, dan judul. Periksa juga apakah sudah diubah atau dicabut. / Check
  whether a regulation was amended or repealed.
