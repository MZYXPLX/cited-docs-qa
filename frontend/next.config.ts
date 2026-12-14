import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Both settings stop `next dev` writing a generated AGENTS.md into the repository.
  agentRules: false,
  // The dev badge sits over the corner of the bottom sheets on a phone.
  devIndicators: false,
  cacheComponents: true,
  partialPrefetching: true,
  experimental: {
    agentUpgrade: false,
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
