(async function () {
  const box = document.getElementById('homepageEvents');
  const cfg = window.FAR_EVENTS_CONFIG;
  if (!box || !cfg || !window.FAREventMedia) return;
  const esc = value => String(value || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  try {
    const db = supabase.createClient(cfg.SUPABASE_URL, cfg.SUPABASE_ANON_KEY);
    const media = await FAREventMedia.load(db);
    const today = FAREventMedia.londonNow().day;
    const starts = Object.values(media).filter(m => FAREventMedia.isDay(m.start_date) && FAREventMedia.isDay(m.end_date) && m.end_date >= today).map(m => m.start_date);
    const earliest = [today, ...starts].sort()[0];
    const {data, error} = await db.from('events')
      .select('id,title,event_date,start_time,end_time,venue,town,description')
      .eq('status','approved').gte('event_date',earliest)
      .order('event_date',{ascending:true}).order('start_time',{ascending:true});
    if (error) throw error;
    const events = (data || []).map(e => ({...e,end_date:media[e.id]?.end_date}))
      .filter(e => FAREventMedia.upcoming(e)).slice(0,3);
    if (!events.length) {
      box.innerHTML = '<p>No upcoming events are currently listed. <a href="submit-event.html">Submit your event →</a></p>';
      return;
    }
    const date = value => new Date(value+'T12:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'});
    box.innerHTML = events.map(e => {
      const m = media[e.id];
      const image = FAREventMedia.valid(m)
        ? `<img src="${esc(FAREventMedia.url(m.image_url))}" alt="${esc(m.alt)}" loading="lazy">`
        : '<div class="news-fallback"><img src="fenland-angels-radio-logo.jpg" alt="Fenland Angels Radio"><span>WHAT’S ON</span><strong>ACROSS THE FENS</strong></div>';
      const when = FAREventMedia.dateRange(e).map(date).join(' – ') + (e.start_time ? ' · '+e.start_time.slice(0,5) : '');
      return `<a class="news-preview event-preview" href="events.html"><div class="news-image">${image}</div><span class="news-source">${esc(when)}</span><strong>${esc(e.title)}</strong><p>${esc(e.description)}</p><span class="news-source">${esc([e.venue,e.town].filter(Boolean).join(', '))}</span>${FAREventMedia.valid(m) ? `<span class="event-image-credit">${esc(m.credit)}</span>` : ''}</a>`;
    }).join('');
  } catch (error) {
    box.innerHTML = '<p>Events are temporarily unavailable. <a href="events.html">Visit What’s On →</a></p>';
  }
})();
