interface LoadingSkeletonProps {
  rows?: number;
  cards?: number;
}

export function LoadingSkeleton({ rows = 4, cards = 0 }: LoadingSkeletonProps) {
  return (
    <div className="space-y-4 animate-pulse">
      {cards > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: cards }).map((_, i) => (
            <div key={i} className="ds-card p-5 space-y-3">
              <div className="h-3 w-24 rounded-full bg-[var(--border-subtle)]" />
              <div className="h-7 w-32 rounded-full bg-[var(--border-subtle)]" />
              <div className="h-3 w-20 rounded-full bg-[var(--border-subtle)]" />
            </div>
          ))}
        </div>
      )}
      {rows > 0 && (
        <div className="ds-card p-5 space-y-3">
          {Array.from({ length: rows }).map((_, i) => (
            <div
              key={i}
              className="h-10 w-full rounded-xl bg-[var(--bg-canvas)]"
            />
          ))}
        </div>
      )}
    </div>
  );
}
