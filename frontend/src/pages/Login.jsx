import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { GoogleLogin } from "@react-oauth/google";
import { useAuth } from "../auth";

const hasGoogle = !!import.meta.env.VITE_GOOGLE_CLIENT_ID;

import BG_IMAGE from "./images/gedung-usu.jpg";
import LOGO_USU from "./images/imilkom.jpg";

function EyeIcon({ off }) {
  return (
    <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {off ? (
        <>
          <path d="M3 3l18 18" />
          <path d="M10.6 6.1A10.6 10.6 0 0 1 12 6c5 0 9 4.5 10 6a15.6 15.6 0 0 1-3.2 3.7" />
          <path d="M6.6 6.6C4.4 8 2.8 10.2 2 12c1 1.5 5 6 10 6 1.5 0 2.9-.4 4.1-1" />
          <path d="M9.9 9.9a3 3 0 0 0 4.2 4.2" />
        </>
      ) : (
        <>
          <path d="M2 12c1-1.5 5-6 10-6s9 4.5 10 6c-1 1.5-5 6-10 6S3 13.5 2 12z" />
          <circle cx="12" cy="12" r="3" />
        </>
      )}
    </svg>
  );
}

function PasswordInput({ show, onToggle, className, ...props }) {
  return (
    <div className="relative">
      <input {...props} type={show ? "text" : "password"} className={`${className} pr-11`} />
      <button
        type="button"
        onClick={onToggle}
        aria-label={show ? "Sembunyikan kata sandi" : "Tampilkan kata sandi"}
        className="absolute inset-y-0 right-0 flex w-11 items-center justify-center text-muted hover:text-accent focus:outline-none focus-visible:text-accent"
      >
        <EyeIcon off={show} />
      </button>
    </div>
  );
}

export default function Login({ register = false }) {
  const { login, register: signUp, google } = useAuth();
  const [form, setForm] = useState({ name: "", email: "", password: "", confirm: "" });
  const [showPw, setShowPw] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // Bersihkan error & konfirmasi saat berpindah antara Masuk <-> Daftar
  useEffect(() => {
    setError("");
    setShowPw(false);
    setShowConfirm(false);
    setForm((f) => ({ ...f, confirm: "" }));
  }, [register]);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (register && form.password !== form.confirm) {
      setError("Konfirmasi kata sandi tidak cocok.");
      return;
    }
    setBusy(true);
    try {
      if (register) await signUp(form.name, form.email, form.password);
      else await login(form.email, form.password);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const field =
    "w-full rounded-lg border border-line bg-white px-3.5 py-2.5 text-[15px] placeholder:text-muted/70 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15";

  return (
    <main className="grid min-h-full lg:grid-cols-2">
      {/* Kiri: form */}
      <section className="flex items-center justify-center bg-[#f7f8f6] px-5 py-10 lg:px-12">
        <div className="w-full max-w-md">
          <div className="flex items-center gap-3">
            <img src={LOGO_USU} alt="Logo USU" className="h-11 w-11 shrink-0 object-contain" />
            <h1 className="font-serif text-[32px] leading-tight">Asisten Akademik</h1>
          </div>
          <p className="mt-2 text-muted">Program Studi S-1 Ilmu Komputer, Universitas Sumatera Utara</p>

          {/* Box besar pembungkus kolom input */}
          <div className="mt-8 rounded-2xl border border-line bg-white p-6 shadow-[0_20px_50px_-20px_rgba(20,83,45,0.25)] sm:p-7">
            <h2 className="mb-5 text-lg font-semibold">{register ? "Buat akun baru" : "Masuk ke akun Anda"}</h2>

            <form onSubmit={submit} className="space-y-3">
              {register && (
                <input className={field} placeholder="Nama lengkap" value={form.name} onChange={set("name")} required minLength={2} autoComplete="name" />
              )}
              <input className={field} type="email" placeholder="Email" value={form.email} onChange={set("email")} required autoComplete="email" />

              <PasswordInput
                className={field}
                show={showPw}
                onToggle={() => setShowPw((v) => !v)}
                placeholder={register ? "Kata sandi (minimal 8 karakter)" : "Kata sandi"}
                value={form.password}
                onChange={set("password")}
                required
                minLength={register ? 8 : 1}
                autoComplete={register ? "new-password" : "current-password"}
              />

              {register && (
                <PasswordInput
                  className={field}
                  show={showConfirm}
                  onToggle={() => setShowConfirm((v) => !v)}
                  placeholder="Konfirmasi kata sandi"
                  value={form.confirm}
                  onChange={set("confirm")}
                  required
                  autoComplete="new-password"
                />
              )}

              {error && <p role="alert" className="text-sm text-danger">{error}</p>}
              <button disabled={busy} className="w-full rounded-lg bg-accent py-2.5 font-medium text-white hover:bg-accent-dark disabled:opacity-60">
                {busy ? "Memproses…" : register ? "Buat akun" : "Masuk"}
              </button>
            </form>

            {hasGoogle && (
              <>
                <div className="my-5 flex items-center gap-3 text-sm text-muted">
                  <span className="h-px flex-1 bg-line" /> atau <span className="h-px flex-1 bg-line" />
                </div>
                <div className="flex justify-center">
                  <GoogleLogin
                    onSuccess={async (r) => {
                      setError("");
                      try { await google(r.credential); } catch (err) { setError(err.message); }
                    }}
                    onError={() => setError("Login Google gagal. Coba lagi.")}
                    text={register ? "signup_with" : "signin_with"}
                    shape="rectangular"
                    width="400"
                  />
                </div>
              </>
            )}

            <p className="mt-6 border-t border-line pt-5 text-sm text-muted">
              {register ? "Sudah punya akun? " : "Belum punya akun? "}
              <Link to={register ? "/login" : "/register"} className="font-medium text-accent hover:underline">
                {register ? "Masuk" : "Daftar"}
              </Link>
            </p>
          </div>
        </div>
      </section>

      {/* Kanan: foto gedung + gradasi berlapis (pekat di kiri -> transparan ke kanan) */}
      <aside className="relative hidden overflow-hidden lg:block">
        <img src={BG_IMAGE} alt="" className="absolute inset-0 h-full w-full object-cover" />
        {/* 1. gradasi utama hijau: dari sisi form ke arah foto */}
        <div className="absolute inset-0 bg-gradient-to-r from-accent-dark via-accent/50 to-transparent" />
        {/* 2. bayangan gelap tipis di bawah agar foto terasa dalam */}
        <div className="absolute inset-0 bg-gradient-to-t from-black/45 via-transparent to-transparent" />
        {/* 3. cahaya keemasan di pojok kanan atas (senada warna logo USU) */}
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_90%_8%,rgba(250,204,21,0.28),transparent_45%)]" />
      </aside>
    </main>
  );
} 