# Panduan Implementasi Light Mode dan Dark Mode — Lintang Bakso

Penerapan *light mode* dan *dark mode* pada platform **Lintang Bakso** memerlukan pendekatan arsitektur yang terkoordinasi karena antarmuka pengguna tidak hanya terdiri atas satu aplikasi tunggal. Berdasarkan dokumen `PROJECT_OVERVIEW.md`, bagian *frontend* dibangun sebagai *Single Page Application* (SPA) menggunakan **React.js, Vite, dan Tailwind CSS** pada port `5173`, yang di dalamnya turut menyematkan **Streamlit Dashboard** (port `8501`) melalui elemen `<iframe>` pada halaman `DashboardPage.jsx`. Oleh karena itu, mekanisme pengalihan tema harus mampu mengelola *state* secara global di seluruh rute React sekaligus meneruskan status tema aktif ke halaman Streamlit yang disematkan.

---

## 1. Arsitektur Theming pada Ekosistem Lintang Bakso

Mekanisme *theming* yang dipilih menggunakan strategi berbasis kelas CSS (`.dark` pada elemen `<html>`) yang dikendalikan oleh **React Context API** dan disinkronkan dengan `localStorage` serta preferensi sistem operasi (`prefers-color-scheme`). Pendekatan ini memastikan seluruh halaman—mulai dari `LoginPage.jsx`, `DashboardPage.jsx`, `BenchmarkingPage.jsx`, hingga fitur ekspansi di `src/features/expansion/`—membaca sumber kebenaran (*single source of truth*) yang sama tanpa ketergantungan pada *state* lokal tiap komponen.

Untuk mencegah kedipan layar putih (*Flash of Unstyled Content* atau FOUC) saat pengguna membuka atau memuat ulang halaman dalam mode gelap, skrip inisialisasi ringan disisipkan langsung di bagian `<head>` pada `index.html`. Sementara itu, pada sisi `DashboardPage.jsx`, perubahan tema di React akan memicu pembaruan parameter URL `embed_options` pada `<iframe>` Streamlit agar tampilan analitik tetap selaras dengan tema aplikasi induk.

---

## 2. Peta Perubahan File dan Struktur Direktori

Sebelum menulis kode, tim pengembang perlu memetakan berkas baru yang harus dibuat dan berkas eksisting yang perlu diperbarui di dalam direktori `frontend/` dan `streamlit-dashboard/dashboard_capstone/`. Tabel berikut merangkum daftar berkas beserta tanggung jawab masing-masing dalam arsitektur tema.

| Direktori / Berkas | Status | Peran dan Tanggung Jawab |
| :--- | :--- | :--- |
| `frontend/index.html` | Modifikasi | Menyisipkan skrip inline anti-FOUC pada `<head>` sebelum React dirender. |
| `frontend/src/index.css` | Modifikasi | Mendeklarasikan direktif `@custom-variant dark` (Tailwind v4) dan variabel warna dasar. |
| `frontend/tailwind.config.js` | Modifikasi (jika v3) | Mengaktifkan `darkMode: 'class'` apabila proyek masih memakai Tailwind CSS v3. |
| `frontend/src/context/ThemeContext.jsx` | Baru | Menyediakan *state* `theme` (`light`, `dark`, `system`), `resolvedTheme`, dan fungsi `setTheme`. |
| `frontend/src/hooks/useTheme.js` | Baru | *Custom hook* untuk mengakses `ThemeContext` secara aman di komponen mana pun. |
| `frontend/src/components/ThemeToggle.jsx` | Baru | Komponen tombol interaktif untuk beralih antara mode terang, gelap, atau mengikuti sistem. |
| `frontend/src/layouts/MainLayout.jsx` | Baru / Modifikasi | Tata letak bersama (Navbar/Sidebar) yang memuat tautan navigasi dan `ThemeToggle`. |
| `frontend/src/App.jsx` | Modifikasi | Membungkus *router* (`BrowserRouter` / `Routes`) dengan `ThemeProvider` serta mengatur rute. |
| `frontend/src/pages/LoginPage.jsx` | Modifikasi | Menambahkan kelas utilitas `dark:*` dan menempatkan `ThemeToggle` di sudut halaman. |
| `frontend/src/pages/DashboardPage.jsx` | Modifikasi | Mengirimkan parameter `embed_options=dark_theme` / `light_theme` ke URL `<iframe>`. |
| `frontend/src/pages/BenchmarkingPage.jsx` | Modifikasi | Menyesuaikan kelas `dark:*` serta warna grafik Recharts berdasarkan `resolvedTheme`. |
| `frontend/src/features/expansion/` | Modifikasi | Menyesuaikan kelas `dark:*` pada `WeightEditor.jsx`, tabel perbandingan, dan opsi peta. |
| `streamlit-dashboard/dashboard_capstone/.streamlit/config.toml` | Baru / Modifikasi | Mendefinisikan palet `[theme.light]` dan `[theme.dark]` agar selaras dengan identitas visual. |

