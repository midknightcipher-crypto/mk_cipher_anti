"use client";

import { create } from "zustand";

import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { UserProfile } from "@/types/auth";

interface AuthState {
  user: UserProfile | null;
  initialized: boolean;
  loading: boolean;
  fetchMe: () => Promise<UserProfile | null>;
  setUser: (user: UserProfile | null) => void;
  logout: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  initialized: false,
  loading: false,

  fetchMe: async () => {
    set({ loading: true });
    try {
      const profile = await apiFetch<UserProfile>("/users/me");
      set({ user: profile, initialized: true, loading: false });
      return profile;
    } catch (error) {
      if (error instanceof ApiClientError && error.status === 401) {
        set({ user: null, initialized: true, loading: false });
        return null;
      }
      set({ initialized: true, loading: false });
      return null;
    }
  },

  setUser: (user) => set({ user, initialized: true }),

  logout: async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST", skipAuthRefresh: true });
    } finally {
      set({ user: null, initialized: true });
    }
  },
}));
