"use client";

import { useState, useEffect } from "react";
import Sidebar from "@/components/Sidebar";
import api from "@/lib/api";
import { useAuthStore } from "@/store/auth";

interface Business {
  id: string;
  name: string;
  plan: string;
  is_active?: boolean;
}

export default function BusinessesPage({ params: { locale } }: { params: { locale: string } }) {
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [step, setStep]             = useState(1);
  const [showWizard, setShowWizard] = useState(false);
  const [loading, setLoading]       = useState(false);
  const [fetching, setFetching]     = useState(true);
  const [toast, setToast]           = useState<{ type: "success" | "error"; msg: string } | null>(null);
  const [createdKey, setCreatedKey] = useState<string | null>(null);

  const setApiKey = useAuthStore((s) => s.setApiKey);

  const [formData, setFormData] = useState({ name: "", email: "", plan: "free" });

  const showToast = (type: "success" | "error", msg: string) => {
    setToast({ type, msg });
    setTimeout(() => setToast(null), 5000);
  };

  // Fetch businesses list — admin only
  const fetchBusinesses = async () => {
    setFetching(true);
    try {
      const res = await api.get("/admin/businesses");
      setBusinesses(res.data.businesses ?? []);
    } catch {
      // Non-blocking — table will be empty if endpoint unavailable
    } finally {
      setFetching(false);
    }
  };

  useEffect(() => {
    fetchBusinesses();
  }, []);

  const handleSubmit = async () => {
    if (!formData.name.trim()) {
      showToast("error", "Business name is required.");
      return;
    }
    setLoading(true);
    try {
      const res = await api.post("/admin/businesses", {
        name: formData.name.trim(),
        plan: formData.plan,
      });
      // Store the raw API key so admin can use chat immediately
      if (res.data.api_key) {
        setApiKey(res.data.api_key);
        setCreatedKey(res.data.api_key);
      }
      showToast("success", `Business "${res.data.name}" created successfully.`);
      setShowWizard(false);
      setStep(1);
      setFormData({ name: "", email: "", plan: "free" });
      await fetchBusinesses();
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      showToast("error", typeof detail === "string" ? detail : "Failed to create business.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex bg-slate-900 min-h-screen">
      <Sidebar locale={locale} />
      <main className="flex-1 p-8">
        <div className="flex justify-between items-center mb-8">
          <h1 className="text-3xl font-bold">Businesses Management</h1>
          <button
            onClick={() => { setShowWizard(true); setCreatedKey(null); }}
            className="px-4 py-2 bg-blue-600 rounded hover:bg-blue-500 font-semibold"
          >
            + New Business
          </button>
        </div>

        {/* Toast */}
        {toast && (
          <div
            className={`mb-4 p-3 rounded text-sm ${
              toast.type === "success"
                ? "bg-green-900/40 text-green-400"
                : "bg-red-900/40 text-red-400"
            }`}
          >
            {toast.msg}
          </div>
        )}

        {/* API key reveal banner */}
        {createdKey && (
          <div className="mb-6 p-4 bg-yellow-900/40 border border-yellow-600 rounded-lg">
            <p className="text-yellow-300 font-semibold mb-1">
              ⚠ Store this API key — it will not be shown again:
            </p>
            <code className="block bg-slate-900 p-3 rounded text-sm text-yellow-200 break-all select-all">
              {createdKey}
            </code>
          </div>
        )}

        {!showWizard ? (
          <table className="w-full text-left bg-slate-800 rounded overflow-hidden">
            <thead className="bg-slate-700">
              <tr>
                <th className="p-4">ID</th>
                <th className="p-4">Name</th>
                <th className="p-4">Plan</th>
                <th className="p-4">Status</th>
              </tr>
            </thead>
            <tbody>
              {fetching ? (
                <tr>
                  <td colSpan={4} className="p-4 text-blue-400">Loading…</td>
                </tr>
              ) : businesses.length === 0 ? (
                <tr>
                  <td colSpan={4} className="p-4 text-slate-400">No businesses found.</td>
                </tr>
              ) : (
                businesses.map((b) => (
                  <tr key={b.id} className="border-t border-slate-700">
                    <td className="p-4 text-xs text-slate-400 font-mono">{b.id.slice(0, 8)}…</td>
                    <td className="p-4 font-semibold">{b.name}</td>
                    <td className="p-4">
                      <span className="px-2 py-1 bg-blue-900 text-blue-200 rounded text-xs capitalize">
                        {b.plan}
                      </span>
                    </td>
                    <td className="p-4">
                      <span className="text-green-400">Active</span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        ) : (
          <div className="bg-slate-800 p-6 rounded-xl border border-slate-700 max-w-2xl mx-auto mt-10">
            <h2 className="text-2xl font-bold mb-6">Create New Business — Step {step}/5</h2>

            {step === 1 && (
              <div className="space-y-4">
                <h3 className="text-lg text-slate-300">Business Info</h3>
                <input
                  type="text"
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  placeholder="Business Name *"
                  className="w-full p-3 rounded bg-slate-900 border border-slate-700 outline-none focus:border-blue-500"
                />
                <input
                  type="email"
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  placeholder="Admin Email (optional)"
                  className="w-full p-3 rounded bg-slate-900 border border-slate-700 outline-none focus:border-blue-500"
                />
              </div>
            )}

            {step === 2 && (
              <div className="space-y-4">
                <h3 className="text-lg text-slate-300">Business Type</h3>
                <select className="w-full p-3 rounded bg-slate-900 border border-slate-700 outline-none">
                  <option>E-commerce Support</option>
                  <option>SaaS Sales</option>
                  <option>Real Estate Lead Gen</option>
                </select>
              </div>
            )}

            {step === 3 && (
              <div className="space-y-4">
                <h3 className="text-lg text-slate-300">Feature Flags</h3>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" defaultChecked className="w-4 h-4" /> Enable AI Agent
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" defaultChecked className="w-4 h-4" /> WhatsApp Broadcasts
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" className="w-4 h-4" /> Internal CRM
                </label>
              </div>
            )}

            {step === 4 && (
              <div className="space-y-4">
                <h3 className="text-lg text-slate-300">Integrations (optional)</h3>
                <button className="flex items-center gap-2 w-full p-4 border border-slate-600 rounded hover:bg-slate-700 text-left">
                  Connect Stripe
                </button>
                <button className="flex items-center gap-2 w-full p-4 border border-slate-600 rounded hover:bg-slate-700 text-left">
                  Connect Shopify
                </button>
              </div>
            )}

            {step === 5 && (
              <div className="space-y-4">
                <h3 className="text-lg text-slate-300">Plan &amp; Usage Limits</h3>
                <select
                  value={formData.plan}
                  onChange={(e) => setFormData({ ...formData, plan: e.target.value })}
                  className="w-full p-3 rounded bg-slate-900 border border-slate-700 outline-none"
                >
                  <option value="free">Free Plan (1,000 tokens/day)</option>
                  <option value="pro">Pro Plan (100,000 tokens/day)</option>
                  <option value="enterprise">Enterprise (Unlimited)</option>
                </select>
                <p className="text-slate-400 text-sm">
                  Selected plan: <strong className="text-white capitalize">{formData.plan}</strong>
                </p>
              </div>
            )}

            <div className="flex justify-between mt-8 pt-4 border-t border-slate-700">
              <button
                onClick={() => (step > 1 ? setStep(step - 1) : setShowWizard(false))}
                className="px-6 py-2 text-slate-300 hover:text-white"
                disabled={loading}
              >
                {step === 1 ? "Cancel" : "Back"}
              </button>

              {step < 5 ? (
                <button
                  onClick={() => setStep(step + 1)}
                  className="px-6 py-2 bg-blue-600 rounded font-semibold hover:bg-blue-500"
                >
                  Next Step
                </button>
              ) : (
                <button
                  onClick={handleSubmit}
                  disabled={loading}
                  className="px-6 py-2 bg-green-600 rounded font-semibold hover:bg-green-500 disabled:opacity-50"
                >
                  {loading ? "Creating…" : "Create Business"}
                </button>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
