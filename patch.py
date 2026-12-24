from pathlib import Path
p=Path('/mnt/data/yoru_src/app.js')
s=p.read_text()
s=s.replace('const ANILIST="https://graphql.anilist.co",ZOKO="https://zokoanime.video",ACCENT="c4f36b";','const ANILIST="https://graphql.anilist.co",ZOKO="https://zokoanime.video",ACCENT="c4f36b";')
s=s.replace('id idMal title{romaji english native}', 'id idMal title{romaji english native}')
# replace loadEpisode implementation
start=s.index('function loadEpisode(){')
end=s.index('\nfunction handleZokoMessage', start)
new='''let playerFallbackTimer=null, playerAttempt=0;
function buildPlayerUrl(a,ep,track,source="anilist"){
 const id=source==="mal"?Number(a.idMal):Number(a.id);
 return `${ZOKO}/stream/${source}/${id}/${ep}/${track}?color=${ACCENT}&autoplay=0&autonext=${$("autoNextToggle")?.checked!==false?1:0}`;
}
function mountPlayer(url,a,ep,track,attempt){
 const wrap=$("playerFrameWrap");
 wrap.innerHTML=`<iframe id="zokoFrame" src="${url}" title="${esc(titleOf(a))} episode ${ep}" allow="fullscreen; autoplay; picture-in-picture; encrypted-media" allowfullscreen referrerpolicy="strict-origin-when-cross-origin" loading="eager"></iframe>`;
 const frame=$("zokoFrame");
 frame.addEventListener("load",()=>{if(attempt===playerAttempt){$("playbackStatus").textContent="Player page loaded. If playback does not start, try another audio track."}},{once:true});
}
function loadEpisode(){
 const a=state.current;if(!a)return;
 const ep=Number($("episodeSelect").value)||1,track=$("trackSelect").value;
 $("playerEpisodeLabel").textContent=`Episode ${ep}`;
 state.playerReady=false;state.duration=0;state.currentTime=0;
 clearTimeout(playerFallbackTimer);playerAttempt++;
 const attempt=playerAttempt;
 $("playbackStatus").textContent="Connecting to ZokoAnime…";
 $("progressText").textContent="Playback progress will appear when the player reports it.";
 mountPlayer(buildPlayerUrl(a,ep,track,"anilist"),a,ep,track,attempt);
 // AniList IDs are preferred. If the embed reports a missing stream, retry using the linked MAL ID.
 if(a.idMal&&Number(a.idMal)>0){
  playerFallbackTimer=setTimeout(()=>{
   if(attempt!==playerAttempt||state.playerReady)return;
   $("playbackStatus").textContent="Trying the MyAnimeList source…";
   mountPlayer(buildPlayerUrl(a,ep,track,"mal"),a,ep,track,attempt);
  },9000);
 }
 $("episodeSelect").value=String(ep);
 $("prevEpisode").disabled=ep<=1;
 $("nextEpisode").disabled=ep>=Math.max(1,Number(a.episodes)||500);
 const prior=state.history.find(h=>h.anime.id===a.id);
 if(!prior||prior.episode!==ep)saveProgress(a,ep,0,0,0,false);else{renderHistory();renderContinue()}
}
'''
s=s[:start]+new+s[end:]
# on ready cancel fallback
s=s.replace('if(["ready","loaded","player_ready"].includes(event))$("playbackStatus").textContent="ZokoAnime player ready — use its video controls";', 'if(["ready","loaded","player_ready"].includes(event)){state.playerReady=true;clearTimeout(playerFallbackTimer);$("playbackStatus").textContent="ZokoAnime player ready — use the controls in the video.";}')
# error should immediately fallback to MAL once
s=s.replace('if(["error","playback_error"].includes(event))$("playbackStatus").textContent="ZokoAnime could not load this episode. Try another episode or audio track.";', '''if(["error","playback_error"].includes(event)){
  const a=state.current,ep=Number($("episodeSelect").value)||1,track=$("trackSelect").value;
  if(a?.idMal&&playerAttempt===1){clearTimeout(playerFallbackTimer);playerAttempt++;$("playbackStatus").textContent="AniList stream unavailable — trying MyAnimeList…";mountPlayer(buildPlayerUrl(a,ep,track,"mal"),a,ep,track,playerAttempt)}
  else $("playbackStatus").textContent="ZokoAnime could not find this episode. Try another track or episode.";
 }''')
