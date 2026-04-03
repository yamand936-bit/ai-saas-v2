"use client";

import { useEffect } from 'react';
import { useRouter, useParams } from 'next/navigation';
import { useAuthStore } from '@/store/auth';

export function useRequireAuth() {
  const token = useAuthStore((s) => s.token);
  const router = useRouter();
  const params = useParams();
  const locale = (params?.locale as string) ?? 'en';

  useEffect(() => {
    if (!token) {
      router.replace(`/${locale}/auth`);
    }
  }, [token, router, locale]);

  return { isAuthenticated: !!token };
}
