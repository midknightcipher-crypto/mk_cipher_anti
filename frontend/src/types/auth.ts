export interface UserProfile {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  phone: string | null;
  is_active: boolean;
  is_email_verified: boolean;
  email_verified_at: string | null;
  last_login_at: string | null;
  roles: string[];
  permissions: string[];
  created_at: string;
}

export interface AuthSessionResponse {
  user: UserProfile;
  merged_cart_items: number;
  dev_verification_token?: string | null;
}

export interface AuthMessageResponse {
  message: string;
  dev_token?: string | null;
}

export type AddressType = "shipping" | "billing" | "both";

export interface Address {
  id: string;
  user_id: string;
  label: string | null;
  recipient_name: string;
  phone: string;
  line1: string;
  line2: string | null;
  landmark: string | null;
  city: string;
  state: string;
  postal_code: string;
  country_code: string;
  address_type: AddressType;
  is_default_shipping: boolean;
  is_default_billing: boolean;
  created_at: string;
  updated_at: string;
}
