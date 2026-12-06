import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";

/* ---------- util: hapus sitasi [1], [2][3], dsb. dari teks jawaban ---------- */
const stripCitations = (t) =>
  t
    .replace(/\n+Sumber:[\s\S]*$/i, "")
    .replace(/\[\d+\]/g, "")
    .replace(/[ \t]+\n/g, "\n")
    .replace(/\n{3,}/g, "\n\n")
    .replace(/ {2,}/g, " ")
    .trim();

/* ---------- indikator status dengan titik beranimasi ---------- */
function StatusLine({ label }) {
  return (
    <p className="flex items-center gap-2.5 text-sm text-muted" role="status">
      <span className="inline-flex items-center gap-1">
        <i className="dot h-1.5 w-1.5 rounded-full bg-muted" />
        <i className="dot h-1.5 w-1.5 rounded-full bg-muted" />
        <i className="dot h-1.5 w-1.5 rounded-full bg-muted" />
      </span>
      {label}
    </p>
  );
}

/* ---------- efek mengetik ala chatbot LLM (pendekatan A: frontend saja) ---------- */
function Typewriter({ text, onDone, onTick }) {
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const [n, setN] = useState(reduced ? text.length : 0);
  const doneRef = useRef(false);
  const onDoneRef = useRef(onDone);
  onDoneRef.current = onDone;

  useEffect(() => {
    if (n >= text.length) {
      if (!doneRef.current) {
        doneRef.current = true;
        onDoneRef.current?.();
      }
      return;
    }
    const ch = text[n];
    const delay = /[.!?,;:\n]/.test(ch) ? 42 : 11; // jeda natural di tanda baca
    const t = setTimeout(() => setN((v) => Math.min(v + 2, text.length)), delay);
    return () => clearTimeout(t);
  }, [n, text]);

  useEffect(() => { onTick?.(); }, [n, onTick]);

  const partial = text.slice(0, n);
  const finished = n >= text.length;
  return (
    <p
      onClick={() => setN(text.length)} /* klik untuk langsung tampil penuh */
      title={finished ? undefined : "Klik untuk menampilkan seluruh jawaban"}
      className={`whitespace-pre-wrap font-serif text-[18px] leading-[1.7] ${finished ? "" : "cursor-pointer"}`}
    >
      {partial}
      {!finished && <span className="animate-pulse text-accent">▏</span>}
    </p>
  );
}

