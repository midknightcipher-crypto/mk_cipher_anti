export interface PaginationMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface MediaAssetSummary {
  id: string;
  product_image_id?: string | null;
  url: string;
  secure_url: string;
  alt_text: string | null;
  width: number | null;
  height: number | null;
  color_id?: string | null;
  color_slug?: string | null;
  is_primary?: boolean;
  sort_order?: number;
}

export interface ColorSummary {
  id: string;
  name: string;
  slug: string;
  hex_code: string;
}

export interface SizeSummary {
  id: string;
  code: string;
  name: string;
  size_group: string;
}

export interface CategorySummary {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  image_url: string | null;
  parent_slug: string | null;
  product_count: number;
  seo_title?: string | null;
  seo_description?: string | null;
}

export interface CategoryTree extends CategorySummary {
  subcategories: CategorySummary[];
}

export interface SizeFacetItem {
  code: string;
  name: string;
  count: number;
}

export interface ColorFacetItem {
  slug: string;
  name: string;
  hex_code: string;
  count: number;
}

export interface ProductTypeFacetItem {
  slug: string;
  name: string;
  count: number;
}

export interface PriceRangeFacet {
  min_minor: number;
  max_minor: number;
}

export interface StringFacetItem {
  value: string;
  count: number;
}

export interface AvailabilityCounts {
  in_stock: number;
  out_of_stock: number;
  all: number;
}

export interface CatalogFacets {
  sizes: SizeFacetItem[];
  colors: ColorFacetItem[];
  product_types: ProductTypeFacetItem[];
  fits?: StringFacetItem[];
  patterns?: StringFacetItem[];
  availability?: AvailabilityCounts;
  price_range: PriceRangeFacet;
}

export interface AppliedCatalogFilters {
  category: string | null;
  subcategory: string | null;
  sizes: string[];
  colors: string[];
  product_types: string[];
  fits?: string[];
  patterns?: string[];
  availability?: string;
  min_price: number | null;
  max_price: number | null;
  sort_by: string;
}

export interface SearchSuggestionProduct {
  id: string;
  name: string;
  slug: string;
  category_name: string;
  sku_prefix: string | null;
  price_minor: number;
  currency: string;
  image_url: string | null;
}

export interface SearchSuggestionCategory {
  id: string;
  name: string;
  slug: string;
  parent_slug: string | null;
}

export interface SearchSuggestionsResponse {
  query: string;
  products: SearchSuggestionProduct[];
  categories: SearchSuggestionCategory[];
  popular_terms: string[];
}

export interface RecentSearchItem {
  id: string;
  query: string;
  searched_at: string;
}

export interface CategoryDetail extends CategorySummary {
  parent: CategorySummary | null;
  subcategories: CategorySummary[];
  facets: CatalogFacets;
}

export interface CollectionSummary {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  banner_url: string | null;
  is_featured: boolean;
  product_count: number;
}

export interface BannerSummary {
  id: string;
  title: string;
  subtitle: string | null;
  cta_label: string | null;
  cta_url: string | null;
  placement: string;
  desktop_image_url: string | null;
  mobile_image_url: string | null;
}

export interface ProductCard {
  id: string;
  name: string;
  slug: string;
  category_name: string;
  category_slug: string;
  currency: string;
  base_price_minor: number;
  compare_at_price_minor: number | null;
  primary_image_url: string | null;
  secondary_image_url: string | null;
  primary_image_alt: string | null;
  is_featured: boolean;
  is_new_arrival: boolean;
  available_stock: number;
  colors: ColorSummary[];
  default_variant_id: string | null;
  total_sold: number;
}

export interface ProductVariant {
  id: string;
  sku: string;
  size: SizeSummary;
  color: ColorSummary;
  price_minor: number;
  compare_at_price_minor: number | null;
  available_stock: number;
  in_stock: boolean;
  low_stock: boolean;
  allow_backorder: boolean;
}

export interface ProductReviewItem {
  id: string;
  author_name: string;
  rating: number;
  title: string | null;
  body: string | null;
  is_verified_purchase: boolean;
  status: string;
  created_at: string;
}

export interface ProductReviewSummary {
  average_rating: number;
  total_reviews: number;
  rating_counts: Record<string, number>;
}

export interface ProductReviewsResponse {
  summary: ProductReviewSummary;
  items: ProductReviewItem[];
}

