"use client";

import { useState, useEffect } from "react";
import Sidebar from "@/components/Sidebar";
import api from "@/lib/api";

interface Settings {
  system_prompt: string;
  primary_provider: string;
  model: string;
}

const DEFAULT_SETTINGS: Settings = {
  system_prompt: "You are a helpful sales assistant representing this business.",
  primary_provider: "openai",
  model: "gpt-3.5-turbo",
};

export default function SettingsPage({ params: { locale } }: { params: { locale: string } }) {
  const [loading, setLoading]   = useState(false);
  const [fetching, setFetching] = useState(true);
  const [settings, setSettings] = useState<Settings>(DEFAULT_SETTINGS);
  const [toast, setToast]       = useState<{ type: "success" | "error"; msg: string } | null>(null);

  // Load current settings on mount
  useEffect(() => {
    api.get("/business/settings")
      .then((res) => {
        const s = res.data.settings ?? {};
        setSettings({
          system_prompt:    s.system_prompt    ?? DEFAULT_SETTINGS.system_prompt,
          primary_provider: s.primary_provider ?? DEFAULT_SETTINGS.primary_provider,
          model:            s.model            ?? DEFAULT_SETTINGS.model,
        });
      })
      .catch(() => {
        /* Keep defaults if endpoint fails (e.g. user has no business) */
      })
      .finally(() => setFetching(false));
  }, []);

  const showToast = (type: "success" | "error", msg: string) => {
    setToast({ type, msg });
    setTimeout(() => setToast(null), 3000);
  };

  const handleSave = async () => {
    setLoading(true);
    try {
      await api.patch("/business/settings", {
        system_prompt:    settings.system_prompt,
        primary_provider: settings.primary_provider,
        model:            settings.model,
      });
      showToast("success", "Settings saved successfully.");
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      showToast("error", typeof detail === "string" ? detail : "Failed to save settings.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex bg-slate-900 min-h-screen">
      <Sidebar locale={locale} />
      <main className="flex-1 p-8">
        <h1 className="text-3xl font-bold mb-8">Business Settings</h1>

        {/* Toast notification */}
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

        {fetching ? (
          <div className="text-blue-400">Loading settings…</div>
        ) : (
          <div className="bg-slate-800 p-8 rounded-xl max-w-2xl border border-slate-700 space-y-6">
            <div>
              <label className="block text-slate-300 font-semibold mb-2">System AI Prompt</label>
              <textarea
                value={settings.system_prompt}
                onChange={(e) => setSettings({ ...settings, system_prompt: e.target.value })}
                className="w-full h-32 p-3 bg-slate-900 border border-slate-600 rounded outline-none focus:border-blue-500"
              />
            </div>

            <div>
              <label className="block text-slate-300 font-semibold mb-2">Primary Provider</label>
              <select
                value={settings.primary_provider}
                onChange={(e) => setSettings({ ...settings, primary_provider: e.target.value })}
                className="w-full p-3 bg-slate-900 border border-slate-600 rounded outline-none"
              >
                <option value="openai">OpenAI</option>
                <option value="gemini">Google Gemini</option>
                <option value="anthropic">Anthropic</option>
              </select>
            </div>

            <div>
              <label className="block text-slate-300 font-semibold mb-2">Preferred Model</label>
              <select
                value={settings.model}
                onChange={(e) => setSettings({ ...settings, model: e.target.value })}
                className="w-full p-3 bg-slate-900 border border-slate-600 rounded outline-none"
              >
                <option value="gpt-3.5-turbo">gpt-3.5-turbo (Fast, Cost-effective)</option>
                <option value="gpt-4">gpt-4 (Powerful, Slower)</option>
                <option value="gpt-4o">gpt-4o (Balanced)</option>
                <option value="gemini-pro">gemini-pro (Google)</option>
              </select>
            </div>

            <div className="pt-6 border-t border-slate-700 flex justify-end">
              <button
                onClick={handleSave}
                disabled={loading}
                className="px-6 py-2 bg-blue-600 hover:bg-blue-500 rounded font-bold disabled:opacity-50"
              >
                {loading ? "Saving…" : "Save Settings"}
              </button>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
