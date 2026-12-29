// Next's file tracer records the .node binding but not the dynamically linked
// ONNX Runtime shared library. Copy exactly the installed native target for
// each traced ORT version (both direct and optional transformer dependency).
import { readdir, stat, cp, mkdir } from "node:fs/promises";
import path from "node:path";
const root=process.cwd();
const packages=path.join(root,".next/standalone/node_modules/.pnpm");
const sourcePackages=path.join(root,"node_modules/.pnpm");
const names=(await readdir(packages)).filter(n=>n.startsWith("onnxruntime-node@"));
if (names.length===0) throw Error("No ONNX Runtime package traced");
for (const name of names) {
  const subtree=path.join("node_modules","onnxruntime-node","bin","napi-v6",process.platform,process.arch);
  const src=path.join(sourcePackages,name,subtree), dst=path.join(packages,name,subtree);
  if (!(await stat(src)).isDirectory()) throw Error("ONNX native target missing: "+name);
  await mkdir(dst,{recursive:true});
  await cp(src,dst,{recursive:true,force:true});
  console.log("Native runtime packaged:",name,process.platform,process.arch);
}
