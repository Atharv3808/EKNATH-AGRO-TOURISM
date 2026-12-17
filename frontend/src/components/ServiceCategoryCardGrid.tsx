import { useState, type RefObject } from "react";
import { CheckCircle2, Image as ImageIcon, Search } from "lucide-react";
import type { ServiceCategoryRecord } from "../lib/api";
import { EmptyState, LoadingSkeleton } from "./ui";

interface CardProps {
  category: ServiceCategoryRecord;
  isSelected: boolean;
  onSelect: (category: ServiceCategoryRecord) => void;
}

export function ServiceCategoryCard({ category, isSelected, onSelect }: CardProps) {
  const [imageBroken, setImageBroken] = useState(false);
  const showFallback = !category.image_url || imageBroken;

  return (
    <button
      type="button"
      onClick={() => onSelect(category)}
      className={`group text-left rounded-[var(--radius-card)] border overflow-hidden transition-all duration-150 focus:outline-none focus:ring-2 focus:ring-[var(--accent-primary)]/30 flex flex-col ${
        isSelected
          ? "border-[var(--accent-primary)] bg-[var(--accent-soft)]/35 ring-2 ring-[var(--accent-primary)]/20"
          : "border-[var(--border-subtle)] bg-[var(--bg-surface)] hover:border-[var(--accent-primary)]/50"
      }`}
    >
      <div className="aspect-[16/10] w-full relative overflow-hidden bg-[var(--bg-canvas)] flex items-center justify-center">
        {!showFallback ? (
          <img
            src={category.image_url!}
            alt={category.image_alt_text || category.name}
            loading="lazy"
            onError={() => setImageBroken(true)}
            className="w-full h-full object-cover group-hover:scale-[1.03] transition-transform duration-200"
          />
        ) : (
          <div className="flex flex-col items-center justify-center text-[var(--text-secondary)] px-3 text-center">
            <ImageIcon className="h-7 w-7 mb-1.5 opacity-60" />
            <span className="text-[11px] font-medium">{category.code}</span>
          </div>
        )}

        {isSelected && (
          <span className="absolute top-3 right-3 inline-flex items-center gap-1 rounded-[var(--radius-pill)] bg-[var(--accent-primary)] text-white px-2.5 py-1 text-[11px] font-semibold">
            <CheckCircle2 className="h-3.5 w-3.5" /> Selected
          </span>
        )}

        {category.gst_summary && (
          <span className="absolute bottom-3 left-3 rounded-[var(--radius-pill)] bg-[var(--bg-surface)]/95 border border-[var(--border-subtle)] text-[var(--text-primary)] px-2.5 py-0.5 text-[11px] font-semibold">
            GST {category.gst_summary.gst_rate}%
          </span>
        )}
      </div>

      <div className="p-4 flex-1 flex flex-col justify-between gap-2 w-full">
        <div className="space-y-1">
          <p className="text-sm font-semibold text-[var(--text-primary)] line-clamp-1">
            {category.name}
          </p>
          <p className="text-xs text-[var(--text-secondary)] line-clamp-2 min-h-[2rem]">
            {category.description || "Tap to configure and add to invoice"}
          </p>
        </div>

        {category.starting_price && (
          <p className="text-xs font-semibold text-[var(--accent-primary)] pt-1">
            From ₹{category.starting_price}
          </p>
        )}
      </div>
    </button>
  );
}

interface GridProps {
  categories: ServiceCategoryRecord[];
  selectedCategoryId: number | null;
  onSelectCategory: (category: ServiceCategoryRecord) => void;
  searchRef?: RefObject<HTMLInputElement>;
  loading?: boolean;
}

export function ServiceCategoryCardGrid({
  categories,
  selectedCategoryId,
  onSelectCategory,
  searchRef,
  loading,
}: GridProps) {
  const [search, setSearch] = useState("");

  const filtered = categories.filter(
    (c) =>
      c.name.toLowerCase().includes(search.toLowerCase()) ||
      c.description.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[var(--text-primary)]">
            Select Service Category
          </h2>
          <p className="text-xs text-[var(--text-secondary)]">
            Choose a category card to configure quantity, rate, and add to the invoice.
          </p>
        </div>
        <div className="relative w-full sm:w-64">
          <Search className="h-4 w-4 text-[var(--text-secondary)] absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            ref={searchRef}
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter categories (F2)..."
            className="w-full h-9 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] pl-9 pr-4 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-secondary)] focus:border-[var(--accent-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-soft)]"
          />
        </div>
      </div>

      {loading && <LoadingSkeleton cards={4} rows={0} />}

      {!loading && filtered.length === 0 && (
        <div className="ds-card border-dashed">
          <EmptyState
            title="No matching categories"
            description="No active service categories match your search filter."
          />
        </div>
      )}

      {!loading && filtered.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {filtered.map((cat) => (
            <ServiceCategoryCard
              key={cat.id}
              category={cat}
              isSelected={cat.id === selectedCategoryId}
              onSelect={onSelectCategory}
            />
          ))}
        </div>
      )}
    </div>
  );
}
