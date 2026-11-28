import { Readable } from "node:stream";
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { handleVault, vaultPrefix } from "./server/vault-gateway.js";

function localVault(env) {
  function attach(server) {
    server.middlewares.use(async (request, response, next) => {
      const path = request.url || "/";
      if (
        path !== vaultPrefix &&
        !path.startsWith(`${vaultPrefix}/`) &&
        !path.startsWith(`${vaultPrefix}?`)
      )
        return next();

      try {
        const base = `http://${request.headers.host}`;
        const method = request.method;
        if (["CONNECT", "TRACE", "TRACK"].includes(method)) {
          response.writeHead(405, { "Cache-Control": "no-store" }).end();
          return;
        }
        const hasBody =
          !["GET", "HEAD"].includes(method) &&
          (method === "POST" ||
            Number(request.headers["content-length"]) > 0 ||
            request.headers["transfer-encoding"]);
        const webRequest = new Request(new URL(path, base), {
          method,
          headers: request.headers,
          ...(hasBody ? { body: Readable.toWeb(request), duplex: "half" } : {}),
        });
        const result = await handleVault(webRequest, { env, local: true });
        response
          .writeHead(result.status, Object.fromEntries(result.headers))
          .end(await result.text());
      } catch {
        response
          .writeHead(400, {
            "Cache-Control": "no-store",
            "Content-Type": "application/json",
          })
          .end(
            JSON.stringify({
              detail: "Could not read the local Vault request.",
            }),
          );
      }
    });
  }

  return {
    name: "local-vault-gateway",
    configureServer: attach,
    configurePreviewServer: attach,
  };
}

export default defineConfig(({ command, mode }) => ({
  plugins: [
    react(),
    tailwindcss(),
    ...(command === "serve"
      ? [
          localVault(
            loadEnv(mode, process.cwd(), [
              "ADMIN_API_KEY",
              "VAULT_DEMO_PASSWORD",
              "VAULT_SESSION_SECRET",
              "VAULT_BACKEND_URL",
            ]),
          ),
        ]
      : []),
  ],
  server: {
    fs: {
      deny: [
        ".env",
        ".env.*",
        "*.{crt,pem}",
        "**/.git/**",
        "**/.vercel/**",
        "**/server/**",
        "**/api/**",
      ],
    },
  },
}));
