export function StarShieldLoading() {
  return (
    <div
      dir="rtl"
      className="flex h-screen w-screen items-center justify-center bg-background"
    >
      <div className="flex flex-col items-center gap-3">
        <div className="h-2 w-32 overflow-hidden rounded-full bg-secondary/40">
          <div className="h-full w-1/3 animate-pulse rounded-full bg-accent" />
        </div>
        <div className="font-mono text-[10px] uppercase tracking-[0.3em] text-muted-foreground">
          StarShield loading
        </div>
      </div>
    </div>
  );
}
