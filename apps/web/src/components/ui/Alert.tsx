export function Alert({
  children,
  tone = "alert",
}: {
  children: React.ReactNode;
  tone?: "alert" | "info";
}) {
  const info = tone === "info";
  return (
    <p
      role={info ? "status" : "alert"}
      className={`mb-4 flex items-start gap-3 rounded-tile px-4 py-3.5 text-copy shadow-lift-xs ${
        info ? "bg-brand-softer text-charcoal" : "bg-alert-wash text-alert-ink"
      }`}
    >
      <span
        aria-hidden="true"
        className={`mt-0.5 grid size-6 shrink-0 place-items-center rounded-full text-fine font-semibold text-paper ${
          info ? "bg-brand-deep" : "bg-alert"
        }`}
      >
        {info ? "i" : "!"}
      </span>
      {children}
    </p>
  );
}
