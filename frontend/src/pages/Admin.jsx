import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";

const PAGE_SIZE = 15;
const fmtDate = (iso) =>
  new Date(iso).toLocaleDateString("id-ID", { day: "2-digit", month: "short", year: "numeric" });
const fmtTime = (iso) =>
  new Date(iso).toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });

function StatCard({ label, value, hint }) {
  return (
    <div className="rounded-xl border border-line bg-white p-5">
      <p className="font-serif text-[36px] leading-none tabular-nums">{value ?? "–"}</p>
      <p className="mt-2 text-[13px] font-medium leading-snug text-muted">{label}</p>
      {hint && <p className="mt-1 text-xs text-muted/70">{hint}</p>}
    </div>
  );
}

function ScoreBar({ score }) {
  const pct = Math.max(0, Math.min(100, score * 100));
  const tone = score >= 0.7 ? "bg-emerald-500" : score >= 0.4 ? "bg-amber-500" : "bg-rose-400";
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-24 overflow-hidden rounded-full bg-side">
        <div className={`h-full rounded-full ${tone}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs tabular-nums text-muted">{score.toFixed(3)}</span>
    </div>
  );
}

function Badge({ children, tone = "neutral" }) {
  const tones = {
    neutral: "bg-side text-muted",
    accent: "bg-accent/10 text-accent",
    repeat: "bg-amber-100 text-amber-700",
  };
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium ${tones[tone]}`}>
      {children}
    </span>
  );
}

