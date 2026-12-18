import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import { SecondaryButton } from "./Buttons";

export function ListSearch({ value, onChange, placeholder }: {
  value: string; onChange: (value: string) => void; placeholder: string;
}) {
  return <div className="list-search">
    <Search size={17} aria-hidden="true" />
    <input type="search" className="ds-input" aria-label={placeholder} placeholder={placeholder}
      value={value} onChange={e => onChange(e.target.value)} />
  </div>;
}

export function ListPagination({ page, count, hasNext, onPage }: {
  page: number; count: number; hasNext: boolean; onPage: (page: number) => void;
}) {
  return <div className="list-tools">
    <p className="text-xs text-[var(--text-secondary)]">{count.toLocaleString("en-IN")} records · Page {page}</p>
    <div className="flex gap-2">
      <SecondaryButton size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)}><ChevronLeft size={15} /> Previous</SecondaryButton>
      <SecondaryButton size="sm" disabled={!hasNext} onClick={() => onPage(page + 1)}>Next <ChevronRight size={15} /></SecondaryButton>
    </div>
  </div>;
}