# Improve message source verification, event parsing
s=s.replace('window.addEventListener("message",event=>{if(event.origin!=="https://zokoanime.video")return;handleZokoMessage(event.data)});','window.addEventListener("message",event=>{if(event.origin!=="https://zokoanime.video")return;const f=$("zokoFrame");if(f&&event.source!==f.contentWindow)return;handleZokoMessage(event.data)});')
# Cache API results locally for fast repeat visits, modify init to load cached and refresh network
start=s.index('async function init(){')
end=s.index('\ninit().then',start)
newinit='''async function init(){
 persist();renderAll();
 const cached=readStore("yoru-catalog-cache",null);
 if(cached?.trending?.length&&cached?.popular?.length){state.trending=cached.trending;state.popular=cached.popular;state.featured=state.trending.find(a=>a.bannerImage)||state.trending[0];if(state.featured){$("heroImage").src=state.featured.bannerImage||state.featured.coverImage?.extraLarge||"";$("heroTitle").textContent=titleOf(state.featured);$("heroCopy").textContent=clean(state.featured.description||"Your next favourite anime is waiting.").slice(0,145)}renderAll()}
 try{
  const [t,p]=await Promise.all([gql(`query{Page(page:1,perPage:18){media(sort:TRENDING_DESC,type:ANIME,isAdult:false){${FIELDS}}}}`),gql(`query{Page(page:1,perPage:18){media(sort:POPULARITY_DESC,type:ANIME,isAdult:false){${FIELDS}}}}`)]);
  state.trending=t.Page.media;state.popular=p.Page.media;state.featured=state.trending.find(a=>a.bannerImage)||state.trending[0];
  if(state.featured){$("heroImage").src=state.featured.bannerImage||state.featured.coverImage?.extraLarge||"";$("heroTitle").textContent=titleOf(state.featured);$("heroCopy").textContent=clean(state.featured.description||"Your next favourite anime is waiting.").slice(0,145)}
  try{localStorage.setItem("yoru-catalog-cache",JSON.stringify({trending:state.trending,popular:state.popular,savedAt:Date.now()}))}catch{}
  renderAll();
 }catch(e){console.error(e);if(!cached){["trendingGrid","popularGrid","discoverTrending","discoverPopular"].forEach(id=>$(id).innerHTML='<div class="empty-state">Could not load anime. Check your connection and refresh.</div>')}}
}'''
s=s[:start]+newinit+s[end:]
p.write_text(s)

# Remove overlay/tap-feedback element and footnote that distracts; retain a clear status line
p=Path('/mnt/data/yoru_src/index.html');h=p.read_text()
h=h.replace('<div class="tap-feedback" id="tapFeedback"></div>','')
h=h.replace('<p class="player-footnote">Play, pause, seek, volume and playback speed are controlled by ZokoAnime inside the video. Yoru provides episode/audio selection, previous/next episode, auto-next, fullscreen and watch history.</p>','')
h=h.replace('allow="fullscreen; autoplay; picture-in-picture"','allow="fullscreen; autoplay; picture-in-picture; encrypted-media"')
p.write_text(h)

# service worker update cache policy and version
p=Path('/mnt/data/yoru_src/sw.js');sw=p.read_text().replace('yoru-static-v5','yoru-static-v6')
# Network-first for document/js/css, cache-first for images/static icon assets.
sw='''const CACHE = "yoru-static-v6";
const CORE = ["/", "/index.html", "/styles.css", "/app.js", "/pwa.js", "/manifest.webmanifest", "/icons/icon-192.png", "/icons/icon-512.png"];
self.addEventListener("install", event => { event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(CORE))); self.skipWaiting(); });
self.addEventListener("activate", event => { event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))); self.clients.claim(); });
self.addEventListener("fetch", event => {
 const req=event.request,url=new URL(req.url);
 if(req.method!=="GET"||url.origin!==self.location.origin)return;
 const isPage=req.mode==="navigate"||/\\.(js|css)$/.test(url.pathname);
 if(isPage){event.respondWith(fetch(req).then(res=>{if(res.ok){const copy=res.clone();caches.open(CACHE).then(c=>c.put(req,copy))}return res}).catch(()=>caches.match(req).then(hit=>hit||caches.match("/index.html"))));return}
 event.respondWith(caches.match(req).then(hit=>hit||fetch(req).then(res=>{if(res.ok){const copy=res.clone();caches.open(CACHE).then(c=>c.put(req,copy))}return res}).catch(()=>caches.match("/index.html"))));
});
'''
p.write_text(sw)

# CSS remove overlay selector and add improved focus and loading stage state
p=Path('/mnt/data/yoru_src/styles.css');css=p.read_text()
css=css.replace('.tap-overlay{position:absolute;inset:0 0 24% 0;z-index:2;background:transparent;pointer-events:auto}.tap-feedback{position:absolute;z-index:4;left:50%;top:50%;transform:translate(-50%,-50%);background:#0009;color:white;border-radius:50%;width:55px;height:55px;display:grid;place-items:center;font-size:24px;opacity:0;pointer-events:none}.tap-feedback.show{opacity:1}', '')
css+='\n/* Keep the provider iframe completely unobstructed so its native playback controls remain usable. */\n.player-stage,.player-frame-wrap{pointer-events:auto}.player-frame-wrap iframe{display:block;pointer-events:auto}\n.media-controller button:focus-visible,.media-controller select:focus-visible{outline:2px solid var(--accent);outline-offset:2px}\n'
p.write_text(css)