export interface ProductDetail {
  id: string;
  name: string;
  slug: string;
  sku_prefix?: string | null;
  short_description: string | null;
  description: string | null;
  fabric_composition: string | null;
  care_instructions: string | null;
  fit_type: string | null;
  model_info: string | null;
  specifications?: Record<string, unknown>;
  category: CategorySummary;
  parent_category?: CategorySummary | null;
  currency: string;
  base_price_minor: number;
  compare_at_price_minor: number | null;
  discount_percent?: number | null;
  is_featured: boolean;
  is_new_arrival: boolean;
  available_stock: number;
  images: MediaAssetSummary[];
  variants: ProductVariant[];
  tags: string[];
  review_summary?: ProductReviewSummary;
  reviews?: ProductReviewItem[];
  related_products: ProductCard[];
  seo_title: string | null;
  seo_description: string | null;
}

export interface ProductListResponse {
  items: ProductCard[];
  meta: PaginationMeta;
  category: CategorySummary | null;
  active_subcategory: CategorySummary | null;
  collection: CollectionSummary | null;
  query: string | null;
  subcategories: CategorySummary[];
  facets: CatalogFacets;
  applied_filters: AppliedCatalogFilters;
}

export interface AnnouncementConfig {
  enabled: boolean;
  message: string;
  cta_label: string | null;
  cta_url: string | null;
}

export interface FooterLinkItem {
  label: string;
  href: string;
}

export interface FooterColumn {
  heading: string;
  links: FooterLinkItem[];
}

export interface SocialLink {
  platform: string;
  url: string;
}

export interface FooterConfig {
  brand_name: string;
  tagline: string;
  description: string;
  columns: FooterColumn[];
  socials: SocialLink[];
  support_email: string;
  support_hours: string;
  default_currency: string;
}

export interface StorefrontChrome {
  announcement: AnnouncementConfig;
  nav_categories: CategorySummary[];
  footer: FooterConfig;
}

export interface HomepageSection {
  id: string;
  section_key: string;
  section_type: string;
  title: string | null;
  subtitle: string | null;
  sort_order: number;
  is_active: boolean;
  config: Record<string, unknown>;
  banner: BannerSummary | null;
  products: ProductCard[];
  categories: CategorySummary[];
  collections: CollectionSummary[];
  cta_label: string | null;
  cta_url: string | null;
}

export interface HomepageResponse {
  chrome: StorefrontChrome;
  sections: HomepageSection[];
  generated_at: string;
}

export interface AppliedCouponSummary {
  code: string;
  title: string;
  description: string | null;
  discount_type: string;
  discount_minor: number;
}

export interface CartItem {
  id: string;
  variant_id: string;
  product_id: string;
  product_name: string;
  product_slug: string;
  sku: string;
  size_code: string;
  color_name: string;
  color_hex: string;
  image_url: string | null;
  quantity: number;
  unit_price_minor: number;
  compare_at_price_minor?: number | null;
  previous_unit_price_minor?: number | null;
  price_changed?: boolean;
  line_total_minor: number;
  available_stock: number;
  allow_backorder?: boolean;
  is_available: boolean;
  unavailable_reason?: string | null;
}

export interface CartResponse {
  id: string | null;
  currency: string;
  item_count: number;
  subtotal_minor: number;
  discount_minor: number;
  shipping_minor: number;
  free_shipping_threshold_minor: number;
  free_shipping_remaining_minor: number;
  total_minor: number;
  applied_coupon: AppliedCouponSummary | null;
  coupon_warning: string | null;
  can_checkout: boolean;
  warnings: string[];
  items: CartItem[];
}

export interface CartValidationResponse {
  valid: boolean;
  errors: string[];
  cart: CartResponse;
}

export interface WishlistItem {
  id: string;
  product_id: string;
  variant_id: string | null;
  selected_size_code?: string | null;
  selected_color_name?: string | null;
  is_available: boolean;
  unavailable_reason?: string | null;
  available_stock: number;
  product: ProductCard;
}

export interface WishlistResponse {
  count: number;
  product_ids: string[];
  items: WishlistItem[];
}

export interface WishlistToggleResponse {
  product_id: string;
  wishlisted: boolean;
  count: number;
}

export interface WishlistMoveToCartResponse {
  message: string;
  cart: CartResponse;
  wishlist: WishlistResponse;
}

export interface NewsletterSubscribeResponse {
  message: string;
  already_subscribed: boolean;
  email: string;
}

export interface ContactMessageResponse {
  id: string;
  message: string;
}
