import { resolve } from 'node:path';

import react from '@vitejs/plugin-react';
import { loadEnv } from 'vite';
import { defineConfig } from 'vite';

export default defineConfig(({ mode }) => {
  const envDir = resolve(process.cwd(), '..');
  const env = loadEnv(mode, envDir, '');
  const devProxyTarget = env.VITE_DEV_PROXY_TARGET || 'http://localhost:8000';
  const devServerHost = env.VITE_DEV_SERVER_HOST || '0.0.0.0';
  const devServerPort = Number(env.VITE_DEV_SERVER_PORT || '5173');

  return {
    envDir,
    plugins: [react()],
    server: {
      host: devServerHost,
      port: devServerPort,
      proxy: {
        '/api': devProxyTarget,
        '/health': devProxyTarget
      }
    }
  };
});
