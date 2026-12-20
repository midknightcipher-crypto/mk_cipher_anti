import type { PaginationMeta } from "@/types/storefront";

export interface ShippingConfig {
  provider: string;
  configured: boolean;
  webhook_configured: boolean;
  pickup_location: string;
  pickup_postcode: string;
  default_weight_grams: number;
}

export interface CourierOption {
  courier_company_id: number;
  courier_name: string;
  rate_minor: number;
  cod_available: boolean;
  estimated_days: number | null;
  etd: string | null;
}

export interface CourierServiceability {
  pickup_postcode: string;
  delivery_postcode: string;
  weight_grams: number;
  cod: boolean;
  serviceable: boolean;
  source: string;
  recommended_shipping_minor: number;
  couriers: CourierOption[];
  message: string;
}

export interface ShipmentTrackingEvent {
  id: string;
  external_event_id: string | null;
  status_code: string | null;
  status_label: string;
  location: string | null;
  description: string | null;
  event_timestamp: string;
}

export interface ShipmentDetail {
  id: string;
  order_id: string;
  order_number: string;
  provider: string;
  direction: "forward" | "return" | string;
  shiprocket_order_id: string | null;
  shiprocket_shipment_id: string | null;
  awb_code: string | null;
  courier_name: string | null;
  courier_company_id: string | null;
  tracking_url: string | null;
  label_url: string | null;
  shipping_cost_minor: number;
  weight_grams: number | null;
  status: string;
  estimated_delivery_at: string | null;
  shipped_at: string | null;
  delivered_at: string | null;
  ndr_reason: string | null;
  pickup_scheduled_date: string | null;
  created_at: string;
  updated_at: string;
  tracking_events: ShipmentTrackingEvent[];
}

export interface ShipmentListResponse {
  items: ShipmentDetail[];
  meta: PaginationMeta;
}

export interface OrderTrackingResponse {
  order_number: string;
  order_status: string;
  fulfillment_status: string;
  has_shipment: boolean;
  shipments: ShipmentDetail[];
}
