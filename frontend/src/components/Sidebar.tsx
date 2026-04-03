"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuthStore } from "@/store/auth";

export default function Sidebar({ locale }: { locale: string }) {
  const t = useTranslations("Common");
  const logout = useAuthStore(s => s.logout);
  const router = useRouter();
  const pathname = usePathname();

  const switchLanguage = (newLocale: string) => {
     const newPath = pathname.replace(`/${locale}`, `/${newLocale}`);
     router.push(newPath || `/${newLocale}`);
  };

  return (
    <aside className="w-64 bg-slate-800 h-screen p-4 flex flex-col justify-between border-r border-slate-700 shrink-0">
      <nav className="space-y-2">
        <h1 className="text-xl font-bold px-2 mb-6">AI SaaS</h1>
        <Link href={`/${locale}/admin`} className="block px-4 py-2 hover:bg-slate-700 rounded">{t("admin")}</Link>
        <Link href={`/${locale}/chat`} className="block px-4 py-2 hover:bg-slate-700 rounded">{t("chat")}</Link>
        <Link href={`/${locale}/products`} className="block px-4 py-2 hover:bg-slate-700 rounded">{t("products")}</Link>
        <Link href={`/${locale}/usage`} className="block px-4 py-2 hover:bg-slate-700 rounded">{t("usage")}</Link>
        <Link href={`/${locale}/settings`} className="block px-4 py-2 hover:bg-slate-700 rounded">{t("settings")}</Link>
      </nav>
      
      <div className="space-y-4">
        <div className="px-4">
           <label className="text-xs text-slate-400 uppercase font-bold tracking-wider mb-2 block">Language</label>
           <select 
             value={locale} 
             onChange={(e) => switchLanguage(e.target.value)}
             className="w-full bg-slate-700 text-sm p-2 rounded outline-none border border-slate-600 focus:border-blue-500"
           >
              <option value="en">English</option>
              <option value="ar">العربية (Arabic)</option>
              <option value="tr">Türkçe (Turkish)</option>
           </select>
        </div>
        <button onClick={() => { logout(); router.push(`/${locale}/auth`); }} className="w-full text-left px-4 py-2 text-red-400 hover:bg-slate-700 text-sm rounded transition gap-2">
          {t("logout")}
        </button>
      </div>
    </aside>
  );
}
