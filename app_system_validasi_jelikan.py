# ############################################################
# SISTEM VALIDASI DATA JELIKAN - MDPI
# ############################################################
# Isi program:
#   BAGIAN 0 : Import library dan fungsi umum
#
#   SISTEM 1 : DATA SAMPLING (JELIKAN)
#       1.1  Sheet 1-Trip Info
#       1.2  Sheet 2-Umpan Info
#       1.3  Sheet 3-Bycatch Info
#       1.4  Sheet 4-RingkasanSmall
#       1.5  Sheet 5-SmallFish
#       1.6  Sheet 6-RingkasanLarge
#       1.7  Sheet 7-LargeFish
#       1.8  Sheet 8-ETP
#       1.9  Sheet 9-Unloading
#       1.10 Daftar sheet dan proses validasi
#
#   SISTEM 2 : DATA LOGBOOK
#       2.1  Pengaturan
#       2.2  Aturan per sheet
#       2.3  Proses validasi
#
#   BAGIAN 3 : Tampilan aplikasi
#       3.1  Baca file dan cache
#       3.2  Header dan footer
#       3.3  Hasil Data Sampling
#       3.4  Hasil Data Logbook
#       3.5  Jalankan aplikasi
#
# Isi setiap sheet di Sistem 1:
#   a. Pengaturan dan tabel acuan
#   b. Kolom yang boleh kosong
#   c. Hitungan awal (kalau ada)
#   d. Aturan validasi, urut sesuai kolom di sheet
#   e. Daftar pengaturan sheet (SHEET_xxx)
#
# Menambah aturan:
#   - Data Sampling : tulis di fungsi validasi sheet tersebut (bagian d)
#   - Sheet baru    : buat bagian baru, lalu daftarkan di DAFTAR_SHEET_SAMPLING (1.10)
#   - Data Logbook  : tulis di bagian 2.2, lalu daftarkan di VALIDATOR_LOGBOOK
# ############################################################

# ############################################################
# BAGIAN 0 : IMPORT LIBRARY DAN FUNGSI UMUM
# ############################################################
import streamlit as st
import pandas as pd
import calendar
import math
import re
from PIL import Image
from io import BytesIO


def _num(x):
    """Ubah ke angka. Kalau bukan angka hasilnya NaN."""
    return pd.to_numeric(x, errors="coerce")


def _bulat(x):
    """Ubah ke bilangan bulat. Kalau tidak bisa hasilnya None."""
    try:
        return int(x) if math.isfinite(x) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _teks_kosong(nilai):
    """Cek sel kosong (termasuk spasi saja atau tulisan 'nan')."""
    teks = str(nilai).strip()
    return pd.isna(nilai) or teks == "" or teks.lower() == "nan"


def cek_kolom_kosong(row, kolom_list, kolom_dilewati=()):
    """Cek kolom kosong, kecuali kolom yang boleh kosong."""
    error = []
    for kolom in kolom_list:
        if kolom in kolom_dilewati:
            continue
        if pd.isna(row[kolom]) or str(row[kolom]).strip() == "":
            error.append(f"data {kolom} kosong")
    return error


def susun_catatan(error):
    """Gabungkan semua masalah jadi satu catatan."""
    if len(error) == 0:
        return "Data Valid"
    return "; ".join(error) + " (data perlu dicek)"


# ############################################################
# ############################################################
# SISTEM 1 : DATA SAMPLING (JELIKAN)
# ############################################################
# ############################################################
# Setiap fungsi validasi menerima satu baris data (row) dan konteks,
# lalu mengembalikan daftar masalah. Konteks berisi hitungan awal per file.


# ============================================================
# 1.1 SHEET : 1-Trip Info
# ============================================================
# Kolom yang dicek:
#   enumerator1, enumerator2 ..................... salah satu harus diisi
#   grid1_fishing_groud, grid2_fishing_groud ..... grid tersedia dan tidak jauh dari area tangkapan
#   satuan_trip, lama_jam, lama_hari ............. lama trip sesuai satuan J / H
#   penggunaan_bbm ............................... batas wajar BBM per hari sesuai site
#   penggunaan_es ................................ boleh 0, tidak melebihi batas atas ES per hari sesuai site
#   kapasitas_kapal, panjang_kapal, kapasitas_mesin  tidak boleh 0 atau kosong
#   k_alattangkap ................................ harus HL
#   rumpon, teknik_pencarian_lokasi_tuna, jumlah rumpon  harus konsisten
#   jumlah_hari_memancing ........................ tidak melebihi lama_hari, dan lama_hari
#                                                  paling banyak 3 hari di atasnya
#   kedalaman min, kedalaman max ................. diisi, min tidak lebih dari max, 0 - 300
#   jumlah palka, kapasitas palka ................ boleh 0 tapi tidak boleh kosong
#   kolom lain ................................... wajib diisi, kecuali yang ada di bagian b

# --- a1. Grid lokasi tangkapan (grid1_fishing_groud & grid2_fishing_groud) ---
# Kode grid = huruf grid1 + angka grid2, contoh P + 37 = P37.
# Area tangkapan dibuat per kabupaten dari daftar fishing ground per site tahun 2012-2026.
# Grid yang merupakan kesalahan input tidak dimasukkan ke area.
# Grid utama tiap site ditambah semua grid historis yang bersambung dengannya
# (kiri, kanan, atas, bawah) menjadi area kabupaten. Grid yang terpisah jauh tidak dimasukkan.
# Grid boleh keluar 1 kotak dari area. Kalau 2 kotak atau lebih, ditandai anomali lokasi.
GRID_TOLERANSI = 1
GRID_DIAGONAL = False   # True kalau kotak serong juga dihitung bersebelahan
# Site yang belum ada di SITE_Kabupaten:
# False = dilewati, True = diberi catatan "site belum terdaftar di referensi grid".
GRID_CATAT_SITE_TIDAK_TERDAFTAR = False

# Grid yang tetap anomali untuk site tertentu karena ada di seberang daratan
# (hanya Pulau Seram dan Ilomata - Bolaang Mongondow Selatan).
_SERAM_UTARA = ["O36", "O37", "O38", "O39"]   # perairan utara Seram
_SERAM_SELATAN = ["P36", "P37", "P38"]        # perairan selatan Seram dan Ambon
GRID_ANOMALI_SITE = {
    # Bolaang Mongondow Selatan: Ilomata di pantai selatan, K32 di sisi utara
    "Sulut - Ilomata Kab. Bolaang Mongondow Selatan": ["K32"],
    # Site di pantai utara Seram: perairan selatan Seram anomali
    "Maluku - Parigi Kab. Malteng": _SERAM_SELATAN,
    "Maluku - Sesar Kab. Seram Bagian Timur": _SERAM_SELATAN,
    # Site di pantai selatan Seram, Ambon, dan Banda: perairan utara Seram anomali
    "Maluku - Asilulu Kab. Maluku Tengah": _SERAM_UTARA,
    "Maluku - Aira Kab. Malteng": _SERAM_UTARA,
    "Maluku - Ampera Kab. Malteng": _SERAM_UTARA,
    "Maluku - Haruo Kab. Malteng": _SERAM_UTARA,
    "Maluku - Liang Kab.Maluku Tengah": _SERAM_UTARA,
    "Maluku - Missa Kab. Maluku Tengah": _SERAM_UTARA,
    "Maluku - Sakanusa Kab. Malteng": _SERAM_UTARA,
    "Maluku - Supullesy Kab. Malteng": _SERAM_UTARA,
    "Maluku - Tehoru Kab. Malteng": _SERAM_UTARA,
    "Maluku - Yaholu Kab. Malteng": _SERAM_UTARA,
    "Maluku - Yainuelo Kab. Malteng": _SERAM_UTARA,
    "Maluku -  Banda Neira Kab.Maluku Tengah": _SERAM_UTARA,
}

# Grid tambahan yang dibolehkan untuk site tertentu (di luar area dan toleransi 1 kotak)
GRID_IZIN_SITE = {
    "Sulut - Ilomata Kab. Bolaang Mongondow Selatan": ["K33", "M31", "M32"],
    # Bulukumba: baris T dan U dibolehkan dari kolom 26 sampai 31
    "Sulsel - Tanah Jaya Kab. Bulukumba": [f"{h}{a}" for h in "TU" for a in range(26, 32)],
    # Bone: Q31 dan Q32 dibolehkan untuk semua site di Kabupaten Bone
    "Sulsel - Lapecce Kab. Bone": ["Q31", "Q32"],
    "Sulsel - Lonrae Kab. Bone": ["Q31", "Q32"],
    "Sulsel - Cumpae Kab. Bone": ["Q31", "Q32"],
    "Sulsel - Tippulue Kab. Bone": ["Q31", "Q32"],
}

