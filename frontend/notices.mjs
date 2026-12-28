// Keep notices with the bundled assets even when the JS minifier strips comments.
import { readFile, writeFile } from "node:fs/promises";

const packages = ["react", "react-dom", "scheduler", "loose-envify", "js-tokens",
  "lucide-react", "@fontsource-variable/inter"];
const notices = await Promise.all(packages.map(async (name) => {
  const root = new URL(`./node_modules/${name}/`, import.meta.url);
  const pkg = JSON.parse(await readFile(new URL("package.json", root), "utf8"));
  const license = await readFile(new URL("LICENSE", root), "utf8");
  return `${pkg.name} ${pkg.version}\n\n${license.trim()}\n`;
}));
await writeFile(new URL("./dist/third-party-notices.txt", import.meta.url), notices.join("\n"));
