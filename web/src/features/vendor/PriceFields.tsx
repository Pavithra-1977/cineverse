import { Field } from "@/components/Form";
import { titleCase, toPaise } from "@/lib/format";
import type { Prices, SeatCategory } from "@/lib/types";

export function PriceFields({ categories, prices = {} }: { categories: SeatCategory[]; prices?: Prices }) {
  return (
    <div className="prices">
      {categories.map((category) => (
        <Field
          key={category}
          label={`${titleCase(category)} price (₹)`}
          name={`price-${category}`}
          type="number"
          min={1}
          max={10_000}
          step="0.01"
          required
          defaultValue={prices[category] === undefined ? undefined : prices[category] / 100}
        />
      ))}
    </div>
  );
}

export const readPrices = (form: FormData, categories: SeatCategory[]): Prices =>
  Object.fromEntries(categories.map((category) => [category, toPaise(String(form.get(`price-${category}`)))]));