# Kabupaten tiap landing site (site yang ada di daftar fishing ground 2012-2026)
SITE_Kabupaten = {
    "NTB - Labuhan Lombok Timur": "Lombok Timur",
    "NTB - Sumbawa Besar": "Sumbawa",
    "NTT - Bebeng Kab. Sikka": "Sikka",
    "NTT - Wuring Kab. Sikka": "Sikka",
    "NTT - Nangahale Kab. Sikka": "Sikka",
    "Sulsel - Lapecce Kab. Bone": "Bone",
    "Sulsel - Lonrae Kab. Bone": "Bone",
    "Sulsel - Cumpae Kab. Bone": "Bone",
    "Sulsel - Tippulue Kab. Bone": "Bone",
    "Maluku - Air Buaya Kab. Buru": "Buru",
    "Maluku - Waipure Kab. Buru": "Buru",
    "Maluku - Wailihang Kab. Buru": "Buru",
    "Maluku - Wamlana Kab. Buru": "Buru",
    "Maluku - Asilulu Kab. Maluku Tengah": "Maluku Tengah",
    "NTT - PPI. Oeba Kota Kupang": "Kupang",
    "Maluku - Bara Kab. Buru": "Buru",
    "Maluku - Namsina Kab. Buru": "Buru",
    "Maluku - Waprea Kab. Buru": "Buru",
    "Maluku - Aira Kab. Malteng": "Maluku Tengah",
    "Maluku - Sakanusa Kab. Malteng": "Maluku Tengah",
    "Maluku - Supullesy Kab. Malteng": "Maluku Tengah",
    "Maluku - Yaholu Kab. Malteng": "Maluku Tengah",
    "Maluku - Fatmite Kab. Bursel": "Buru Selatan",
    "Maluku - Nalbesi Kab. Bursel": "Buru Selatan",
    "Maluku - Pasir Putih Kab. Bursel": "Buru Selatan",
    "Maluku - Nanali Kab. Bursel": "Buru Selatan",
    "Maluku - Haruo Kab. Malteng": "Maluku Tengah",
    "Maluku -  Banda Neira Kab.Maluku Tengah": "Maluku Tengah",
    "Maluku - Yainuelo Kab. Malteng": "Maluku Tengah",
    "Maluku - Parigi Kab. Malteng": "Maluku Tengah",
    "Maluku - Hatawano Kab. Buru": "Buru",
    "Maluku - Sesar Kab. Seram Bagian Timur": "Seram Bagian Timur",
    "Maluku Utara - Madapolo Barat Kab. Halmahera Selatan": "Halmahera Selatan",
    "Maluku Utara - Waringin Kab. Halmahera Selatan": "Halmahera Selatan",
    "Sulut-Kota Manado": "Manado",
    "Maluku - Waplau Kab. Buru": "Buru",
    "Maluku - Liang Kab.Maluku Tengah": "Maluku Tengah",
    "Maluku Utara - Kampung Makasar Timur Kota Ternate": "Kota Ternate",
    "Maluku Utara – Daeo Majiko Kab. Pulau Morotai": "Pulau Morotai",
    "Maluku Utara – Kupal Kab. Halmahera Selatan": "Halmahera Selatan",
    "Maluku Utara – Bajo Kab. Kepulauan Sula": "Kepulauan Sula",
    "NTB-  Karumbu Kab. Bima": "Bima",
    "Maluku - Tehoru Kab. Malteng": "Maluku Tengah",
    "Sulut-Minaesa Kab. Minahasa Utara": "Minahasa Utara",
    "Maluku Utara - Madapolo Kab. Halmahera Selatan": "Halmahera Selatan",
    "NTB - Kore Kab. Bima": "Bima",
    "Gorontalo - Tanjung Keramat Kota Gorontalo": "Kota Gorontalo",
    "Maluku – Tanjung Karang Kab. Buru": "Buru",
    "Maluku - Ampera Kab. Malteng": "Maluku Tengah",
    "Maluku Utara - Madapolo Timur Kab. Halmahera Selatan": "Halmahera Selatan",
    "Sulut-Malebur Kab. Kepulauan Sangihe": "Kepulauan Sangihe",
    "Maluku - Missa Kab. Maluku Tengah": "Maluku Tengah",
    "Maluku Utara – Sangowo Kab. Pulau Morotai": "Pulau Morotai",
    "Maluku Utara - Jikotamo Kab. Halmahera Selatan": "Halmahera Selatan",
    "Maluku Utara - Jambula Kota Ternate": "Kota Ternate",
    "Maluku Utara – Tongute-Ternate Kab. Halmahera Barat": "Halmahera Barat",
    "Sulsel - Tanah Jaya Kab. Bulukumba": "Bulukumba",
    "NTB - Sukadana - Kab. Lombok Utara": "Lombok Utara",
    "NTT - Kabir Kab. Alor": "Alor",
    "Sulut - Ilomata Kab. Bolaang Mongondow Selatan": "Bolaang Mongondow Selatan",
}

# Area tangkapan tiap kabupaten
GRID_Kabupaten_Ref = {
    "Lombok Timur": [  # 1 site
        "S24", "S25", "S26", "S27", "T23", "T24", "T25", "T26", "T27", "T28", "U23", "U24",
        "U25", "U26", "U27", "U29", "V23", "V24", "V25", "V26", "V27", "V28", "V29", "W23",
        "W24", "W25", "W26", "W27", "W28", "W29", "X24", "X25", "X26", "X27", "X28", "X29",
        "Y24", "Y26", "Y27", "Y28", "Y29",
    ],
    "Sumbawa": ["T25", "T26", "U25", "U26"],  # 1 site
    "Kupang": [  # 1 site
        "S32", "S33", "S34", "S35", "T28", "T29", "T31", "T32", "T33", "T34", "T35", "T36",
        "U24", "U29", "U30", "U31", "U32", "U33", "U34", "U35", "U36", "U37", "V24", "V27",
        "V28", "V29", "V30", "V31", "V32", "V33", "V34", "V35", "V36", "V37", "W24", "W25",
        "W26", "W27", "W28", "W29", "W30", "W31", "W32", "W33", "W34", "W35", "W36", "W37",
        "W38", "X26", "X27", "X28", "X29", "X30", "X31", "X32", "X33", "X35", "Y28", "Y29",
        "Y30", "Z28", "Z29", "Z30",
    ],
    "Sikka": ["T29", "T30", "U29", "U30"],  # 3 site
    "Bone": [  # 4 site
        "P28", "Q28", "Q29", "R28", "R29", "S28", "S29", "S30", "S31", "T29", "T30", "T31",
    ],
    "Buru": ["N34", "O32", "O33", "O34", "O35", "P33", "P34", "Q33"],  # 10 site
    "Maluku Tengah": [  # 13 site
        "O34", "O35", "O36", "O37", "P34", "P35", "P36", "P37", "P38", "Q36", "Q37", "Q38",
        "Q39", "R37", "R38",
    ],
    "Minahasa Utara": ["J32", "J33", "K32", "K33"],  # 1 site
    "Buru Selatan": ["O32", "O33", "O34", "P33", "P34", "Q33", "Q34"],  # 4 site
    "Seram Bagian Timur": ["O37", "O38"],  # 1 site
    "Halmahera Selatan": ["L34", "L35", "M35", "M36", "N35", "N36", "N37"],  # 6 site
    "Manado": ["I31", "I32", "J31", "J32", "J33", "J34", "K32", "K34"],  # 1 site
    "Kota Ternate": ["K34", "K35", "L34", "L35", "L36", "M35"],  # 2 site
    "Pulau Morotai": ["J35", "J36", "K36", "L36"],  # 2 site
    "Kepulauan Sula": ["N33", "N34", "N35", "O33", "O34"],  # 1 site
    "Bima": ["T26", "U25", "U26", "V25", "V26"],  # 2 site
    "Kota Gorontalo": ["L30", "L31", "L32", "M30", "M31", "M32", "M33"],  # 1 site
    "Kepulauan Sangihe": ["I33"],  # 1 site
    "Halmahera Barat": ["K35"],  # 1 site
    "Bulukumba": ["Q28", "R28", "R29", "S28", "S29", "T28", "T29"],  # 1 site
    "Lombok Utara": ["T24"],  # 1 site
    "Alor": ["T31", "T32", "T33", "U32"],  # 1 site
    "Bolaang Mongondow Selatan": ["L32"],  # 1 site
}



def _kunci_site(nama):
    """Samakan penulisan nama site (tanda hubung, spasi, huruf besar kecil)."""
    teks = str(nama).replace("ΓÇô", "-").replace("\u2013", "-").replace("\u2014", "-")
    teks = re.sub(r"\s*-\s*", " - ", teks)
    teks = re.sub(r"\s*\.\s*", ". ", teks)
    return re.sub(r"\s+", " ", teks).strip().lower()


# Grid yang tersedia: huruf C - Z (atas ke bawah) dan angka 0 - 48 (kiri ke kanan)
GRID_HURUF = "CDEFGHIJKLMNOPQRSTUVWXYZ"
GRID_ANGKA = range(0, 49)


def grid_referensi(grid):
    """Cek apakah kode grid tersedia."""
    return grid[:1] in GRID_HURUF and grid[1:].isdigit() and int(grid[1:]) in GRID_ANGKA


def _grid_tetangga(grid, toleransi, diagonal):
    """Daftar grid di sekitar sebuah grid (kiri, kanan, atas, bawah)."""
    if not grid_referensi(grid):
        return {grid}
    baris, kolom = GRID_HURUF.index(grid[0]), int(grid[1:])
    hasil = set()
    for d_baris in range(-toleransi, toleransi + 1):
        for d_kolom in range(-toleransi, toleransi + 1):
            if not diagonal and abs(d_baris) + abs(d_kolom) > toleransi:
                continue
            b, k = baris + d_baris, kolom + d_kolom
            if 0 <= b < len(GRID_HURUF) and k in GRID_ANGKA:
                hasil.add(f"{GRID_HURUF[b]}{k}")
    return hasil


# Area yang dibolehkan per kabupaten (dihitung sekali)
GRID_DIIZINKAN = {
    kab: set().union(*(_grid_tetangga(g, GRID_TOLERANSI, GRID_DIAGONAL) for g in grid))
    for kab, grid in GRID_Kabupaten_Ref.items()
    if grid   # kabupaten dengan daftar grid kosong dilewati
}
KABUPATEN_SITE = {_kunci_site(site): kab for site, kab in SITE_Kabupaten.items()}
ANOMALI_SITE = {_kunci_site(site): set(grid) for site, grid in GRID_ANOMALI_SITE.items()}
IZIN_SITE = {_kunci_site(site): set(grid) for site, grid in GRID_IZIN_SITE.items()}


