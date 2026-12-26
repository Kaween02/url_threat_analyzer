"use client";

import Link from "next/link";

export default function ErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main className="auth-shell">
      <section className="panel about-panel">
        <span className="eyebrow">SOMETHING WENT WRONG</span>
        <h1>This page could not load.</h1>
        <p>{error.message || "An unexpected error occurred."}</p>
        <div className="notice">
          <span>Try again. If the problem continues, go back to the dashboard.</span>
        </div>
        <p>
          <button className="primary-button" onClick={reset}>Try again</button>{" "}
          <Link className="secondary-button" href="/">Back to dashboard</Link>
        </p>
      </section>
    </main>
  );
}
