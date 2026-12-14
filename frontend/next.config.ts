import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Both settings stop `next dev` writing a generated AGENTS.md into the repository.
  agentRules: false,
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