# --- a2. Batas penggunaan BBM per site (penggunaan_bbm) ---
# Batas dalam liter per hari, dari data Trip Info 2026 (data_ref_bbm.xlsx, sheet Ref BBM Site).
# BBM per hari = penggunaan_bbm dibagi lama_hari. Satuan J atau lama_hari 0 dihitung 1 hari.
# Contoh Tanah Jaya (5, 54): trip 2 hari boleh 10 - 108 liter.
# Site yang tidak ada di daftar ini hanya dicek BBM terisi angka dan lebih dari 0.
BBM_BATAS_SITE = {
    # site: (batas bawah, batas atas) liter per hari
    "Gorontalo - Tanjung Keramat Kota Gorontalo": (3, 45),
    "Maluku - Haruo Kab. Malteng": (7, 70),
    "Maluku - Nanali Kab. Bursel": (5, 48),
    "Maluku - Pasir Putih Kab. Bursel": (5, 53),
    "Maluku - Sakanusa Kab. Malteng": (8, 79),
    "Maluku - Tehoru Kab. Malteng": (6, 70),
    "Maluku - Wailihang Kab. Buru": (6, 58),
    "Maluku - Waipure Kab. Buru": (6, 59),
    "Maluku - Wamlana Kab. Buru": (6, 60),
    "Maluku - Waprea Kab. Buru": (6, 77),
    "Maluku - Yaholu Kab. Malteng": (7, 66),
    "Maluku Utara - Kampung Makasar Timur Kota Ternate": (7, 150),   # trip 1 hari 150 L masih wajar
    "Maluku utara - Bajo Kab. Kepulauan Sula": (6, 101),
    "Maluku utara - Sangowo Kab. Pulau Morotai": (6, 100),           # 70 - 100 L masih wajar
    "Maluku - Tanjung Karang Kab. Buru": (5, 53),
    "NTB - Kore Kab. Bima": (5, 48),
    "NTB - Sukadana - Kab. Lombok Utara": (6, 65),
    "NTT - Kabir Kab. Alor": (6, 58),
    "Sulsel - Lonrae Kab. Bone": (7, 109),
    "Sulsel - Tanah Jaya Kab. Bulukumba": (5, 54),
    "Sulut - Ilomata Kab. Bolaang Mongondow Selatan": (8, 77),
}
CATATAN_BBM = "penggunaan BBM dgn lama hari trip tidak sesuai"

# --- a3. Batas penggunaan ES per site (penggunaan_es) ---
# Batas atas dalam ES per hari, dari data Trip Info 2026 (sudah ditambah 60 sebagai kelonggaran).
# ES per hari = penggunaan_es dibagi lama_hari. Satuan J atau lama_hari 0 dihitung 1 hari.
# ES boleh 0 (nelayan tidak membawa es), jadi tidak ada batas bawah.
# Contoh Kore (155): trip 3 hari paling banyak 465.
# Site di ES_BATAS_PER_TRIP juga punya batas per trip, karena es dibawa dalam jumlah tetap
# walaupun trip lebih pendek. ES lolos kalau masih di bawah salah satu batas.
# Site yang tidak ada di daftar ini hanya dicek ES berisi angka dan tidak minus.
ES_BATAS_ATAS_SITE = {
    "Gorontalo - Tanjung Keramat Kota Gorontalo": 194,
    "Maluku - Haruo Kab. Malteng": 93,
    "Maluku - Nanali Kab. Bursel": 98,
    "Maluku - Pasir Putih Kab. Bursel": 98,
    "Maluku - Sakanusa Kab. Malteng": 98,
    "Maluku - Tehoru Kab. Malteng": 120,
    "Maluku - Wailihang Kab. Buru": 90,
    "Maluku - Waipure Kab. Buru": 95,
    "Maluku - Wamlana Kab. Buru": 89,
    "Maluku - Waprea Kab. Buru": 93,
    "Maluku - Yaholu Kab. Malteng": 93,
    "Maluku Utara - Kampung Makasar Timur Kota Ternate": 427,
    "Maluku utara - Bajo Kab. Kepulauan Sula": 103,
    "Maluku utara - Sangowo Kab. Pulau Morotai": 240,
    "Maluku - Tanjung Karang Kab. Buru": 110,
    "NTB - Kore Kab. Bima": 155,
    "NTB - Sukadana - Kab. Lombok Utara": 89,
    "NTT - Kabir Kab. Alor": 102,
    "Sulsel - Lonrae Kab. Bone": 426,
    "Sulsel - Tanah Jaya Kab. Bulukumba": 368,
    "Sulut - Ilomata Kab. Bolaang Mongondow Selatan": 108,
}
ES_BATAS_PER_TRIP = {
    # site: batas atas ES satu trip, tidak melihat lama hari
    "Gorontalo - Tanjung Keramat Kota Gorontalo": 660,
    "Maluku Utara - Kampung Makasar Timur Kota Ternate": 1160,
    "Sulsel - Tanah Jaya Kab. Bulukumba": 2435,
}
CATATAN_ES = "Cek penggunaan es"

# --- b. Kolom boleh kosong ---
KOLOM_DILEWATI_TRIP_INFO = [
    "enumerator1", "enumerator2",
    "kapasitas_kapal", "panjang_kapal", "kapasitas_mesin",
    "kedalaman min", "kedalaman max", "jumlah palka", "kapasitas palka",
    "handline_troll", "alat_tangkap_lain", "tipe_template", "tlc",
    "spot trace", "flywire", "pds", "gps", "gps merk",
    "Kapal andon", "asal andon", "Fairtrade name",
    "Deskripsi Kesesuaian", "Deskripsi Kendala Nelayan",
    "tipe_mata_pancing",
]


# --- d. Aturan validasi ---
# Cek penggunaan BBM
BATAS_BBM = {_kunci_site(site): batas for site, batas in BBM_BATAS_SITE.items()}


def validasi_bbm(row):
    """Cek penggunaan_bbm terhadap batas per hari site tersebut."""
    raw = row.get("penggunaan_bbm")
    if _teks_kosong(raw):
        return []  # kosong sudah ditangani cek kolom kosong
    bbm = _num(raw)
    if pd.isna(bbm) or bbm <= 0:
        return [CATATAN_BBM]
    batas = BATAS_BBM.get(_kunci_site(row.get("n_tpi")))
    if batas is None:
        return []  # site belum punya batas BBM
    lama_hari = _num(row.get("lama_hari"))
    hari = lama_hari if pd.notna(lama_hari) and lama_hari >= 1 else 1
    bawah, atas = batas
    if bbm < bawah * hari or bbm > atas * hari:
        return [CATATAN_BBM]
    return []


# Cek penggunaan ES
BATAS_ES = {_kunci_site(site): batas for site, batas in ES_BATAS_ATAS_SITE.items()}
ES_PER_TRIP = {_kunci_site(site): batas for site, batas in ES_BATAS_PER_TRIP.items()}


def validasi_es(row):
    """Cek penggunaan_es: boleh 0, tapi tidak boleh melebihi batas atas per hari site."""
    raw = row.get("penggunaan_es")
    if _teks_kosong(raw):
        return []  # kosong sudah ditangani cek kolom kosong
    es = _num(raw)
    if pd.isna(es) or es < 0:
        return [CATATAN_ES]
    kunci = _kunci_site(row.get("n_tpi"))
    atas = BATAS_ES.get(kunci)
    if atas is None:
        return []  # site belum punya batas ES
    lama_hari = _num(row.get("lama_hari"))
    hari = lama_hari if pd.notna(lama_hari) and lama_hari >= 1 else 1
    batas = atas * hari
    if kunci in ES_PER_TRIP:
        batas = max(batas, ES_PER_TRIP[kunci])  # pakai batas yang lebih besar
    if es > batas:
        return [CATATAN_ES]
    return []


# Cek grid lokasi tangkapan
def validasi_grid(row):
    """Cek grid tersedia dan masih di area tangkapan kabupaten site."""
    error = []
    g1_raw, g2_raw = row.get("grid1_fishing_groud"), row.get("grid2_fishing_groud")
    if _teks_kosong(g1_raw) or _teks_kosong(g2_raw):
        return error  # kosong sudah ditangani cek kolom kosong

    g1 = str(g1_raw).strip().upper()
    g2 = _num(g2_raw)
    grid = f"{g1}{int(g2)}" if pd.notna(g2) and g2 % 1 == 0 else f"{g1}{str(g2_raw).strip()}"
    if not grid_referensi(grid):
        error.append(f"grid {grid} tidak tersedia")
        return error
    site = row.get("n_tpi")
    kab = KABUPATEN_SITE.get(_kunci_site(site))
    if kab not in GRID_DIIZINKAN:
        if GRID_CATAT_SITE_TIDAK_TERDAFTAR:
            error.append(f"site {site} belum terdaftar di referensi grid")
        return error
    kunci = _kunci_site(site)
    boleh = grid in GRID_DIIZINKAN[kab] or grid in IZIN_SITE.get(kunci, ())
    if not boleh or grid in ANOMALI_SITE.get(kunci, ()):
        error.append(f"grid {grid} di luar area tangkapan Kab. {kab} (anomali lokasi)")
    return error


