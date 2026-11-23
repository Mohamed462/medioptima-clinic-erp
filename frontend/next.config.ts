import type { NextConfig } from "next";

const backend = process.env.MEDIOPTIMA_API_ORIGIN || "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  // Keep framework development controls out of the clinic product UI.
  devIndicators: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
