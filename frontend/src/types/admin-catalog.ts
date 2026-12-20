import type { PaginationMeta } from "@/types/storefront";

export interface AdminProductListItem {
  id: string;
  name: string;
  slug: string;
  sku_prefix: string | null;
  category_id: string;
  category_name: string;
  category_slug: string;
  currency: string;
  base_price_minor: number;
  compare_at_price_minor: number | null;
  status: "draft" | "active" | "archived";
  is_featured: boolean;
  is_new_arrival: boolean;
  variant_count: number;
  total_stock: number;
  primary_image_url: string | null;
  updated_at: string;
}

export interface AdminProductListResponse {
  items: AdminProductListItem[];
  meta: PaginationMeta;
}

export interface AdminProductImage {
  id: string;
  media_asset_id: string;
  public_id: string;
  url: string;
  secure_url: string;
  alt_text: string | null;
  color_id: string | null;
  color_name: string | null;
  is_primary: boolean;
  sort_order: number;
}

export interface AdminVariant {
  id: string;
  product_id: string;
  sku: string;
  size_id: string;
  size_code: string;
  size_name: string;
  color_id: string;
  color_name: string;
  color_hex: string;
  price_override_minor: number | null;
  compare_at_price_minor: number | null;
  effective_price_minor: number;
  weight_grams: number | null;
  is_active: boolean;
  quantity_on_hand: number;
  quantity_reserved: number;
  available_stock: number;
  low_stock_threshold: number;
  allow_backorder: boolean;
}

export interface AdminProductDetail {
  id: string;
  department_id: string | null;
  category_id: string;
  category_name: string;
  category_slug: string;
  name: string;
  slug: string;
  sku_prefix: string | null;
  short_description: string | null;
  description: string | null;
  fabric_composition: string | null;
  care_instructions: string | null;
  fit_type: string | null;
  model_info: string | null;
  currency: string;
  base_price_minor: number;
  compare_at_price_minor: number | null;
  tax_rate_bps: number;
  status: "draft" | "active" | "archived";
  is_featured: boolean;
  is_new_arrival: boolean;
  attributes_json: Record<string, unknown>;
  seo_title: string | null;
  seo_description: string | null;
  tag_ids: string[];
  collection_ids: string[];
  images: AdminProductImage[];
  variants: AdminVariant[];
  has_order_history: boolean;
  published_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AdminCategory {
  id: string;
  department_id: string | null;
  parent_id: string | null;
  name: string;
  slug: string;
  description: string | null;
  seo_title: string | null;
  seo_description: string | null;
  sort_order: number;
  is_active: boolean;
}

export interface AdminSize {
  id: string;
  code: string;
  name: string;
  size_group: "alpha" | "numeric" | "one_size";
  sort_order: number;
  is_active: boolean;
}

export interface AdminColor {
  id: string;
  name: string;
  slug: string;
  hex_code: string;
  sort_order: number;
  is_active: boolean;
}

export interface AdminTag {
  id: string;
  name: string;
  slug: string;
}

export interface AdminMediaStatus {
  provider: string;
  configured: boolean;
  folder: string;
}
