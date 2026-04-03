import { create } from 'zustand';

interface BusinessState {
  businessId: string | null;
  features: string[];
  limits: { tokens: number; requests: number };
  setBusinessDetails: (id: string, features: string[], limits: any) => void;
}

export const useBusinessStore = create<BusinessState>((set) => ({
  businessId: null,
  features: [],
  limits: { tokens: 0, requests: 0 },
  setBusinessDetails: (businessId, features, limits) => set({ businessId, features, limits }),
}));
