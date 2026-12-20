"use client";

import { create } from "zustand";

import { ApiClientError, apiFetch } from "@/lib/api-client";
import { useCartStore } from "@/stores/cart-store";
import type {
  WishlistMoveToCartResponse,
  WishlistResponse,
  WishlistToggleResponse,
} from "@/types/storefront";

interface WishlistState {
  data: WishlistResponse;
  loading: boolean;
  initialized: boolean;
  busyProductId: string | null;
  busyItemId: string | null;
  notice: string | null;
  error: string | null;
  fetchWishlist: () => Promise<void>;
  resetWishlist: () => void;
  toggleProduct: (
    productId: string,
    variantId?: string | null,
  ) => Promise<"toggled" | "auth_required" | "error">;
  removeItem: (itemId: string) => Promise<void>;
  moveToCart: (itemId: string, variantId?: string | null) => Promise<boolean>;
  hasProduct: (productId: string) => boolean;
  clearNotice: () => void;
}

const EMPTY_WISHLIST: WishlistResponse = {
  count: 0,
  product_ids: [],
  items: [],
};

export const useWishlistStore = create<WishlistState>((set, get) => ({
  data: EMPTY_WISHLIST,
  loading: false,
  initialized: false,
  busyProductId: null,
  busyItemId: null,
  notice: null,
  error: null,

  clearNotice: () => set({ notice: null, error: null }),

  resetWishlist: () =>
    set({ data: EMPTY_WISHLIST, initialized: true, loading: false, notice: null, error: null }),

  fetchWishlist: async () => {
    set({ loading: true, error: null });
    try {
      const data = await apiFetch<WishlistResponse>("/wishlist");
      set({ data, loading: false, initialized: true });
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 401) {
        set({ data: EMPTY_WISHLIST, loading: false, initialized: true });
        return;
      }
      set({ loading: false, initialized: true });
    }
  },

  toggleProduct: async (productId, variantId = null) => {
    set({ busyProductId: productId, notice: null, error: null });
    try {
      const res = await apiFetch<WishlistToggleResponse>("/wishlist/toggle", {
        method: "POST",
        body: JSON.stringify({ product_id: productId, variant_id: variantId }),
      });
      const currentIds = get().data.product_ids;
      const nextIds = res.wishlisted
        ? Array.from(new Set([...currentIds, productId]))
        : currentIds.filter((id) => id !== productId);
      set({
        data: {
          ...get().data,
          count: res.count,
          product_ids: nextIds,
          items: res.wishlisted
            ? get().data.items
            : get().data.items.filter((item) => item.product_id !== productId),
        },
        busyProductId: null,
        notice: res.wishlisted ? "Saved to your wishlist." : "Removed from your wishlist.",
      });
      return "toggled";
    } catch (err) {
      set({ busyProductId: null });
      if (err instanceof ApiClientError && err.status === 401) {
        return "auth_required";
      }
      set({
        error: err instanceof ApiClientError ? err.message : "Could not update wishlist.",
      });
      return "error";
    }
  },

  removeItem: async (itemId) => {
    set({ busyItemId: itemId, notice: null, error: null });
    try {
      const data = await apiFetch<WishlistResponse>(`/wishlist/items/${itemId}`, {
        method: "DELETE",
      });
      set({ data, busyItemId: null, notice: "Item removed from wishlist." });
    } catch (err) {
      set({
        busyItemId: null,
        error: err instanceof ApiClientError ? err.message : "Could not remove item.",
      });
    }
  },

  moveToCart: async (itemId, variantId = null) => {
    set({ busyItemId: itemId, notice: null, error: null });
    try {
      const res = await apiFetch<WishlistMoveToCartResponse>(
        `/wishlist/items/${itemId}/move-to-cart`,
        {
          method: "POST",
          body: JSON.stringify({ variant_id: variantId, quantity: 1 }),
        },
      );
      set({ data: res.wishlist, busyItemId: null, notice: res.message });
      useCartStore.getState().setCart(res.cart);
      useCartStore.getState().openDrawer();
      return true;
    } catch (err) {
      set({
        busyItemId: null,
        error: err instanceof ApiClientError ? err.message : "Could not move item to bag.",
      });
      return false;
    }
  },

  hasProduct: (productId) => get().data.product_ids.includes(productId),
}));
