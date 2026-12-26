import Link from "next/link";
import { ShieldQuestion } from "lucide-react";

export default function NotFound() {
  return (
    <main className="auth-shell">
      <section className="panel about-panel">
        <span className="eyebrow">404</span>
        <h1>This page does not exist.</h1>
        <p>The link may be old, or the address may be wrong.</p>
        <p>
          <Link className="primary-button" href="/">
            <ShieldQuestion size={18} /> Back to dashboard
          </Link>
        </p>
      </section>
    </main>
  );
}
