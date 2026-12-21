FAR REVIEWED NEWSROOM — 21 December 2026

The newspaper scraping/rewriting importer is retired.
The publishing workflow is MANUAL ONLY. No scheduled imports, Gemini requests or automatic source-image harvesting.

AUTHORING
Edit newsroom/stories.json using a new unique ID and slug. Keep new work status=draft.
Prepare an original article, website summary and separate radio_brief from verified evidence.
Record all sources and the use basis/evidence. Do not use Lynn News, Fenland Citizen or Google News aggregation as publication evidence.
A press release/public document is not a blanket licence for every image or third-party passage.
Record required attributions. Supply image use permission/licence/ownership evidence separately; omit uncertain images.
Do not strip required credits/licence links to meet a no-links style preference.
Review facts, dates, quotations, rights, privacy and any court/crime reporting restrictions before approving.
Set explicit website/rss/radio channel choices. Publication needs status=published and an approval record.
Do not describe AI assistance as independent verification or eyewitness reporting.

PUBLISH
node --test tests/newsroom.test.mjs
node scripts/build_news.mjs
Review all generated outputs, then commit them together, or run the manual Publish reviewed FAR newsroom GitHub workflow.
Publish failure must never be treated as approval.
Sources/evidence in this repository are visible to anyone with repository access. Never place confidential evidence, personal contact data or unpublished allegations here. Keep sensitive source documents in station-controlled private storage and put a non-sensitive reference in the record.

OUTPUTS
news-data.json: website summaries only
radio-news-data.json: approved radio scripts only
news.xml: current public FAR stories (24h first;48h only if none)
news/<slug>.html: static complete FAR article, with required attribution
sitemap.xml: generated article URLs
newsroom/generated-pages.json: manifest enabling removal of withdrawn pages

WITHDRAW
Set status=withdrawn and rebuild/review/publish.
This removes generated web/RSS/radio data and article page. Existing social posts and already produced audio must be handled separately.
The historical news-state.json is no longer used.

ADMIN
admin-news.html provides status and instructions. It is not a server-backed write editor.
New copy can be prepared by staff and passed to the owner for source review and publication.
No browser page holds a GitHub write token or service-role key.

AUDIO
Existing hourly Windows news/weather task was disabled for this rebuild.
The old Desktop script must use radio-news-data.json before approved audio automation can resume.
Current task settings backed up privately in outputs/news-audit-21dec/news-task-backup.xml.
Do not re-enable until weather freshness and full generated audio are reviewed.
Other weather workflows were not disabled.

SOCIAL
Old news.xml was designed for Make. Its current automation state has not been verified.
Only approved, published RSS content is exported. Direct posts must respect source/channel permissions separately.
Do not assume old Facebook posts were removed by this rebuild.

LEGAL REVIEW
This pipeline provides controls, not a guarantee of legal compliance.
Refer uncertain rights, contentious allegations and court reporting to the station's adviser.

