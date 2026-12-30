export function Numbers({ items }: { items: [label: string, value: string | number][] }) {
  return (
    <dl className="numbers">
      {items.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
