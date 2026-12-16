// Render the saved final PPTX after importing it, without rewriting the deck.
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const { FileBlob, PresentationFile }=await import(pathToFileURL(path.join(process.env.RUNTIME_NODE_MODULES,'@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const deck=await PresentationFile.importPptx(await FileBlob.load(path.join(root,'deliverables/release_english_20261216/Constrained_Tree_English_Final.pptx')));
const out=path.join(root,'deliverables/release_english_20261216/build/final_slides');
await fs.mkdir(out,{recursive:true});
for(const [i,slide] of deck.slides.items.entries()) {
  const png=await deck.export({slide,format:'png',scale:1});
  await fs.writeFile(path.join(out,`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await png.arrayBuffer()));
}
console.log(`Rendered ${deck.slides.items.length} slides from the saved final PPTX`);


