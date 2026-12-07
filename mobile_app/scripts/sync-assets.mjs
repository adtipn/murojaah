import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const mobileRoot = path.resolve(__dirname, '..');
const sourceAssets = path.resolve(mobileRoot, '..', 'murojaah_app', 'assets');
const targetAssets = path.resolve(mobileRoot, 'public', 'assets');

const ITEMS_TO_SYNC = [
  { rel: 'data_surat.json', required: true },
  { rel: 'fonts', required: true },
  { rel: 'audio', required: false },
];

function needsCopy(srcFile, dstFile) {
  if (!fs.existsSync(dstFile)) return true;
  const srcStat = fs.statSync(srcFile);
  const dstStat = fs.statSync(dstFile);
  return srcStat.size !== dstStat.size || srcStat.mtimeMs > dstStat.mtimeMs;
}

function syncFile(srcFile, dstFile, stats) {
  fs.mkdirSync(path.dirname(dstFile), { recursive: true });
  if (needsCopy(srcFile, dstFile)) {
    fs.copyFileSync(srcFile, dstFile);
    stats.copied += 1;
  } else {
    stats.skipped += 1;
  }
}

function syncDir(srcDir, dstDir, stats) {
  fs.mkdirSync(dstDir, { recursive: true });
  const entries = fs.readdirSync(srcDir, { withFileTypes: true });
  const activeNames = new Set(entries.map((entry) => entry.name));

  for (const entry of entries) {
    const srcPath = path.join(srcDir, entry.name);
    const dstPath = path.join(dstDir, entry.name);
    if (entry.isDirectory()) {
      syncDir(srcPath, dstPath, stats);
    } else if (entry.isFile()) {
      syncFile(srcPath, dstPath, stats);
    }
  }

  for (const existing of fs.readdirSync(dstDir, { withFileTypes: true })) {
    if (!activeNames.has(existing.name)) {
      fs.rmSync(path.join(dstDir, existing.name), { recursive: true, force: true });
      stats.removed += 1;
    }
  }
}

function main() {
  if (!fs.existsSync(sourceAssets)) {
    if (fs.existsSync(path.join(targetAssets, 'data_surat.json'))) {
      console.log('[sync-assets] Source murojaah_app/assets not found; keeping existing public/assets.');
      return;
    }
    console.error(`[sync-assets] Missing source assets directory: ${sourceAssets}`);
    process.exit(1);
  }

  const stats = { copied: 0, skipped: 0, removed: 0 };

  for (const item of ITEMS_TO_SYNC) {
    const src = path.join(sourceAssets, item.rel);
    const dst = path.join(targetAssets, item.rel);
    if (!fs.existsSync(src)) {
      if (item.required) {
        console.error(`[sync-assets] Required asset missing: ${src}`);
        process.exit(1);
      }
      continue;
    }
    const stat = fs.statSync(src);
    if (stat.isDirectory()) {
      syncDir(src, dst, stats);
    } else {
      syncFile(src, dst, stats);
    }
  }

  console.log(
    `[sync-assets] Synced murojaah_app/assets -> mobile_app/public/assets ` +
      `(copied: ${stats.copied}, unchanged: ${stats.skipped}, removed: ${stats.removed})`
  );
}

main();
