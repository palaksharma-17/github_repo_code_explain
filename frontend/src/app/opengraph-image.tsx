import { ImageResponse } from "next/og";

export const alt = "Code Explainer - Source-Grounded GitHub Repository Q&A";
export const size = {
  width: 1200,
  height: 630,
};
export const contentType = "image/png";

export default async function Image() {
  return new ImageResponse(
    (
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          width: "100%",
          height: "100%",
          backgroundColor: "#0f0f0f",
          color: "#ffffff",
          padding: "64px 72px",
          fontFamily:
            '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif',
          border: "1px solid #2a2a2a",
        }}
      >
        {/* Top Header with geometric mark */}
        <div style={{ display: "flex", alignItems: "center", gap: "16px" }}>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              width: "48px",
              height: "48px",
              borderRadius: "10px",
              backgroundColor: "#171717",
              border: "1px solid #2a2a2a",
              color: "#ffffff",
              fontSize: "24px",
              fontWeight: 700,
            }}
          >
            <span style={{ color: "#ffffff" }}>&gt;</span>
            <span style={{ color: "#3b82f6", marginLeft: "2px" }}>|</span>
          </div>
          <span
            style={{
              fontSize: "22px",
              fontWeight: 600,
              letterSpacing: "-0.02em",
              color: "#e5e5e5",
            }}
          >
            Code Explainer
          </span>
        </div>

        {/* Center Hero Content */}
        <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
          <h1
            style={{
              fontSize: "56px",
              fontWeight: 800,
              letterSpacing: "-0.03em",
              lineHeight: 1.15,
              color: "#ffffff",
              margin: 0,
              maxWidth: "960px",
            }}
          >
            Ask questions about any GitHub repository
          </h1>
          <p
            style={{
              fontSize: "24px",
              lineHeight: 1.45,
              color: "#a3a3a3",
              margin: 0,
              maxWidth: "880px",
            }}
          >
            Grounded code explanations with exact file paths, line ranges, and
            side-by-side source inspection.
          </p>
        </div>

        {/* Bottom Feature Badges */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: "24px",
            borderTop: "1px solid #2a2a2a",
            paddingTop: "32px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <div
              style={{
                width: "8px",
                height: "8px",
                borderRadius: "4px",
                backgroundColor: "#3b82f6",
              }}
            />
            <span style={{ fontSize: "16px", color: "#e5e5e5" }}>
              Public Repositories
            </span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <div
              style={{
                width: "8px",
                height: "8px",
                borderRadius: "4px",
                backgroundColor: "#22c55e",
              }}
            />
            <span style={{ fontSize: "16px", color: "#e5e5e5" }}>
              Precise Line Citations
            </span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <div
              style={{
                width: "8px",
                height: "8px",
                borderRadius: "4px",
                backgroundColor: "#eab308",
              }}
            />
            <span style={{ fontSize: "16px", color: "#e5e5e5" }}>
              Zero Cookies &amp; Full Data Control
            </span>
          </div>
        </div>
      </div>
    ),
    {
      ...size,
    }
  );
}
