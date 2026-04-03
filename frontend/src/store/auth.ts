import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface AuthState {
  token: string | null;
  refreshToken: string | null;
  apiKey: string | null;
  role: 'admin' | 'user' | null;
  userId: string | null;
  businessId: string | null;

  // Combined setter — used by the 401-interceptor after a silent refresh
  setAuth: (token: string, refreshToken: string, apiKey?: string | null) => void;

  // Individual setters — used by auth/page.tsx after POST /auth/login + GET /auth/me
  setToken: (token: string) => void;
  setRefreshToken: (token: string) => void;
  setApiKey: (key: string) => void;
  setRole: (role: 'admin' | 'user') => void;
  setUserId: (id: string) => void;
  setBusinessId: (id: string | null) => void;

  logout: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token:        null,
      refreshToken: null,
      apiKey:       null,
      role:         null,
      userId:       null,
      businessId:   null,

      setAuth: (token, refreshToken, apiKey) =>
        set((state) => ({
          token,
          refreshToken,
          apiKey: apiKey !== undefined ? apiKey : state.apiKey,
        })),

      setToken:       (token)       => set({ token }),
      setRefreshToken:(refreshToken)=> set({ refreshToken }),
      setApiKey:      (apiKey)      => set({ apiKey }),
      setRole:        (role)        => set({ role }),
      setUserId:      (userId)      => set({ userId }),
      setBusinessId:  (businessId)  => set({ businessId }),

      logout: () =>
        set({
          token:        null,
          refreshToken: null,
          apiKey:       null,
          role:         null,
          userId:       null,
          businessId:   null,
        }),
    }),
    { name: 'auth-storage' }
  )
);
