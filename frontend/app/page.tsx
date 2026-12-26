"use client";

import { type FormEvent, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  CheckCircle2,
  CircleAlert,
  Clock3,
  Home,
  Info,
  Lightbulb,
  Link2,
  LogOut,
  Search,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  UserRound,
} from "lucide-react";
import {
  api,
  clearToken,
  token,
  UNAUTHORIZED_EVENT,
  type Scan,
  type ScanStats,
  type User,
} from "@/lib/api";

const PAGE_SIZE = 50;

const levels = [
  {
    title: "High Risk",
    color: "red",
    text: "Strong warning signs. Avoid opening this link.",
    icon: ShieldAlert,
    statKey: "high_risk",
  },
  {
    title: "Suspicious",
    color: "amber",
    text: "Several warning signs. Verify it independently.",
    icon: CircleAlert,
    statKey: "suspicious",
  },
  {
    title: "Low Risk",
    color: "blue",
    text: "A few concerns were found. Proceed carefully.",
    icon: Info,
    statKey: "low_risk",
  },
  {
    title: "Safe",
    color: "green",
    text: "No known warning signs matched. Not a guarantee.",
    icon: ShieldCheck,
    statKey: "safe",
  },
] as const;

const EMPTY_STATS: ScanStats = {
  total: 0,
  high_risk: 0,
  suspicious: 0,
  low_risk: 0,
  safe: 0,
};

