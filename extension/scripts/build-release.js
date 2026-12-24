import { mkdir, readdir, readFile, rm, stat, writeFile, copyFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const dist = path.join(root, "dist");

const sharedFiles = [
  "popup.html",
  "dashboard.html",
  "css/styles.css",
  "js/api-adapter.js",
  "js/dashboard.js",
  "js/i18n.js",
  "js/models.js",
  "js/popup.js",
  "js/storage.js",
];

const crcTable = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n += 1) {
    let c = n;
    for (let k = 0; k < 8; k += 1) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(data) {
  let crc = 0xffffffff;
  for (const byte of data) crc = crcTable[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}
await rm(dist, { recursive: true, force: true });
await mkdir(dist, { recursive: true });

async function buildPackage(name, manifestSource) {
  const folder = path.join(dist, name);
  await mkdir(folder, { recursive: true });
  await copyFile(path.join(root, manifestSource), path.join(folder, "manifest.json"));
  for (const file of sharedFiles) {
    const source = path.join(root, file);
    const destination = path.join(folder, file);
    await mkdir(path.dirname(destination), { recursive: true });
    await copyFile(source, destination);
  }
  await createZip(folder, path.join(dist, `${name}.zip`));
  return folder;
}

await buildPackage("repository-guardian-chromium", "manifest.json");
await buildPackage("repository-guardian-firefox", "manifests/manifest.firefox.json");

console.log("Built:");
console.log("- dist/repository-guardian-chromium.zip");
console.log("- dist/repository-guardian-firefox.zip");

async function createZip(folder, output) {
  const entries = [];
  await collectFiles(folder, folder, entries);
  entries.sort((a, b) => a.name.localeCompare(b.name));

  const localParts = [];
  const centralParts = [];
  let offset = 0;

  for (const entry of entries) {
    const nameBytes = Buffer.from(entry.name, "utf8");
    const data = await readFile(entry.fullPath);
    const crc = crc32(data);
    const localHeader = Buffer.alloc(30);
    localHeader.writeUInt32LE(0x04034b50, 0);
    localHeader.writeUInt16LE(20, 4);
    localHeader.writeUInt16LE(0x0800, 6);
    localHeader.writeUInt16LE(0, 8);
    localHeader.writeUInt16LE(0, 10);
    localHeader.writeUInt16LE(0, 12);
    localHeader.writeUInt32LE(crc, 14);
    localHeader.writeUInt32LE(data.length, 18);
    localHeader.writeUInt32LE(data.length, 22);
    localHeader.writeUInt16LE(nameBytes.length, 26);
    localHeader.writeUInt16LE(0, 28);

    const localRecord = Buffer.concat([localHeader, nameBytes, data]);
    localParts.push(localRecord);

    const centralHeader = Buffer.alloc(46);
    centralHeader.writeUInt32LE(0x02014b50, 0);
    centralHeader.writeUInt16LE(20, 4);
    centralHeader.writeUInt16LE(20, 6);
    centralHeader.writeUInt16LE(0x0800, 8);
    centralHeader.writeUInt16LE(0, 10);
    centralHeader.writeUInt16LE(0, 12);
    centralHeader.writeUInt16LE(0, 14);
    centralHeader.writeUInt32LE(crc, 16);
    centralHeader.writeUInt32LE(data.length, 20);
    centralHeader.writeUInt32LE(data.length, 24);
    centralHeader.writeUInt16LE(nameBytes.length, 28);
    centralHeader.writeUInt16LE(0, 32);
    centralHeader.writeUInt16LE(0, 34);
    centralHeader.writeUInt16LE(0, 36);
    centralHeader.writeUInt16LE(0, 38);
    centralHeader.writeUInt32LE(0, 40);
    centralHeader.writeUInt32LE(offset, 42);
    centralParts.push(Buffer.concat([centralHeader, nameBytes]));

    offset += localRecord.length;
  }

  const centralDirectory = Buffer.concat(centralParts);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(0, 4);
  end.writeUInt16LE(0, 6);
  end.writeUInt16LE(entries.length, 8);
  end.writeUInt16LE(entries.length, 10);
  end.writeUInt32LE(centralDirectory.length, 12);
  end.writeUInt32LE(offset, 16);
  end.writeUInt16LE(0, 20);

  await writeFile(output, Buffer.concat([...localParts, centralDirectory, end]));
}

async function collectFiles(directory, rootFolder, entries) {
  const names = await readdir(directory);
  for (const name of names) {
    const fullPath = path.join(directory, name);
    const info = await stat(fullPath);
    if (info.isDirectory()) {
      await collectFiles(fullPath, rootFolder, entries);
    } else {
      entries.push({
        fullPath,
        name: path.relative(rootFolder, fullPath).split(path.sep).join("/"),
      });
    }
  }
}

