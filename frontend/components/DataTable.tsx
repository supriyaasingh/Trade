"use client";
import { ReactNode, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowDown, ArrowUp } from "lucide-react";
import { LearnMore } from "./LearnMore";

export type Column<T> = {
  key: string;
  header: ReactNode;
  cell: (r: T) => ReactNode;
  /** Sort value. Nulls always sort last. Omit to make the column unsortable. */
  sort?: (r: T) => number | string | null | undefined;
  align?: "left" | "right";
  className?: string;
  hide?: "sm" | "md" | "lg" | "xl";
  learn?: string;
  title?: string;
};

const HIDE: Record<string, string> = { sm: "hidden sm:table-cell", md: "hidden md:table-cell", lg: "hidden lg:table-cell", xl: "hidden xl:table-cell" };

export function DataTable<T>({ rows, columns, rowKey, href, initialSort, empty, maxHeight, caption }: {
  rows: T[];
  columns: Column<T>[];
  rowKey: (r: T) => string;
  href?: (r: T) => string | null | undefined;
  initialSort?: { key: string; dir: "asc" | "desc" };
  empty?: ReactNode;
  maxHeight?: number;
  caption?: string;
}) {
  const router = useRouter();
  const [sort, setSort] = useState(initialSort);
  const sorted = useMemo(() => {
    const col = columns.find((c) => c.key === sort?.key);
    if (!col?.sort || !sort) return rows;
    const f = col.sort;
    return [...rows].sort((a, b) => {
      const x = f(a), y = f(b);
      if (x === null || x === undefined) return 1;
      if (y === null || y === undefined) return -1;
      const d = typeof x === "string" ? x.localeCompare(String(y)) : (x as number) - (y as number);
      return sort.dir === "asc" ? d : -d;
    });
  }, [rows, columns, sort]);

  if (!rows.length && empty) return <>{empty}</>;

  return (
    <div className="overflow-auto" style={maxHeight ? { maxHeight } : undefined}>
      <table className="w-full border-separate border-spacing-0 text-[13px]">
        {caption ? <caption className="sr-only">{caption}</caption> : null}
        <thead>
          <tr>
            {columns.map((c, i) => {
              const active = sort?.key === c.key;
              return (
                <th key={c.key} scope="col" title={c.title}
                  aria-sort={active ? (sort!.dir === "asc" ? "ascending" : "descending") : undefined}
                  className={`sticky top-0 z-10 border-b border-line bg-bg-2 px-3 py-2.5 text-[11px] font-medium tracking-wide text-ink-3 whitespace-nowrap first:pl-5 last:pr-5 ${c.align === "right" ? "text-right" : "text-left"} ${i === 0 ? "left-0 z-20" : ""} ${c.hide ? HIDE[c.hide] : ""}`}>
                  <span className={`inline-flex items-center gap-1 ${c.align === "right" ? "flex-row-reverse" : ""}`}>
                    {c.sort ? (
                      <button className={`inline-flex items-center gap-1 uppercase hover:text-ink ${active ? "text-ink" : ""}`}
                        onClick={() => setSort({ key: c.key, dir: active && sort!.dir === "desc" ? "asc" : "desc" })}>
                        {c.header}
                        {active ? (sort!.dir === "asc" ? <ArrowUp size={11} /> : <ArrowDown size={11} />) : null}
                      </button>
                    ) : <span className="uppercase">{c.header}</span>}
                    {c.learn ? <LearnMore k={c.learn} /> : null}
                  </span>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => {
            const link = href?.(r);
            return (
              <tr key={rowKey(r)} onClick={link ? () => router.push(link) : undefined}
                className={`group ${link ? "cursor-pointer" : ""}`}>
                {columns.map((c, i) => (
                  <td key={c.key}
                    className={`border-b border-line/70 px-3 py-2.5 align-middle whitespace-nowrap transition-colors first:pl-5 last:pr-5 group-hover:bg-[#191e2a] ${c.align === "right" ? "text-right" : ""} ${i === 0 ? "sticky left-0 z-[5] bg-card" : ""} ${c.hide ? HIDE[c.hide] : ""} ${c.className || ""}`}>
                    {c.cell(r)}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
