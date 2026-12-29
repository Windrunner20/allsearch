// Node 24+. Exercise the extension without launching a model or a Pi process.
import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import { mkdtemp, mkdir, writeFile, utimes, readdir, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

const stubs = {
  "@earendil-works/pi-coding-agent": "export const formatSize=String",
  "@earendil-works/pi-ai": "export const StringEnum=x=>x",
  typebox: "export const Type=new Proxy({}, {get:()=>x=>x})",
};
registerHooks({
  resolve(specifier, context, next) {
    if (!(specifier in stubs)) return next(specifier, context);
    return { shortCircuit: true, url: "data:text/javascript," + encodeURIComponent(stubs[specifier]) };
  }
});
const state = await mkdtemp(join(tmpdir(), "allsearch-test-"));
process.env.XDG_STATE_HOME = state;
process.env.LOCALAPPDATA = state;
try {
  const { default: register } = await import("../../integrations/pi/index.ts");
  const tools = {}, events = {};
  let calls = 0;
  register({
    registerTool: tool => tools[tool.name] = tool,
    registerCommand: () => {},
    on: (event, fn) => events[event] = fn,
    exec: async () => {
      if (++calls < 4) throw new Error("synthetic cancellation");
      return {code:0,stdout:JSON.stringify({ok:true, digest:"ok"})};
    }
  });
  const base = join(state, "allsearch", "pi-artifacts");
  for (const name of ["run-aaaaaaaa", "run-bbbbbbbb", "run-cccccccc", "run-dddddddd"]) {
    const dir = join(base,name);
    await mkdir(dir,{recursive:true});
    if (name !== "run-aaaaaaaa") {
      await writeFile(join(dir, ".owner"), name==="run-bbbbbbbb" ? String(process.pid) : "2147483647");
    }
    await writeFile(join(dir, name==="run-cccccccc" ? "foreign.json":"search.json"),"{}");
    await utimes(dir,1000,1000);
  }
  await events.session_start();
  assert.deepEqual((await readdir(base)).sort(),["run-aaaaaaaa","run-bbbbbbbb","run-cccccccc"]);
  const search = () => tools.allsearch_search.execute("1",{query:"test"},null,null,{});
  for(let i=0;i<3;i++) await assert.rejects(search,/synthetic cancellation/);
  assert.equal((await search()).details.contextBudgetBytes,8192);
} finally {
  await rm(state,{recursive:true,force:true});
}
