#!/usr/bin/env node
/**
 * extract-axure-data.mjs
 *
 * Extract structured data from Axure prototypes.
 * Cross-platform support: macOS / Windows / Linux
 * Zero build dependencies: run directly with node
 *
 * Usage:
 *   node extract-axure-data.mjs <url> [options]
 */

import * as vm from 'node:vm';
import * as fs from 'node:fs';
import * as path from 'node:path';
import * as os from 'node:os';
import { fileURLToPath } from 'node:url';
import { execSync } from 'node:child_process';
import { createRequire } from 'node:module';

import {
  buildDefaultPageResourceBaseUrl,
  buildPageUrl,
  normalizeBaseUrl,
  parseAxureRouteContext,
  resolvePageResourceBaseUrl,
} from './routing.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// ============================================================================
// Phase 0: Environment checks & automatic installation (cross-platform)
// ============================================================================

/**
 * Get the Playwright installation directory (cross-platform)
 */
function getRunnerDir() {
  return path.join(agentDataRoot(), 'cache', 'axure-read');
}

const RUNNER_DIR = getRunnerDir();

async function ensureDependencies() {
  const pkgPath = path.join(RUNNER_DIR, 'node_modules', 'playwright');
  if (fs.existsSync(pkgPath)) return;

  console.log('📦 First run, installing Playwright (about 1-2 minutes)...');
  fs.mkdirSync(RUNNER_DIR, { recursive: true });
  fs.writeFileSync(
    path.join(RUNNER_DIR, 'package.json'),
    JSON.stringify({ type: 'module', private: true }, null, 2),
  );

  const env = {
    ...process.env,
    PLAYWRIGHT_DOWNLOAD_HOST:
      process.env.PLAYWRIGHT_DOWNLOAD_HOST || 'https://npmmirror.com/mirrors/playwright',
  };

  // The npm command is npm.cmd on Windows
  const npmCmd = process.platform === 'win32' ? 'npm.cmd' : 'npm';
  const npxCmd = process.platform === 'win32' ? 'npx.cmd' : 'npx';

  try {
    execSync(`${npmCmd} install playwright`, { cwd: RUNNER_DIR, stdio: 'inherit', env });
  } catch {
    console.error('❌ npm install failed; trying the --prefix approach...');
    try {
      execSync(`${npmCmd} install playwright --prefix "${RUNNER_DIR}"`, { stdio: 'inherit', env });
    } catch {
      console.error('❌ Playwright installation failed. Falling back to pure HTTP mode (no screenshots, no theme extraction).');
      console.error('   Manual installation:');
      console.error(`   cd "${RUNNER_DIR}"`);
      console.error(`   ${npmCmd} install playwright`);
      console.error(`   ${npxCmd} playwright install chromium`);
      return;
    }
  }

  console.log('🌐 Installing Chromium...');
  try {
    execSync(`${npxCmd} playwright install chromium`, { cwd: RUNNER_DIR, stdio: 'inherit', env });
  } catch {
    console.warn('⚠️  Chromium installation failed; will try to use the system browser.');
  }

  console.log('✅ Playwright + Chromium installation complete.');
}

const localRequire = createRequire(import.meta.url);
function resolvePlaywright() {
  for (const candidate of [process.env.AXURE_PLAYWRIGHT_PATH, 'playwright', path.join(RUNNER_DIR, 'node_modules', 'playwright')].filter(Boolean)) {
    try { return localRequire(candidate); } catch (e) { if (e.code !== 'MODULE_NOT_FOUND') throw e; }
  }
  return null;
}
function isPlaywrightAvailable() { return !!resolvePlaywright(); }
async function loadPlaywright() { return resolvePlaywright(); }
// ============================================================================
// Pure Node.js parsing layer (no browser dependency)
// ============================================================================

/**
 * Execute Axure's data.js / document.js in a vm sandbox
 */
