#!/usr/bin/env node
"use strict";

const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const out = path.join(root, "public");

const files = [
  "index.html",
  "about.html",
  "methodology.html",
  "adam-hochfelder.html",
  "sources.html",
  "api.html",
  "embed.html",
  "feed.xml",
  "manifest.webmanifest",
  "icon-192.png",
  "icon-512.png",
  "apple-touch-icon.png",
  "favicon.svg",
  "logo.png",
  "og.jpg",
  "robots.txt",
  "sitemap.xml",
  "441d70e1966b39ed68491cc768e23667.txt",
];
const dirs = ["css", "js", "data"];

fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(out, { recursive: true });

for (const file of files) {
  fs.copyFileSync(path.join(root, file), path.join(out, file));
}
for (const dir of dirs) {
  fs.cpSync(path.join(root, dir), path.join(out, dir), { recursive: true });
}

if (!fs.existsSync(path.join(out, "index.html"))) {
  console.error("public/index.html was not written");
  process.exit(1);
}

console.log("wrote public/");