export default function Dashboard() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [scans, setScans] = useState<Scan[]>([]);
  const [stats, setStats] = useState<ScanStats>(EMPTY_STATS);
  const [url, setUrl] = useState("");
  const [result, setResult] = useState<Scan | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState("");
  const [view, setView] = useState<"Home" | "History" | "About">("Home");

  const logout = useCallback(() => {
    clearToken();
    router.replace("/login");
  }, [router]);

  const loadStats = useCallback(async () => {
    try {
      setStats(await api<ScanStats>("/api/scans/stats"));
    } catch {
      // Stats are support data; keep the last known values on failure.
    }
  }, []);

  useEffect(() => {
    if (!token()) {
      router.replace("/login");
      return;
    }
    const onUnauthorized = () => logout();
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);

    let active = true;
    async function load() {
      try {
        const [currentUser, history] = await Promise.all([
          api<User>("/api/auth/me"),
          api<Scan[]>(`/api/scans?limit=${PAGE_SIZE}&offset=0`),
          loadStats(),
        ]);
        if (!active) return;
        setUser(currentUser);
        setScans(history);
        setHasMore(history.length === PAGE_SIZE);
      } catch (loadError) {
        if (!active) return;
        setError(loadError instanceof Error ? loadError.message : "Could not load your dashboard.");
      } finally {
        if (active) setLoading(false);
      }
    }
    load();

    return () => {
      active = false;
      window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    };
  }, [loadStats, logout, router]);

  async function loadMore() {
    setBusy(true);
    setError("");
    try {
      const next = await api<Scan[]>(`/api/scans?limit=${PAGE_SIZE}&offset=${scans.length}`);
      setScans((old) => [...old, ...next]);
      setHasMore(next.length === PAGE_SIZE);
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "Could not load older scans.");
    } finally {
      setBusy(false);
    }
  }

  async function analyze(event: FormEvent) {
    event.preventDefault();
    setError("");
    setResult(null);
    if (!url.trim()) {
      setError("Paste a URL to analyze first.");
      return;
    }
    setBusy(true);
    try {
      const item = await api<Scan>("/api/scans", {
        method: "POST",
        body: JSON.stringify({ url: url.trim() }),
      });
      setResult(item);
      setScans((old) => [item, ...old.filter((scan) => scan.id !== item.id)]);
      await loadStats();
    } catch (analyzeError) {
      setError(analyzeError instanceof Error ? analyzeError.message : "Analysis failed.");
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: number) {
    if (!confirm("Delete this scan from your history?")) return;
    setError("");
    try {
      await api(`/api/scans/${id}`, { method: "DELETE" });
      setScans((old) => old.filter((scan) => scan.id !== id));
      if (result?.id === id) setResult(null);
      await loadStats();
    } catch (removeError) {
      setError(removeError instanceof Error ? removeError.message : "Could not delete scan.");
    }
  }

  async function clearHistory() {
    if (!confirm("Clear your entire scan history? This cannot be undone.")) return;
    setError("");
    try {
      await api("/api/scans", { method: "DELETE" });
      setScans([]);
      setResult(null);
      setHasMore(false);
      await loadStats();
    } catch (clearError) {
      setError(clearError instanceof Error ? clearError.message : "Could not clear history.");
    }
  }

  const historyPanel = (
    <article className="panel history-panel" id="history">
      <div className="section-heading">
        <div>
          <Clock3 size={21} />
          <h2>Your Scan History</h2>
        </div>
        <button className="secondary-button" onClick={clearHistory} disabled={!scans.length}>
          <Trash2 size={15} /> Clear all
        </button>
      </div>
      {scans.length === 0 ? (
        <div className="empty-state">
          <div><Link2 size={24} /></div>
          <b>No scans yet</b>
          <span>Your analyzed links will appear here.</span>
        </div>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>URL</th><th>Result</th><th>Analyzed</th><th></th></tr>
            </thead>
            <tbody>
              {scans.map((scan) => (
                <tr key={scan.id}>
                  <td className="url-cell" title={scan.url}>
                    <Link2 size={15} /><span>{scan.url}</span>
                  </td>
                  <td><span className={`status-pill ${riskClass(scan.risk)}`}>{scan.risk}</span></td>
                  <td className="date-cell">{new Date(scan.created_at).toLocaleString()}</td>
                  <td>
                    <button
                      className="clear-row"
                      onClick={() => remove(scan.id)}
                      aria-label={`Delete scan for ${scan.url}`}
                    >
                      <Trash2 size={14} /> Clear
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {hasMore && (
            <div className="load-more">
              <button className="secondary-button" onClick={loadMore} disabled={busy}>
                {busy ? "Loading…" : "Load older scans"}
              </button>
            </div>
          )}
        </div>
      )}
    </article>
  );

  return (
    <main className="app-shell">
      <header className="topbar">
        <Link className="brand" href="/">
          <span className="brand-mark"><ShieldCheck size={25} /></span>
          <span><b>URL Threat Analyzer</b><small>Safer links. Safer you.</small></span>
        </Link>
        <nav className="topnav">
          {(["Home", "History", "About"] as const).map((item, index) => (
            <button
              key={item}
              className={view === item ? "nav-item active" : "nav-item"}
              aria-current={view === item ? "page" : undefined}
              onClick={() => setView(item)}
            >
              {index === 0 ? <Home size={17} /> : index === 1 ? <Clock3 size={17} /> : <Info size={17} />}
              {" "}{item}
            </button>
          ))}
        </nav>
        <div className="user-area">
          <span className="avatar"><UserRound size={18} /></span>
          <span className="user-name">{user?.name || "Account"}</span>
          <button className="icon-button" onClick={logout} title="Log out" aria-label="Log out">
            <LogOut size={17} />
          </button>
        </div>
      </header>

      <div className="layout">
        <aside className="sidebar">
          <div className="side-links">
            {(["Home", "History", "About"] as const).map((item, index) => (
              <button
                key={item}
                className={view === item ? "side-link selected" : "side-link"}
                aria-current={view === item ? "page" : undefined}
                onClick={() => setView(item)}
              >
                {index === 0 ? <Home size={18} /> : index === 1 ? <Clock3 size={18} /> : <Info size={18} />}
                {" "}{item}
              </button>
            ))}
          </div>
          <div className="sidebar-bottom">
            <div className="side-shield"><ShieldCheck size={30} /></div>
            <b>Your security matters</b>
            <span>Check first. Click with confidence.</span>
          </div>
        </aside>

        <section className="content">
          {error && (
            <div className="error-banner" role="alert">
              <span>{error}</span>
              <button className="secondary-button" onClick={() => setError("")}>Dismiss</button>
            </div>
          )}

          {loading ? (
            <section className="panel loading-panel" aria-busy="true">
              Loading your dashboard…
            </section>
          ) : view === "About" ? (
            <section className="panel about-panel">
              <span className="eyebrow">ABOUT THIS TOOL</span>
              <h1>Understand links before you open them.</h1>
              <p>
                URL Threat Analyzer checks a URL for common warning signs and explains
                what it found in plain language.
              </p>
              <div className="notice">
                <Info size={19} />
                <span>
                  This build uses simple URL heuristics. It is not yet connected to a
                  trained machine-learning model or live threat-intelligence provider.
                  A Safe result is not a guarantee.
                </span>
              </div>
            </section>
          ) : view === "History" ? (
            historyPanel
          ) : (
            <>
              <section className="scanner panel">
                <div className="scanner-copy">
                  <span className="eyebrow"><Activity size={14} /> URL SECURITY CHECK</span>
                  <h1>Check if a link is safe</h1>
                  <p>Paste a link below to check for common phishing warning signs.</p>
                  <form className="scan-form" onSubmit={analyze}>
                    <div className="url-input">
                      <Link2 size={21} />
                      <input
                        value={url}
                        onChange={(event) => setUrl(event.target.value)}
                        placeholder="Paste a URL (e.g. https://example.com)"
                        aria-label="URL to analyze"
                      />
                    </div>
                    <button className="primary-button" disabled={busy}>
                      {busy ? <span className="spinner" /> : <Search size={19} />}
                      {" "}{busy ? "Analyzing…" : "Analyze"} {!busy && <span>›</span>}
                    </button>
                  </form>
                </div>
                <div className="hero-art">
                  <div className="orbit orbit-one" />
                  <div className="orbit orbit-two" />
                  <div className="hero-shield"><ShieldCheck size={67} /></div>
                  <div className="orbit-dot dot-one" />
                  <div className="orbit-dot dot-two" />
                  <span className="art-tag tag-one">URL SCAN</span>
                  <span className="art-tag tag-two">THREAT CHECK</span>
                </div>
              </section>

              <section className="risk-grid">
                {levels.map(({ title, color, text, icon: Icon, statKey }) => (
                  <article className={`risk-card ${color}`} key={title}>
                    <div className="risk-icon"><Icon size={24} /></div>
                    <div className="risk-copy"><h3>{title}</h3><p>{text}</p></div>
                    <div className="risk-count"><b>{stats[statKey]}</b><span>scans</span></div>
                  </article>
                ))}
              </section>

              {result && (
                <section className={`result-panel panel ${riskClass(result.risk)}`}>
                  <div className="result-heading">
                    <div>
                      <span className="eyebrow">LATEST RESULT</span>
                      <h2>{result.risk} <span className="score">Score {result.score}/100</span></h2>
                    </div>
                    <button className="secondary-button" onClick={() => setResult(null)}>Dismiss</button>
                  </div>
                  <p>{result.explanation}</p>
                  <ul className="indicator-list">
                    {result.indicators.map((item, index) => (
                      <li key={index}><span className="bullet" />{item}</li>
                    ))}
                  </ul>
                  <small>Prototype heuristic result · No live reputation check performed</small>
                </section>
              )}

              <section className="lower-grid">
                {historyPanel}
                <article className="panel explain-panel">
                  <div className="section-heading">
                    <div><Lightbulb size={22} /><h2>Understanding results</h2></div>
                  </div>
                  <div className="explain-list">
                    {levels.map(({ title, color, icon: Icon }) => (
                      <div className={`explain-item ${color}`} key={title}>
                        <div className="explain-icon"><Icon size={20} /></div>
                        <div>
                          <b>{title}</b>
                          <p>
                            {title === "High Risk"
                              ? "Strong warning signs were found. Do not open unless independently verified."
                              : title === "Suspicious"
                                ? "Some signals may indicate a lure or misleading destination. Verify it through an official channel."
                                : title === "Low Risk"
                                  ? "A few unusual patterns were detected. Check the address carefully."
                                  : "No warning signs matched this basic check. Unknown threats may still exist."}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="notice">
                    <Info size={17} />
                    <span>A Safe result does not guarantee a website is harmless.</span>
                  </div>
                </article>
              </section>
            </>
          )}
        </section>
      </div>
    </main>
  );
}

function riskClass(risk: string) {
  return risk.toLowerCase().replaceAll(" ", "-");
}
