import type { ReactNode } from "react";

export function PanelHeader({
  index,
  titleAr,
  titleEn,
  subtitle,
}: {
  index: number;
  titleAr: string;
  titleEn: string;
  subtitle: string;
}) {
  return (
    <div className="mb-6 border-b border-border/60 pb-4">
      <div className="flex items-center gap-3 text-xs uppercase tracking-[0.2em] text-muted-foreground/80">
        <span className="font-mono text-accent">
          {String(index).padStart(2, "0")}
        </span>
        <span className="h-px w-8 bg-accent/40" />
        <span>{titleEn}</span>
      </div>
      <h2 className="mt-3 text-3xl font-bold text-foreground md:text-4xl">
        {titleAr}
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">{subtitle}</p>
    </div>
  );
}

export function SectionTitle({ ar, en }: { ar: string; en?: string }) {
  return (
    <div className="mb-3 flex items-baseline justify-between">
      <h3 className="text-sm font-semibold tracking-wide text-foreground/90">
        {ar}
      </h3>
      {en && (
        <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground/70">
          {en}
        </span>
      )}
    </div>
  );
}

export function MicroCard({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`rounded-lg border border-border/50 bg-card/40 p-3 backdrop-blur-sm ${className}`}
    >
      {children}
    </div>
  );
}

export const toneClass: Record<string, string> = {
  ok: "text-emerald-700 border-emerald-700/25",
  warn: "text-amber-700 border-amber-700/25",
  neutral: "text-sky-800 border-sky-800/25",
  bad: "text-rose-700 border-rose-700/25",
};
