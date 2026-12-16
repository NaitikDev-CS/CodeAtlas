export function CodeAtlasLogo({ size = 32, variant = "full" }: { size?: number; variant?: "full" | "mark" }) {
  return (
    <div className="brand-logo">
      <img
        src="/codeatlas-icon.png"
        width={size}
        height={size}
        alt={variant === "mark" ? "CodeAtlas" : ""}
      />
      {variant === "full" && (
        <div className="wordmark">
          <strong>CODE</strong><strong>ATLAS</strong>
        </div>
      )}
    </div>
  );
}
