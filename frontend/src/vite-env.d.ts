/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_ADK_API_BASE?: string
  readonly VITE_APP_NAME?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
