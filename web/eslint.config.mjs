// Contract names live only in the generated lib/api-types.ts (AD-3). No
// eslint-config-next: this config exists for the contract rule alone.
import tseslint from "typescript-eslint";

const CONTRACT_NAME = String.raw`/^(AskRequest|AskEvent\w*|Citation|Part|Usage)$/`;
// esquery regexes cannot contain a literal slash, so "." stands in for it.
const API_TYPES_SOURCE =
  String.raw`/^(@.lib.api-types|\..api-types|(\.{1,2}.)+([\w.-]+.)*lib.api-types)$/`;

const message =
  "Contract types are generated: import them from '@/lib/api-types' instead of declaring or re-exporting them.";

const restricted = [
  "TSInterfaceDeclaration",
  "TSTypeAliasDeclaration",
  "TSEnumDeclaration",
  "ClassDeclaration",
  "ClassExpression",
].map((node) => ({ selector: `${node}[id.name=${CONTRACT_NAME}]`, message }));

restricted.push(
  {
    selector: `ImportDeclaration:not([source.value=${API_TYPES_SOURCE}]) > ImportSpecifier[imported.name=${CONTRACT_NAME}]`,
    message,
  },
  {
    selector: `ImportDeclaration:not([source.value=${API_TYPES_SOURCE}]) > ImportSpecifier[local.name=${CONTRACT_NAME}]`,
    message,
  },
  {
    selector: `ImportDeclaration:not([source.value=${API_TYPES_SOURCE}]) > ImportDefaultSpecifier[local.name=${CONTRACT_NAME}]`,
    message,
  },
  {
    selector: `ImportDeclaration:not([source.value=${API_TYPES_SOURCE}]) > ImportNamespaceSpecifier[local.name=${CONTRACT_NAME}]`,
    message,
  },
  {
    selector: `ExportNamedDeclaration[source]:not([source.value=${API_TYPES_SOURCE}]) > ExportSpecifier[exported.name=${CONTRACT_NAME}]`,
    message,
  },
  {
    selector: `ExportNamedDeclaration[source]:not([source.value=${API_TYPES_SOURCE}]) > ExportSpecifier[local.name=${CONTRACT_NAME}]`,
    message,
  },
  {
    selector: `ExportAllDeclaration:not([source.value=${API_TYPES_SOURCE}])`,
    message:
      "'export * from' hides which names are re-exported; re-export contract types only from '@/lib/api-types'.",
  },
);

export default [
  { ignores: ["lib/api-types.ts", ".next/**", "node_modules/**"] },
  {
    files: ["**/*.{ts,tsx,mts}"],
    languageOptions: { parser: tseslint.parser },
    rules: { "no-restricted-syntax": ["error", ...restricted] },
  },
];