# Cek per baris, urut sesuai kolom di sheet
def validasi_trip_info(row, konteks):
    error = []

    # Kolom: enumerator1, enumerator2
    if _teks_kosong(row.get("enumerator1")) and _teks_kosong(row.get("enumerator2")):
        error.append("enumerator 1 kosong")

    # Kolom: grid1_fishing_groud, grid2_fishing_groud
    error.extend(validasi_grid(row))

    # Kolom: satuan_trip, lama_jam, lama_hari
    satuan = str(row.get("satuan_trip", "")).strip().upper()
    lama_jam = _num(row.get("lama_jam"))
    lama_hari = _num(row.get("lama_hari"))
    hari_mancing = _num(row.get("jumlah_hari_memancing"))

    # Satuan J, lama_hari 0, lama_jam di bawah 48 jam dihitung 1 hari dan dianggap benar
    is_j_satu_hari = (
        satuan == "J"
        and pd.notna(lama_jam) and lama_jam < 48
        and pd.notna(lama_hari) and lama_hari == 0
    )

    # Trip satuan J 1 hari dengan 1 hari memancing dianggap benar
    is_pengecualian_valid = (
        is_j_satu_hari
        and pd.notna(hari_mancing) and hari_mancing == 1
    )

    if satuan == "J":
        # Satuan J: lama_jam 1 - 24 jam, lama_hari menyesuaikan dan tidak dicek.
        # lama_jam 0 atau lebih dari 24 jam berarti seharusnya satuan H,
        # kecuali lama_hari 0 dan lama_jam di bawah 48 jam (dihitung 1 hari).
        if pd.notna(lama_jam) and lama_jam < 1:
            error.append("Satuan J tapi lama_jam 0")
        elif pd.notna(lama_jam) and lama_jam > 24 and not is_j_satu_hari:
            error.append("lama_jam lebih dari 24 jam, seharusnya satuan trip H")
    elif satuan == "H":
        if pd.notna(lama_jam) and lama_jam != 0:
            error.append("lama_jam harus 0 karena satuan trip H")
        if pd.isna(lama_hari) or lama_hari == 0:
            error.append("lama_hari tidak boleh 0 atau kosong karena satuan trip H")

    # Kolom: penggunaan_bbm
    error.extend(validasi_bbm(row))

    # Kolom: penggunaan_es
    error.extend(validasi_es(row))

    # Kolom: kapasitas_kapal, panjang_kapal, kapasitas_mesin
    for col in ["kapasitas_kapal", "panjang_kapal", "kapasitas_mesin"]:
        val = _num(row.get(col))
        if pd.isna(val) or val == 0:
            error.append(f"{col} tidak boleh 0 dan kosong")

    # Kolom: k_alattangkap
    alat = str(row.get("k_alattangkap", "")).strip().upper()
    if alat != "HL":
        error.append("Alat tangkap bukan HL")

    # Kolom: rumpon, teknik_pencarian_lokasi_tuna, jumlah rumpon
    rumpon = str(row.get("rumpon", "")).strip().upper()
    teknik = str(row.get("teknik_pencarian_lokasi_tuna", "")).strip().lower()
    jml_rumpon = _num(row.get("jumlah rumpon"))

    if rumpon == "F":
        if "rumpon" not in teknik:
            error.append("kolom rumpon dan teknik pencarian tidak konsisten")
        if pd.isna(jml_rumpon) or jml_rumpon == 0:
            error.append("jumlah rumpon tidak sesuai (rumpon F jumlah rumpon tidak boleh kosong/0)")
    elif rumpon == "N":
        if "rumpon" in teknik:
            error.append("kolom rumpon dan teknik pencarian tidak konsisten")
        if pd.notna(jml_rumpon) and jml_rumpon != 0:
            error.append("jumlah rumpon tidak sesuai (rumpon N harusnya jumlah rumpon 0/kosong)")
    elif rumpon == "X":
        if "rumpon" not in teknik or teknik.replace(" ", "") == "rumpon":
            error.append("kolom rumpon dan teknik pencarian tidak konsisten")
        if pd.isna(jml_rumpon) or jml_rumpon == 0:
            error.append("jumlah rumpon tidak sesuai (rumpon X jumlah rumpon tidak boleh kosong/0)")

    # Kolom: jumlah_hari_memancing
    if pd.notna(hari_mancing) and pd.notna(lama_hari):
        if hari_mancing > lama_hari and not is_pengecualian_valid:
            error.append("Jumlah Hari Memancing lebih lama dari Jumlah Hari Trip")
        # lama_hari paling banyak 3 hari lebih dari jumlah_hari_memancing
        # (contoh: 1 hari memancing, lama_hari 1 - 4 lolos)
        elif lama_hari > hari_mancing + 3:
            error.append("cek lama hari trip dan hari memancing")

    # Kolom: kedalaman min, kedalaman max
    k_min = _num(row.get("kedalaman min"))
    k_max = _num(row.get("kedalaman max"))
    if pd.isna(k_min) or pd.isna(k_max):
        error.append("kedalaman min dan max tidak boleh kosong")
    else:
        if k_min > k_max:
            error.append("kedalaman min lebih besar dari kedalaman max")
        if not (0 <= k_min <= 300) or not (0 <= k_max <= 300):
            error.append("nilai kedalaman max lebih dari 300")

    # Kolom: jumlah palka, kapasitas palka
    for col in ["jumlah palka", "kapasitas palka"]:
        val_str = str(row.get(col, "")).strip()
        if val_str == "" or val_str.lower() == "nan":
            error.append(f"{col} boleh 0 tapi tidak boleh kosong")

    return error


# --- e. Pengaturan sheet ---
SHEET_TRIP_INFO = {
    "validasi": validasi_trip_info,
    "kolom_dilewati": KOLOM_DILEWATI_TRIP_INFO,
}


# ============================================================
# 1.2 SHEET : 2-Umpan Info
# ============================================================
# Kolom yang dicek:
#   kategori_umpan ............................... menentukan aturan berat dan kolom yang boleh kosong
#   total_umpan, estimasi_umpan .................. kategori A-E dan G: isi salah satu saja
#   kolom lain ................................... wajib diisi, kecuali yang ada di bagian b

# --- a. Pengaturan dan tabel acuan ---
KATEGORI_UMPAN_WAJIB_BERAT = ["A", "B", "C", "D", "E", "G"]  # kategori yang wajib ada berat umpan


# --- b. Kolom boleh kosong (sesuai kategori umpan) ---
def kolom_dilewati_umpan(row, kolom_list):
    kategori = str(row.get("kategori_umpan", "")).strip().upper()
    if kategori == "F":
        return ["grid1", "grid2", "total_umpan", "estimasi_umpan",
                "alattangkap_umpan", "domestic_or_import", "pengadaan_umpan"]
    return ["total_umpan", "estimasi_umpan", "domestic_or_import", "pengadaan_umpan"]


# --- d. Aturan validasi ---
def validasi_umpan(row, konteks):
    error = []
    kategori_umpan = str(row.get("kategori_umpan", "")).strip().upper()
    t_umpan = _num(row.get("total_umpan"))
    e_umpan = _num(row.get("estimasi_umpan"))

    has_total = pd.notna(t_umpan) and t_umpan > 0
    has_estimasi = pd.notna(e_umpan) and e_umpan > 0

    if kategori_umpan in KATEGORI_UMPAN_WAJIB_BERAT:
        if has_total and has_estimasi:
            error.append("pilih berat umpan salah satu (total ril atau estimasi)")
        elif not has_total and not has_estimasi:
            error.append("berat umpan kosong")
    return error



# --- e. Pengaturan sheet ---
SHEET_UMPAN = {
    "validasi": validasi_umpan,
    "kolom_dilewati": kolom_dilewati_umpan,
}


# ============================================================
# 1.3 SHEET : 3-Bycatch Info
# ============================================================
# Kolom yang dicek:
#   berat ........................................ 0,005 - 290 kg
#   harga_per_kg ................................. Rp500 - Rp200.000
#   kolom lain ................................... wajib diisi

# --- a. Pengaturan dan tabel acuan ---
BYCATCH_BERAT_MIN = 0.005     # kg
BYCATCH_BERAT_MAX = 290       # kg
BYCATCH_HARGA_MIN = 500       # Rp/kg
BYCATCH_HARGA_MAX = 200000    # Rp/kg


# --- b. Kolom boleh kosong ---
KOLOM_DILEWATI_BYCATCH = []


# --- d. Aturan validasi ---
def validasi_bycatch(row, konteks):
    error = []
    b_val = _num(row.get("berat"))
    if pd.notna(b_val) and (b_val > BYCATCH_BERAT_MAX or b_val < BYCATCH_BERAT_MIN):
        error.append("apakah berat sudah sesuai ?")

    harga_val = _num(row.get("harga_per_kg"))
    if pd.notna(harga_val) and (harga_val < BYCATCH_HARGA_MIN or harga_val >= BYCATCH_HARGA_MAX):
        error.append("apakah harga sudah sesuai ?")
    return error


# --- e. Pengaturan sheet ---
SHEET_BYCATCH = {
    "validasi": validasi_bycatch,
    "kolom_dilewati": KOLOM_DILEWATI_BYCATCH,
}


# ============================================================
# 1.4 SHEET : 4-RingkasanSmall
# ============================================================
# Belum ada aturan khusus. Semua kolom wajib diisi.

# --- a. Pengaturan dan tabel acuan ---
# (belum ada)


# --- b. Kolom boleh kosong ---
KOLOM_DILEWATI_RINGKASAN_SMALL = []


# --- d. Aturan validasi ---
def validasi_ringkasan_small(row, konteks):
    error = []
    # Aturan sheet 4-RingkasanSmall ditulis di sini
    return error


# --- e. Pengaturan sheet ---
SHEET_RINGKASAN_SMALL = {
    "validasi": validasi_ringkasan_small,
    "kolom_dilewati": KOLOM_DILEWATI_RINGKASAN_SMALL,
}


# ============================================================
# 1.5 SHEET : 5-SmallFish
# ============================================================
# Belum ada aturan khusus. Semua kolom wajib diisi.

# --- a. Pengaturan dan tabel acuan ---
# (belum ada)


# --- b. Kolom boleh kosong ---
KOLOM_DILEWATI_SMALL_FISH = []


# --- d. Aturan validasi ---
def validasi_small_fish(row, konteks):
    error = []
    # Aturan sheet 5-SmallFish ditulis di sini
    return error


# --- e. Pengaturan sheet ---
SHEET_SMALL_FISH = {
    "validasi": validasi_small_fish,
    "kolom_dilewati": KOLOM_DILEWATI_SMALL_FISH,
}


# ============================================================
# 1.6 SHEET : 6-RingkasanLarge
# ============================================================
# Belum ada aturan khusus. Semua kolom wajib diisi.

# --- a. Pengaturan dan tabel acuan ---
# (belum ada)


# --- b. Kolom boleh kosong ---
KOLOM_DILEWATI_RINGKASAN_LARGE = []


# --- d. Aturan validasi ---
def validasi_ringkasan_large(row, konteks):
    error = []
    # Aturan sheet 6-RingkasanLarge ditulis di sini
    return error


# --- e. Pengaturan sheet ---
SHEET_RINGKASAN_LARGE = {
    "validasi": validasi_ringkasan_large,
    "kolom_dilewati": KOLOM_DILEWATI_RINGKASAN_LARGE,
}


# ============================================================
# 1.7 SHEET : 7-LargeFish
# ============================================================
# Kolom yang dicek:
#   k_species .................................... YFT, BET, atau ALB
#   berat, panjang ............................... dicek dengan tabel YFT/BET/ALB_utuh_Ref
#   loin1_berat, loin1_panjang ................... YFT loin dicek dengan tabel YFT_Loin_Ref
#   karkas_panjang, karkas_berat ................. BET dan ALB: minimal satu pasangan lengkap
#   kolom lain ................................... wajib diisi, kecuali yang ada di bagian b

