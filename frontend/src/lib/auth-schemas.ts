import { z } from "zod";

const strongPassword = z
  .string()
  .min(8, "Password must be at least 8 characters long.")
  .max(128, "Password is too long.")
  .regex(/[A-Za-z]/, "Password must include at least one letter.")
  .regex(/\d/, "Password must include at least one number.");

export const loginSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});

export const registerSchema = z
  .object({
    first_name: z.string().trim().min(1, "First name is required.").max(100),
    last_name: z.string().trim().max(100).default(""),
    email: z.string().trim().email("Enter a valid email address."),
    phone: z.string().trim().max(32).optional().or(z.literal("")),
    password: strongPassword,
    confirm_password: z.string().min(1, "Please confirm your password."),
  })
  .refine((data) => data.password === data.confirm_password, {
    message: "Passwords do not match.",
    path: ["confirm_password"],
  });

export const forgotPasswordSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
});

export const resetPasswordSchema = z
  .object({
    token: z.string().trim().min(16, "Reset token is missing or invalid."),
    new_password: strongPassword,
    confirm_password: z.string().min(1, "Please confirm your new password."),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "Passwords do not match.",
    path: ["confirm_password"],
  });

export const updateProfileSchema = z.object({
  first_name: z.string().trim().min(1, "First name is required.").max(100),
  last_name: z.string().trim().max(100).default(""),
  phone: z.string().trim().max(32).optional().or(z.literal("")),
});

export const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, "Current password is required."),
    new_password: strongPassword,
    confirm_password: z.string().min(1, "Please confirm your new password."),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "Passwords do not match.",
    path: ["confirm_password"],
  })
  .refine((data) => data.current_password !== data.new_password, {
    message: "New password must be different from your current password.",
    path: ["new_password"],
  });

export const addressSchema = z.object({
  label: z.string().trim().max(60).optional().or(z.literal("")),
  recipient_name: z.string().trim().min(2, "Recipient name is required.").max(150),
  phone: z.string().trim().min(7, "Enter a valid phone number.").max(32),
  line1: z.string().trim().min(3, "Address line 1 is required.").max(255),
  line2: z.string().trim().max(255).optional().or(z.literal("")),
  landmark: z.string().trim().max(150).optional().or(z.literal("")),
  city: z.string().trim().min(2, "City is required.").max(100),
  state: z.string().trim().min(2, "State is required.").max(100),
  postal_code: z.string().trim().min(4, "Postal code is required.").max(20),
  country_code: z
    .string()
    .trim()
    .length(2, "Use a 2-letter ISO code (e.g. IN).")
    .transform((v) => v.toUpperCase()),
  address_type: z.enum(["shipping", "billing", "both"]),
  is_default_shipping: z.boolean(),
  is_default_billing: z.boolean(),
});

export type LoginFormValues = z.infer<typeof loginSchema>;
export type RegisterFormValues = z.infer<typeof registerSchema>;
export type ForgotPasswordFormValues = z.infer<typeof forgotPasswordSchema>;
export type ResetPasswordFormValues = z.infer<typeof resetPasswordSchema>;
export type UpdateProfileFormValues = z.infer<typeof updateProfileSchema>;
export type ChangePasswordFormValues = z.infer<typeof changePasswordSchema>;
export type AddressFormValues = z.infer<typeof addressSchema>;
