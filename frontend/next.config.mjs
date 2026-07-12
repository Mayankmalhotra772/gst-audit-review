/** @type {import('next').NextConfig} */
const API = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8080";


const nextConfig = {
  async rewrites() {
    return [
      { source: "/api/v3/:path*", destination: "http://localhost:8300/api/v3/:path*" },
      { source: "/api/:path*", destination: `${API}/api/:path*` }
    ];
  },
  httpAgentOptions: {
    keepAlive: true,
  },
  experimental: {
    proxyTimeout: 120000,
  },
};

export default nextConfig;