# --- a. Tabel acuan berat menurut panjang {panjang_cm: (berat_min, berat_max)} ---
YFT_Loin_Ref = {
    45: (2, 4.1), 46: (2, 3), 47: (2, 4.2), 48: (2, 3.7), 49: (2, 4.9), 50: (2, 3.46),
    51: (2, 3.6), 52: (2, 3.62), 53: (2, 3.51), 54: (2, 3.72), 55: (2, 3.9), 56: (2, 3.75),
    57: (2, 4.1), 58: (2, 4.32), 59: (2, 4.44), 60: (2.1, 4.6), 61: (2.1, 4.88), 62: (2.1, 5),
    63: (2.1, 5.1), 64: (2.2, 5.4), 65: (2.3, 5.74), 66: (2.7, 6.3), 67: (2.5, 6.3), 68: (2.7, 6.7),
    69: (2.9, 6.84), 70: (3, 7.4), 71: (3.2, 7.58), 72: (3.1, 7.63), 73: (3.2, 8.37), 74: (3.4, 8.5),
    75: (3.5, 8.6), 76: (3.8, 9.1), 77: (3.9, 9.7), 78: (4.1, 9.74), 79: (4.3, 9.92), 80: (4.5, 10.78),
    81: (4.7, 11.12), 82: (5, 11.23), 83: (4.9, 11.34), 84: (5.2, 12), 85: (5.8, 12.6), 86: (5.9, 13.4),
    87: (5.8, 12.9), 88: (5.8, 13.8), 89: (6.1, 13.6), 90: (7.26, 14.3), 91: (6.8, 14.58), 92: (7.7, 14.8),
    93: (8, 14.6), 94: (8.9, 15), 95: (7.5, 14), 96: (8.2, 15.01), 97: (7.6, 15.3), 98: (8.7, 15.5),
    99: (9.3, 15.1), 100: (10.1, 15.1)
}

YFT_utuh_Ref = {
    80: (10, 16.28), 81: (10, 16.36), 82: (10, 19.4), 83: (10, 14.29), 84: (10, 16), 85: (10, 19.78),
    86: (10, 17.85), 87: (10, 18.01), 88: (10, 19), 89: (10, 19.85), 90: (10, 21), 91: (10, 18.45),
    92: (10, 19), 93: (10, 19.1), 94: (11, 19.52), 95: (11, 21), 96: (11, 22), 97: (10, 21), 98: (12, 25),
    99: (11.3, 22.3), 100: (10, 24), 101: (13, 27), 102: (11.23, 27), 103: (14, 25.85), 104: (15, 28.15),
    105: (14, 27.45), 106: (14, 29.1), 107: (16, 28), 108: (13.63, 30), 109: (14, 34), 110: (15, 34.81),
    111: (16, 30), 112: (14, 34.01), 113: (17, 35.05), 114: (19, 37), 115: (17, 36), 116: (15, 37),
    117: (17, 39), 118: (18, 40.05), 119: (17, 39.3), 120: (20, 41), 121: (20, 42), 122: (22, 44),
    123: (20.22, 42), 124: (26, 45.81), 125: (26, 46.06), 126: (21, 45.45), 127: (29, 48), 128: (27, 50),
    129: (27.5, 50), 130: (29, 49), 131: (31, 48), 132: (31.05, 52.8), 133: (30, 50), 134: (29, 56.15),
    135: (33, 57), 136: (31, 59), 137: (34, 52), 138: (38, 53), 139: (36, 55.75), 140: (39, 59),
    141: (39, 61), 142: (40, 65), 143: (43, 64), 144: (44, 68), 145: (44, 66), 146: (46, 69),
    147: (43.37, 68), 148: (49, 69), 149: (47, 70), 150: (53, 71), 151: (51, 73), 152: (54, 72),
    153: (55, 71), 154: (51.24, 78), 155: (57, 85), 156: (56, 82), 157: (54, 83), 158: (60, 79),
    159: (64, 83), 160: (64, 90), 161: (64, 90), 162: (64, 81), 163: (70, 90), 164: (63, 86),
    165: (70, 89), 166: (72, 90), 167: (70, 85), 168: (81, 92), 169: (85, 97), 170: (80, 87)
}

BET_utuh_Ref = {
    74: (10, 11), 75: (10, 12), 76: (10, 11), 77: (10, 11), 78: (10, 12),
    79: (10, 12), 80: (10, 13), 81: (10, 15), 82: (10, 13), 83: (11, 14),
    84: (10, 17), 85: (10, 14), 86: (10, 15), 87: (11, 16), 88: (11, 16),
    89: (11, 20), 90: (11, 20), 91: (13, 20), 92: (13, 18), 93: (13, 18),
    94: (14, 19), 95: (13, 20), 96: (14, 20), 97: (14, 20), 98: (13, 24),
    99: (17, 21), 100: (19, 24), 101: (18, 22), 102: (17, 23), 103: (18, 25),
    104: (19, 27), 105: (11, 30), 106: (20, 28), 107: (22, 26), 108: (21, 29),
    109: (22, 28), 110: (21, 34), 111: (23, 34), 112: (20, 33), 113: (24, 35),
    114: (25, 38), 115: (27, 33), 116: (26, 35), 117: (29, 38), 118: (28, 37),
    119: (26, 39), 120: (28, 39), 121: (32, 44), 122: (32, 43), 123: (29, 40),
    124: (29, 42), 125: (35, 43), 126: (34, 42), 127: (38, 45), 128: (27, 46),
    129: (37, 50), 130: (40, 49), 131: (41, 48), 132: (41, 54), 133: (37, 52),
    134: (41, 54), 135: (41, 56), 136: (42, 55), 137: (46, 56), 138: (43, 57),
    139: (48, 61), 140: (45, 61), 141: (51, 68), 142: (50, 65), 143: (48, 63),
    144: (53, 69), 145: (55, 69), 146: (55, 74), 147: (57, 70), 148: (57, 73),
    149: (58, 71), 150: (55, 78), 151: (57, 83), 152: (63, 79), 153: (64, 75),
    154: (61, 77), 155: (63, 78), 156: (67, 81), 157: (68, 87), 158: (69, 83),
    159: (66, 88), 160: (72, 88), 161: (69, 86), 162: (77, 91), 163: (76, 94),
    164: (82, 95), 165: (79, 95), 166: (80, 95), 167: (90, 100), 168: (86, 88),
    169: (85, 92), 170: (94, 104), 171: (99, 105), 172: (99, 99), 173: (112, 112)
}

ALB_utuh_Ref = {
    74: (11, 11), 77: (11, 11), 78: (11, 11), 79: (14, 14), 80: (14, 14),
    81: (14, 15), 82: (10, 11), 84: (11, 12), 85: (12, 16), 86: (15, 15),
    87: (12, 14), 88: (12, 14), 89: (13, 15), 90: (13, 15), 91: (13, 15),
    92: (14, 16), 93: (15, 17), 94: (15, 17), 95: (16, 18), 96: (16, 18),
    97: (17, 19), 98: (18, 20), 99: (18, 20), 100: (18, 20), 101: (18, 22),
    102: (19, 23), 103: (21, 23), 104: (21, 23), 105: (21, 23), 106: (21, 23),
    107: (22, 26), 108: (24, 25), 109: (21, 24), 110: (24, 25), 111: (26, 28),
    112: (27, 27), 113: (27, 27), 114: (24, 24), 115: (24, 25), 116: (27, 27),
    117: (30, 30), 119: (28, 28), 120: (30, 33), 122: (32, 32), 123: (33, 33),
    125: (35, 35), 129: (38, 39), 130: (40, 40), 132: (41, 41), 140: (51, 51),
    143: (54, 54), 144: (50, 50), 147: (57, 57), 148: (59, 60), 163: (77, 77),
    164: (80, 80)
}


# --- b. Kolom boleh kosong ---
KOLOM_DILEWATI_LARGE_FISH = [
    "berat", "panjang", "loin1_berat", "loin1_panjang",
    "karkas_panjang", "karkas_berat"
]


# --- d. Aturan validasi ---
def _validasi_yft(row):
    error = []
    b_val = _num(row.get("berat"))
    p_val = _num(row.get("panjang"))
    lb_val = _num(row.get("loin1_berat"))
    lp_val = _num(row.get("loin1_panjang"))

    ada_indikasi_loin = (pd.notna(lb_val) and lb_val > 0) or (pd.notna(lp_val) and lp_val > 0)

    if ada_indikasi_loin:
        # Kalau loin diisi, berat dan panjang utuh dihitung otomatis oleh aplikasi,
        # jadi cukup loin yang dicek.
        if pd.isna(lb_val) or pd.isna(lp_val) or lb_val <= 0 or lp_val <= 0:
            error.append("Data loin tidak lengkap (loin1_berat dan loin1_panjang keduanya harus diisi jika salah satu ada nilainya)")
        else:
            lp_int = _bulat(lp_val)
            if lp_int in YFT_Loin_Ref:
                lb_min, lb_max = YFT_Loin_Ref[lp_int]
                if not (lb_min <= lb_val <= lb_max):
                    error.append(f"loin1_berat ({lb_val}) tidak sesuai standard loin1_panjang ({lp_val})")
            else:
                error.append(f"loin1_panjang ({lp_val}) di luar batas pengecekan referensi YFT")
    else:
        has_bp = (pd.notna(b_val) and b_val > 0) and (pd.notna(p_val) and p_val > 0)
        if not has_bp:
            error.append("Harus mengisi (berat & panjang) utuh, atau mengisi data loin (jika ikan berupa loin)")
        else:
            p_int = _bulat(p_val)
            if p_int in YFT_utuh_Ref:
                b_min, b_max = YFT_utuh_Ref[p_int]
                if not (b_min <= b_val <= b_max):
                    error.append(f"Berat ikan ({b_val}) tidak sesuai standard panjang ({p_val})")
            else:
                error.append(f"Panjang ({p_val}) di luar batas pengecekan referensi berat-panjang YFT")
    return error


def _validasi_bet_alb(row, kode, tabel_batas):
    """Aturan BET dan ALB sama, hanya beda tabel acuan."""
    error = []
    b_val = _num(row.get("berat"))
    p_val = _num(row.get("panjang"))
    lb_val = _num(row.get("loin1_berat"))
    lp_val = _num(row.get("loin1_panjang"))
    kb_val = _num(row.get("karkas_berat"))
    kp_val = _num(row.get("karkas_panjang"))

    has_bp = (pd.notna(b_val) and b_val > 0) and (pd.notna(p_val) and p_val > 0)
    has_loin = (pd.notna(lb_val) and lb_val > 0) and (pd.notna(lp_val) and lp_val > 0)
    has_karkas = (pd.notna(kb_val) and kb_val > 0) and (pd.notna(kp_val) and kp_val > 0)

    if not (has_bp or has_loin or has_karkas):
        error.append("Harus melengkapi minimal salah satu pasangan data (berat & panjang) ATAU (loin1) ATAU (karkas)")

    if has_bp:
        p_int = _bulat(p_val)
        if p_int in tabel_batas:
            b_min, b_max = tabel_batas[p_int]
            if not (b_min <= b_val <= b_max):
                error.append(f"Berat ikan {kode} ({b_val}) tidak sesuai standard panjang ({p_val})")
        else:
            error.append(f"Panjang {kode} ({p_val}) di luar batas referensi berat-panjang")
    return error


