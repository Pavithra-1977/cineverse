import type { ReactNode } from "react";

export type Column<T> = [heading: string, cell: (item: T) => ReactNode];

/** A plain table that scrolls sideways on a phone. */
export const RecordTable = <T extends { id: string }>({
  label,
  columns,
  items,
}: {
  label: string;
  columns: Column<T>[];
  items: T[];
}) => (
  <div className="table-wrap" tabIndex={0} role="region" aria-label={label}>
    <table>
      <thead>
        <tr>
          {columns.map(([heading]) => (
            <th key={heading}>{heading}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <tr key={item.id}>
            {columns.map(([heading, cell]) => (
              <td key={heading}>{cell(item)}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  </div>
);
