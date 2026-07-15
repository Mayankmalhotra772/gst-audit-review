/** @type {import('next').NextConfig} */
// Static export -> Cloudflare Pages serves ./out as pure static assets.
// App is fully client-side; it calls the H100 backend over the network.
const nextConfig = {
  output: "export",
  images: { unoptimized: true },
};
export default nextConfig;
