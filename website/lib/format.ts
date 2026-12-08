export function money(amount: number): string {
  return amount.toLocaleString("en-US", { style: "currency", currency: "USD" });
}

/** A cost that may be unknown (NULL from the DrinkCost view when an ingredient has no price). */
export function cost(amount: number | null | undefined): string {
  return amount == null ? "Not priced" : money(amount);
}

export function formatQty(amount: number): string {
  return Number(amount.toFixed(2)).toString();
}

/** A quantity in the ingredient's base unit, e.g. "45 ml" or "2 each". */
export function measure(amount: number | null, unit: string): string {
  return amount == null ? "amount not given" : `${formatQty(amount)} ${unit}`;
}

/** MySQL DATETIME text ("2026-12-07 23:40:31") or ISO, shown as "Dec 7, 2026". */
export function formatDate(value: string): string {
  const date = new Date(value.includes("T") ? value : value.replace(" ", "T"));
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}
