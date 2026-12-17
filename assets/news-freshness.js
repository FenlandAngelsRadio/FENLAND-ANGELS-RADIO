/* Shared website rule: current publication dates first; older only when empty. */
window.farCurrentNews = function (items, now = Date.now()) {
  const candidates = (Array.isArray(items) ? items : []).filter(story => {
    const published = Date.parse(story.published);
    const age = now - published;
    return Number.isFinite(published) && age >= 0 && age <= 48 * 3600000;
  }).sort((a, b) => Date.parse(b.published) - Date.parse(a.published));
  const recent = candidates.filter(story => now - Date.parse(story.published) <= 24 * 3600000);
  return recent.length ? recent : candidates;
};
