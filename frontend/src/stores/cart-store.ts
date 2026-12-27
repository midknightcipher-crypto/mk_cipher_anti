"use client";

import { create } from "zustand";

import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { CartResponse, CartValidationResponse } from "@/types/storefront";

const EMPTY_CART: CartResponse = {
  id: null,
  currency: "INR",
  item_count: 0,
  subtotal_minor: 0,
  discount_minor: 0,
  shipping_minor: 0,
  free_shipping_threshold_minor: 299900,
  free_shipping_remaining_minor: 299900,
  total_minor: 0,
  applied_coupon: null,
  coupon_warning: null,
  can_checkout: false,
  warnings: [],
  items: [],
};

interface CartState {
  cart: CartResponse;
  loading: boolean;
  busyItemId: string | null;
  couponBusy: boolean;
  error: string | null;
  couponError: string | null;
  isOpen: boolean;
  initialized: boolean;
  openDrawer: () => void;
  closeDrawer: () => void;
  setCart: (cart: CartResponse) => void;
  fetchCart: () => Promise<void>;
  addItem: (
    variantId: string,
    quantity?: number,
    options?: { openDrawer?: boolean },
  ) => Promise<boolean>;
  updateQuantity: (itemId: string, quantity: number) => Promise<void>;
  removeItem: (itemId: string) => Promise<void>;
  applyCoupon: (code: string) => Promise<boolean>;
  removeCoupon: () => Promise<void>;
  validateForCheckout: () => Promise<CartValidationResponse | null>;
  clearError: () => void;
  clearCouponError: () => void;
}

export const useCartStore = create<CartState>((set) => ({
  cart: EMPTY_CART,
  loading: false,
  busyItemId: null,
  couponBusy: false,
  error: null,
  couponError: null,
  isOpen: false,
  initialized: false,

  openDrawer: () => set({ isOpen: true }),
  closeDrawer: () => set({ isOpen: false }),
  setCart: (cart) => set({ cart, initialized: true }),
  clearError: () => set({ error: null }),
  clearCouponError: () => set({ couponError: null }),

  fetchCart: async () => {
    set({ loading: true, error: null });
    try {
      const data = await apiFetch<CartResponse>("/cart", { skipAuthRefresh: true });
      set({ cart: data, loading: false, initialized: true });
    } catch {
      set({ loading: false, initialized: true });
    }
  },

  addItem: async (variantId, quantity = 1, options) => {
    const shouldOpen = options?.openDrawer ?? true;
    set({ loading: true, error: null });
    try {
      const data = await apiFetch<CartResponse>("/cart/items", {
        method: "POST",
        body: JSON.stringify({ variant_id: variantId, quantity }),
        skipAuthRefresh: true,
      });
      set({ cart: data, loading: false, isOpen: shouldOpen, initialized: true });
      return true;
    } catch (err) {
      set({
        loading: false,
        error: err instanceof ApiClientError ? err.message : "Could not add item to bag.",
      });
      return false;
    }
  },

  updateQuantity: async (itemId, quantity) => {
    set({ busyItemId: itemId, error: null });
    try {
      const data = await apiFetch<CartResponse>(`/cart/items/${itemId}`, {
        method: "PATCH",
        body: JSON.stringify({ quantity }),
        skipAuthRefresh: true,
      });
      set({ cart: data, busyItemId: null });
    } catch (err) {
      set({
        busyItemId: null,
        error: err instanceof ApiClientError ? err.message : "Could not update quantity.",
      });
    }
  },

  removeItem: async (itemId) => {
    set({ busyItemId: itemId, error: null });
    try {
      const data = await apiFetch<CartResponse>(`/cart/items/${itemId}`, {
        method: "DELETE",
        skipAuthRefresh: true,
      });
      set({ cart: data, busyItemId: null });
    } catch (err) {
      set({
        busyItemId: null,
        error: err instanceof ApiClientError ? err.message : "Could not remove item.",
      });
    }
  },

  applyCoupon: async (code) => {
    set({ couponBusy: true, couponError: null });
    try {
      const data = await apiFetch<CartResponse>("/cart/coupon", {
        method: "POST",
        body: JSON.stringify({ code }),
        skipAuthRefresh: true,
      });
      set({ cart: data, couponBusy: false, couponError: null });
      return true;
    } catch (err) {
      set({
        couponBusy: false,
        couponError: err instanceof ApiClientError ? err.message : "Could not apply coupon.",
      });
      return false;
    }
  },

  removeCoupon: async () => {
    set({ couponBusy: true, couponError: null });
    try {
      const data = await apiFetch<CartResponse>("/cart/coupon", {
        method: "DELETE",
        skipAuthRefresh: true,
      });
      set({ cart: data, couponBusy: false });
    } catch (err) {
      set({
        couponBusy: false,
        couponError: err instanceof ApiClientError ? err.message : "Could not remove coupon.",
      });
    }
  },

  validateForCheckout: async () => {
    set({ loading: true, error: null });
    try {
      const res = await apiFetch<CartValidationResponse>("/cart/validate", {
        method: "POST",
        skipAuthRefresh: true,
      });
      set({ cart: res.cart, loading: false });
      return res;
    } catch (err) {
      set({
        loading: false,
        error: err instanceof ApiClientError ? err.message : "Could not validate cart.",
      });
      return null;
    }
  },
}));