def validasi_large_fish(row, konteks):
    k_species = str(row.get("k_species", "")).strip().upper()
    if k_species == "YFT":
        return _validasi_yft(row)
    if k_species == "BET":
        return _validasi_bet_alb(row, "BET", BET_utuh_Ref)
    if k_species == "ALB":
        return _validasi_bet_alb(row, "ALB", ALB_utuh_Ref)
    return []


# --- e. Pengaturan sheet ---
SHEET_LARGE_FISH = {
    "validasi": validasi_large_fish,
    "kolom_dilewati": KOLOM_DILEWATI_LARGE_FISH,
}


# ============================================================
# 1.8 SHEET : 8-ETP
# ============================================================
# Kolom yang dicek:
#   interaksi .................................... "ya" atau "tidak"
#   jml_interaksi ................................ "ya": tidak boleh 0 atau kosong
#   jml_didaratkan, didaratkan_* ................. "ya": total didaratkan_* sama dengan jml_didaratkan
#   dibuang, dimakan, dijual, diumpan ............ "ya": totalnya sama dengan jml_didaratkan
#   kolom rincian dan lokasi_interaksi ........... "tidak": harus 0 atau kosong
#   kolom lain ................................... wajib diisi, kecuali yang ada di bagian b

# --- a. Pengaturan dan tabel acuan ---
KOLOM_RINCIAN_ETP = [
    "jml_interaksi", "jml_didaratkan", "didaratkan_mati", "didaratkan_luka_serius",
    "didaratkan_luka_ringan", "didaratkan_tidak_terluka", "didaratkan_tidak_tahu",
    "tidak_didaratkan_mati", "tidak_didaratkan_luka_serius", "tidak_didaratkan_luka_ringan",
    "tidak_didaratkan_tidak_terluka", "tidak_didaratkan_tidak_tahu", "dibuang",
    "dimakan", "dijual", "diumpan", "lokasi_interaksi"
]
KOLOM_DIDARATKAN_ETP = [
    "didaratkan_mati", "didaratkan_luka_serius", "didaratkan_luka_ringan",
    "didaratkan_tidak_terluka", "didaratkan_tidak_tahu"
]
KOLOM_DIMANFAATKAN_ETP = ["dibuang", "dimakan", "dijual", "diumpan"]


# --- b. Kolom boleh kosong ---
KOLOM_DILEWATI_ETP = ["k_species"] + KOLOM_RINCIAN_ETP


# --- d. Aturan validasi ---
def _jumlahkan(row, kolom_list):
    total = 0
    for c in kolom_list:
        val = _num(row.get(c))
        total += val if pd.notna(val) else 0
    return total


def validasi_etp(row, konteks):
    error = []
    interaksi_val = str(row.get("interaksi", "")).strip().lower()
    jml_interaksi = _num(row.get("jml_interaksi"))

    if interaksi_val == "tidak":
        is_invalid = False
        for col in KOLOM_RINCIAN_ETP:
            val = row.get(col)
            if col == "lokasi_interaksi":
                if str(val).strip().lower() not in ["", "nan", "0", "0.0", "none"]:
                    is_invalid = True
                    break
            else:
                val_num = _num(val)
                if pd.notna(val_num) and val_num != 0:
                    is_invalid = True
                    break
        if is_invalid:
            error.append("rincian interaksi tidak sesuai (harus 0/kosong saat interaksi tidak)")

    elif interaksi_val == "ya":
        if pd.isna(jml_interaksi) or jml_interaksi == 0:
            error.append("jml_interaksi tidak boleh 0 atau kosong")
        else:
            jml_didaratkan = _num(row.get("jml_didaratkan"))
            jml_didaratkan_clean = 0 if pd.isna(jml_didaratkan) else jml_didaratkan

            if _jumlahkan(row, KOLOM_DIDARATKAN_ETP) != jml_didaratkan_clean:
                error.append("total didaratkan tidak sesuai")
            if _jumlahkan(row, KOLOM_DIMANFAATKAN_ETP) != jml_didaratkan_clean:
                error.append("total dimanfaatkan tidak sesuai")
    return error


# --- e. Pengaturan sheet ---
SHEET_ETP = {
    "validasi": validasi_etp,
    "kolom_dilewati": KOLOM_DILEWATI_ETP,
}


# ============================================================
# 1.9 SHEET : 9-Unloading
# ============================================================
# Kolom yang dicek:
#   tahun ........................................ untuk cek tahun kabisat
#   bulan ........................................ bilangan bulat 1 - 12
#   tanggal ...................................... 1 - 31 dan sesuai jumlah hari di bulan itu
#   wpp .......................................... tidak boleh 0
#   n_tpi, n_perusahaan, nama_kapal, tempat ...... wajib diisi

# --- a. Pengaturan dan tabel acuan ---
TAHUN_CADANGAN = 2026   # dipakai kalau kolom tahun salah


# --- b. Kolom wajib (kolom lain boleh kosong) ---
KOLOM_WAJIB_UNLOADING = ["n_tpi", "n_perusahaan", "nama_kapal", "tempat", "tahun", "bulan", "tanggal", "wpp"]


def kolom_dilewati_unloading(row, kolom_list):
    return [c for c in kolom_list if c not in KOLOM_WAJIB_UNLOADING]


# --- d. Aturan validasi ---
def validasi_unloading(row, konteks):
    error = []
    bulan_val = _num(row.get("bulan"))
    tanggal_val = _num(row.get("tanggal"))
    tahun_val = _num(row.get("tahun"))

    # Bulan (1-12)
    bulan_is_valid = False
    if pd.notna(bulan_val):
        if 1 <= bulan_val <= 12 and (bulan_val % 1 == 0):
            bulan_is_valid = True
        else:
            error.append("bulan harus diisi nilai 1-12")

    # Tanggal (1-31 & jumlah hari per bulan, termasuk kabisat)
    if pd.notna(tanggal_val):
        if not (1 <= tanggal_val <= 31 and (tanggal_val % 1 == 0)):
            error.append("tanggal harus diisi nilai 1-31")
        elif bulan_is_valid:
            # Tahun di atas 9999 tidak bisa dibaca calendar
            thn = int(tahun_val) if (pd.notna(tahun_val) and (tahun_val % 1 == 0) and 0 < tahun_val <= 9999) else TAHUN_CADANGAN
            _, max_hari = calendar.monthrange(thn, int(bulan_val))
            if int(tanggal_val) > max_hari:
                error.append(f"tanggal bulan {int(bulan_val)} tahun {thn} maksimal {max_hari}")

    # WPP tidak boleh 0
    wpp_raw = row.get("wpp")
    if pd.notna(wpp_raw):
        wpp_str = str(wpp_raw).strip()
        wpp_num = _num(wpp_raw)
        if wpp_str in ["0", "0.0"] or wpp_num == 0:
            error.append("wpp tidak boleh bernilai 0")
    return error



# --- e. Pengaturan sheet ---
SHEET_UNLOADING = {
    "validasi": validasi_unloading,
    "kolom_dilewati": kolom_dilewati_unloading,
}


# ============================================================
# 1.10 DAFTAR SHEET DAN PROSES VALIDASI
# ============================================================
# Nama sheet lain bisa ditambahkan dengan pengaturan yang sama.
DAFTAR_SHEET_SAMPLING = {
    "1-Trip Info": SHEET_TRIP_INFO,
    "2-Umpan Info": SHEET_UMPAN,
    "3-Bycatch Info": SHEET_BYCATCH,
    "Bycatch Info": SHEET_BYCATCH,
    "4-RingkasanSmall": SHEET_RINGKASAN_SMALL,
    "5-SmallFish": SHEET_SMALL_FISH,
    "6-RingkasanLarge": SHEET_RINGKASAN_LARGE,
    "7-LargeFish": SHEET_LARGE_FISH,
    "8-ETP": SHEET_ETP,
    "9-Unloading": SHEET_UNLOADING,
    "Unloading": SHEET_UNLOADING,
}


def _ambil_kolom_dilewati(konfig, row, kolom_list):
    """Ambil daftar kolom yang boleh kosong."""
    aturan = konfig.get("kolom_dilewati", [])
    return aturan(row, kolom_list) if callable(aturan) else aturan


def jalankan_validasi_sampling(all_sheets):
    """Jalankan validasi semua sheet Data Sampling."""
    # Hitungan awal per file (kalau sheet punya "siapkan")
    konteks = {}
    for konfig in DAFTAR_SHEET_SAMPLING.values():
        siapkan = konfig.get("siapkan")
        if siapkan is not None:
            konteks.update(siapkan(all_sheets))

    validated_sheets = {}
    for sheet_name, df in all_sheets.items():
        # Sheet yang tidak terdaftar tetap dicek kolom kosongnya
        konfig = DAFTAR_SHEET_SAMPLING.get(sheet_name, {})
        validator = konfig.get("validasi")
        kolom_list = list(df.columns)
        catatan = []
        for _, row in df.iterrows():
            error = []
            # Aturan khusus sheet
            if validator is not None:
                error.extend(validator(row, konteks))
            # Cek kolom kosong
            dilewati = _ambil_kolom_dilewati(konfig, row, kolom_list)
            error.extend(cek_kolom_kosong(row, kolom_list, dilewati))
            catatan.append(susun_catatan(error))

        df["Catatan Validasi"] = catatan
        validated_sheets[sheet_name] = df
    return validated_sheets, None


# ############################################################
# ############################################################
# SISTEM 2 : DATA LOGBOOK
# ############################################################
# ############################################################

# ============================================================
# 2.1 PENGATURAN
# ============================================================
SHEET_LOGBOOK = ["Monthly Data", "ETP"]

