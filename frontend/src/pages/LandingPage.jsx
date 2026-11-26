import { Link } from "react-router-dom";
import Mascot from "../components/Mascot";
import ThemeToggle from "../components/ThemeToggle";
import { IconDroplet, IconGauge, IconShieldCheck, IconMap, IconAlert } from "../components/Icons";

const FEATURES = [
  {
    icon: IconGauge,
    title: "Trained on real hydraulics",
    body: "Not a mock-up - every reading comes from a live EPANET/WNTR simulation of the Net3 benchmark network, the same one researchers use to validate leak-detection work.",
  },
  {
    icon: IconAlert,
    title: "Catches what matters",
    body: "A random-forest and gradient-boosted ensemble flags leaks from pressure-residual evidence alone, honestly reported: strong on medium/large leaks, transparent about the hard, near-noise-floor cases.",
  },
  {
    icon: IconMap,
    title: "Zone-level localization",
    body: "The network is split into 10 isolation zones behind real candidate valve points - the model narrows a leak to a zone, not just 'somewhere'.",
  },
  {
    icon: IconShieldCheck,
    title: "Auto-isolation, instantly",
    body: "Once a zone is identified, JalRakshak proposes exactly which boundary pipes to close - and shows the litres of water that action would have saved.",
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[var(--bg-app)] text-[var(--text-primary)]">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-2 font-display text-lg font-semibold">
          <IconDroplet className="text-teal-500" />
          JalRakshak <span className="text-teal-500">AI</span>
        </div>
        <div className="flex items-center gap-3">
          <ThemeToggle />
          <Link
            to="/auth"
            className="rounded-full bg-navy-900 px-4 py-2 text-sm font-medium text-white hover:bg-navy-800 dark:bg-teal-500 dark:hover:bg-teal-400 dark:text-navy-950"
          >
            Sign in
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6">
        <section className="grid items-center gap-10 py-16 md:grid-cols-2 md:py-24">
          <div>
            <span className="inline-block rounded-full bg-teal-100 px-3 py-1 text-xs font-semibold tracking-wide text-teal-700 dark:bg-teal-900/40 dark:text-teal-300">
              TiH Hackathon · AI in Water Management
            </span>
            <h1 className="mt-5 font-display text-4xl font-bold leading-[1.1] md:text-5xl">
              Find the leak. <br />
              Close the valve. <br />
              <span className="text-teal-600 dark:text-teal-400">Before it's a crisis.</span>
            </h1>
            <p className="mt-5 max-w-md text-[var(--text-secondary)]">
              JalRakshak watches a city's water network in real time, detects pipe leaks from pressure
              signatures, narrows them to an isolation zone, and recommends which valves to close - all on a
              real hydraulic simulation, with real trained models behind it.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link
                to="/auth"
                className="rounded-full bg-teal-500 px-6 py-3 text-sm font-semibold text-navy-950 shadow-lg shadow-teal-500/20 hover:bg-teal-400"
              >
                Launch the dashboard
              </Link>
              <a
                href="#how-it-works"
                className="rounded-full border border-[var(--border-subtle)] px-6 py-3 text-sm font-semibold hover:bg-[var(--bg-surface)]"
              >
                How it works
              </a>
            </div>
          </div>
          <div className="flex justify-center">
            <div className="relative flex h-72 w-72 items-center justify-center">
              <span className="ripple-dot absolute h-40 w-40 rounded-full bg-teal-400/30" />
              <span className="ripple-dot absolute h-40 w-40 rounded-full bg-teal-400/30 [animation-delay:0.8s]" />
              <Mascot size={180} />
            </div>
          </div>
        </section>

        <section id="how-it-works" className="grid gap-5 py-10 sm:grid-cols-2">
          {FEATURES.map(({ icon: Icon, title, body }) => (
            <div
              key={title}
              className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6"
            >
              <Icon className="text-teal-500" />
              <h3 className="mt-3 font-display text-base font-semibold">{title}</h3>
              <p className="mt-2 text-sm text-[var(--text-secondary)]">{body}</p>
            </div>
          ))}
        </section>

        <footer className="py-10 text-center text-xs text-[var(--text-muted)]">
          Built for TiH Hackathon - E-Summit'26, IIT Bombay · Simulation data is synthetic; built on the
          EPANET Net3 benchmark network.
        </footer>
      </main>
    </div>
  );
}