---

## 3. Konfigurasi Tailwind CSS dan Pencegahan FOUC

Sesuai dokumentasi resmi **Tailwind CSS**, secara bawaan varian `dark:` mengikuti pengaturan sistem operasi melalui media query `prefers-color-scheme`. Agar pengguna dapat mengganti tema secara manual melalui tombol, varian `dark:` perlu diarahkan untuk membaca kelas `.dark` pada elemen akar HTML.

### 3.1. Menentukan Strategi CSS (Tailwind v4 vs v3)

Pilih konfigurasi yang sesuai dengan versi Tailwind CSS yang terpasang pada `frontend/package.json`:

1. **Untuk Tailwind CSS v4 (berbasis plugin Vite)**: Buka berkas CSS utama (`frontend/src/index.css`) dan tambahkan direktif `@custom-variant dark` tepat di bawah baris impor Tailwind. Pada versi ini, berkas `tailwind.config.js` tidak lagi digunakan untuk mengatur *dark mode*.

```css
@import "tailwindcss";

@custom-variant dark (&:where(.dark, .dark *));
```

2. **Untuk Tailwind CSS v3**: Jika proyek masih menggunakan berkas konfigurasi JavaScript, buka `frontend/tailwind.config.js` dan tetapkan properti `darkMode` menjadi `'class'`.

```javascript
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {},
  },
  plugins: [],
};
```

### 3.2. Skrip Inline Anti-FOUC pada `index.html`

Menempatkan logika pengecekan tema hanya di dalam `useEffect` React dapat menyebabkan layar berkedip terang sejenak (*flicker*) sebelum kelas `.dark` ditambahkan. Untuk menghindarinya, tambahkan skrip sinkron berikut di dalam tag `<head>` pada `frontend/index.html`:

```html
<!doctype html>
<html lang="id">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Lintang Bakso — Analytics & Expansion</title>
    <script>
      (function () {
        const storedTheme = localStorage.getItem('theme');
        const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
        if (storedTheme === 'dark' || (!storedTheme && prefersDark) || (storedTheme === 'system' && prefersDark)) {
          document.documentElement.classList.add('dark');
        } else {
          document.documentElement.classList.remove('dark');
        }
      })();
    </script>
  </head>
  <body class="bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100 transition-colors duration-200">
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
```

---

## 4. Manajemen State Global dengan ThemeContext

Agar seluruh komponen dan halaman di React dapat membaca sekaligus mengubah tema secara reaktif, buatlah *context* khusus dan *custom hook* pendampingnya. Pemisahan antara `theme` (pilihan pengguna: `'light'`, `'dark'`, atau `'system'`) dan `resolvedTheme` (tema aktual yang sedang tampil: `'light'` atau `'dark'`) sangat berguna untuk komponen pihak ketiga seperti grafik Recharts atau *iframe* Streamlit yang hanya memahami nilai eksplisit terang atau gelap.

