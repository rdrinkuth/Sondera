/// <reference types="vite/client" />

// Variables from frontend/.env. Anything prefixed VITE_ is baked into the public
// JavaScript bundle, so these must never hold secrets.
interface ImportMetaEnv {
  readonly VITE_API_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
