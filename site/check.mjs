// SPDX-License-Identifier: MIT
// Check the links readers and crawlers actually get from the static HTML.
import assert from 'node:assert/strict';
import { existsSync, readdirSync } from 'node:fs';
import { read } from './content.mjs';

const root = 'https://bloodscore.org';
const urls = [...read('sitemap.xml').matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]);
const files = readdirSync(new URL('.', import.meta.url), {recursive:true});
assert.deepEqual(urls.slice().sort(), files.filter(f => f.endsWith('index.html')).map(f => root + '/' + f.slice(0,-10)).sort());
assert(read('robots.txt').includes('Sitemap: ' + root + '/sitemap.xml'));
const summary = read('llms.txt');
const visited = new Set([root + '/']);
const titles = new Set();
const page = url => read(new URL(url).pathname.slice(1) + 'index.html');
for (const url of visited) {
  const html = page(url);
  assert(summary.includes('(' + url + ')'), url);
  assert.equal(html.match(/<h1>/g)?.length, 1, url);
  const title = html.match(/<title>(.+?)<\/title>/)[1];
  assert(!titles.has(title), title);
  titles.add(title);
  for (const tag of [`rel="canonical" href="${url}"`, `property="og:url" content="${url}"`,
    `property="og:title" content="${title}"`, `name="twitter:title" content="${title}"`]) {
    assert(html.includes(tag), url + ' needs ' + tag);
  }
  for (const [,ref] of html.matchAll(/(?:href|src)="([^"]+)"/g)) {
    const target = new URL(ref, url);
    if (target.origin !== root) continue;
    assert(existsSync(new URL('.' + target.pathname, import.meta.url)), url + ' → ' + ref);
    if (target.pathname.endsWith('/')) visited.add(root + target.pathname);
  }
  const lang = html.match(/<html lang="(.*?)">/)[1];
  const translations = [...html.matchAll(/rel="alternate" hreflang="(.*?)" href="(.*?)"/g)];
  if (lang === 'id' || translations.length) {
    assert.deepEqual(translations.map(m => m[1]), ['en','id','x-default']);
    for (const [,locale,target] of translations) {
      const other = page(target);
      assert(other.includes(`<html lang="${locale === 'x-default' ? 'en' : locale}">`));
      assert(other.includes(`rel="alternate" hreflang="${lang}" href="${url}"`));
    }
  }
  const graph = JSON.parse(html.match(/<script type="application\/ld\+json">(.*?)<\/script>/s)[1])['@graph'];
  if (url === root + '/') {
    assert.deepEqual(graph.map(item => item['@type']), ['Organization','WebSite','SoftwareApplication']);
  } else {
    assert(!html.includes('<script src='));
    const [item] = graph;
    const steps = [...html.matchAll(/<section id="(step-\d+)">/g)].map(m => url + '#' + m[1]);
    assert.equal(item.url, url);
    if (steps.length) {
      assert.equal(item['@type'], 'HowTo');
      assert.deepEqual(item.step.map(s => s.url), steps);
    }
    if (url === root + '/faq/') {
      assert.equal(item['@type'], 'FAQPage');
      assert.equal(item.mainEntity.length, html.match(/<h3>/g).length);
    }
  }
}
assert.deepEqual(visited, new Set(urls));
console.log(visited.size + ' linked pages checked');