### 4.1. Membuat `frontend/src/context/ThemeContext.jsx`

Berkas ini bertugas membaca nilai awal dari `localStorage`, memantau perubahan preferensi sistem operasi melalui `window.matchMedia`, serta memperbarui kelas `.dark` pada `document.documentElement`.

```jsx
import { createContext, useEffect, useState } from 'react';

export const ThemeContext = createContext(null);

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(() => {
    return localStorage.getItem('theme') || 'system';
  });

  const [resolvedTheme, setResolvedTheme] = useState('light');

  useEffect(() => {
    const root = document.documentElement;
    const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');

    const applyTheme = () => {
      const isDark =
        theme === 'dark' || (theme === 'system' && mediaQuery.matches);

      root.classList.toggle('dark', isDark);
      setResolvedTheme(isDark ? 'dark' : 'light');
    };

    applyTheme();
    localStorage.setItem('theme', theme);

    const handleSystemChange = () => {
      if (theme === 'system') {
        applyTheme();
      }
    };

    mediaQuery.addEventListener('change', handleSystemChange);
    return () => mediaQuery.removeEventListener('change', handleSystemChange);
  }, [theme]);

  return (
    <ThemeContext.Provider value={{ theme, resolvedTheme, setTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}
```

### 4.2. Membuat `frontend/src/hooks/useTheme.js`

Buat *custom hook* sederhana agar komponen lain cukup memanggil `useTheme()` tanpa perlu mengimpor `useContext` dan `ThemeContext` secara berulang.

```javascript
import { useContext } from 'react';
import { ThemeContext } from '../context/ThemeContext';

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme harus digunakan di dalam ThemeProvider');
  }
  return context;
}
```

---

## 5. Integrasi Routing dan Komponen Pengalih Tema

Berdasarkan pola integrasi *Theme Provider* pada React Router, `ThemeProvider` harus diletakkan di lapisan terluar yang membungkus komponen *router* aplikasi. Dengan struktur ini, perpindahan rute antarhalaman (`LoginPage`, `DashboardPage`, `BenchmarkingPage`, dan `ExpansionPage`) tidak akan mereset *state* tema yang sedang aktif.

### 5.1. Membuat Komponen `frontend/src/components/ThemeToggle.jsx`

Komponen ini menampilkan tombol *toggle* dengan gaya Tailwind yang adaptif terhadap kedua mode.

```jsx
import { useTheme } from '../hooks/useTheme';

export default function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();

  const handleToggle = () => {
    setTheme(resolvedTheme === 'dark' ? 'light' : 'dark');
  };

  return (
    <button
      type="button"
      onClick={handleToggle}
      aria-label="Ubah tema tampilan"
      className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700 transition-colors"
    >
      <span>{resolvedTheme === 'dark' ? '☀️ Light' : '🌙 Dark'}</span>
    </button>
  );
}
```

### 5.2. Membuat `frontend/src/layouts/MainLayout.jsx`

Untuk halaman yang sudah terautentikasi (`DashboardPage.jsx`, `BenchmarkingPage.jsx`, dan `ExpansionPage.jsx`), letakkan `ThemeToggle` di dalam komponen *layout* bersama yang membungkus `<Outlet />` dari `react-router-dom`. Dengan demikian, tombol tema selalu tersedia di bilah navigasi tanpa perlu diduplikasi di setiap halaman.

