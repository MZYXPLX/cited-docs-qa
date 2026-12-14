// Writes lib/api/types.ts from the back end's OpenAPI schema (`npm run gen:api`).
// With --check, writes nothing and fails when the file is out of date, as CI does.
// Needs uv and the back end's code beside this folder; no database and no keys.

import { execFileSync } from "node:child_process";
import { readFile, writeFile } from "node:fs/promises";
import openapiTS, { astToString } from "openapi-typescript";

const backend = new URL("../../backend/", import.meta.url);
const target = new URL("../lib/api/types.ts", import.meta.url);

const HEADER = `// Generated from the back end's OpenAPI schema by \`npm run gen:api\`. Do not edit.
// Change backend/app/schemas.py and generate again.

`;

const schema = JSON.parse(
  execFileSync("uv", ["run", "--quiet", "python", "-m", "app.openapi"], {
    cwd: backend,
    encoding: "utf8",
    maxBuffer: 16 * 1024 * 1024,
  }),
);
const ast = await openapiTS(schema, { rootTypes: true, rootTypesNoSchemaPrefix: true });
const generated = HEADER + astToString(ast);

// Git may check the file out with Windows line endings.
const unixLines = (text) => text.replaceAll("\r\n", "\n");

if (process.argv.includes("--check")) {
  const current = await readFile(target, "utf8");
  if (unixLines(current) !== unixLines(generated)) {
    console.error("lib/api/types.ts is out of date with the API. Run: npm run gen:api");
    process.exit(1);
  }
  console.log("lib/api/types.ts matches the API.");
} else {
  await writeFile(target, generated, "utf8");
  console.log("Wrote lib/api/types.ts.");
}
