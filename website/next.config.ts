import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // This folder sits inside an STM32 workspace that has its own lockfile.
  // Pin tracing to Mock-Tastic so Next does not treat the firmware project as the app root.
  outputFileTracingRoot: path.join(__dirname),
};

export default nextConfig;
