import type { PaginationMeta } from "@/types/storefront";

export interface AccountSummary {
  order_count: number;
  active_orders_count: number;
  wishlist_count: number;
  address_count: number;
  review_count: number;
  return_count: number;
  unread_notifications_count: number;
  recently_viewed_count: number;
}

export interface CustomerReview {
  id: string;
  product_id: string;
  product_name: string;
  product_slug: string;
  product_image_url: string | null;
  rating: number;
  title: string | null;
  body: string | null;
  is_verified_purchase: boolean;
  status: string;
  created_at: string;
}

export interface CustomerReviewList {
  items: CustomerReview[];
  meta: PaginationMeta;
}

export interface ReturnItemSummary {
  id: string;
  order_item_id: string;
  product_name_snapshot: string | null;
  sku_snapshot: string | null;
  quantity: number;
  condition_notes: string | null;
  restock_approved: boolean;
}

export interface ReturnPolicy {
  return_window_days: number;
  exchange_enabled: boolean;
  require_delivered: boolean;
  require_images_for_damaged: boolean;
  max_supporting_images: number;
  allowed_reasons: string[];
}

export interface ExchangeVariantOption {
  variant_id: string;
  sku: string;
  color_name: string;
  size_code: string;
  available: number;
}

export interface EligibleOrderItem {
  order_item_id: string;
  product_id: string | null;
  variant_id: string | null;
  product_name: string;
  sku: string;
  color_name: string | null;
  size_code: string | null;
  quantity: number;
  image_url: string | null;
  exchange_options: ExchangeVariantOption[];
}

export interface EligibleReturnOrder {
  order_id: string;
  order_number: string;
  status: string;
  delivered_at: string | null;
  eligible_until: string | null;
  items: EligibleOrderItem[];
}

export interface ReturnRequestItem {
  id: string;
  return_number: string;
  order_id: string;
  order_number: string;
  request_type?: string;
  exchange_variant_id?: string | null;
  status: string;
  inspection_status?: string;
  reason: string;
  customer_notes: string | null;
  admin_notes: string | null;
  supporting_image_urls?: string[];
  requested_at: string | null;
  received_at?: string | null;
  resolved_at: string | null;
  created_at: string;
  items: ReturnItemSummary[];
}

export interface SupportMessageItem {
  id: string;
  subject: string;
  message: string;
  status: string;
  admin_notes: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface ReturnRequestList {
  items: ReturnRequestItem[];
  meta: PaginationMeta;
}

export interface NotificationItem {
  id: string;
  channel: string;
  notification_type: string;
  title: string;
  message: string;
  action_url: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationList {
  items: NotificationItem[];
  unread_count: number;
  meta: PaginationMeta;
}
