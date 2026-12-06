import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Local development: proxy /api to uvicorn so the browser talks to one origin (cookies stay first-party).
  // On Vercel the platform routes /api/* to the backend service, so no rewrite is added there.
  async rewrites() {
    if (process.env.VERCEL) return [];
    const target = (process.env.STOCKMIND_API_ORIGIN || "http://127.0.0.1:8000").replace(/\/$/, "");
    return [{ source: "/api/:path*", destination: `${target}/api/:path*` }];
  },
  async redirects() {
    return [
      { source: "/engines", destination: "/discover", permanent: false },
      { source: "/engines/:h", destination: "/discover?h=:h", permanent: false },
      { source: "/models", destination: "/backtesting", permanent: false },
    ];
  },
};

export default nextConfig;
