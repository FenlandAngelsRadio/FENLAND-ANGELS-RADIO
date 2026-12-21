import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SITE = 'https://fenlandangelsradio.co.uk';
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const validDate = value => typeof value === 'string' && /T.*(?:Z|[+-]\d\d:\d\d)$/.test(value) && Number.isFinite(Date.parse(value));
const basis = new Set(['supplied_press_release','public_document','direct_interview','far_reporting','licensed_material']);
function requireValue(ok, message) { if (!ok) throw new Error(message); }
function safeUrl(value) {
  const u = new URL(value);
  requireValue(u.protocol === 'https:', 'Evidence and image URLs must use HTTPS');
  return u;
}
export function validate(stories, now) {
  requireValue(Array.isArray(stories), 'stories must be an array');
  const ids = new Set(), slugs = new Set();
  for (const s of stories) {
    requireValue(/^[a-z0-9-]+$/.test(s.id || ''), 'Invalid story ID');
    requireValue(/^[a-z0-9-]+$/.test(s.slug || ''), 'Invalid story slug');
    requireValue(!ids.has(s.id) && !slugs.has(s.slug), 'Duplicate ID or slug');
    ids.add(s.id); slugs.add(s.slug);
    requireValue(['draft','reviewed','published','withdrawn'].includes(s.status), 'Invalid status');
    if (s.status !== 'published') continue;
    requireValue(s.review?.approved === true && s.review.record?.trim(), 'Publication needs an approval record');
    requireValue(s.headline?.trim() && s.summary?.trim() && s.author?.trim(), 'Missing headline, summary or author');
    requireValue(Array.isArray(s.body) && s.body.length && s.body.every(p => typeof p === 'string' && p.trim()), 'Missing article body');
    requireValue(validDate(s.published) && Date.parse(s.published) <= now, 'Invalid or future publication');
    if (s.source_published) requireValue(validDate(s.source_published) && Date.parse(s.source_published) <= now, 'Invalid source date');
    requireValue(Array.isArray(s.sources) && s.sources.length, 'Missing source evidence');
    for (const source of s.sources) {
      requireValue(source.name?.trim() && basis.has(source.basis) && source.evidence?.trim(), 'Missing permitted source basis/evidence');
      const u = safeUrl(source.url);
      requireValue(!/(^|\.)(lynnnews\.co\.uk|fenlandcitizen\.co\.uk|news\.google\.com)$/.test(u.hostname), 'Newspaper and Google aggregation sources excluded from publication');
    }
    requireValue(s.channels && ['website','rss','radio'].every(k => typeof s.channels[k] === 'boolean'), 'Explicit channel choices required');
    requireValue(!s.channels.rss || s.channels.website, 'RSS requires a public FAR article');
    if (s.channels.radio) requireValue(s.radio_brief?.trim(), 'Separate radio script required');
    requireValue(Array.isArray(s.attributions) && s.attributions.every(a => a.text?.trim()), 'Attribution requirements must be recorded');
    for (const a of s.attributions) { if (a.url) safeUrl(a.url); }
    if (s.image?.url) {
      safeUrl(s.image.url);
      requireValue(s.image.credit?.trim() && s.image.alt?.trim() && ['owned','written_permission','licensed'].includes(s.image.basis) && s.image.evidence?.trim(), 'Image rights evidence, credit and alt text required');
    }
  }
}
export function current(stories, now) {
  const eligible = stories.filter(s => {const age = now - Date.parse(s.published); return age >= 0 && age <= 48*3600000;});
  const recent = eligible.filter(s => now - Date.parse(s.published) <= 24*3600000);
  return recent.length ? recent : eligible;
}
function articlePage(s) {
  const url = SITE + '/news/' + s.slug + '.html';
  const schema = JSON.stringify({'@context':'https://schema.org','@type':'NewsArticle',headline:s.headline,datePublished:s.published,author:{'@type':'Organization',name:s.author},publisher:{'@type':'Organization',name:'Fenland Angels Radio'},mainEntityOfPage:url}).replace(/</g,'\\u003c');
  return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(s.headline)+' | Fenland Angels Radio</title><meta name="description" content="'+esc(s.summary)+'"><link rel="canonical" href="'+url+'"><link rel="stylesheet" href="../style.css"><link rel="stylesheet" href="../site-nav.css?v=5"><script type="application/ld+json">'+schema+'</script></head><body><main style="max-width:850px;margin:40px auto;padding:24px;line-height:1.7"><a href="../news.html">← FAR News</a><article><h1>'+esc(s.headline)+'</h1><p>'+esc(s.author)+' · <time datetime="'+esc(s.published)+'">'+esc(new Date(s.published).toLocaleDateString('en-GB',{timeZone:'Europe/London'}))+'</time></p>'+(s.image?.url?'<figure><img src="'+esc(s.image.url)+'" alt="'+esc(s.image.alt)+'" style="max-width:100%;height:auto"><figcaption>'+esc(s.image.credit)+'</figcaption></figure>':'')+s.body.map(p=>'<p>'+esc(p)+'</p>').join('')+s.attributions.map(a=>'<p>'+esc(a.text)+(a.url?' <a href="'+esc(a.url)+'" rel="noopener">Licence information</a>':'')+'</p>').join('')+'<p>For corrections, contact <a href="mailto:fenlandangelsradio@gmail.com">fenlandangelsradio@gmail.com</a>.</p></article></main></body></html>';
}
export function build(root, now = Date.now()) {
  const input = JSON.parse(fs.readFileSync(path.join(root,'newsroom/stories.json'),'utf8'));
  validate(input.stories, now); // Validate everything before changing any output.
  const published = input.stories.filter(s=>s.status==='published' && now-Date.parse(s.published)<30*86400000).sort((a,b)=>Date.parse(b.published)-Date.parse(a.published));
  const web = published.filter(s=>s.channels.website);
  const data = {updated_at:new Date(now).toISOString(),editorial_mode:'reviewed_far_reporting',stories:web.map(s=>({
    id:s.id,headline:s.headline,brief:s.summary,article_url:SITE+'/news/'+s.slug+'.html',
    original_url:SITE+'/news/'+s.slug+'.html',source:s.author,published:s.published,source_published:s.source_published||null,
    image_url:s.image?.url||'',image_alt:s.image?.alt||'',image_credit:s.image?.credit||'',rss_date:new Date(s.published).toUTCString()
  }))};
  const radio = {updated_at:new Date(now).toISOString(),editorial_mode:'reviewed_far_reporting',stories:published.filter(s=>s.channels.radio).map(s=>({id:s.id,headline:s.headline,brief:s.radio_brief,source:s.author,published:s.published,original_url:SITE+'/news/'+s.slug+'.html'}))};
  const items = current(published.filter(s=>s.channels.rss),now).map(s=>'<item><title>'+esc(s.headline)+'</title><link>'+SITE+'/news/'+s.slug+'.html</link><guid isPermaLink="false">'+s.id+'</guid><pubDate>'+new Date(s.published).toUTCString()+'</pubDate><description>'+esc(s.summary)+' — Read the FAR report: '+SITE+'/news/'+s.slug+'.html</description></item>').join('\n');
  const rss = '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Fenland Angels Radio Local News</title><link>'+SITE+'/news.html</link><description>Reviewed FAR local reporting</description><lastBuildDate>'+new Date(now).toUTCString()+'</lastBuildDate>'+items+'</channel></rss>\n';
  const outputs = {'news-data.json':JSON.stringify(data,null,2)+'\n','radio-news-data.json':JSON.stringify(radio,null,2)+'\n','news.xml':rss};
  for (const s of web) outputs['news/'+s.slug+'.html']=articlePage(s);
  const sitemapPath=path.join(root,'sitemap.xml');
  if (fs.existsSync(sitemapPath)) {
    let sitemap=fs.readFileSync(sitemapPath,'utf8').replace(/\s*<url>\s*<loc>https:\/\/fenlandangelsradio\.co\.uk\/news\/[^<]+<\/loc>[\s\S]*?<\/url>/g,'');
    outputs['sitemap.xml']=sitemap.replace('</urlset>',web.map(s=>'<url><loc>'+SITE+'/news/'+s.slug+'.html</loc></url>').join('\n')+'\n</urlset>');
  }
  const oldManifestPath=path.join(root,'newsroom/generated-pages.json');
  const oldManifest=fs.existsSync(oldManifestPath)?JSON.parse(fs.readFileSync(oldManifestPath,'utf8')):[];
  const generated=web.map(s=>'news/'+s.slug+'.html');
  for(const p of oldManifest) { requireValue(/^news\/[a-z0-9-]+\.html$/.test(p),'Unsafe generated page path'); }
  outputs['newsroom/generated-pages.json']=JSON.stringify(generated,null,2)+'\n';
  for (const [name,content] of Object.entries(outputs)) { const dest=path.join(root,name);fs.mkdirSync(path.dirname(dest),{recursive:true});fs.writeFileSync(dest+'.pending',content); }
  for (const name of Object.keys(outputs)) fs.renameSync(path.join(root,name+'.pending'),path.join(root,name));
  for (const p of oldManifest.filter(p=>!generated.includes(p))) { const dest=path.join(root,p);if(fs.existsSync(dest))fs.unlinkSync(dest); }
  return {web:web.length,radio:radio.stories.length,files:Object.keys(outputs)};
}
if (process.argv[1] && path.resolve(process.argv[1])===fileURLToPath(import.meta.url)) console.log(JSON.stringify(build(process.cwd())));

