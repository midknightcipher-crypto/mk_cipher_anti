export function formatMoney(minorUnits: number, currency = "INR"): string {
  const major = minorUnits / 100;
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency,
      maximumFractionDigits: major % 1 === 0 ? 0 : 2,
    }).format(major);
  } catch {
    return `${currency} ${major.toFixed(0)}`;
  }
}

export function discountPercent(baseMinor: number, compareAtMinor: number | null): number | null {
  if (!compareAtMinor || compareAtMinor <= baseMinor) {
    return null;
  }
  return Math.round(((compareAtMinor - baseMinor) / compareAtMinor) * 100);
}
