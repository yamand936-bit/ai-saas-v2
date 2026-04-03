"use client";

import { useEffect, useState } from "react";
import Sidebar from "@/components/Sidebar";
import api from "@/lib/api";

export default function UsagePage({ params: { locale } }: { params: { locale: string } }) {
  const [usage, setUsage] = useState({ tokens_today: 0, requests_today: 0, plan_limits: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.get("/usage")
      .then(res => setUsage(res.data))
      .catch(err => setError("Failed to load usage data."))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="flex h-screen bg-slate-900 border-t border-slate-700">
      <Sidebar locale={locale} />
      <main className="flex-1 p-8 overflow-y-auto">
        <h1 className="text-3xl font-bold mb-8">Current Usage</h1>
        
        {loading && <div className="text-blue-400">Loading usage...</div>}
        {error && <div className="text-red-400 bg-red-900/20 p-4 rounded">{error}</div>}
        
        {!loading && !error && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="p-6 bg-slate-800 rounded shadow border border-slate-700">
              <h3 className="text-slate-400 mb-2">Tokens Today</h3>
              <p className="text-3xl font-bold">{usage.tokens_today}</p>
            </div>
            <div className="p-6 bg-slate-800 rounded shadow border border-slate-700">
              <h3 className="text-slate-400 mb-2">Requests Today</h3>
              <p className="text-3xl font-bold">{usage.requests_today}</p>
            </div>
            <div className="p-6 bg-slate-800 rounded shadow border border-slate-700">
              <h3 className="text-slate-400 mb-2">Daily Token Limit</h3>
              <p className="text-3xl font-bold text-blue-400">
                {usage.plan_limits === 'unlimited' ? 'Unlimited' : usage.plan_limits}
              </p>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