```jsx
import { Link, Outlet } from 'react-router-dom';
import ThemeToggle from '../components/ThemeToggle';

export default function MainLayout() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100 transition-colors">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/80 backdrop-blur dark:border-slate-800 dark:bg-slate-900/80">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
          <nav className="flex items-center gap-6 text-sm font-medium">
            <Link to="/dashboard" className="hover:text-amber-600 dark:hover:text-amber-400">
              Dashboard
            </Link>
            <Link to="/benchmarking" className="hover:text-amber-600 dark:hover:text-amber-400">
              Benchmarking
            </Link>
            <Link to="/expansion" className="hover:text-amber-600 dark:hover:text-amber-400">
              Ekspansi Cabang
            </Link>
          </nav>
          <ThemeToggle />
        </div>
      </header>
      <main className="mx-auto max-w-7xl p-4 sm:p-6">
        <Outlet />
      </main>
    </div>
  );
}
```

### 5.3. Mengatur Routing pada `frontend/src/App.jsx`

Bungkus seluruh konfigurasi `BrowserRouter` dan `Routes` dengan `ThemeProvider`. Halaman publik seperti `LoginPage` berada di luar `MainLayout` (dan dapat meletakkan `ThemeToggle` secara mandiri di pojok kanan atas), sedangkan halaman internal berada di dalam rute bersarang (*nested route*) `MainLayout`.

```jsx
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import MainLayout from './layouts/MainLayout';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import BenchmarkingPage from './pages/BenchmarkingPage';
import ExpansionPage from './features/expansion/ExpansionPage';

export default function App() {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<MainLayout />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/benchmarking" element={<BenchmarkingPage />} />
            <Route path="/expansion" element={<ExpansionPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </ThemeProvider>
  );
}
```

---

## 6. Sinkronisasi Tema pada Streamlit Iframe dan Halaman Khusus

Selain tata letak umum, terdapat tiga area spesifik pada proyek **Lintang Bakso** yang memerlukan penyesuaian lanjutan agar tidak tetap tampil terang saat mode gelap diaktifkan.

### 6.1. Integrasi Streamlit via `<iframe>` pada `DashboardPage.jsx`

Dokumentasi **Streamlit** mendukung parameter penyematan URL `embed=true` beserta `embed_options=dark_theme` atau `embed_options=light_theme`. Pada `DashboardPage.jsx`, baca `resolvedTheme` dari `useTheme()` dan susun URL `iframe` secara dinamis:

```jsx
import { useTheme } from '../hooks/useTheme';

export default function DashboardPage() {
  const { resolvedTheme } = useTheme();
  const baseUrl = import.meta.env.VITE_STREAMLIT_URL || 'http://localhost:8501';
  const themeOption = resolvedTheme === 'dark' ? 'dark_theme' : 'light_theme';
  const iframeSrc = `${baseUrl}/?embed=true&embed_options=${themeOption}`;

  return (
    <div className="h-[calc(100vh-5rem)] w-full overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
      <iframe
        key={themeOption}
        src={iframeSrc}
        title="Streamlit Analytics Dashboard"
        className="h-full w-full border-0"
      />
    </div>
  );
}
```

