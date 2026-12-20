"use client";

import { useCallback, useEffect, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { Plus, Trash2 } from "lucide-react";
import { useForm } from "react-hook-form";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { addressSchema, type AddressFormValues } from "@/lib/auth-schemas";
import type { Address } from "@/types/auth";

const EMPTY_FORM: AddressFormValues = {
  label: "Home",
  recipient_name: "",
  phone: "",
  line1: "",
  line2: "",
  landmark: "",
  city: "",
  state: "",
  postal_code: "",
  country_code: "IN",
  address_type: "both",
  is_default_shipping: false,
  is_default_billing: false,
};

export default function AddressesPage() {
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<AddressFormValues>({
    resolver: zodResolver(addressSchema),
    defaultValues: EMPTY_FORM,
  });

  const loadAddresses = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<Address[]>("/users/addresses");
      setAddresses(data);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load saved addresses.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAddresses();
  }, [loadAddresses]);

  const startCreate = () => {
    setEditingId(null);
    reset(EMPTY_FORM);
    setShowForm(true);
    setError(null);
  };

  const startEdit = (address: Address) => {
    setEditingId(address.id);
    reset({
      label: address.label ?? "",
      recipient_name: address.recipient_name,
      phone: address.phone,
      line1: address.line1,
      line2: address.line2 ?? "",
      landmark: address.landmark ?? "",
      city: address.city,
      state: address.state,
      postal_code: address.postal_code,
      country_code: address.country_code,
      address_type: address.address_type,
      is_default_shipping: address.is_default_shipping,
      is_default_billing: address.is_default_billing,
    });
    setShowForm(true);
    setError(null);
  };

  const onSubmit = async (values: AddressFormValues) => {
    setError(null);
    const payload = {
      ...values,
      label: values.label || null,
      line2: values.line2 || null,
      landmark: values.landmark || null,
    };
    try {
      if (editingId) {
        await apiFetch<Address>(`/users/addresses/${editingId}`, {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
      } else {
        await apiFetch<Address>("/users/addresses", {
          method: "POST",
          body: JSON.stringify(payload),
        });
      }
      setShowForm(false);
      setEditingId(null);
      reset(EMPTY_FORM);
      await loadAddresses();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not save address.");
    }
  };

  const handleDelete = async (id: string) => {
    setBusyId(id);
    setError(null);
    try {
      await apiFetch<void>(`/users/addresses/${id}`, { method: "DELETE" });
      await loadAddresses();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not delete address.");
    } finally {
      setBusyId(null);
    }
  };

  const handleSetDefault = async (id: string, kind: "shipping" | "billing") => {
    setBusyId(id);
    setError(null);
    try {
      await apiFetch<Address>(`/users/addresses/${id}`, {
        method: "PATCH",
        body: JSON.stringify(
          kind === "shipping"
            ? { is_default_shipping: true }
            : { is_default_billing: true },
        ),
      });
      await loadAddresses();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not update default address.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 border border-hairline bg-white p-6 sm:flex-row sm:items-center md:p-8">
        <div>
          <h2 className="font-display text-3xl font-normal text-obsidian">Saved Addresses</h2>
          <p className="mt-1 text-sm text-stone">
            Manage shipping and billing addresses for faster checkout.
          </p>
        </div>
        <Button size="sm" onClick={startCreate}>
          <Plus className="mr-2 h-3.5 w-3.5" />
          Add Address
        </Button>
      </div>

      {error ? (
        <div role="alert" className="border border-obsidian bg-white px-4 py-3 text-xs text-obsidian">
          {error}
        </div>
      ) : null}

      {showForm ? (
        <form
          onSubmit={handleSubmit(onSubmit)}
          className="space-y-5 border border-obsidian bg-white p-6 md:p-8"
          noValidate
        >
          <div className="flex items-center justify-between border-b border-hairline pb-4">
            <h3 className="text-xs font-medium uppercase tracking-nav text-obsidian">
              {editingId ? "Edit Address" : "New Address"}
            </h3>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setShowForm(false);
                setEditingId(null);
              }}
            >
              Cancel
            </Button>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="label">Label</Label>
              <Input id="label" placeholder="Home / Office" {...register("label")} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="address_type">Address Type</Label>
              <select
                id="address_type"
                className="flex h-11 w-full rounded-sm border border-input bg-white px-3 text-sm text-obsidian focus-visible:border-obsidian focus-visible:outline-none"
                {...register("address_type")}
              >
                <option value="both">Shipping &amp; Billing</option>
                <option value="shipping">Shipping Only</option>
                <option value="billing">Billing Only</option>
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="recipient_name">Recipient Name</Label>
              <Input id="recipient_name" {...register("recipient_name")} />
              {errors.recipient_name ? (
                <p className="text-xs text-destructive">{errors.recipient_name.message}</p>
              ) : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="phone">Phone</Label>
              <Input id="phone" type="tel" {...register("phone")} />
              {errors.phone ? (
                <p className="text-xs text-destructive">{errors.phone.message}</p>
              ) : null}
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="line1">Address Line 1</Label>
            <Input id="line1" {...register("line1")} />
            {errors.line1 ? <p className="text-xs text-destructive">{errors.line1.message}</p> : null}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="line2">Address Line 2 (Optional)</Label>
              <Input id="line2" {...register("line2")} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="landmark">Landmark (Optional)</Label>
              <Input id="landmark" {...register("landmark")} />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-4">
            <div className="space-y-2">
              <Label htmlFor="city">City</Label>
              <Input id="city" {...register("city")} />
              {errors.city ? <p className="text-xs text-destructive">{errors.city.message}</p> : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="state">State</Label>
              <Input id="state" {...register("state")} />
              {errors.state ? <p className="text-xs text-destructive">{errors.state.message}</p> : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="postal_code">Postal Code</Label>
              <Input id="postal_code" {...register("postal_code")} />
              {errors.postal_code ? (
                <p className="text-xs text-destructive">{errors.postal_code.message}</p>
              ) : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="country_code">Country</Label>
              <Input id="country_code" maxLength={2} {...register("country_code")} />
              {errors.country_code ? (
                <p className="text-xs text-destructive">{errors.country_code.message}</p>
              ) : null}
            </div>
          </div>

          <div className="flex flex-wrap gap-6 pt-2 text-xs text-charcoal">
            <label className="inline-flex items-center gap-2">
              <input type="checkbox" className="h-4 w-4 accent-black" {...register("is_default_shipping")} />
              Default shipping address
            </label>
            <label className="inline-flex items-center gap-2">
              <input type="checkbox" className="h-4 w-4 accent-black" {...register("is_default_billing")} />
              Default billing address
            </label>
          </div>

          <div className="flex gap-3 pt-2">
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? "Saving..." : editingId ? "Update Address" : "Save Address"}
            </Button>
          </div>
        </form>
      ) : null}

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {[1, 2].map((slot) => (
            <div key={slot} className="h-44 animate-pulse border border-hairline bg-white" />
          ))}
        </div>
      ) : addresses.length === 0 ? (
        <div className="border border-hairline bg-white p-12 text-center">
          <p className="font-display text-2xl text-obsidian">No saved addresses</p>
          <p className="mt-2 text-sm text-stone">
            Add your first shipping or billing address to streamline checkout.
          </p>
          <Button className="mt-6" variant="outline" size="sm" onClick={startCreate}>
            Add Your First Address
          </Button>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {addresses.map((address) => (
            <article key={address.id} className="flex flex-col justify-between border border-hairline bg-white p-6">
              <div>
                <div className="mb-3 flex flex-wrap items-center gap-2">
                  <p className="text-xs font-medium uppercase tracking-nav text-obsidian">
                    {address.label || address.address_type}
                  </p>
                  {address.is_default_shipping ? <Badge variant="default">Default Shipping</Badge> : null}
                  {address.is_default_billing ? <Badge variant="outline">Default Billing</Badge> : null}
                </div>
                <p className="text-sm font-medium text-obsidian">{address.recipient_name}</p>
                <p className="mt-1 text-sm text-stone">{address.line1}</p>
                {address.line2 ? <p className="text-sm text-stone">{address.line2}</p> : null}
                {address.landmark ? <p className="text-sm text-stone">{address.landmark}</p> : null}
                <p className="text-sm text-stone">
                  {address.city}, {address.state} {address.postal_code} ({address.country_code})
                </p>
                <p className="mt-2 text-xs text-stone">Phone: {address.phone}</p>
              </div>

              <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-hairline pt-4">
                <Button variant="outline" size="sm" onClick={() => startEdit(address)} disabled={busyId === address.id}>
                  Edit
                </Button>
                {!address.is_default_shipping ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => void handleSetDefault(address.id, "shipping")}
                    disabled={busyId === address.id}
                  >
                    Set Default Shipping
                  </Button>
                ) : null}
                {!address.is_default_billing ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => void handleSetDefault(address.id, "billing")}
                    disabled={busyId === address.id}
                  >
                    Set Default Billing
                  </Button>
                ) : null}
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => void handleDelete(address.id)}
                  disabled={busyId === address.id}
                  aria-label={`Delete address ${address.label || address.line1}`}
                >
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