# Kolom yang boleh kosong per sheet
KOLOM_DILEWATI_LOGBOOK = {
    "Monthly Data": [],
    "ETP": [],
}


# ============================================================
# 2.2 ATURAN PER SHEET
# ============================================================
# Belum ada aturan khusus, sementara hanya cek kolom kosong.
def validasi_monthly_data(row, konteks):
    error = []
    return error


def validasi_etp_logbook(row, konteks):
    error = []
    return error


VALIDATOR_LOGBOOK = {
    "Monthly Data": validasi_monthly_data,
    "ETP": validasi_etp_logbook,
}


# ============================================================
# 2.3 PROSES VALIDASI
# ============================================================
def jalankan_validasi_logbook(all_sheets):
    """Jalankan validasi sheet Data Logbook."""
    sheet_tersedia = [s for s in SHEET_LOGBOOK if s in all_sheets]
    if len(sheet_tersedia) == 0:
        return {}, (
            "Sheet 'Monthly Data' dan/atau 'ETP' tidak ditemukan di dalam file yang diupload. "
            "Pastikan nama sheet sesuai."
        )

    konteks = {}
    validated_sheets = {}
    for sheet_name in sheet_tersedia:
        df = all_sheets[sheet_name]
        validator = VALIDATOR_LOGBOOK.get(sheet_name)
        kolom_list = list(df.columns)
        dilewati = KOLOM_DILEWATI_LOGBOOK.get(sheet_name, [])
        catatan = []
        for _, row in df.iterrows():
            error = []
            if validator is not None:
                error.extend(validator(row, konteks))
            error.extend(cek_kolom_kosong(row, kolom_list, dilewati))
            catatan.append(susun_catatan(error))

        df["Catatan Validasi"] = catatan
        validated_sheets[sheet_name] = df
    return validated_sheets, None


# ############################################################
# ############################################################
# BAGIAN 3 : TAMPILAN APLIKASI
# ############################################################
# ############################################################
KOLOM_CATATAN = "Catatan Validasi"
TINGGI_TABEL_REKAP = 248   # tinggi tetap tabel rekap jenis masalah (± 6 baris terlihat)

SISTEM_VALIDASI = {
    "Data Sampling (Jelikan)": {
        "label_upload": "Upload File Excel Data Sampling (ExtractDataSampling.xlsx)",
        "jalankan": jalankan_validasi_sampling,
    },
    "Data Logbook": {
        "label_upload": "Upload File Excel Data Logbook",
        "jalankan": jalankan_validasi_logbook,
    },
}


# ============================================================
# 3.1 BACA FILE DAN CACHE
# ============================================================
# File yang sama cukup dibaca dan divalidasi sekali, supaya pindah sheet tidak lambat.

# Ganti VERSI_VALIDASI setiap kali aturan diubah, supaya hasil lama tidak terpakai.
VERSI_VALIDASI = "2026-12-08 batas BBM Sangowo dan Kampung Makasar"


@st.cache_data(show_spinner="Membaca dan memvalidasi file...", max_entries=3)
def proses_file(file_bytes, jenis_data, versi):
    """Baca file Excel lalu jalankan validasi."""
    try:
        all_sheets = pd.read_excel(BytesIO(file_bytes), sheet_name=None)
    except Exception:
        # Pesan error teknis tidak ditampilkan ke pengguna
        return {}, (
            "File tidak dapat dibaca. Pastikan file adalah Excel (.xlsx) yang valid dan tidak rusak, "
            "lalu coba upload ulang."
        )
    return SISTEM_VALIDASI[jenis_data]["jalankan"](all_sheets)


WARNA_PERLU_DICEK = "FDE2E1"   # warna merah muda untuk seluruh baris yang perlu dicek


def warnai_baris_perlu_dicek(ws, df):
    """Warnai baris yang perlu dicek."""
    if KOLOM_CATATAN not in df.columns:
        return
    from openpyxl.styles import PatternFill
    warna = PatternFill("solid", start_color=WARNA_PERLU_DICEK, end_color=WARNA_PERLU_DICEK)
    jumlah_kolom = len(df.columns)
    for i, catatan in enumerate(df[KOLOM_CATATAN]):
        if catatan != "Data Valid":
            for c in range(1, jumlah_kolom + 1):
                ws.cell(row=i + 2, column=c).fill = warna   # baris 1 = judul kolom


def tulis_excel(sheets):
    """Buat file Excel hasil validasi."""
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            warnai_baris_perlu_dicek(writer.sheets[sheet_name], df)
        # Teks yang diawali "=" disimpan sebagai teks biasa, bukan rumus.
        for ws in writer.book.worksheets:
            for baris in ws.iter_rows():
                for sel in baris:
                    if sel.data_type == "f":
                        sel.data_type = "s"
    return output.getvalue()


# --- Olah hasil Data Sampling ---
def pecah_catatan(catatan):
    """Pecah catatan menjadi daftar masalah."""
    if catatan == "Data Valid":
        return []
    teks = catatan
    if teks.endswith(" (data perlu dicek)"):
        teks = teks[: -len(" (data perlu dicek)")]
    return [p for p in teks.split("; ") if p]


def jenis_masalah(pesan):
    """Ambil jenis masalah dari catatan (tanpa angka)."""
    p = re.sub(r"\s*\(\s*-?[\d.,]+\s*\)", "", pesan)            # hapus nilai dalam kurung, mis. (12.5)
    p = re.sub(r"^tanggal bulan .*", "tanggal melebihi jumlah hari dalam bulan", p)
    return re.sub(r"\s+", " ", p).strip()


@st.cache_data(show_spinner="Menyiapkan ringkasan hasil...", max_entries=3)
def analisis_sampling(file_bytes, versi):
    """Hasil validasi dan jenis masalah tiap baris."""
    validated_sheets, pesan_error = proses_file(file_bytes, "Data Sampling (Jelikan)", versi)
    if pesan_error:
        return None, pesan_error
    hasil = {}
    for sheet_name, df in validated_sheets.items():
        hasil[sheet_name] = {
            "df": df,
            "jenis": df[KOLOM_CATATAN].map(lambda c: [jenis_masalah(p) for p in pecah_catatan(c)]),
        }
    return hasil, None


@st.cache_data(show_spinner="Menyiapkan file hasil validasi lengkap...", max_entries=3)
def file_download_lengkap(file_bytes, versi):
    validated_sheets, _ = proses_file(file_bytes, "Data Sampling (Jelikan)", versi)
    return tulis_excel(validated_sheets)


@st.cache_data(show_spinner="Menyiapkan file data bermasalah...", max_entries=3)
def file_download_bermasalah(file_bytes, versi):
    """File berisi baris yang perlu dicek saja."""
    hasil, _ = analisis_sampling(file_bytes, versi)
    sheets = {}
    for sheet_name, h in hasil.items():
        df = h["df"]
        mask = df[KOLOM_CATATAN] != "Data Valid"
        if mask.any():
            sheets[sheet_name] = df[mask]
    return tulis_excel(sheets) if sheets else None


def lebar_penuh(fungsi, *args, **kwargs):
    """Tampilkan selebar halaman (untuk Streamlit versi lama dan baru)."""
    try:
        return fungsi(*args, width="stretch", **kwargs)
    except Exception:
        return fungsi(*args, use_container_width=True, **kwargs)


