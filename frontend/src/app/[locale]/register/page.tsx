"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import api from "@/lib/api";
import Link from "next/link";

export default function RegisterPage({ params: { locale } }: { params: { locale: string } }) {
  const t = useTranslations("Auth");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState("");
  const router = useRouter();

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await api.post("/auth/register", { email, password });
      setSuccess(true);
      setTimeout(() => router.push(`/${locale}/auth`), 1500);
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      setError(
        typeof detail === "string"
          ? detail
          : "Registration failed. Please try again.",
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-screen items-center justify-center bg-slate-900">
      <div className="w-full max-w-md p-8 bg-slate-800 rounded shadow-xl">
        <h2 className="text-2xl mb-6 font-bold text-center">Register Account</h2>

        {success && (
          <div className="mb-4 p-3 bg-green-900/40 text-green-400 rounded text-sm text-center">
            Registration successful! Redirecting to login…
          </div>
        )}
        {error && (
          <div className="mb-4 p-3 bg-red-900/40 text-red-400 rounded text-sm text-center">
            {error}
          </div>
        )}

        <form onSubmit={handleRegister} className="space-y-4">
          <div>
            <label className="block text-sm mb-1">{t("email")}</label>
            <input
              type="email"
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
            disabled={loading || success}
            className="w-full py-2 bg-green-600 hover:bg-green-500 font-semibold rounded disabled:opacity-50"
          >
            {loading ? "Registering…" : "Register"}
          </button>
        </form>

        <div className="mt-4 text-center text-sm text-slate-400">
          Already have an account?{" "}
          <Link href={`/${locale}/auth`} className="text-blue-400 hover:underline">
            {t("login")}
          </Link>
        </div>
      </div>
    </div>
  );
}