function ChunkCard({ c, best }) {
  return (
    <li className={`rounded-xl border p-4 ${best ? "border-accent/40 bg-accent/[0.03]" : "border-line bg-white"}`}>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <span className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold ${best ? "bg-accent text-white" : "bg-side text-muted"}`}>
          {c.rank}
        </span>
        <span className="text-sm font-medium">{c.doc}</span>
        <Badge>hlm. {c.page}</Badge>
        {best && <Badge tone="accent">skor tertinggi</Badge>}
        <span className="ml-auto"><ScoreBar score={c.score} /></span>
      </div>
      <p className="mt-2.5 whitespace-pre-wrap text-[13.5px] leading-relaxed text-ink/85">{c.text}</p>
    </li>
  );
}

function LogRow({ log, repeatCount }) {
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState("retrieval");
  const bestScore = Math.max(...log.retrieved.map((c) => c.score));

  return (
    <li className="border-b border-line">
      <button
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="grid w-full grid-cols-[110px_1fr_auto] items-start gap-4 px-2 py-4 text-left transition-colors hover:bg-side/50"
      >
        <div className="pt-0.5">
          <p className="text-[13px] font-medium tabular-nums">{fmtDate(log.created_at)}</p>
          <p className="text-xs text-muted tabular-nums">{fmtTime(log.created_at)}</p>
        </div>
        <div className="min-w-0">
          <p className={`text-[15px] leading-snug ${open ? "" : "line-clamp-1"}`}>{log.question}</p>
          <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
            {repeatCount > 1 && <Badge tone="repeat">ditanyakan {repeatCount}×</Badge>}
            {log.rewritten_query && <Badge>query ditulis ulang</Badge>}
            <Badge tone="accent">{log.retrieved.length} chunk</Badge>
          </div>
        </div>
        <span className={`pt-1 text-muted transition-transform ${open ? "rotate-45" : ""}`}>＋</span>
      </button>

      {open && (
        <div className="px-2 pb-7 pl-[126px]">
          {log.rewritten_query && (
            <div className="mb-5 rounded-lg border border-dashed border-accent/40 bg-accent/[0.04] p-3.5">
              <p className="text-xs font-semibold uppercase tracking-wide text-accent">Query setelah ditulis ulang</p>
              <p className="mt-1 text-[14px]">{log.rewritten_query}</p>
            </div>
          )}

          <div className="flex gap-1 border-b border-line">
            {[["retrieval", `Retrieval (${log.retrieved.length})`], ["answer", "Jawaban"]].map(([key, label]) => (
              <button
                key={key}
                onClick={() => setTab(key)}
                className={`relative px-4 py-2 text-sm transition-colors ${tab === key ? "font-medium text-ink" : "text-muted hover:text-ink"}`}
              >
                {label}
                {tab === key && <span className="absolute inset-x-3 -bottom-px h-0.5 rounded-full bg-accent" />}
              </button>
            ))}
          </div>

          {tab === "retrieval" ? (
            <ol className="mt-4 space-y-3">
              {log.retrieved.map((c) => (
                <ChunkCard key={c.rank} c={c} best={c.score === bestScore} />
              ))}
            </ol>
          ) : (
            <div className="mt-4 rounded-xl border border-line bg-white p-5">
              <p className="whitespace-pre-wrap font-serif text-[16px] leading-[1.7]">{log.answer}</p>
            </div>
          )}
        </div>
      )}
    </li>
  );
}

export default function Admin() {
  const { user, logout } = useAuth();
  const [stats, setStats] = useState(null);
  const [data, setData] = useState({ items: [], total: 0 });
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [onlyRepeated, setOnlyRepeated] = useState(false);

  useEffect(() => { api("/api/admin/stats").then(setStats).catch((e) => setError(e.message)); }, []);
  useEffect(() => {
    api(`/api/admin/logs?page=${page}&page_size=${PAGE_SIZE}`).then(setData).catch((e) => setError(e.message));
  }, [page]);

  const repeatMap = useMemo(() => {
    const m = new Map();
    for (const l of data.items) {
      const key = l.question.trim().toLowerCase();
      m.set(key, (m.get(key) ?? 0) + 1);
    }
    return m;
  }, [data.items]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return data.items.filter((l) => {
      if (onlyRepeated && (repeatMap.get(l.question.trim().toLowerCase()) ?? 0) < 2) return false;
      if (!q) return true;
      return (
        l.question.toLowerCase().includes(q) ||
        l.answer.toLowerCase().includes(q) ||
        l.retrieved.some((c) => c.doc.toLowerCase().includes(q))
      );
    });
  }, [data.items, query, onlyRepeated, repeatMap]);

  const pages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
  const repeatedTotal = [...repeatMap.values()].filter((n) => n > 1).reduce((a, n) => a + n, 0);

  return (
    <div className="mx-auto max-w-6xl px-5 py-8">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-line pb-6">
        <div>
          <h1 className="font-serif text-3xl">Dasbor Admin</h1>
          <p className="mt-1 text-sm text-muted">Pantau pertanyaan pengguna, kualitas retrieval, dan jawaban chatbot.</p>
        </div>
        <nav className="flex items-center gap-5 text-sm">
          <Link to="/chat" className="rounded-lg border border-line px-3 py-1.5 text-accent hover:border-accent">← Buka chatbot</Link>
          <span className="text-muted">{user.email}</span>
          <button onClick={logout} className="text-muted underline-offset-2 hover:text-ink hover:underline">Keluar</button>
        </nav>
      </header>

      {error && <p role="alert" className="mt-4 rounded-lg border border-danger/30 bg-danger/5 px-4 py-2.5 text-sm text-danger">{error}</p>}

      <section aria-label="Statistik" className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard label="Total pertanyaan" value={stats?.total_questions} hint="seluruh pengguna terdaftar" />
        <StatCard label="Pertanyaan hari ini" value={stats?.questions_today} hint="zona waktu UTC" />
        <StatCard label="Pengguna terdaftar" value={stats?.total_users} />
      </section>

      <section className="mt-10">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="font-serif text-2xl">Log pertanyaan</h2>
            <p className="mt-0.5 text-sm text-muted">Identitas pengguna tidak ditampilkan. Klik baris untuk melihat detail chunk & jawaban.</p>
          </div>
          <p className="text-sm text-muted">
            {filtered.length} dari {data.total} pertanyaan
            {repeatedTotal > 0 && (
              <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-700">
                {repeatedTotal} pertanyaan berulang di halaman ini
              </span>
            )}
          </p>
        </div>

        <div className="sticky top-0 z-10 mt-4 flex flex-wrap items-center gap-3 rounded-xl border border-line bg-white/90 p-3 backdrop-blur">
          <div className="relative min-w-[240px] flex-1">
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Cari pertanyaan, jawaban, atau dokumen…"
              className="w-full rounded-lg border border-line bg-white px-3.5 py-2 pl-9 text-sm outline-none placeholder:text-muted/60 focus:border-accent"
            />
            <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted">⌕</span>
          </div>
          <label className="flex cursor-pointer select-none items-center gap-2 text-sm text-muted">
            <input
              type="checkbox"
              checked={onlyRepeated}
              onChange={(e) => setOnlyRepeated(e.target.checked)}
              className="h-4 w-4 accent-[color:var(--color-accent)]"
            />
            Hanya pertanyaan berulang
          </label>
        </div>

        <ul className="mt-2 border-t border-line">
          {filtered.map((l) => (
            <LogRow key={l.id} log={l} repeatCount={repeatMap.get(l.question.trim().toLowerCase()) ?? 1} />
          ))}
          {filtered.length === 0 && (
            <li className="py-10 text-center text-muted">
              {data.items.length === 0 ? "Belum ada pertanyaan." : "Tidak ada hasil yang cocok dengan pencarian."}
            </li>
          )}
        </ul>

        <div className="mt-5 flex items-center justify-between text-sm">
          <span className="text-muted">Halaman {page} dari {pages}</span>
          <div className="flex gap-2">
            <button disabled={page <= 1} onClick={() => setPage(page - 1)} className="rounded-lg border border-line px-3.5 py-1.5 disabled:opacity-40 hover:border-accent">← Sebelumnya</button>
            <button disabled={page >= pages} onClick={() => setPage(page + 1)} className="rounded-lg border border-line px-3.5 py-1.5 disabled:opacity-40 hover:border-accent">Berikutnya →</button>
          </div>
        </div>
      </section>
    </div>
  );
}