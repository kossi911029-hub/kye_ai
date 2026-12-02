import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Agent SDK는 Claude Code 실행 파일을 하위 프로세스로 띄우므로 번들링하지 않고 node_modules에서 그대로 불러온다.
  serverExternalPackages: ["@anthropic-ai/claude-agent-sdk"],
};

export default nextConfig;
