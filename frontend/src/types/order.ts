import type { PaginationMeta } from "@/types/storefront";

export interface CheckoutConfig {
  guest_checkout_enabled: boolean;
  cod_enabled: boolean;
  stripe_enabled: boolean;
  cod_max_amount_minor: number;
  free_shipping_threshold_minor: number;
  standard_shipping_minor: number;
  currency: string;
}

export interface ServiceabilityResponse {
  postal_code: string;
  serviceable: boolean;
  cod_available: boolean;
  estimated_days_min: number | null;
  estimated_days_max: number | null;
  shipping_minor: number;
  free_shipping_applied: boolean;
  message: string;
  source: string;
}

export interface AddressSnapshot {
  label?: string | null;
  recipient_name: string;
  phone: string;
  line1: string;
  line2?: string | null;
  landmark?: string | null;
  city: string;
  state: string;
  postal_code: string;
  country_code: string;
}

export interface OrderItem {
  id: string;
  product_id: string | null;
  variant_id: string | null;
  sku_snapshot: string;
  product_name_snapshot: string;
  color_snapshot: string | null;
  size_snapshot: string | null;
  image_url_snapshot: string | null;
  quantity: number;
  unit_price_minor: number;
  discount_minor: number;
  tax_minor: number;
  line_total_minor: number;
}

export interface OrderStatusEvent {
  id: string;
  from_status: string | null;
  to_status: string;
  note: string | null;
  created_at: string;
}

export interface PaymentSummary {
  id: string;
  provider: string;
  provider_payment_intent_id?: string | null;
  provider_charge_id?: string | null;
  status: string;
  currency: string;
  amount_minor: number;
  payment_method_type?: string | null;
  failure_code: string | null;
  failure_message: string | null;
  paid_at: string | null;
  created_at: string;
}

export interface PaymentConfig {
  provider: string;
  configured: boolean;
  webhook_configured: boolean;
  mode: "test" | "live" | "unconfigured";
  inr_enabled: boolean;
  currency: string;
  supported_flows: string[];
}

export interface CreateStripePaymentResponse {
  payment_id: string;
  order_id: string;
  order_number: string;
  flow: "checkout_session" | "payment_intent";
  status: string;
  currency: string;
  amount_minor: number;
  checkout_session_id: string | null;
  checkout_url: string | null;
  payment_intent_id: string | null;
  reused: boolean;
}

export interface PaymentVerifyResponse {
  order_number: string;
  order_status: string;
  payment_status: string;
  verified_by_stripe: boolean;
  message: string;
  paid_at: string | null;
}

export interface OrderSummary {
  id: string;
  order_number: string;
  currency: string;
  status: string;
  payment_status: string;
  fulfillment_status: string;
  item_count: number;
  subtotal_minor: number;
  discount_minor: number;
  shipping_minor: number;
  tax_minor: number;
  total_minor: number;
  coupon_code_snapshot: string | null;
  payment_method: string | null;
  primary_image_url: string | null;
  placed_at: string | null;
  created_at: string;
}

export interface OrderDetail {
  id: string;
  order_number: string;
  user_id: string | null;
  guest_email: string | null;
  currency: string;
  status: string;
  payment_status: string;
  fulfillment_status: string;
  subtotal_minor: number;
  discount_minor: number;
  shipping_minor: number;
  tax_minor: number;
  total_minor: number;
  coupon_code_snapshot: string | null;
  shipping_address_snapshot: AddressSnapshot;
  billing_address_snapshot: AddressSnapshot;
  customer_notes: string | null;
  can_cancel: boolean;
  placed_at: string | null;
  paid_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  items: OrderItem[];
  status_history: OrderStatusEvent[];
  payments: PaymentSummary[];
  guest_access_token?: string | null;
}

export interface OrderListResponse {
  items: OrderSummary[];
  meta: PaginationMeta;
}
