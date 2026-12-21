import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {build,validate,current} from '../scripts/build_news.mjs';
const now=Date.parse('2026-12-21T18:00:00Z');
const fixture=JSON.parse(fs.readFileSync(new URL('../newsroom/stories.json',import.meta.url),'utf8')).stories[0];
const clone=()=>structuredClone(fixture);
function env(stories){const root=fs.mkdtempSync(path.join(os.tmpdir(),'far-news-test-'));fs.mkdirSync(path.join(root,'newsroom'));fs.writeFileSync(path.join(root,'newsroom/stories.json'),JSON.stringify({stories}));return root;}
test('published record needs approval and evidence',()=>{let s=clone();s.review.approved=false;assert.throws(()=>validate([s],now),/approval/);s=clone();s.sources[0].evidence='';assert.throws(()=>validate([s],now),/evidence/);});
test('newspaper and Google aliases excluded',()=>{for(const host of ['www.lynnnews.co.uk','lynnnews.co.uk','www.fenlandcitizen.co.uk','news.google.com']){const s=clone();s.sources[0].url='https://'+host+'/story';assert.throws(()=>validate([s],now),/excluded/);}});
test('drafts never appear and radio has its own approved script',()=>{const published=clone(),draft=clone();draft.id='draft-one';draft.slug='draft-one';draft.status='draft';draft.review.approved=false;const root=env([published,draft]);try{build(root,now);const web=JSON.parse(fs.readFileSync(path.join(root,'news-data.json')));const radio=JSON.parse(fs.readFileSync(path.join(root,'radio-news-data.json')));assert.equal(web.stories.length,1);assert.equal(radio.stories[0].brief,published.radio_brief);assert.equal(web.stories[0].brief,published.summary);assert.equal(fs.existsSync(path.join(root,'news/draft-one.html')),false);assert.match(fs.readFileSync(path.join(root,'news.xml'),'utf8'),/Mon, 21 Dec 2026 12:20:57 GMT/);}finally{fs.rmSync(root,{recursive:true});}});
test('validation failure preserves prior outputs',()=>{const s=clone(),root=env([s]);try{build(root,now);const before=fs.readFileSync(path.join(root,'news-data.json'),'utf8');s.published='2027-01-01T00:00:00Z';fs.writeFileSync(path.join(root,'newsroom/stories.json'),JSON.stringify({stories:[s]}));assert.throws(()=>build(root,now),/future/);assert.equal(fs.readFileSync(path.join(root,'news-data.json'),'utf8'),before);}finally{fs.rmSync(root,{recursive:true});}});
test('withdrawal removes article, RSS and radio output',()=>{const s=clone(),root=env([s]);try{build(root,now);s.status='withdrawn';fs.writeFileSync(path.join(root,'newsroom/stories.json'),JSON.stringify({stories:[s]}));build(root,now);assert.equal(fs.existsSync(path.join(root,'news/'+s.slug+'.html')),false);assert.equal(JSON.parse(fs.readFileSync(path.join(root,'radio-news-data.json'))).stories.length,0);assert.doesNotMatch(fs.readFileSync(path.join(root,'news.xml'),'utf8'),/Christmas fair/);}finally{fs.rmSync(root,{recursive:true});}});
test('no padding with older stories; fallback only when empty',()=>{const a={published:new Date(now-3600000).toISOString()},b={published:new Date(now-30*3600000).toISOString()},c={published:new Date(now-49*3600000).toISOString()};assert.deepEqual(current([a,b,c],now),[a]);assert.deepEqual(current([b,c],now),[b]);assert.deepEqual(current([c],now),[]);});
test('images require credit and use evidence; duplicate IDs rejected',()=>{const s=clone();s.image={url:'https://example.com/photo.jpg',credit:'Owner',alt:'Photo',basis:'written_permission',evidence:''};assert.throws(()=>validate([s],now),/Image/);assert.throws(()=>validate([clone(),clone()],now),/Duplicate/);});

