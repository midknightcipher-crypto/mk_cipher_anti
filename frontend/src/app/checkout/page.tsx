"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  Banknote,
  CheckCircle2,
  CreditCard,
  ShieldCheck,
  Tag,
  Truck,
  X,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";
import { useAuthStore } from "@/stores/auth-store";
import { useCartStore } from "@/stores/cart-store";
import type { Address } from "@/types/auth";
import type {
  CheckoutConfig,
  CreateStripePaymentResponse,
  OrderDetail,
  PaymentConfig,
  ServiceabilityResponse,
} from "@/types/order";

interface InlineAddress {
  recipient_name: string;
  phone: string;
  line1: string;
  line2: string;
  landmark: string;
  city: string;
  state: string;
  postal_code: string;
  country_code: string;
}

const EMPTY_ADDR: InlineAddress = {
  recipient_name: "",
  phone: "",
  line1: "",
  line2: "",
  landmark: "",
  city: "",
  state: "",
  postal_code: "",
  country_code: "IN",
};

function generateIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `mc-${crypto.randomUUID()}`;
  }
  return `mc-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export default function CheckoutPage() {
  const router = useRouter();
  const { user, initialized: authInit } = useAuthStore();
  const { cart, loading: cartLoading, couponBusy, couponError, fetchCart, applyCoupon, removeCoupon, clearCouponError } =
    useCartStore();

  const [config, setConfig] = useState<CheckoutConfig | null>(null);
  const [paymentConfig, setPaymentConfig] = useState<PaymentConfig | null>(null);
  const [savedAddresses, setSavedAddresses] = useState<Address[]>([]);
  const [selectedShipAddrId, setSelectedShipAddrId] = useState<string>("new");
  const [selectedBillAddrId, setSelectedBillAddrId] = useState<string>("new");

  const [contactEmail, setContactEmail] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [shippingAddr, setShippingAddr] = useState<InlineAddress>(EMPTY_ADDR);
  const [useShippingAsBilling, setUseShippingAsBilling] = useState(true);
  const [billingAddr, setBillingAddr] = useState<InlineAddress>(EMPTY_ADDR);
  const [customerNotes, setCustomerNotes] = useState("");
  const [paymentMethod, setPaymentMethod] = useState<"stripe" | "cod">("stripe");

  const [serviceability, setServiceability] = useState<ServiceabilityResponse | null>(null);
  const [checkingPin, setCheckingPin] = useState(false);

  const [couponInput, setCouponInput] = useState("");
  const [couponSuccess, setCouponSuccess] = useState<string | null>(null);

  const [placing, setPlacing] = useState(false);
  const [processingLabel, setProcessingLabel] = useState("Placing Order...");
  const [submitError, setSubmitError] = useState<string | null>(null);

  // Stable idempotency key per checkout session prevents duplicate orders on double-clicks/retries
  const idempotencyKey = useMemo(() => generateIdempotencyKey(), []);

  useEffect(() => {
    void fetchCart();
    void apiFetch<CheckoutConfig>("/checkout/config", { skipAuthRefresh: true })
      .then(setConfig)
      .catch(() => null);
    void apiFetch<PaymentConfig>("/payments/config", { skipAuthRefresh: true })
      .then(setPaymentConfig)
      .catch(() => null);
  }, [fetchCart]);

  useEffect(() => {
    if (!user) return;
    setContactEmail((prev) => prev || user.email);
    setContactPhone((prev) => prev || user.phone || "");
    void apiFetch<Address[]>("/users/addresses")
      .then((addrs) => {
        setSavedAddresses(addrs);
        const defShip = addrs.find((a) => a.is_default_shipping) ?? addrs[0];
        if (defShip) {
          setSelectedShipAddrId(defShip.id);
        }
        const defBill = addrs.find((a) => a.is_default_billing) ?? defShip;
        if (defBill) {
          setSelectedBillAddrId(defBill.id);
        }
      })
      .catch(() => setSavedAddresses([]));
  }, [user]);

  const activePostalCode = useMemo(() => {
    if (user && selectedShipAddrId !== "new") {
      return savedAddresses.find((a) => a.id === selectedShipAddrId)?.postal_code ?? "";
    }
    return shippingAddr.postal_code;
  }, [user, selectedShipAddrId, savedAddresses, shippingAddr.postal_code]);

  const handleCheckPincode = async () => {
    const pin = activePostalCode.trim();
    if (!pin) return;
    setCheckingPin(true);
    try {
      const res = await apiFetch<ServiceabilityResponse>(
        `/checkout/serviceability?postal_code=${encodeURIComponent(pin)}`,
        { skipAuthRefresh: true },
      );
      setServiceability(res);
    } catch {
      setServiceability({
        postal_code: pin,
        serviceable: false,
        cod_available: false,
        estimated_days_min: null,
        estimated_days_max: null,
        shipping_minor: cart.shipping_minor,
        free_shipping_applied: false,
        message: "Could not verify pincode serviceability right now.",
        source: "standard_rules",
      });
    } finally {
      setCheckingPin(false);
    }
  };

  const handleApplyCoupon = async () => {
    setCouponSuccess(null);
    clearCouponError();
    const code = couponInput.trim().toUpperCase();
    if (!code) return;
    const ok = await applyCoupon(code);
    if (ok) {
      setCouponInput("");
      setCouponSuccess(`Coupon ${code} applied.`);
      setServiceability(null);
    }
  };

  const handlePlaceOrder = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitError(null);
    if (!contactEmail.trim()) {
      setSubmitError("Contact email is required.");
      return;
    }

    const body: Record<string, unknown> = {
      contact_email: contactEmail.trim(),
      contact_phone: contactPhone.trim() || null,
      use_shipping_as_billing: useShippingAsBilling,
      payment_method: paymentMethod,
      customer_notes: customerNotes.trim() || null,
      idempotency_key: idempotencyKey,
    };

    if (user && selectedShipAddrId !== "new") {
      body.shipping_address_id = selectedShipAddrId;
    } else {
      body.shipping_address = {
        ...shippingAddr,
        line2: shippingAddr.line2 || null,
        landmark: shippingAddr.landmark || null,
      };
    }

    if (!useShippingAsBilling) {
      if (user && selectedBillAddrId !== "new") {
        body.billing_address_id = selectedBillAddrId;
      } else {
        body.billing_address = {
          ...billingAddr,
          line2: billingAddr.line2 || null,
          landmark: billingAddr.landmark || null,
        };
      }
    }

    setPlacing(true);
    setProcessingLabel("Creating Order...");
    try {
      const order = await apiFetch<OrderDetail>("/checkout/orders", {
        method: "POST",
        headers: { "Idempotency-Key": idempotencyKey },
        body: JSON.stringify(body),
      });
      await fetchCart();
      const tokenQs = order.guest_access_token
        ? `?token=${encodeURIComponent(order.guest_access_token)}`
        : "";

      if (paymentMethod === "stripe") {
        setProcessingLabel("Launching Stripe Checkout...");
        try {
          const session = await apiFetch<CreateStripePaymentResponse>(
            `/payments/stripe/session${tokenQs}`,
            {
              method: "POST",
              body: JSON.stringify({
                order_number: order.order_number,
                flow: "checkout_session",
              }),
            },
          );
          if (session.checkout_url) {
            window.location.href = session.checkout_url;
            return;
          }
        } catch (payErr) {
          const reason =
            payErr instanceof ApiClientError
              ? payErr.message
              : "Could not start Stripe Checkout session.";
          const failParams = new URLSearchParams();
          if (order.guest_access_token) failParams.set("token", order.guest_access_token);
          failParams.set("reason", reason);
          router.push(
            `/orders/${encodeURIComponent(order.order_number)}/payment/failed?${failParams.toString()}`,
          );
          return;
        }
      }

      router.push(`/orders/${encodeURIComponent(order.order_number)}/confirmation${tokenQs}`);
    } catch (err) {
      setSubmitError(
        err instanceof ApiClientError ? err.message : "Could not place your order. Please try again.",
      );
    } finally {
      setPlacing(false);
      setProcessingLabel("Placing Order...");
    }
  };

  if (cartLoading && cart.items.length === 0) {
    return (
      <div className="container py-16">
        <div className="h-10 w-64 animate-pulse bg-neutral-200" />
        <div className="mt-8 h-96 animate-pulse bg-neutral-200" />
      </div>
    );
  }

  if (cart.items.length === 0) {
    return (
      <div className="container max-w-2xl py-20 text-center">
        <p className="text-[11px] font-medium uppercase tracking-nav text-stone">Checkout</p>
        <h1 className="mt-2 font-display text-4xl text-obsidian">Your shopping bag is empty</h1>
        <p className="mt-3 text-sm text-stone">
          Add T-shirts, shirts, or jeans to your bag before checking out.
        </p>
        <Link href="/categories" className="mt-6 inline-block">
          <Button>Browse Catalog</Button>
        </Link>
      </div>
    );
  }

  if (authInit && !user && config && !config.guest_checkout_enabled) {
    return (
      <div className="container max-w-xl py-20 text-center">
        <h1 className="font-display text-4xl text-obsidian">Sign in to Checkout</h1>
        <p className="mt-3 text-sm text-stone">
          Guest checkout is currently disabled. Please sign in to place your order.
        </p>
        <Link href="/login?next=/checkout" className="mt-6 inline-block">
          <Button>Sign In</Button>
        </Link>
      </div>
    );
  }

  const shippingFee = serviceability?.serviceable ? serviceability.shipping_minor : cart.shipping_minor;
  const codAllowed = (config?.cod_enabled ?? true) && cart.total_minor <= (config?.cod_max_amount_minor ?? 2000000);

  return (
    <div className="container py-10 lg:py-16">
      <div className="mb-10 flex flex-wrap items-end justify-between gap-4 border-b border-hairline pb-6">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
            MIDKNIGHT CIPHER
          </p>
          <h1 className="mt-2 font-display text-4xl font-normal text-obsidian sm:text-5xl">
            Checkout
          </h1>
        </div>
        <Link href="/cart" className="text-xs uppercase tracking-nav text-obsidian underline underline-offset-4">
          Back to Bag
        </Link>
      </div>

      {submitError ? (
        <div
          className="mb-6 flex items-center gap-2 border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive"
          role="alert"
        >
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{submitError}</span>
        </div>
      ) : null}

      <form onSubmit={handlePlaceOrder} className="grid gap-10 lg:grid-cols-12">
        <div className="space-y-8 lg:col-span-7">
          {/* 1. Customer Contact Details */}
          <section className="space-y-4 border border-hairline bg-white p-6">
            <div className="flex items-center justify-between border-b border-hairline pb-3">
              <h2 className="text-xs font-medium uppercase tracking-nav text-obsidian">
                1. Contact Details
              </h2>
              {!user ? (
                <Link href="/login?next=/checkout" className="text-[11px] text-stone underline hover:text-obsidian">
                  Already have an account? Sign in
                </Link>
              ) : null}
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="chk-email">Email Address</Label>
                <Input
                  id="chk-email"
                  type="email"
                  required
                  value={contactEmail}
                  onChange={(e) => setContactEmail(e.target.value)}
                  placeholder="you@example.com"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="chk-phone">Phone Number</Label>
                <Input
                  id="chk-phone"
                  value={contactPhone}
                  onChange={(e) => setContactPhone(e.target.value)}
                  placeholder="+91 98765 43210"
                />
              </div>
            </div>
          </section>

          {/* 2. Shipping Address + Serviceability */}
          <section className="space-y-4 border border-hairline bg-white p-6">
            <h2 className="border-b border-hairline pb-3 text-xs font-medium uppercase tracking-nav text-obsidian">
              2. Shipping Address
            </h2>

            {user && savedAddresses.length > 0 ? (
              <div className="space-y-2.5">
                {savedAddresses.map((addr) => (
                  <label
                    key={addr.id}
                    className={`flex cursor-pointer items-start gap-3 border p-4 text-xs transition-colors ${
                      selectedShipAddrId === addr.id
                        ? "border-obsidian bg-alabaster"
                        : "border-hairline hover:border-stone"
                    }`}
                  >
                    <input
                      type="radio"
                      name="ship-addr"
                      checked={selectedShipAddrId === addr.id}
                      onChange={() => {
                        setSelectedShipAddrId(addr.id);
                        setServiceability(null);
                      }}
                      className="mt-0.5"
                    />
                    <div>
                      <p className="font-medium text-obsidian">
                        {addr.recipient_name} {addr.label ? `(${addr.label})` : ""}
                      </p>
                      <p className="mt-0.5 text-stone">
                        {addr.line1}
                        {addr.line2 ? `, ${addr.line2}` : ""}, {addr.city}, {addr.state}{" "}
                        {addr.postal_code}
                      </p>
                      <p className="text-stone">{addr.phone}</p>
                    </div>
                  </label>
                ))}
                <label className="flex cursor-pointer items-center gap-2 pt-1 text-xs text-obsidian">
                  <input
                    type="radio"
                    name="ship-addr"
                    checked={selectedShipAddrId === "new"}
                    onChange={() => {
                      setSelectedShipAddrId("new");
                      setServiceability(null);
                    }}
                  />
                  Enter a different shipping address
                </label>
              </div>
            ) : null}

            {!user || selectedShipAddrId === "new" ? (
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label>Recipient Full Name</Label>
                  <Input
                    required
                    value={shippingAddr.recipient_name}
                    onChange={(e) => setShippingAddr((p) => ({ ...p, recipient_name: e.target.value }))}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Phone</Label>
                  <Input
                    required
                    value={shippingAddr.phone}
                    onChange={(e) => setShippingAddr((p) => ({ ...p, phone: e.target.value }))}
                  />
                </div>
                <div className="space-y-1.5 sm:col-span-2">
                  <Label>Address Line 1</Label>
                  <Input
                    required
                    value={shippingAddr.line1}
                    onChange={(e) => setShippingAddr((p) => ({ ...p, line1: e.target.value }))}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Apartment / Floor (Optional)</Label>
                  <Input
                    value={shippingAddr.line2}
                    onChange={(e) => setShippingAddr((p) => ({ ...p, line2: e.target.value }))}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Landmark (Optional)</Label>
                  <Input
                    value={shippingAddr.landmark}
                    onChange={(e) => setShippingAddr((p) => ({ ...p, landmark: e.target.value }))}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>City</Label>
                  <Input
                    required
                    value={shippingAddr.city}
                    onChange={(e) => setShippingAddr((p) => ({ ...p, city: e.target.value }))}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>State</Label>
                  <Input
                    required
                    value={shippingAddr.state}
                    onChange={(e) => setShippingAddr((p) => ({ ...p, state: e.target.value }))}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Pincode</Label>
                  <Input
                    required
                    maxLength={6}
                    value={shippingAddr.postal_code}
                    onChange={(e) => {
                      setShippingAddr((p) => ({ ...p, postal_code: e.target.value }));
                      setServiceability(null);
                    }}
                    placeholder="400001"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Country</Label>
                  <Input value="IN" disabled />
                </div>
              </div>
            ) : null}

            {/* Delivery Serviceability Check */}
            <div className="space-y-2 border-t border-hairline pt-4">
              <div className="flex flex-wrap items-center gap-3">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={checkingPin || !activePostalCode.trim()}
                  onClick={() => void handleCheckPincode()}
                  className="gap-1.5"
                >
                  <Truck className="h-3.5 w-3.5" />
                  {checkingPin ? "Checking..." : "Check Delivery Availability"}
                </Button>
                <span className="text-[11px] text-stone">
                  Verify pincode {activePostalCode || "—"}
                </span>
              </div>
              {serviceability ? (
                <p
                  className={`flex items-center gap-1.5 text-xs ${
                    serviceability.serviceable ? "text-obsidian" : "text-destructive"
                  }`}
                >
                  {serviceability.serviceable ? (
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                  ) : (
                    <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                  )}
                  {serviceability.message}
                </p>
              ) : null}
            </div>
          </section>

          {/* 3. Billing Address */}
          <section className="space-y-4 border border-hairline bg-white p-6">
            <h2 className="border-b border-hairline pb-3 text-xs font-medium uppercase tracking-nav text-obsidian">
              3. Billing Address
            </h2>
            <label className="flex cursor-pointer items-center gap-2.5 text-xs text-obsidian">
              <input
                type="checkbox"
                checked={useShippingAsBilling}
                onChange={(e) => setUseShippingAsBilling(e.target.checked)}
              />
              Use shipping address as billing address
            </label>

            {!useShippingAsBilling ? (
              <div className="space-y-4 pt-2">
                {user && savedAddresses.length > 0 ? (
                  <select
                    value={selectedBillAddrId}
                    onChange={(e) => setSelectedBillAddrId(e.target.value)}
                    className="flex h-10 w-full border border-input bg-white px-3 text-xs"
                  >
                    {savedAddresses.map((addr) => (
                      <option key={addr.id} value={addr.id}>
                        {addr.recipient_name} — {addr.line1}, {addr.city} ({addr.postal_code})
                      </option>
                    ))}
                    <option value="new">Enter a different billing address</option>
                  </select>
                ) : null}

                {!user || selectedBillAddrId === "new" ? (
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label>Billing Name</Label>
                      <Input
                        required
                        value={billingAddr.recipient_name}
                        onChange={(e) => setBillingAddr((p) => ({ ...p, recipient_name: e.target.value }))}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Phone</Label>
                      <Input
                        required
                        value={billingAddr.phone}
                        onChange={(e) => setBillingAddr((p) => ({ ...p, phone: e.target.value }))}
                      />
                    </div>
                    <div className="space-y-1.5 sm:col-span-2">
                      <Label>Address Line 1</Label>
                      <Input
                        required
                        value={billingAddr.line1}
                        onChange={(e) => setBillingAddr((p) => ({ ...p, line1: e.target.value }))}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>City</Label>
                      <Input
                        required
                        value={billingAddr.city}
                        onChange={(e) => setBillingAddr((p) => ({ ...p, city: e.target.value }))}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>State</Label>
                      <Input
                        required
                        value={billingAddr.state}
                        onChange={(e) => setBillingAddr((p) => ({ ...p, state: e.target.value }))}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Pincode</Label>
                      <Input
                        required
                        maxLength={6}
                        value={billingAddr.postal_code}
                        onChange={(e) => setBillingAddr((p) => ({ ...p, postal_code: e.target.value }))}
                      />
                    </div>
                  </div>
                ) : null}
              </div>
            ) : null}
          </section>

          {/* 4. Payment Selection */}
          <section className="space-y-4 border border-hairline bg-white p-6">
            <h2 className="border-b border-hairline pb-3 text-xs font-medium uppercase tracking-nav text-obsidian">
              4. Payment Method
            </h2>
            <div className="space-y-3">
              <label
                className={`flex cursor-pointer items-start gap-3 border p-4 transition-colors ${
                  paymentMethod === "stripe"
                    ? "border-obsidian bg-alabaster"
                    : "border-hairline hover:border-stone"
                }`}
              >
                <input
                  type="radio"
                  name="pay-method"
                  checked={paymentMethod === "stripe"}
                  onChange={() => setPaymentMethod("stripe")}
                  className="mt-1"
                />
                <div className="space-y-1">
                  <p className="flex flex-wrap items-center gap-2 text-xs font-medium uppercase tracking-nav text-obsidian">
                    <CreditCard className="h-4 w-4" />
                    Online Payment (Stripe)
                    {paymentConfig?.mode === "test" ? (
                      <span className="border border-obsidian/30 px-1.5 py-0.5 text-[9px] tracking-[0.16em]">
                        Test Mode
                      </span>
                    ) : paymentConfig && !paymentConfig.configured ? (
                      <span className="border border-hairline px-1.5 py-0.5 text-[9px] tracking-[0.16em] text-stone">
                        Keys Not Set
                      </span>
                    ) : null}
                  </p>
                  <p className="text-xs text-stone">
                    Hosted Stripe Checkout handles card entry securely (no card details touch our
                    servers). Orders are marked paid strictly after verified Stripe confirmation.
                  </p>
                  {paymentConfig && !paymentConfig.inr_enabled ? (
                    <p className="text-[11px] text-destructive">
                      INR is currently disabled on Stripe. Enable INR on your account before paying
                      online.
                    </p>
                  ) : null}
                </div>
              </label>

              <label
                className={`flex items-start gap-3 border p-4 transition-colors ${
                  !codAllowed
                    ? "cursor-not-allowed border-hairline opacity-50"
                    : paymentMethod === "cod"
                      ? "cursor-pointer border-obsidian bg-alabaster"
                      : "cursor-pointer border-hairline hover:border-stone"
                }`}
              >
                <input
                  type="radio"
                  name="pay-method"
                  disabled={!codAllowed}
                  checked={paymentMethod === "cod"}
                  onChange={() => setPaymentMethod("cod")}
                  className="mt-1"
                />
                <div className="space-y-1">
                  <p className="flex items-center gap-2 text-xs font-medium uppercase tracking-nav text-obsidian">
                    <Banknote className="h-4 w-4" />
                    Cash on Delivery (COD)
                  </p>
                  <p className="text-xs text-stone">
                    {codAllowed
                      ? "Order confirmed immediately; payment remains pending until collected upon delivery."
                      : "Unavailable for this order total."}
                  </p>
                </div>
              </label>
            </div>

            <div className="space-y-1.5 pt-2">
              <Label htmlFor="chk-notes">Delivery Instructions (Optional)</Label>
              <Input
                id="chk-notes"
                value={customerNotes}
                onChange={(e) => setCustomerNotes(e.target.value)}
                placeholder="Leave with reception, call before delivery..."
              />
            </div>
          </section>
        </div>

        {/* Order Summary Sidebar */}
        <aside className="h-fit space-y-6 border border-hairline bg-white p-6 lg:col-span-5">
          <h2 className="border-b border-hairline pb-4 text-xs font-medium uppercase tracking-nav text-obsidian">
            Order Summary ({cart.item_count} {cart.item_count === 1 ? "item" : "items"})
          </h2>

          <ul className="divide-y divide-hairline">
            {cart.items.map((item) => (
              <li key={item.id} className="flex gap-3 py-3 first:pt-0">
                <div className="relative h-20 w-16 shrink-0 overflow-hidden bg-[#EFEFEB]">
                  {item.image_url ? (
                    <Image
                      src={item.image_url}
                      alt={item.product_name}
                      fill
                      sizes="64px"
                      className="object-cover"
                    />
                  ) : null}
                </div>
                <div className="flex flex-1 justify-between gap-2 text-xs">
                  <div>
                    <p className="font-medium text-obsidian">{item.product_name}</p>
                    <p className="text-stone">
                      {item.color_name} / {item.size_code} · Qty {item.quantity}
                    </p>
                  </div>
                  <p className="font-medium text-obsidian">
                    {formatMoney(item.line_total_minor, cart.currency)}
                  </p>
                </div>
              </li>
            ))}
          </ul>

          {/* Coupon inside checkout */}
          <div className="space-y-2 border-y border-hairline py-4">
            <p className="flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-nav text-obsidian">
              <Tag className="h-3.5 w-3.5" />
              Coupon Code
            </p>
            {cart.applied_coupon ? (
              <div className="flex items-center justify-between border border-obsidian bg-alabaster px-3 py-2 text-xs">
                <span className="font-medium uppercase">{cart.applied_coupon.code}</span>
                <button type="button" onClick={() => void removeCoupon()} aria-label="Remove coupon">
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <div className="flex gap-2">
                <Input
                  value={couponInput}
                  onChange={(e) => setCouponInput(e.target.value.toUpperCase())}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      if (!couponBusy && couponInput.trim()) {
                        void handleApplyCoupon();
                      }
                    }
                  }}
                  placeholder="CIPHER10"
                  aria-label="Coupon code"
                  className="h-9 uppercase"
                />
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={couponBusy || !couponInput.trim()}
                  onClick={() => void handleApplyCoupon()}
                >
                  Apply
                </Button>
              </div>
            )}
            {couponError ? <p className="text-xs text-destructive">{couponError}</p> : null}
            {couponSuccess ? <p className="text-xs text-obsidian">{couponSuccess}</p> : null}
          </div>

          <div className="space-y-2.5 text-sm">
            <div className="flex justify-between">
              <span className="text-stone">Subtotal</span>
              <span className="text-obsidian">{formatMoney(cart.subtotal_minor, cart.currency)}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-stone">Discount</span>
              <span className="text-obsidian">
                {cart.discount_minor > 0 ? `−${formatMoney(cart.discount_minor, cart.currency)}` : "—"}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-stone">Shipping</span>
              <span className="text-obsidian">
                {shippingFee === 0 ? "Complimentary" : formatMoney(shippingFee, cart.currency)}
              </span>
            </div>
            <div className="flex justify-between border-t border-obsidian pt-3 text-base font-medium">
              <span className="uppercase tracking-nav text-obsidian">Total</span>
              <span className="text-obsidian">{formatMoney(cart.total_minor, cart.currency)}</span>
            </div>
            <p className="text-[11px] text-stone">
              Includes applicable GST. Final totals are recalculated and stock is reserved
              atomically inside PostgreSQL when you place your order.
            </p>
          </div>

          <Button type="submit" size="lg" className="w-full" disabled={placing || !cart.can_checkout}>
            {placing ? processingLabel : paymentMethod === "stripe" ? "Place Order & Pay with Stripe" : "Place Order"}
          </Button>
          <p className="flex items-center justify-center gap-1.5 text-[11px] text-stone">
            <ShieldCheck className="h-3.5 w-3.5" />
            Protected by server-verified pricing &amp; stock reservation
          </p>
        </aside>
      </form>
    </div>
  );
}
