import type { NextConfig } from "next";

// The brain stays frozen: the browser calls /api/* on the Next server, and Next
// proxies those calls straight to OUR FastAPI engine (app/main.py) on :8000.
// No CORS, no backend change — app/ and engine/ are never touched.
const API_TARGET = process.env.STARSHIELD_API ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  typescript: {
    ignoreBuildErrors: true,
  },
  reactStrictMode: false,
  async rewrites() {
    return [
      // proxy live decisions to OUR frozen engine
      { source: "/api/:path*", destination: `${API_TARGET}/api/:path*` },
      // clean URL for the advisor app (repo design served from public/advisor/)
      { source: "/advisor", destination: "/advisor/index.html" },
    ];
  },
};

export default nextConfig;
