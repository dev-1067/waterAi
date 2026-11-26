import { useEffect, useState } from "react";
import { api } from "../api/client";
import NetworkMap from "../components/NetworkMap";

export default function NetworkMapPage() {
  const [topology, setTopology] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.getTopology().then(setTopology).catch((e) => setError(e.message));
  }, []);

  if (error) return <p className="text-sm text-coral-500">{error}</p>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-2xl font-semibold">Network Map</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Net3 benchmark network, partitioned into {topology?.num_zones ?? "..."} isolation zones. Dark markers
          are tanks/reservoirs; outlined dots are pressure sensors.
        </p>
      </div>
      <div className="h-[560px] rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4">
        {topology ? <NetworkMap topology={topology} /> : <p className="text-sm">Loading network...</p>}
      </div>
    </div>
  );
}