export default function Chat() {
  const { user, logout } = useAuth();
  const [convs, setConvs] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [status, setStatus] = useState(""); // "" | "search" | "compose"
  const [error, setError] = useState("");
  const [drawer, setDrawer] = useState(false);
  const [drawerMounted, setDrawerMounted] = useState(false);
  const bottomRef = useRef(null);
  const taRef = useRef(null);

  const refresh = useCallback(() => api("/api/conversations").then(setConvs).catch(() => {}), []);
  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages, sending]);

  /* animasi buka/tutup drawer ponsel: render dulu, lalu geser */
  useEffect(() => {
    if (drawer) {
      setDrawerMounted(true);
    } else if (drawerMounted) {
      const t = setTimeout(() => setDrawerMounted(false), 300);
      return () => clearTimeout(t);
    }
  }, [drawer, drawerMounted]);

  const scrollToEnd = useCallback(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, []);

  async function openConv(id) {
    setDrawer(false); setError(""); setActiveId(id); setStatus("");
    try { setMessages(await api(`/api/conversations/${id}/messages`)); }
    catch (e) { setError(e.message); }
  }

  function newPage() {
    setActiveId(null); setMessages([]); setError(""); setDrawer(false); setStatus("");
    taRef.current?.focus();
  }

  async function removeConv(e, id) {
    e.stopPropagation();
    if (!confirm("Hapus riwayat ini?")) return;
    await api(`/api/conversations/${id}`, { method: "DELETE" }).catch(() => {});
    if (id === activeId) newPage();
    refresh();
  }

  async function send() {
    const message = input.trim();
    if (!message || sending) return;
    setInput(""); setError(""); setSending(true); setStatus("search");
    if (taRef.current) taRef.current.style.height = "auto";
    setActiveId(null);
    setMessages([{ id: "q", role: "user", content: message }]);
    try {
      const res = await api("/api/chat", { method: "POST", body: { message } });
      setActiveId(res.conversation_id);
      setStatus("compose");
      setMessages((m) => [...m, { id: "a", role: "assistant", content: res.answer, live: true }]);
      refresh();
    } catch (e) {
      setError(e.message);
      setStatus("");
    } finally { setSending(false); }
  }

  const grow = (e) => {
    e.target.style.height = "auto";
    e.target.style.height = Math.min(e.target.scrollHeight, 200) + "px";
  };

  const sidebar = (
    <aside className="flex h-full w-72 flex-col bg-side">
      <div className="p-3">
        <button onClick={newPage} className="w-full rounded-lg border border-line bg-white px-3 py-2 text-left text-[15px] font-medium transition-colors hover:border-accent">
          ＋ Pertanyaan baru
        </button>
      </div>
      <nav className="flex-1 overflow-y-auto px-2" aria-label="Riwayat">
        {convs.length === 0 && <p className="px-3 py-2 text-sm text-muted">Belum ada riwayat.</p>}
        {convs.map((c) => (
          <div key={c.id} onClick={() => openConv(c.id)}
            className={`group flex cursor-pointer items-center justify-between rounded-lg px-3 py-2 text-[14.5px] transition-colors ${c.id === activeId ? "bg-white shadow-[inset_2px_0_0_var(--color-accent)]" : "hover:bg-white/70"}`}>
            <span className="truncate">{c.title}</span>
            <button onClick={(e) => removeConv(e, c.id)} aria-label={`Hapus ${c.title}`}
              className="ml-2 hidden shrink-0 text-muted hover:text-danger group-hover:block focus:block">✕</button>
          </div>
        ))}
      </nav>
      <div className="border-t border-line p-3 text-sm">
        <p className="truncate font-medium">{user.name}</p>
        <p className="truncate text-muted">{user.email}</p>
        <div className="mt-2 flex gap-4">
          {user.role === "admin" && <Link to="/admin" className="text-accent hover:underline">Dasbor admin</Link>}
          <button onClick={logout} className="text-muted hover:text-ink">Keluar</button>
        </div>
      </div>
    </aside>
  );

  return (
    <div className="flex h-full">
      <div className="hidden md:block">{sidebar}</div>

      {/* drawer ponsel dengan animasi geser */}
      {drawerMounted && (
        <div className="fixed inset-0 z-20 md:hidden">
          <div
            className={`absolute inset-0 bg-black/30 transition-opacity duration-300 ${drawer ? "opacity-100" : "opacity-0"}`}
            onClick={() => setDrawer(false)}
          />
          <div className={`relative h-full w-72 shadow-xl transition-transform duration-300 ease-out ${drawer ? "translate-x-0" : "-translate-x-full"}`}>
            {sidebar}
          </div>
        </div>
      )}

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-line bg-page px-4 py-2.5 md:hidden">
          <button onClick={() => setDrawer(true)} aria-label="Buka riwayat" className="rounded-lg p-1 text-xl leading-none hover:bg-side">☰</button>
          <span className="font-serif text-lg">Asisten Akademik</span>
        </header>

        <div className="flex-1 overflow-y-auto">
          <div className="mx-auto w-full max-w-3xl space-y-7 px-5 py-8">
            {messages.length === 0 && !sending ? (
              <div className="pt-[12vh]">
                <h1 className="font-serif text-[40px] leading-[1.1] tracking-tight">
                  Halo, {user.name.split(" ")[0]}.<br />Ada yang ingin ditanyakan soal akademik?
                </h1>
                <p className="mt-3 max-w-xl text-muted">
                  Jawaban disusun dari dokumen resmi Program Studi S-1 Ilmu Komputer USU.
                </p>
              </div>
            ) : (
              messages.map((m) => m.role === "user" ? (
                <div key={m.id} className="flex justify-end">
                  <p className="max-w-[85%] whitespace-pre-wrap rounded-2xl bg-accent-soft px-4 py-2.5 leading-relaxed">{m.content}</p>
                </div>
              ) : m.live ? (
                <Typewriter
                  key={m.id}
                  text={stripCitations(m.content)}
                  onTick={scrollToEnd}
                  onDone={() => setStatus("")}
                />
              ) : (
                <p key={m.id} className="whitespace-pre-wrap font-serif text-[18px] leading-[1.7]">{stripCitations(m.content)}</p>
              ))
            )}

            {status === "search" && <StatusLine label="Mencari dokumen yang sesuai…" />}
            {status === "compose" && <StatusLine label="Merangkai jawaban…" />}
            {error && <p role="alert" className="rounded-lg border border-danger/30 bg-danger/5 px-4 py-2.5 text-sm text-danger">{error}</p>}
            <div ref={bottomRef} />
          </div>
        </div>

        <div className="px-4 pb-4">
          <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-2xl border border-line bg-white p-2 shadow-sm transition-shadow focus-within:border-accent focus-within:shadow">
            <textarea ref={taRef} rows={1} value={input} maxLength={1000} aria-label="Pertanyaan"
              placeholder="Tulis pertanyaan baru" onChange={(e) => setInput(e.target.value)} onInput={grow}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }}
              className="max-h-[200px] flex-1 resize-none bg-transparent px-2 py-2 text-[15.5px] outline-none" />
            <button onClick={send} disabled={!input.trim() || sending}
              className="rounded-xl bg-accent px-4 py-2 font-medium text-white transition-colors hover:bg-accent-dark disabled:opacity-40">
              Kirim
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}