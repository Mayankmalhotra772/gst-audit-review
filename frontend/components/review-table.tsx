"use client";
import * as React from "react";
import {
  type ColumnDef,
  type FilterFn,
  flexRender,
  getCoreRowModel,
  getFilteredRowModel,
  useReactTable,
} from "@tanstack/react-table";
import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { ReviewRow } from "@/components/review-row";
import type { Paragraph } from "@/lib/types";

const HEADERS = ["Original Paragraph", "AI Remark", "GST Reference", "Status", "Actions"];

// Free-text filter across the three text fields.
const fuzzy: FilterFn<Paragraph> = (row, _id, value) => {
  const q = String(value).toLowerCase();
  const p = row.original;
  return [p.original_text, p.remark, p.gst_reference].some((f) =>
    (f || "").toLowerCase().includes(q)
  );
};

export function ReviewTable({
  paragraphs,
  onChange,
  generating = false,
  asOf,
}: {
  paragraphs: Paragraph[];
  onChange: (next: Paragraph) => void;
  generating?: boolean;
  asOf?: string | null;
}) {
  const [globalFilter, setGlobalFilter] = React.useState("");

  // Columns are declarative for TanStack; rendering is delegated to ReviewRow.
  const columns = React.useMemo<ColumnDef<Paragraph>[]>(
    () => HEADERS.map((h) => ({ id: h, accessorKey: "id", header: h })),
    []
  );

  const table = useReactTable({
    data: paragraphs,
    columns,
    state: { globalFilter },
    onGlobalFilterChange: setGlobalFilter,
    globalFilterFn: fuzzy,
    getCoreRowModel: getCoreRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
  });

  const rows = table.getRowModel().rows;

  return (
    <div className="space-y-3">
      <div className="relative max-w-sm">
        <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          value={globalFilter}
          onChange={(e) => setGlobalFilter(e.target.value)}
          placeholder="Search paragraphs, remarks, references…"
          className="pl-9"
        />
      </div>

      <div className="overflow-hidden rounded-xl border bg-card shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[920px] border-collapse text-left">
            <thead>
              {table.getHeaderGroups().map((hg) => (
                <tr key={hg.id} className="border-b bg-muted/50">
                  {hg.headers.map((header) => (
                    <th
                      key={header.id}
                      className="px-4 py-3 text-xs font-semibold uppercase tracking-wide text-muted-foreground"
                    >
                      {flexRender(header.column.columnDef.header, header.getContext())}
                    </th>
                  ))}
                </tr>
              ))}
            </thead>
            <tbody>
              {rows.map((row) => (
                <ReviewRow
                  key={row.original.id}
                  p={row.original}
                  index={paragraphs.findIndex((x) => x.id === row.original.id)}
                  onChange={onChange}
                  dimmed={generating && !row.original.remark}
                  asOf={asOf}
                />
              ))}
            </tbody>
          </table>
        </div>
        {rows.length === 0 && (
          <div className="px-4 py-12 text-center text-sm text-muted-foreground">
            No paragraphs match “{globalFilter}”.
          </div>
        )}
      </div>
    </div>
  );
}