function evaluateAxureCode(jsCode) {
  const result = {};
  const sandbox = {
    $axure: {
      loadDocument(fn) {
        const data = typeof fn === 'function' ? fn() : fn;
        Object.assign(result, data);
      },
      loadCurrentPage(fn) {
        const data = typeof fn === 'function' ? fn() : fn;
        result.page = data;
      },
    },
    console: { log() {}, warn() {}, error() {} },
  };
  vm.createContext(sandbox);
  vm.runInContext(jsCode, sandbox, { timeout: 5000 });
  return result;
}

async function fetchText(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`HTTP ${response.status}: ${url}`);
  return response.text();
}

async function extractSitemap(baseUrl) {
  const jsCode = await fetchText(new URL('data/document.js', baseUrl).href);
  const axure = evaluateAxureCode(jsCode);
  const sitemap = axure.sitemap?.rootNodes || [];
  const logo = axure.configuration?.logoImagePath || '';

  const pages = [];
  function walk(nodes) {
    if (!nodes) return;
    for (const node of nodes) {
      if (node.children) walk(node.children);
      if (node.type !== 'Folder') pages.push(node);
    }
  }
  walk(sitemap);
  return { sitemap, pages, logo };
}

async function extractPageData(pageResourceBaseUrl, pageName) {
  const jsCode = await fetchText(new URL('data.js', pageResourceBaseUrl).href);
  const axure = evaluateAxureCode(jsCode);
  if (!axure.page) throw new Error(`Failed to parse ${pageName}/data.js: page is empty`);
  const currentPage = axure.page.page || axure.page;

  const imageRegex = /"images\/[^/]+\/[^,]+."/gi;
  const images = (jsCode.match(imageRegex) || [])
    .map((m) => m.replace(/"/g, ''))
    .filter((img) => !/\.(png|jpg|jpeg|gif|svg|webp)-/.test(img));

  return {
    pageId: currentPage.packageId,
    pageName,
    diagram: currentPage.diagram,
    interactionMap: currentPage.interactionMap,
    pageNotes: currentPage.notes,
    widgetNotes: currentPage.annotations,
    objectPaths: axure.objectPaths || axure.page.objectPaths,
    generationDate: axure.generationDate || axure.page.generationDate,
    url: axure.url || axure.page.url,
    jsImages: images,
  };
}

function extractNotes(pageData) {
  const notes = {};
  const idMap = new Map();

  if (pageData.objectPaths) {
    for (const [id, pd] of Object.entries(pageData.objectPaths)) {
      if (pd?.scriptId && pd.scriptId !== id) idMap.set(id, pd.scriptId);
    }
  }
  const opt = (id) => idMap.get(id) || id;

  if (pageData.pageNotes && typeof pageData.pageNotes === 'object') {
    notes['page'] = pageData.pageNotes;
  }
  if (Array.isArray(pageData.widgetNotes)) {
    for (const w of pageData.widgetNotes) {
      if (!w.ownerId) continue;
      const cleaned = {};
      for (const [k, v] of Object.entries(w)) {
        if (!['fn', 'ownerId', 'label'].includes(k)) cleaned[k] = v;
      }
      notes[`id-${opt(w.ownerId)}`] = cleaned;
    }
  } else if (pageData.diagram?.objects) {
    (function walkObj(objs) {
      for (const o of objs) {
        if (o.annotation) notes[`id-${opt(o.id)}`] = o.annotation;
        if (Array.isArray(o.objs)) walkObj(o.objs);
      }
    })(pageData.diagram.objects);
  }
  return notes;
}

/**
 * Download image resources referenced by the Axure page
 */
async function downloadImages(pageResourceBaseUrl, images, outputDir) {
  const imagesDir = path.join(outputDir, 'images');
  fs.mkdirSync(imagesDir, { recursive: true });
  let downloaded = 0;
  for (const imgPath of images) {
    try {
      const imgUrl = new URL(imgPath, pageResourceBaseUrl).href;
      const res = await fetch(imgUrl);
      if (!res.ok) continue;
      const buffer = Buffer.from(await res.arrayBuffer());
      const filename = path.basename(imgPath);
      fs.writeFileSync(path.join(imagesDir, filename), buffer);
      downloaded++;
    } catch { /* skip broken images */ }
  }
  return downloaded;
}

// ============================================================================
// Playwright browser operation layer
// ============================================================================

let _browser = null;

async function getBrowser(playwright, options = {}) {
  if (_browser) return _browser;
  const { headless = true, connectCdp } = options;

  if (connectCdp) {
    console.log(`🔗 Connecting to Chrome: ${connectCdp}`);
    _browser = await playwright.chromium.connectOverCDP(connectCdp);
  } else {
    _browser = await playwright.chromium.launch({
      headless,
      args: [],
    });
  }
  return _browser;
}

async function closeBrowser() {
  if (_browser) { await _browser.close().catch(() => {}); _browser = null; }
}

async function openRenderedPage(playwright, baseUrl, pageName, options = {}) {
  const browser = await getBrowser(playwright, options);
  const context = await browser.newContext({ viewport: { width: 1280, height: 720 } });
  const page = await context.newPage();
  const pageUrl = buildPageUrl(baseUrl, pageName, options.routeContext);
  await page.goto(pageUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.waitForTimeout(3000);
  const notice = page.getByText('知道了', { exact: true });
  if (await notice.count()) await notice.first().click({ timeout: 2000 }).catch(() => {});
  const mainFrame = page.frame('mainFrame');
  if (mainFrame) {
    await mainFrame.waitForLoadState('domcontentloaded');
    await mainFrame.locator('body').waitFor({ state: 'attached', timeout: 15000 });
    await page.waitForTimeout(1000);
  }
  return { context, page, mainFrame, target: mainFrame || page };
}

async function resolveRenderedPageResourceBaseUrl(playwright, baseUrl, pageName, options = {}) {
  const { context, page, mainFrame } = await openRenderedPage(playwright, baseUrl, pageName, options);
  try {
    const fallbackBaseUrl = buildDefaultPageResourceBaseUrl(baseUrl, pageName);
    return resolvePageResourceBaseUrl(
      mainFrame?.url() || page.url(),
      fallbackBaseUrl,
      options.routeContext,
    );
  } finally { await context.close(); }
}

async function captureScreenshot(playwright, baseUrl, pageName, outputPath, options = {}) {
  const { context, page, mainFrame } = await openRenderedPage(playwright, baseUrl, pageName, options);
  try {
    if (mainFrame) {
      const el = await page.$('#mainFrame');
      if (el) { await el.screenshot({ path: outputPath, type: 'png' }); return outputPath; }
    }
    await page.screenshot({ path: outputPath, fullPage: true, type: 'png' });
    return outputPath;
  } finally { await context.close(); }
}

async function extractThemeTokens(playwright, baseUrl, pageName, options = {}) {
  const { context, target } = await openRenderedPage(playwright, baseUrl, pageName, options);
  try {
    return await target.evaluate(() => {
      const bucket = () => new Map();
      const add = (b, v, t) => { if (!v) return; if (!b.has(v)) b.set(v, { count: 0, tags: new Set() }); const i = b.get(v); i.count++; if (t) i.tags.add(t); };
      const clear = (v) => { if (!v) return false; const l = v.trim().toLowerCase(); return l === 'transparent' || l === 'rgba(0, 0, 0, 0)' || l === 'rgba(0,0,0,0)'; };
      const zero = (v) => { if (!v) return false; const t = v.trim(); return t === '0' || t === '0px'; };

      const colors = { bg: bucket(), text: bucket(), border: bucket() };
      const typo = { family: bucket(), style: bucket() };
      const spacing = bucket(), radius = bucket();

      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
      let el = w.currentNode;
      while (el) {
        const tag = el.tagName?.toLowerCase() || '';
        const s = getComputedStyle(el);
        if (s.backgroundColor && !clear(s.backgroundColor)) add(colors.bg, s.backgroundColor, tag);
        if (s.color && !clear(s.color)) add(colors.text, s.color, tag);
        if (s.borderColor && !clear(s.borderColor)) add(colors.border, s.borderColor, tag);
        add(typo.family, s.fontFamily, tag);
        if (s.fontSize && s.fontWeight && s.lineHeight) add(typo.style, `${s.fontSize}|${s.lineHeight}|${s.fontWeight}`, tag);
        if (s.margin && !zero(s.margin)) add(spacing, s.margin, tag);
        if (s.padding && !zero(s.padding)) add(spacing, s.padding, tag);
        if (s.borderRadius && !zero(s.borderRadius)) add(radius, s.borderRadius, tag);
        el = w.nextNode();
      }

      const sort = (b) => [...b.entries()].sort((a, b) => b[1].count - a[1].count).slice(0, 10)
        .map(([v, { count, tags }]) => ({ value: v, count, tags: [...tags] }));
      return {
        colors: { background: sort(colors.bg), text: sort(colors.text), border: sort(colors.border) },
        typography: {
          families: sort(typo.family),
          textStyles: sort(typo.style).map(({ value, count, tags }) => { const [size, lineHeight, weight] = value.split('|'); return { size, lineHeight, weight, count, tags }; }),
        },
        spacing: sort(spacing), radius: sort(radius),
      };
    });
  } finally { await context.close(); }
}

async function extractMarkdown(playwright, baseUrl, pageName, options = {}) {
  const { context, page, mainFrame } = await openRenderedPage(playwright, baseUrl, pageName, options);
  try {
    if (!mainFrame) return await page.evaluate(() => document.body?.innerText || '');

    return await mainFrame.evaluate(() => {
      function toMd(el) {
        const lines = [];
        for (const child of el.childNodes) {
          if (child.nodeType === Node.TEXT_NODE) { const t = child.textContent?.trim(); if (t) lines.push(t); }
          else if (child.nodeType === Node.ELEMENT_NODE) {
            const tag = child.tagName?.toLowerCase();
            const s = getComputedStyle(child);
            if (s.display === 'none' || s.visibility === 'hidden') continue;
            if (['script', 'style', 'noscript'].includes(tag)) continue;
            const text = child.innerText?.trim(); if (!text) continue;
            const fs = parseFloat(s.fontSize);
            const fw = parseInt(s.fontWeight) || (s.fontWeight === 'bold' ? 700 : 400);
            if (fs >= 24 && fw >= 600) lines.push(`\n## ${text}\n`);
            else if (fs >= 18 && fw >= 600) lines.push(`\n### ${text}\n`);
            else if (child.children.length === 0) lines.push(text);
            else { const sub = toMd(child); if (sub) lines.push(sub); }
          }
        }
        return lines.join('\n');
      }
      return toMd(document.body);
    });
  } finally { await context.close(); }
}

// ============================================================================
// CLI
// ============================================================================

function agentDataRoot() {
  return path.resolve(process.env.AGENT_DATA_HOME || path.join(os.homedir(), 'agent-data'));
}

function parseArgs(argv) {
  const args = {
    url: null, output: path.join(agentDataRoot(), 'data', 'axure-read', 'output', 'axure-export'), pages: [], all: false,
    advanced: false, screenshot: true, headless: true,
    connectCdp: null, verbose: false, help: false,
  };
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--help' || a === '-h') args.help = true;
    else if (a === '-o' || a === '--output') args.output = argv[++i];
    else if (a === '--pages') args.pages = argv[++i]?.split(',').map(s => s.trim()) || [];
    else if (a === '--all') args.all = true;
    else if (a === '--advanced') args.advanced = true;
    else if (a === '--no-screenshot') args.screenshot = false;
    else if (a === '--no-headless') args.headless = false;
    else if (a === '--connect-cdp') args.connectCdp = argv[++i];
    else if (a === '--verbose') args.verbose = true;
    else if (!a.startsWith('-') && !args.url) args.url = a;
  }
  return args;
}

/**
 * Get the command to launch Chrome with a debugging port (cross-platform)
 */
function getChromeDebugCommand() {
  switch (process.platform) {
    case 'darwin':
      return '/Applications/Google\\ Chrome.app/Contents/MacOS/Google\\ Chrome --remote-debugging-port=9222';
    case 'win32':
      return 'start chrome --remote-debugging-port=9222';
    default:
      return 'google-chrome --remote-debugging-port=9222';
  }
}

function showHelp() {
  console.log(`
Axure prototype data extraction tool

Usage:
  node extract-axure-data.mjs <url> [options]

Data levels:
  (default)       Screenshot + design theme tokens
  --advanced   Append interaction data, component annotations, and page text

Options:
  -o, --output DIR    Output directory (default: $AGENT_DATA_HOME/data/axure-read/output/axure-export)
  --pages P1,P2       Extract only the specified pages (comma-separated)
  --all               Extract all pages
  --advanced          Additionally extract interactions, annotations, and text
  --no-screenshot     Skip screenshots
  --no-headless       Show the browser window
  --connect-cdp URL   Connect to a running Chrome (reuse login state)
  --verbose           Verbose logging
  -h, --help          Show help

Examples:
  # Extract screenshots + themes
  node extract-axure-data.mjs http://localhost:8080/ --all

  # Extract all data
  node extract-axure-data.mjs http://localhost:8080/ --all --advanced

  # Connect to a logged-in Chrome
  # First start Chrome: ${getChromeDebugCommand()}
  node extract-axure-data.mjs https://example.com/axure --connect-cdp http://localhost:9222
`);
}

async function main() {
  const args = parseArgs(process.argv);
  if (args.help) { showHelp(); process.exit(0); }
  if (!args.url) { console.error('❌ Please provide an Axure prototype URL'); showHelp(); process.exit(1); }

  const routeContext = parseAxureRouteContext(args.url);
  const baseUrl = normalizeBaseUrl(args.url);
  const outputDir = path.resolve(args.output);
  const log = args.verbose ? console.log.bind(console) : () => {};
  const mode = args.advanced ? 'advanced' : 'basic';

  console.log(`🚀 Axure data extraction (${mode} conversion)`);
  console.log(`   URL: ${baseUrl}`);
  console.log(`   Output: ${outputDir}`);

  // Dependencies are managed by the caller; do not install implicitly.
  let playwright = null;
  if (isPlaywrightAvailable()) {
    playwright = await loadPlaywright();
    log('✅ Playwright loaded');
  } else {
    console.warn('⚠️  Playwright unavailable; skipping screenshot and theme extraction');
  }

  fs.mkdirSync(outputDir, { recursive: true });

  // ── Sitemap (pure Node.js) ────────────────────────────
  console.log('\n📄 Extracting sitemap...');
  let sitemapData;
  try {
    sitemapData = await extractSitemap(baseUrl);
    fs.writeFileSync(path.join(outputDir, 'sitemap.json'), JSON.stringify(sitemapData, null, 2));
    console.log(`   ✅ ${sitemapData.pages.length} pages → sitemap.json`);
  } catch (e) {
    console.error(`   ❌ Sitemap extraction failed: ${e.message}`);
    process.exit(1);
  }

  // Page list
  let pagesToProcess = [];
  if (args.all) pagesToProcess = sitemapData.pages;
  else if (args.pages.length > 0) {
    pagesToProcess = sitemapData.pages.filter(p => {
      const name = (p.pageName || p.url || '').replace('.html', '');
      return args.pages.includes(name);
    });
  } else if (sitemapData.pages.length > 0) {
    pagesToProcess = [sitemapData.pages[0]];
  }

  if (pagesToProcess.length === 0) { console.log('   ⚠️  No pages to process'); process.exit(0); }

  console.log(`\n📑 ${mode} conversion: ${pagesToProcess.length} pages\n`);

  const browserOpts = { headless: args.headless, connectCdp: args.connectCdp };

  for (const pg of pagesToProcess) {
    const pageName = (pg.url || pg.pageName || '').replace('.html', '');
    const pageDir = path.join(outputDir, 'pages', pageName);
    fs.mkdirSync(pageDir, { recursive: true });

    console.log(`📖 ${pageName}`);
    const pageOpts = { ...browserOpts, routeContext };

    // ── Screenshot + theme (default) ──────────────────────────
    if (playwright) {
      if (args.screenshot) {
        try {
          await captureScreenshot(playwright, baseUrl, pageName, path.join(pageDir, 'screenshot.png'), pageOpts);
          console.log(`   ✅ Screenshot → screenshot.png`);
        } catch (e) { console.error(`   ❌ Screenshot failed: ${e.message}`); }
      }
      try {
        const tokens = await extractThemeTokens(playwright, baseUrl, pageName, pageOpts);
        fs.writeFileSync(path.join(pageDir, 'theme.json'), JSON.stringify(tokens, null, 2));
        console.log(`   ✅ Theme → theme.json`);
      } catch (e) { console.error(`   ❌ Theme extraction failed: ${e.message}`); }
    } else {
      console.log(`   ⏭️  Skipping screenshot and theme (Playwright unavailable)`);
    }

    // ── Interactions + annotations + text (--advanced) ─────────────
    if (args.advanced) {
      let pageData = null;
      let pageResourceBaseUrl = buildDefaultPageResourceBaseUrl(baseUrl, pageName);
      try {
        if (playwright) {
          try { pageResourceBaseUrl = await resolveRenderedPageResourceBaseUrl(playwright, baseUrl, pageName, pageOpts); } catch (e) { log("Rendered resource resolution failed: " + e.message); }
          log(`   ✅ Page resource path: ${pageResourceBaseUrl}`);
        }
        try { pageData = await extractPageData(pageResourceBaseUrl, pageName); } catch (e) {
          const fallback = buildDefaultPageResourceBaseUrl(baseUrl, pageName);
          if (pageResourceBaseUrl === fallback) throw e;
          pageResourceBaseUrl = fallback;
          pageData = await extractPageData(fallback, pageName);
        }
        fs.writeFileSync(path.join(pageDir, 'data.json'), JSON.stringify(pageData, null, 2));
        log(`   ✅ Page data → data.json`);

        const notes = extractNotes(pageData);
        if (Object.keys(notes).length > 0) {
          fs.writeFileSync(path.join(pageDir, 'notes.json'), JSON.stringify(notes, null, 2));
          console.log(`   ✅ Annotations → notes.json (${Object.keys(notes).length} entries)`);
        }
        if (pageData.interactionMap) {
          fs.writeFileSync(path.join(pageDir, 'interactions.json'), JSON.stringify(pageData.interactionMap, null, 2));
          console.log(`   ✅ Interactions → interactions.json`);
        }
      } catch (e) { console.error(`   ❌ Page data extraction failed: ${e.message}`); }

      // Download referenced images
      if (pageData?.jsImages?.length > 0) {
        try {
          const count = await downloadImages(pageResourceBaseUrl, pageData.jsImages, pageDir);
          if (count > 0) console.log(`   ✅ Images → images/ (${count} files)`);
        } catch (e) { console.error(`   ❌ Image download failed: ${e.message}`); }
      }

      if (playwright) {
        try {
          const md = await extractMarkdown(playwright, baseUrl, pageName, pageOpts);
          if (md) {
            fs.writeFileSync(path.join(pageDir, 'content.md'), md);
            console.log(`   ✅ Text → content.md (${md.length} characters)`);
          }
        } catch (e) { console.error(`   ❌ Text extraction failed: ${e.message}`); }
      }
    }
  }

  await closeBrowser();

  console.log(`\n${'═'.repeat(50)}`);
  console.log(`✅ ${mode} conversion complete!`);
  console.log(`   Output directory: ${outputDir}`);

  if (!args.advanced) {
    console.log(`\n💡 Screenshots and design themes have been extracted.`);
    console.log(`   To add interaction and annotation data, rerun with the --advanced flag.`);
  }
}

main().catch((e) => {
  console.error('❌ Fatal error:', e);
  closeBrowser().then(() => process.exit(1));
});
