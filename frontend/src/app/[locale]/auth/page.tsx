"use client";

import { useState } from "react";
import { useAuthStore } from "@/store/auth";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import Link from "next/link";
import api from "@/lib/api";

export default function LoginPage({ params: { locale } }: { params: { locale: string } }) {
  const t = useTranslations("Auth");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const setToken      = useAuthStore((s) => s.setToken);
  const setRefreshTok = useAuthStore((s) => s.setRefreshToken);
  const setUserId     = useAuthStore((s) => s.setUserId);
  const setRole       = useAuthStore((s) => s.setRole);
  const setBusinessId = useAuthStore((s) => s.setBusinessId);

  const router = useRouter();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      // 1. Login — backend expects OAuth2 form-encoded body
      const res = await api.post(
        "/auth/login",
        new URLSearchParams({ username: email, password }),
      );

      const { access_token, refresh_token } = res.data;

      // 2. Persist tokens immediately so interceptor can use them
      setToken(access_token);
      setRefreshTok(refresh_token);

      // 3. Fetch user profile to populate role / businessId
      const me = await api.get("/auth/me", {
        headers: { Authorization: `Bearer ${access_token}` },
      });

      setUserId(me.data.id);
      setRole(me.data.role as "admin" | "user");
      setBusinessId(me.data.business_id ?? null);

      // 4. Role-based redirect
      if (me.data.role === "admin") {
        router.push(`/${locale}/admin`);
      } else {
        router.push(`/${locale}/chat`);
      }
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      setError(
        typeof detail === "string"
          ? detail
          : "Login failed. Check your credentials.",
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-screen items-center justify-center bg-slate-900">
      <div className="w-full max-w-md p-8 bg-slate-800 rounded shadow-xl">
        <h2 className="text-2xl mb-6 font-bold text-center">{t("login")}</h2>

        {error && (
          <div className="mb-4 p-3 bg-red-900/40 text-red-400 rounded text-sm text-center">
            {error}
          </div>
        )}

        <form onSubmit={handleLogin} className="space-y-4">
          <div>
            <label className="block text-sm mb-1">{t("email")}</label>
            <input
              type="text"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full p-2 bg-slate-700 rounded border border-slate-600 outline-none focus:border-blue-500"
              required
            />
          </div>
          <div>
            <label className="block text-sm mb-1">{t("password")}</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full p-2 bg-slate-700 rounded border border-slate-600 outline-none focus:border-blue-500"
              required
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full py-2 bg-blue-600 hover:bg-blue-500 font-semibold rounded disabled:opacity-50"
          >
            {loading ? "Signing in…" : t("login_button")}
          </button>
        </form>

        <div className="mt-4 text-center text-sm text-slate-400">
          Need an account?{" "}
          <Link href={`/${locale}/register`} className="text-blue-400 hover:underline">
            Register
          </Link>
        </div>
      </div>
    </div>
  );
}
