import js from "@eslint/js"
import ts from "typescript-eslint"

export default [
  { ignores: ["dist/**", "playwright-report/**", "test-results/**", "src/schema.d.ts"] },
  js.configs.recommended,
  ...ts.configs.recommended,
]