# ============================================================
# 3.2 HEADER DAN FOOTER
# ============================================================
def tampilkan_header():
    logo = None
    try:
        logo = Image.open("_ MDPI Primary Logo.png")
        st.set_page_config(page_title="Sistem Validasi Data Jelikan", page_icon=logo, layout="wide")
    except Exception:
        st.set_page_config(page_title="Sistem Validasi Data Jelikan", layout="wide")

    st.markdown("""
    <style>
    div[data-testid="metric-container"], div[data-testid="stMetric"]{
        background:#f8f9fc;
        border-left:6px solid #0E4C92;
        padding:15px;
        border-radius:10px;
        box-shadow:2px 2px 8px rgba(0,0,0,.1);
    }

    /* Indikator "sedang berjalan" di pojok kanan atas:
       ikon orang bersepeda bawaan Streamlit diganti lingkaran berputar
       berwarna biru MDPI agar tampil lebih formal. */
    [data-testid="stStatusWidgetRunningManIcon"],
    [data-testid="stStatusWidgetNewYearsIcon"]{
        display:none !important;
    }
    [data-testid="stStatusWidgetRunningIcon"]{
        display:flex;
        align-items:center;
        justify-content:center;
    }
    [data-testid="stStatusWidgetRunningIcon"]::before{
        content:"";
        width:1.1rem;
        height:1.1rem;
        border:2px solid #d6dfeb;
        border-top-color:#0E4C92;
        border-radius:50%;
        animation:mdpi-putar .8s linear infinite;
    }
    @keyframes mdpi-putar{
        to{ transform:rotate(360deg); }
    }
    </style>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 4, 1])
    with col1:
        if logo is not None:
            st.image(logo, width=180)
    with col2:
        st.markdown("""
        <h1 style="color:#0E4C92; text-align:center; margin-bottom:0;">Sistem Validasi Data Jelikan</h1>
        <h3 style="color:#555; text-align:center; margin-top:5px;">Yayasan Masyarakat dan Perikanan Indonesia (MDPI)</h3>
        <h4 style="color:#777; text-align:center;">Validasi Data Otomatis</h4>
        """, unsafe_allow_html=True)
    with col3:
        st.empty()

    st.markdown("---")
    st.info("""
    ### Informasi Aplikasi
    Aplikasi ini dapat melakukan validasi otomatis terhadap data dari Jelikan.
    Pilih jenis data yang ingin divalidasi di bawah ini, lalu upload file Excel-nya.

    Output berupa file Excel hasil validasi dengan kolom tambahan Catatan Validasi.
    Cek datamu sekarang jangan tunda-tunda!
    """)


def tampilkan_footer(teks):
    st.markdown("---")
    st.markdown(f"""
    <div style='text-align:center;color:#666'>
    <b>Dashboard Validasi Data Jelikan</b>
    <p>{teks}</p>
    <p style='font-size:12px'>© 2026 Yayasan MDPI. <i>Happy People Many Fish</i>.</p>
    </div>
    """, unsafe_allow_html=True)


# ============================================================
# 3.3 HASIL DATA SAMPLING
# ============================================================
def _persen(bagian, total):
    return (bagian / total * 100) if total > 0 else 0.0


def tampilkan_ringkasan_sampling(hasil):
    """Ringkasan semua sheet."""
    st.subheader("Ringkasan Semua Sheet")
    baris = []
    for sheet_name, h in hasil.items():
        catatan = h["df"][KOLOM_CATATAN]
        total = len(catatan)
        bermasalah = int((catatan != "Data Valid").sum())
        baris.append({
            "Sheet": sheet_name,
            "Total Data": total,
            "Data Bermasalah": bermasalah,
            "% Bermasalah": round(_persen(bermasalah, total), 1),
            "Status": "Perlu dicek" if bermasalah > 0 else "Valid semua",
        })
    ringkasan = pd.DataFrame(baris)

    total_data = int(ringkasan["Total Data"].sum())
    total_masalah = int(ringkasan["Data Bermasalah"].sum())
    sheet_masalah = int((ringkasan["Data Bermasalah"] > 0).sum())
    m1, m2, m3 = st.columns(3)
    m1.metric("Total Data (semua sheet)", f"{total_data:,}")
    m2.metric("Data Bermasalah", f"{total_masalah:,} ({_persen(total_masalah, total_data):.1f}%)")
    m3.metric("Sheet Perlu Dicek", f"{sheet_masalah} dari {len(ringkasan)}")

    lebar_penuh(
        st.dataframe,
        ringkasan,
        hide_index=True,
        column_config={
            "% Bermasalah": st.column_config.ProgressColumn(
                "% Bermasalah", format="%.1f%%", min_value=0, max_value=100
            ),
        },
    )
    return ringkasan


def tampilkan_detail_sheet(hasil, ringkasan):
    """Detail satu sheet."""
    st.subheader("Detail per Sheet")
    jumlah_masalah = dict(zip(ringkasan["Sheet"], ringkasan["Data Bermasalah"]))
    daftar_sheet = list(hasil.keys())
    # Sheet bermasalah pertama langsung dibuka
    default_idx = next((i for i, s in enumerate(daftar_sheet) if jumlah_masalah.get(s, 0) > 0), 0)
    pilih_sheet = st.selectbox(
        "Pilih Sheet",
        daftar_sheet,
        index=default_idx,
        format_func=lambda s: f"{s}  ({jumlah_masalah.get(s, 0):,} bermasalah)",
    )

    h = hasil[pilih_sheet]
    df = h["df"]
    jenis = h["jenis"]

    total = len(df)
    bermasalah = int((df[KOLOM_CATATAN] != "Data Valid").sum())
    valid = total - bermasalah
    sc1, sc2, sc3 = st.columns(3)
    sc1.metric("Total Data", f"{total:,}")
    sc2.metric("Data Valid", f"{valid:,} ({_persen(valid, total):.1f}%)")
    sc3.metric("Data Bermasalah", f"{bermasalah:,} ({_persen(bermasalah, total):.1f}%)")

    if total == 0:
        st.info("Tidak ada data di sheet ini untuk filter yang dipilih.")
        return
    if bermasalah == 0:
        st.success(f"Kerja Bagus kawand...! Seluruh data di sheet {pilih_sheet} valid.")
        with st.expander("Lihat data"):
            lebar_penuh(st.dataframe, df)
        return

    # --- Rekap jenis masalah ---
    st.markdown(f"**Jenis masalah di sheet {pilih_sheet}**")
    rekap = jenis.explode().dropna().value_counts().rename_axis("Jenis Masalah").reset_index(name="Jumlah Baris")
    rekap["% Bermasalah"] = (rekap["Jumlah Baris"] / bermasalah * 100).round(1)
    # Ukuran tabel dibuat tetap supaya tidak bergetar saat pindah sheet
    lebar_penuh(
        st.dataframe,
        rekap,
        hide_index=True,
        height=TINGGI_TABEL_REKAP,
        column_config={
            "Jenis Masalah": st.column_config.TextColumn("Jenis Masalah", width="large"),
            "Jumlah Baris": st.column_config.NumberColumn("Jumlah Baris", width="small"),
            "% Bermasalah": st.column_config.ProgressColumn(
                "% Bermasalah", format="%.1f%%", min_value=0, max_value=100, width="medium"
            ),
        },
    )
    st.caption("Satu baris bisa punya lebih dari satu jenis masalah, jadi totalnya bisa lebih besar dari jumlah data bermasalah.")

    # --- Filter tabel ---
    f1, f2 = st.columns([3, 1])
    with f1:
        pilih_jenis = st.multiselect(
            "Saring berdasarkan jenis masalah",
            rekap["Jenis Masalah"].tolist(),
            key=f"jenis_{pilih_sheet}",
            placeholder="Semua jenis masalah",
        )
    with f2:
        hanya_masalah = st.checkbox("Tampilkan hanya data bermasalah", value=True, key=f"hanya_{pilih_sheet}")

    tampil = pd.Series(True, index=df.index)
    if hanya_masalah:
        tampil &= df[KOLOM_CATATAN] != "Data Valid"
    if pilih_jenis:
        tampil &= jenis.map(lambda daftar: any(j in pilih_jenis for j in daftar))

    df_tampil = df[tampil]
    urutan_kolom = [KOLOM_CATATAN] + [c for c in df_tampil.columns if c != KOLOM_CATATAN]
    st.caption(f"Menampilkan {len(df_tampil):,} dari {total:,} baris.")
    lebar_penuh(
        st.dataframe,
        df_tampil[urutan_kolom],
        height=450,
        column_config={KOLOM_CATATAN: st.column_config.TextColumn(KOLOM_CATATAN, width="large")},
    )


def tampilkan_download_sampling(file_bytes):
    st.subheader("Download Hasil Validasi")

    d1, d2 = st.columns(2)
    with d1:
        lebar_penuh(
            st.download_button,
            "Download Hasil Validasi Lengkap",
            file_download_lengkap(file_bytes, VERSI_VALIDASI),
            "Hasil_Validasi.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        st.caption("Semua sheet dan semua baris, dengan kolom Catatan Validasi.")
    with d2:
        data_masalah = file_download_bermasalah(file_bytes, VERSI_VALIDASI)
        if data_masalah is None:
            lebar_penuh(st.button, "Tidak ada data bermasalah untuk diunduh", disabled=True)
        else:
            lebar_penuh(
                st.download_button,
                "Download Hanya Data Bermasalah",
                data_masalah,
                "Data_Bermasalah.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        st.caption("Hanya baris bermasalah dari semua sheet, dengan kolom Catatan Validasi.")


def tampilkan_hasil_sampling(file_bytes):
    hasil, pesan_error = analisis_sampling(file_bytes, VERSI_VALIDASI)
    if pesan_error:
        st.error(pesan_error)
        st.stop()

    ringkasan = tampilkan_ringkasan_sampling(hasil)
    st.markdown("---")
    tampilkan_detail_sheet(hasil, ringkasan)
    st.markdown("---")
    tampilkan_download_sampling(file_bytes)


# ============================================================
# 3.4 HASIL DATA LOGBOOK (DI-HOLD)
# ============================================================
def tampilkan_hasil_logbook(file_bytes):
    validated_sheets, pesan_error = proses_file(file_bytes, "Data Logbook", VERSI_VALIDASI)
    if pesan_error:
        st.error(pesan_error)
        st.stop()

    st.subheader("Preview Hasil Validasi")
    pilih_sheet = st.selectbox("Pilih Sheet", list(validated_sheets.keys()))
    df_tampil = validated_sheets[pilih_sheet]

    total_data_sheet = len(df_tampil)
    total_error_sheet = (df_tampil[KOLOM_CATATAN] != "Data Valid").sum()
    total_valid_sheet = total_data_sheet - total_error_sheet
    persen_error_sheet = _persen(total_error_sheet, total_data_sheet)
    persen_valid_sheet = _persen(total_valid_sheet, total_data_sheet)

    sc1, sc3, sc2 = st.columns(3)
    sc1.metric("Total Data", f"{total_data_sheet:,}")
    sc2.metric("Data Bermasalah", f"{total_error_sheet:,} ({persen_error_sheet:.1f}%)")
    sc3.metric("Data Valid", f"{total_valid_sheet:,} ({persen_valid_sheet:.1f}%)")

    lebar_penuh(st.dataframe, df_tampil)

    st.subheader("Catatan Validasi Keseluruhan")
    if total_error_sheet == 0:
        st.success("Kerja Bagus kawand...! Seluruh data dari sheet ini valid.")
    else:
        st.warning(
            f"⚠ Ditemukan {total_error_sheet:,} data bermasalah secara keseluruhan dari sheet ini. "
            f"Silakan cek kolom 'Catatan Validasi' pada tabel di atas untuk detailnya atau download filenya."
        )

    st.download_button(
        "Download Hasil Validasi",
        tulis_excel(validated_sheets),
        "Hasil_Validasi.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


# ============================================================
# 3.5 JALANKAN APLIKASI
# ============================================================
def main():
    tampilkan_header()

    # --- Pilih jenis data ---
    jenis_data = st.radio(
        "Pilih Jenis Data yang Akan Divalidasi",
        list(SISTEM_VALIDASI.keys()),
        horizontal=True
    )
    sistem = SISTEM_VALIDASI[jenis_data]
    st.markdown("---")

    # --- Upload file ---
    uploaded_file = st.file_uploader(sistem["label_upload"], type=["xlsx"])
    if uploaded_file is None:
        st.info(f"Silakan upload file Excel (.xlsx) untuk **{jenis_data}**.")
        tampilkan_footer("Dikembangkan untuk mendukung pengelolaan kualitas data Yayasan MDPI.")
        st.stop()

    file_bytes = uploaded_file.getvalue()

    # --- Tampilkan hasil sesuai jenis data ---
    if jenis_data == "Data Sampling (Jelikan)":
        tampilkan_hasil_sampling(file_bytes)
    else:
        tampilkan_hasil_logbook(file_bytes)

    tampilkan_footer("Dikembangkan untuk mendukung kualitas data perikanan tuna skala kecil dampingan MDPI.")


main()

# ############################################################
# PROGRAM SELESAI
# ############################################################