> **Catatan Kompatibilitas Streamlit**: Berdasarkan laporan isu pada repositori resmi Streamlit (Issue #13496), apabila berkas `.streamlit/config.toml` mendefinisikan blok `[theme]` kustom secara global, beberapa versi Streamlit dapat mengabaikan parameter `embed_options=dark_theme` dan memaksa tema ke *Custom Theme Auto*. Untuk menghindarinya, hindari mendefinisikan `[theme]` tunggal jika ingin `embed_options` bekerja penuh, atau gunakan konfigurasi terpisah `[theme.light]` dan `[theme.dark]` pada versi Streamlit yang mendukungnya.

### 6.2. Konfigurasi `.streamlit/config.toml`

Jika aplikasi Streamlit juga diakses secara mandiri atau ingin menyelaraskan warna utama (*primary color*) dengan merek **Lintang Bakso**, buat berkas `streamlit-dashboard/dashboard_capstone/.streamlit/config.toml` dengan memisahkan konfigurasi terang dan gelap. Nilai kode warna di bawah ini merupakan contoh ilustrasi palet yang dapat disesuaikan dengan standar desain tim:

```toml
[theme.light]
primaryColor = "#D97706"
backgroundColor = "#F8FAFC"
secondaryBackgroundColor = "#FFFFFF"
textColor = "#0F172A"

[theme.dark]
primaryColor = "#F59E0B"
backgroundColor = "#020617"
secondaryBackgroundColor = "#0F172A"
textColor = "#F1F5F9"
```

### 6.3. Penyesuaian Grafik Recharts dan Google Maps

Berbeda dengan elemen HTML biasa, komponen visualisasi data dan peta interaktif di dalam React tidak selalu mewarisi warna latar atau teks dari kelas utilitas `dark:*` secara otomatis. Penyesuaian eksplisit berbasis `resolvedTheme` perlu diterapkan pada dua modul utama berikut:

1. **Halaman `BenchmarkingPage.jsx` (Recharts)**: Komponen grafik SVG seperti `<CartesianGrid>`, `<XAxis>`, `<YAxis>`, dan `<Tooltip>` di Recharts menerima properti warna secara eksplisit (*inline props*), bukan kelas Tailwind. Gunakan `resolvedTheme` dari `useTheme()` untuk menyesuaikan warna *grid* (sebagai ilustrasi, `#e2e8f0` pada mode terang dan `#334155` pada mode gelap), warna teks sumbu, dan latar belakang *tooltip*.
2. **Fitur Ekspansi `src/features/expansion/` (`ExpansionMap.jsx`)**: Pada pustaka `@react-google-maps/api`, tampilan peta Google Maps tetap berwarna terang secara bawaan kecuali properti `options={{ styles: darkMapStyles }}` diberikan saat `resolvedTheme === 'dark'`. Sementara itu, komponen pendukung seperti `WeightEditor.jsx`, panel pencarian alamat, dan kartu *AI insight* cukup menggunakan pasangan kelas utilitas Tailwind seperti `bg-white dark:bg-slate-900` dan `border-slate-200 dark:border-slate-800`.

---

## 7. Daftar Periksa Pengujian dan Verifikasi

Setelah seluruh berkas diimplementasikan, lakukan pengujian fungsional pada lingkungan lokal (`npm run dev` pada port `5173` dan `streamlit run app.py` pada port `8501`) untuk memastikan tidak ada inkonsistensi visual maupun kendala teknis. Tabel berikut menyajikan skenario verifikasi yang perlu dijalankan sebelum melakukan *commit*.

| Skenario Pengujian | Langkah Pengujian | Hasil yang Diharapkan |
| :--- | :--- | :--- |
| **Persistensi Tema & Anti-FOUC** | Aktifkan *dark mode*, lalu tekan muat ulang (*refresh* `F5`) di browser. | Halaman langsung tampil dalam mode gelap tanpa kilatan layar putih (*flicker*). |
| **Konsistensi Antar-Rute** | Berpindah dari `/login` ke `/dashboard`, `/benchmarking`, dan `/expansion`. | Seluruh halaman tetap mempertahankan tema aktif tanpa perlu mengatur ulang. |
| **Sinkronisasi Iframe Streamlit** | Ubah tema melalui `ThemeToggle` saat berada di `DashboardPage.jsx`. | `<iframe>` memuat ulang dengan parameter `embed_options` yang sesuai (`dark_theme` / `light_theme`). |
| **Keterbacaan Grafik & Peta** | Periksa label sumbu Recharts di `BenchmarkingPage.jsx` dan kartu di `ExpansionPage.jsx` pada kedua mode. | Kontras teks, garis *grid*, *tooltip*, dan batas kartu tetap jelas terbaca. |
| **Deteksi Tema Sistem** | Hapus kunci `theme` di `localStorage`, lalu ubah tema OS ke *dark mode*. | Aplikasi otomatis menyesuaikan tampilan mengikuti preferensi sistem operasi. |
