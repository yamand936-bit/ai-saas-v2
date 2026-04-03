"use client";

import { useState, useEffect } from "react";
import Sidebar from "@/components/Sidebar";
import api from "@/lib/api";

export default function AdminDashboard({ params: { locale } }: { params: { locale: string } }) {
  const [metrics, setMetrics] = useState({ total_businesses: 0, active_users: 0, tokens_processed: 0 });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get("/admin/metrics").then(res => {
      setMetrics(res.data);
    }).catch(err => {
      console.error(err);
    }).finally(() => {
      setLoading(false);
    });
  }, []);

  return (
    <div className="flex h-screen bg-slate-900">
      <Sidebar locale={locale} />
      <main className="flex-1 p-8 overflow-y-auto">
        <h1 className="text-3xl font-bold mb-8">Admin Dashboard</h1>
        
        {loading ? (
          <div className="text-blue-400">Loading metrics...</div>
        ) : (
          <div className="grid grid-cols-3 gap-6 mb-8">
            <div className="p-6 bg-slate-800 rounded shadow border border-slate-700">
              <h3 className="text-slate-400 mb-2">Total Businesses</h3>
              <p className="text-3xl font-bold">{metrics.total_businesses}</p>
            </div>
            <div className="p-6 bg-slate-800 rounded shadow border border-slate-700">
              <h3 className="text-slate-400 mb-2">Active Users</h3>
              <p className="text-3xl font-bold">{metrics.active_users}</p>
            </div>
            <div className="p-6 bg-slate-800 rounded shadow border border-slate-700">
              <h3 className="text-slate-400 mb-2">Tokens Processed</h3>
              <p className="text-3xl font-bold text-blue-400">
                {metrics.tokens_processed > 1000000 
                  ? (metrics.tokens_processed / 1000000).toFixed(1) + 'M' 
                  : metrics.tokens_processed}
              </p>
            </div>
          </div>
        )}

        <h2 className="text-2xl font-semibold mb-4">Latest Usage vs Limits</h2>
        <div className="bg-slate-800 rounded-xl p-6 border border-slate-700 min-h-[300px]">
          {/* Chart placeholder */}
          <div className="flex items-end gap-2 h-48 border-b border-slate-700 py-2">
            {[40, 70, 30, 90, 50, 100, 80].map((h, i) => (
              <div key={i} className="flex-1 bg-blue-500/80 hover:bg-blue-400 cursor-pointer rounded-t" style={{height: `${h}%`}}></div>
            ))}
          </div>
        </div>
      </main>
    </div>
  );
}
