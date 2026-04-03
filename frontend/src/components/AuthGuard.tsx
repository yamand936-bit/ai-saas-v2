"use client";

import { useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import { useAuthStore } from "@/store/auth";

export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const token = useAuthStore(state => state.token);
  const router = useRouter();
  const pathname = usePathname();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (mounted && !token && !pathname.includes("/auth")) {
       // redirect to auth using current locale prefix via regex
       const localeMatch = pathname.match(/^\/([a-z]{2})\//);
       const locale = localeMatch ? localeMatch[1] : 'en';
       router.push(`/${locale}/auth`);
    }
  }, [token, mounted, pathname, router]);

  if (!mounted) return null;
  if (!token && !pathname.includes("/auth")) return null; // Prevent flash

  return <>{children}</>;
}
