'use strict';
const $=id=>document.getElementById(id), fr=document.documentElement.lang.startsWith('fr'), t=(en,f)=>fr?f:en;
const prefix='mtlp.1.',read=(k,d)=>{try{return JSON.parse(localStorage.getItem(prefix+k))??d}catch{return d}};
function write(k,v){try{localStorage.setItem(prefix+k,JSON.stringify(v));return true}catch{return false}}
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const eventCode=a=>window.pulseEvent?.(a),say=s=>$('announce').textContent=s;
const loc=t('en-CA','fr-CA'),num=n=>n.toLocaleString(loc), nowDay=()=>new Date().toLocaleDateString('en-CA',{timeZone:'America/Toronto'}),today=nowDay();
const date=(s,long=false)=>new Date(s.slice(0,10)+'T12:00:00Z').toLocaleDateString(loc,{month:'short',day:'numeric',year:long?'numeric':undefined,timeZone:'America/Toronto'});
const mode=Number(document.body.dataset.mode)||0,tool=mode>=3;
const names=[t('My Montréal','Mon Montréal'),t('Time Machine','Voyage dans le temps'),t('Guess Montréal','Devinez le lieu'),t('Waste pickup','Collectes'),t('Free events','Sorties gratuites')];
const route=n=>document.querySelector(`a[data-tab="${n}"]`)?.pathname||location.pathname;
const paths={
 map:'M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2z M9 3v16m6-14v16',
 time:'M3 4v6h6 M3 10a9 9 0 1 1 2 8 M12 7v5l3 2',
 game:'M8 6h8q4 0 5 6l1 5q0 5-5 1l-2-2H9l-2 2q-5 4-5-1l1-5q1-6 5-6z M6 11h4m-2-2v4m7-2h.1m2.5-2h.1',
 search:'M17 17l5 5 M19 11a8 8 0 1 1-16 0 8 8 0 1 1 16 0',
 save:'M5 4q0-1 1-1h12q1 0 1 1v17l-7-5-7 5z',
 reset:'M4 12a8 8 0 1 1 16 0 8 8 0 1 1-16 0 M12 1v5m0 12v5M1 12h5m12 0h5 M11 12h2',
 permit:'M4 21V4h11v17M2 21h20M15 10h5v11 M8 8h3m-3 4h3m-3 4h3',
 work:'M3 6h18v9H3zM6 15v5m12-5v5M3 12l5-6m0 9 7-9m-1 9 7-8',
 bell:'M4 17h16l-2-4V9A6 6 0 0 0 6 9v4z M10 20q2 3 4 0M12 2v1',
 arrow:'M9 6l6 6-6 6',pin:'M12 22S4 14 4 10a8 8 0 1 1 16 0q0 4-8 12 M9 10a3 3 0 1 1 6 0 3 3 0 1 1-6 0',
 close:'M5 5l14 14M19 5L5 19',
 bin:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
 ticket:'M3 5h18v5a2 2 0 0 0 0 4v5H3v-5a2 2 0 0 0 0-4zM15 5v2m0 4v2m0 4v2'
};
const icon=(k,filled=false)=>`<svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="${filled?'currentColor':'none'}" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`;
const cats=[t('Permits','Permis'),t('Roadwork','Travaux'),t('Notices','Avis')], glyph=['permit','work','bell'];
const codes=['CO','TR','DE','CA'];
const labels={CO:t('Construction','Construction'),DE:t('Demolition','Démolition'),CA:t('Authorization','Autorisation'),TR:t('Alteration','Transformation'),
home:t('Residential','Logement'),commerce:t('Commercial','Commerce'),industry:t('Industrial','Industrie'),public:t('Public building','Bâtiment public'),other:t('Other','Autre'),
work:t('Construction work','Travaux de construction'),move:t('Moving','Déménagement'),water:t('Water and sewer','Eau et assainissement'),upkeep:t('Maintenance','Entretien'),street:t('Road repairs','Réfection'),utility:t('Utilities','Réseaux'),sidewalk:t('Sidewalk','Trottoir'),
traffic:t('Traffic','Circulation'),waste:t('Waste collection','Collectes'),parks:t('Parks and recreation','Parcs et loisirs'),meeting:t('Public meeting','Réunion publique'),urgent:t('Urgent notice','Avis urgent'),parking:t('Parking','Stationnement'),snow:t('Snow removal','Déneigement'),sports:t('Sports','Sports')};
let atlas,data,years,tab=0,place=null,radius=1,limit=15,yearIdx,area=-1,series=-1,compare=0,timer,selection,rows,onlyNew=false;
let layers=[false,true,false];
const layerKey=prefix+'layers',weekKey=prefix+'week';
let weekOpen=false,eventPage=0,dropIn=false;
function restoreLayers(values){
 if(Array.isArray(values)&&values.length===cats.length&&values.every(v=>typeof v==='boolean'))layers=values;
}
const saved=read('places',[]),seen=read('seen',{}),baseline={...seen};
let state=null,clearing=false;
const entryKey=prefix+'entry.',entry=performance.getEntriesByType('navigation')[0]?.type;
// Each history entry holds a random reference. Personal selections, unsubmitted
// searches and quiz progress stay in this tab's storage, never in links.
const otherLanguage=document.querySelector('#language a:not([aria-current])');
if(location.hash===t('#fr','#en'))location.replace(otherLanguage.href);
try{
 state=JSON.parse(sessionStorage.getItem('pulseSwitch'));sessionStorage.removeItem('pulseSwitch');
 if(state&&(Date.now()-state.at>60000||state.target!==location.pathname))state=null;
 if(!state&&history.state?.pulse&&['reload','back_forward'].includes(entry)){
  state=JSON.parse(sessionStorage.getItem(entryKey+history.state.pulse));
  if(state&&(state.target!==location.pathname||state.day!==today))state=null;
  if(state&&entry==='reload')delete state.baseline;
 }
 if(!history.state?.pulse)history.replaceState({pulse:crypto.randomUUID()},'');
 restoreLayers(JSON.parse(sessionStorage.getItem(layerKey)));
 weekOpen=sessionStorage.getItem(weekKey)==='open';
 dropIn=!!state?.dropIn;
 if(state?.baseline){
  for(const k of Object.keys(baseline))delete baseline[k];
  Object.assign(baseline,state.baseline);
 }
 if(!mode&&!state&&!fr&&!location.hash&&!document.referrer&&entry==='navigate'&&localStorage.getItem('aj.language.v1')==='fr')location.replace(otherLanguage.href);
 else localStorage.setItem('aj.language.v1',fr?'fr':'en');
}catch{}
function remember(key,target){
 if(!atlas||clearing)return;
 const views={...state?.views};
 views[mode]={center:atlas.center,span:atlas.span,sel:selection?.id,scroll:side.scrollTop,place:placeKey(place),radius};
 const visit={target,at:Date.now(),day:today,mode,game:pulseQuiz.state(),place,radius,layers,limit,
  area,series,compare,yearIdx,onlyNew,q:$('query')?.value??state?.q,views,baseline,eventPage,dropIn};
 try{sessionStorage.setItem(key,JSON.stringify(visit))}catch{}
}
addEventListener('pagehide',()=>{
 pause();
 if(history.state?.pulse)remember(entryKey+history.state.pulse,location.pathname);
});
document.addEventListener('click',e=>{
 const a=e.target.closest('#language a,a[data-tab]');
 if(!a||e.defaultPrevented||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey||e.button)return;
 if(a.pathname===location.pathname){e.preventDefault();return}
 remember('pulseSwitch',a.pathname);
 const code=a.lang?'language_change':['view_nearby','view_history',null,'view_pickups','view_events'][Number(a.dataset.tab)];
 if(code)eventCode(code);
});
async function loadData(key,version){
 const res=await fetch('/montreal-pulse/'+key+'.json?v=2-'+version,{cache:'no-cache'});
 if(!res.ok)throw Error(key);
 const src=await res.json();if(typeof src!=='string')return src;
 const bytes=Uint8Array.from(atob(src),c=>c.charCodeAt(0));
 return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
}
async function snapshots(){
 const time=Date.now(),week=Math.floor((time+3*86400000)/(7*86400000));
 for(let i=0;i<2;i++){
  const [d,h,city,streets]=await Promise.all(['now','history','city','streets'].map((k,j)=>
   loadData(k,i?Date.now():j<2?Math.floor(time/900000):week)));
  if(d.latest===h.latest&&d.events&&d.collections&&streets.segments.length&&d.boroughs.every((n,j)=>n===city.boroughs[j][0]))return [d,h,city,streets];
 }
 throw Error('inconsistent');
}
const side=$('side'),float=$('floating'),tip=$('tip');
function clearTip(){if(atlas?.view.mark&&tab===0){atlas.view.mark=null;atlas.draw()}tip.hidden=true;selection=null;tip.innerHTML=''}
function startView(n,keep=false){
 pause();clearTip();tab=n;
 $('map').setAttribute('aria-label',names[mode]+t('. Arrow keys to pan, plus and minus to zoom, Enter to select the centre.','. Flèches pour déplacer la carte, plus et moins pour zoomer, Entrée pour sélectionner le centre.'));
 document.querySelector('.atlas').dataset.tab=n;
 side.scrollTop=0;float.innerHTML='';$('note').textContent='';atlas.view={};
 if(n===0){searchBox();dashboard();frame()}
 if(n===1){if(!keep&&place)area=place.b;historyPanel();frame()}
 if(n===2){atlas.home();gamePanel(!keep)}
}
function frame(){
 if(tab===1&&area>=0){
  const [,x,y,rings]=atlas.city.boroughs[area],r=rings.flatMap(r=>r.filter((_,i)=>i%2===0));
  atlas.focus([x,y],Math.max(6900,(Math.max(...r)-Math.min(...r))*1.05));
 }else if(tab===0&&place)atlas.focus(place.p,place.borough?9500:radius*3450);
 else{atlas.home();atlas.draw()}
}
function pick(p,h){
 if(tab===2){gamePick(p);return}
 if(mode===4&&h){
  showTip(h.rows.map(r=>eventCard(r,nowDay(),place&&!place.borough)).join(''));
  $('dismiss').focus({preventScroll:true});return;
 }
 if(tab===1){
  const cells=atlas.view.history.map(([q,n])=>[km(q,p),n,q]).sort((a,b)=>a[0]-b[0]);
  const cell=cells[0];
  if(cell&&cell[0]<Math.max(.55,atlas.span/33000)){
   showTip(`<b>${years[yearIdx].year} · ${num(cell[1])} ${t('mapped permits','permis localisés')}</b><br>${t('Approximate 700 m grid cell','Maille d’environ 700 m')}`);
  }else clearTip();
  return;
 }
 if(h){
  if(h.rows.length===1){detail(h.rows[0]);return}
  if(atlas.span>650){atlas.focus(h.center,Math.max(450,atlas.span*.37));eventCode('map_zoom')}
  else {showTip(h.rows.map((r,i)=>`<button data-cl="${i}">${cats[r.k]} · ${titleOf(r)} · ${date(r.date||r.start)}</button>`).join(''));tip.querySelectorAll('[data-cl]').forEach((b,i)=>b.onclick=()=>detail(h.rows[i]))}
 }else{
  let dist=Infinity,b,name;
  for(let r of atlas.s.segments){
   const d=km(p,[r[7],r[8]]);if(d<dist){dist=d;b=r[1];name=atlas.s.names[r[0]]}
  }
  if(dist>.8){showTip(t('Choose a point closer to a Montréal street.','Choisissez un point plus proche d’une rue de Montréal.'));return}
  choose({b,p:p.map(Math.round),name,pin:true});eventCode('map_select');
 }
}
function showTip(html){
 tip.hidden=false;tip.innerHTML=`<button id="dismiss" aria-label="${t('Close','Fermer')}">${icon('close')}</button>${html}`;
 $('dismiss').onclick=()=>{clearTip();$('map').focus({preventScroll:true})};tip.scrollTop=0;
}
function searchBox(){
 const search=t('Address, street or borough','Adresse, rue ou quartier');
 float.innerHTML=`<div class="finder"><div class="box">${icon('search')}<input id="query" maxlength="110" type="search" autocomplete="off" aria-label="${search}" placeholder="${search}"><button id="saved" aria-label="${t('Saved places','Lieux enregistrés')}" title="${t('Saved places','Lieux enregistrés')}">${icon('save',saved.length>0)}</button></div><div id="results" hidden></div></div>`;
 const q=$('query'),res=$('results');
 function list(items,isSaved=false){
  res.hidden=false;
  res.innerHTML=(isSaved?`<strong>${t('Saved on this device','Sur cet appareil')}</strong>`:'')+items.map((s,i)=>`<button data-match="${i}">${icon(s.borough?'map':'pin')}<span>${esc(s.name)}<small>${s.borough?t('Borough','Arrondissement'):esc(data.boroughs[s.b])}</small></span></button>`).join('')+(items.length?'':`<p role="status">${isSaved?t('Search for a place, then press Save.','Recherchez un lieu puis cliquez sur Enregistrer.'):t('No match. Try the street without a number or choose a point on the map.','Aucun résultat. Essayez sans numéro ou choisissez un point sur la carte.')}</p>`);
  res.querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{choose(items[i]);eventCode(isSaved?'select_area':'search_completed')});
 }
 q.oninput=()=>{if(q.value.trim().length>=2)list(atlas.search(q.value));else res.hidden=true};
 q.onfocus=()=>{if(q.value)q.oninput()};
 float.onkeydown=e=>{
  let btns=[...res.querySelectorAll('button')],idx=btns.indexOf(e.target);
  if(e.key==='Escape'){res.hidden=true;q.focus();res.hidden=true}
  if(e.key==='Enter'&&e.target===q){
   e.preventDefault();list(atlas.search(q.value));const first=res.querySelector('button');
   if(first)first.click();else eventCode('search_empty');
  }
  if(!res.hidden&&['ArrowDown','ArrowUp'].includes(e.key)){e.preventDefault();(btns[idx+(e.key==='ArrowDown'?1:-1)]||q).focus()}
 };
 $('saved').onclick=()=>{if(!res.hidden&&res.querySelector('strong')){res.hidden=true;return}list(saved,true);eventCode('view_saved')};
}
document.addEventListener('click',e=>{if($('results')&&!float.contains(e.target))$('results').hidden=true});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!tip.hidden)clearTip()});
function choose(s){
 place=s;onlyNew=false;limit=15;eventPage=0;clearTip();searchBox();dashboard();frame();
 side.scrollTop=0;say(place?.name||'Montréal');
}
const placeKey=s=>s?.borough?'b'+s.b:s?.p.join(',')||'all';
function savePlace(){
 let i=saved.findIndex(s=>placeKey(s)===placeKey(place)),prev=saved.slice();
 if(i<0)saved.unshift(place);else saved.splice(i,1);
 if(i>=0){for(let k of Object.keys(seen))if(k.startsWith(placeKey(place)+':')){delete seen[k];delete baseline[k]}write('seen',seen)}
 if(!write('places',saved)){saved.splice(0,saved.length,...prev);showTip(t('Storage unavailable. Enable site storage to save.','Stockage indisponible. Activez-le pour enregistrer ce lieu.'));return}
 eventCode(i<0?'place_saved':'place_removed');searchBox();dashboard();$('bookmark').focus({preventScroll:true});
}
const titleOf=r=>esc(r.k===2?labels[r.type]:(r.street||data.boroughs[r.b]));
const flag=(n,a)=>n?`<span class="flag">${a} · ${n===2?t('Closed','Fermé'):t('Obstructed','Obstrué')}</span>`:'';
function detail(r,restoring=false){
 selection=r;atlas.view.mark=r.p;
 if(r.p)atlas.focus(r.p,1200);
 else atlas.draw();
 const b=r.k===2?r.b.map(i=>data.boroughs[i]).join(', '):data.boroughs[r.b];
 let html=`<div class="eyebrow">${cats[r.k]} · ${esc(b||'Montréal')}</div><h3>${titleOf(r)}</h3>`;
 if(!r.k)html+=`<p>${labels[r.type]} · ${labels[r.use]}<br>${t('Issued','Délivré le')} ${date(r.date,true)}</p>${t('Approximate location. A permit does not confirm work has started.','Localisation approximative. Le permis ne confirme pas le début des travaux.')}`;
 if(r.k===1)html+=`<p>${esc([r.from,r.to].filter(Boolean).join(' — '))}<br>${labels[r.reason]} · ${date(r.start,true)} – ${date(r.end,true)}</p>${flag(r.walk,t('Sidewalk','Trottoir'))}${flag(r.bike,t('Bike path','Itinéraire cyclable'))}<p>${t('Scheduled window. Check signs for actual restrictions.','Période prévue. Vérifiez la signalisation sur place.')}</p>`;
 if(r.k===2)html+=`<p lang="fr">${esc(r.title)}</p>${t('Published','Publié le')} ${date(r.start,true)} · `;
 html+=`<a class="official" target="_blank" rel="noopener noreferrer" href="${esc(r.url||(!r.k?'https://donnees.montreal.ca/dataset/permis-construction':'https://montreal.ca/entraves-travaux'))}">${t('City source','Source municipale')} ↗</a>`;
 showTip(html);$('dismiss').focus({preventScroll:true});if(!restoring)eventCode('view_record');
 if(matchMedia('(max-width:850px)').matches)$('mapbox').scrollIntoView({block:'nearest'});
}
// Rings store the first point and successive offsets. Test only polygons
// near the search point, keeping holes and uncertain street edges distinct.
function zoneAt([x,y],[,,[west,south,east,north],rings]){
 if(x<west-26||x>east+26||y<south-18||y>north+18)return 0;
 let inside=false;
 for(const ring of rings){
  let a=ring[0],b=ring[1];
  for(let i=2;i<=ring.length;i+=2){
   const c=i===ring.length?ring[0]:a+ring[i],d=i===ring.length?ring[1]:b+ring[i+1];
   const dx=(c-a)*.78,dy=(d-b)*1.112,px=(x-a)*.78,py=(y-b)*1.112;
   const fraction=Math.max(0,Math.min(1,(px*dx+py*dy)/(dx*dx+dy*dy||1)));
   if(Math.hypot(px-dx*fraction,py-dy*fraction)<=20)return -1;
   if((b>y)!==(d>y)&&x<a+(y-b)*(c-a)/(d-b))inside=!inside;
   a=c;b=d;
  }
 }
 return inside?1:0;
}
const plusDays=(s,n)=>new Date(Date.parse(s)+n*86400000).toISOString().slice(0,10);
const wasteNames=[t('Garbage','Ordures'),t('Recycling','Recyclage'),t('Food scraps','Résidus alimentaires'),t('Organics','Matières organiques')];
function pickupDays(day){
 const {zones,schedules}=data.collections,byKind=new Map(),weekday=new Date(day).getUTCDay();
 for(const zone of zones){
  const match=zoneAt(place.p,zone);
  if(!match)continue;
  const [kind,index]=zone,prev=byKind.get(kind);
  byKind.set(kind,match<0||prev!==undefined&&prev!==index?-1:index);
 }
 return [...byKind].map(([kind,index])=>{
  const rule=schedules[index],offset=rule?.[2]==null?null:(rule[2]+7-weekday)%7;
  const label=rule?rule[fr?1:0]:t('Check address','Vérifier l’adresse');
  return {kind,label,offset};
 }).sort((a,b)=>(a.offset??8)-(b.offset??8)||a.kind-b.kind);
}
const eventEntry={
 open:t('Drop-in','Entrée libre'),register:t('Registration required','Sur inscription'),ticket:t('Ticket required','Billet requis')
};
function weeklyEvents(day,end,near){
 const events=data.events.items.filter(r=>r.start<=end&&r.end>=day&&(mode!==4||!dropIn||r.registration==='open'))
  .map(r=>({...r,distance:near?km(place.p,pt(r.lat,r.lon)):0}));
 const local=events.filter(r=>!place||(near?r.distance<=radius:r.b===place.b));
 const fallback=!local.length&&events.length>0;
 const picks=fallback?events:local;
 // Prefer dated listings over ongoing ranges. For an empty radius,
 // choose the closest alternatives and label them separately.
 const late=+new Date().toLocaleTimeString('en-CA',{hour:'2-digit',hourCycle:'h23',timeZone:'America/Toronto'})>=18;
 const priority=r=>late&&r.end===day?2:r.start<day?1:0;
 picks.sort((a,b)=>(fallback&&near?a.distance-b.distance:0)||
  priority(a)-priority(b)||
  (a.start<day?a.end.localeCompare(b.end):a.start.localeCompare(b.start))||
  a.distance-b.distance||a.title.localeCompare(b.title,'fr'));
 return {count:local.length,fallback,items:fallback?picks.slice(0,3):picks};
}
function eventCard(r,day,near){
 const range=r.start===r.end?(r.start===day?t('Today','Aujourd’hui'):date(r.start)):
  r.start<day?t('Until ','Jusqu’au ')+date(r.end):date(r.start)+' – '+date(r.end);
 const where=near?(r.distance<1?num(Math.round(r.distance*100)*10)+' m':num(+r.distance.toFixed(1))+' km'):data.boroughs[r.b];
 return `<a class="eventLink" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer" hreflang="fr">
  <span><b lang="fr">${esc(r.title)}</b><small>${range} · ${esc(where)} · ${eventEntry[r.registration]}</small></span>
  <span aria-hidden="true">↗</span></a>`;
}
function eventList(events,day,near){
 const n=events.count;
 eventPage=Math.max(0,Math.min(eventPage,Math.ceil(n/3)-1));
 const from=eventPage*3;
 const info=events.fallback?(near?t('Outside your radius · closest options','Hors du rayon choisi · à proximité'):t('Elsewhere in Montréal','Ailleurs à Montréal')):
  !n?t('No listings to show. Check the City calendar.','Aucune sortie à afficher. Consultez le calendrier de la Ville.'):
  (n>3?(from+1)+'–'+Math.min(from+3,n)+t(' of ',' sur ')+num(n):n===1?t('1 event','1 sortie'):num(n)+t(' events',' sorties'))+
  (near?t(' within ',' à moins de ')+(radius<1?num(radius*1000)+' m':num(radius)+' km'):'');
 if(mode===4){
  atlas.view.rows=events.items.map(r=>({...r,p:pt(r.lat,r.lon),k:0}));
  $('note').textContent=t('Events per cluster','Sorties par groupe');
  atlas.draw();
 }
 return `<div class="eventNav"><p role="status">${info}</p>
  ${n>3?`<button id="prevEvents" class="soft" aria-label="${t('Previous events','Sorties précédentes')}" aria-disabled="${from===0}">${icon('arrow')}</button>
  <button id="nextEvents" class="soft" aria-label="${t('Next events','Sorties suivantes')}" aria-disabled="${from+3>=n}">${icon('arrow')}</button>`:''}</div>
  ${events.items.slice(from,from+3).map(r=>eventCard(r,day,near)).join('')}`;
}
function weekPanel(groups,near,delta,freshCount){
 const day=nowDay(),end=plusDays(day,6),stale=day>plusDays(data.asOf,2);
 const days=near&&!stale?pickupDays(day):[],first=days.find(r=>r.offset!=null);
 const events=stale?{count:0,items:[]}:weeklyEvents(day,end,near);
 const n=events.count;
 const count=n===1?t('1 free event','1 sortie gratuite'):num(n)+t(' free events',' sorties gratuites');
 const calendar=t('Free events','Sorties gratuites');
 const schedule=t('Waste pickup','Collectes');
 const headline=first?wasteNames[first.kind]+' · '+first.label:schedule;
 const preview=stale?t('Check City updates','Voir les mises à jour de la Ville'):
  [headline,n?count:calendar,freshCount?num(freshCount)+t(' new',' nouv.'):null].filter(Boolean).join(' · ');
 const notice=groups[2].find(r=>r.type==='waste'&&r.end>=day);
 const work=groups[1].filter(r=>r.start<=end&&r.end>=day);
 work.sort((a,b)=>near?km(a.p,place.p)-km(b.p,place.p):a.start.localeCompare(b.start));
 const road=work[0];
 const pickupInfo=days.length?t('Usual schedule for this point. Check your building, set-out times and holidays.','Jours habituels à cet endroit. Vérifiez les règles de votre immeuble, les heures de dépôt et les jours fériés.'):
  near?t('Check your exact address with the City.','Vérifiez votre adresse auprès de la Ville.'):
  t('Search an address or select a point on the map to see pickup days.','Recherchez une adresse ou sélectionnez un point sur la carte pour voir les jours de collecte.');
 const month=new Date(day+'T12:00:00Z').toLocaleDateString(loc,{month:'short',timeZone:'America/Toronto'}).replace('.','');
 const heading=(n,iconName,label)=>`<h3>${icon(iconName)}${tool?label:`<a class="sectionLink" data-tab="${n}" href="${route(n)}">${label} <span>${t('Open','Ouvrir')}</span>${icon('arrow')}</a>`}</h3>`;
 const pickups=`<section id="pickups">${heading(3,'bin',schedule)}
  ${days.map(({kind,label})=>`<div class="pickup"><span>${wasteNames[kind]}</span><b>${esc(label)}</b></div>`).join('')}
  <p>${pickupInfo}</p>
  ${notice&&place&&!stale?`<a class="wasteNotice" target="_blank" rel="noopener noreferrer" href="${esc(notice.url)}">${t('Recent pickup notice (French)','Avis de collecte récent')} ↗</a>`:''}
  <a id="collectionSource" target="_blank" rel="noopener noreferrer" href="https://montreal.ca/${t('en/info-collections','info-collectes')}">${t('Check my pickup schedule','Vérifier mon horaire de collecte')} ↗</a></section>`;
 const outings=mode===3?'':`<section id="freeEvents">${heading(4,'ticket',calendar)}
  ${mode===4?`<label class="admission"><input type="checkbox" id="dropIn" ${dropIn?'checked':''}>${t('No registration required','Entrée libre uniquement')}</label>`:''}
  <div id="eventList">${eventList(events,day,near)}</div>
  ${events.items.length?`<p>${t('Check times and availability on the City’s French listings.','Vérifiez les horaires et les places disponibles sur le site de la Ville.')}</p>`:''}
  <a target="_blank" rel="noopener noreferrer" hreflang="fr" href="https://montreal.ca/calendrier">${t('Full City calendar (French)','Calendrier de la Ville')} ↗</a></section>`;
 if(tool)return `<nav class="toolNav" aria-label="${t('Neighbourhood tools','Services de quartier')}">${[3,4].map(n=>
   `<a data-tab="${n}" href="${route(n)}" ${mode===n?'aria-current="page"':''}>${icon(n===3?'bin':'ticket')}${names[n]}</a>`).join('')}</nav>
  <div id="weekBody" class="toolBody">${mode===3?pickups:outings}</div>`;
 return `<div id="week">
 <button id="weekToggle" aria-expanded="${weekOpen}" aria-controls="weekBody">
  <span class="dayIcon" aria-hidden="true"><span>${month}</span>${+day.slice(-2)}</span>
  <span>${place?t('Near you this week','Cette semaine près de vous'):t('Montréal this week','Cette semaine à Montréal')}<small>${esc(preview)}</small></span>${icon('arrow')}
 </button>
 <div id="weekBody" ${weekOpen?'':'hidden'}>
  ${delta}
  ${place&&road&&!stale?`<div class="localWork">${icon('work')}<span>${t('Roadwork','Travaux')} · <b>${titleOf(road)}</b><br>${date(road.start)} – ${date(road.end)}</span></div>`:''}
  ${pickups}${outings}
 </div></div>`;
}
function dashboard(){
 const key=placeKey(place)+':'+radius,near=place&&!place.borough,was=baseline[key];
 const groups=[data.permits,data.roads,data.alerts].map((arr,k)=>arr.filter(r=>{
  if(!place)return true;
  if(k===2)return !r.b.length||r.b.includes(place.b);
  return near?r.p&&km(place.p,r.p)<=radius:r.b===place.b;
 }));
 const ids=groups.flat().map(r=>r.id),old=new Set(was||[]),fresh=new Set(ids.filter(id=>!old.has(id)));
 if(!tool&&place&&saved.some(s=>placeKey(s)===placeKey(place))){
  seen[key]=ids;write('seen',seen);
 }
 if(!was)onlyNew=false;
 const display=groups.map(arr=>onlyNew?arr.filter(r=>fresh.has(r.id)):arr);
 if(near)for(const group of display.slice(0,2))group.sort((a,b)=>km(a.p,place.p)-km(b.p,place.p));
 const isSaved=place&&saved.some(s=>placeKey(s)===placeKey(place));
 const delta=isSaved?`<button class="delta" id="delta" aria-pressed="${onlyNew}" ${!was||!fresh.size?'disabled':''}>${!was?t('Saved here. Come back to see changes.','Lieu enregistré. Revenez voir les nouveautés.'):onlyNew?t('See all activity','Toute l’activité'):num(fresh.size)+t(' new since your last visit',' nouveautés depuis votre visite')}</button>`:'';
 if(tool)atlas.view={rows:[],b:place?.borough?place.b:-1,place:near?place.p:null,radius:near&&mode===4?radius:0};
 side.innerHTML=`<div class="topline"><div><div class="eyebrow">${place?esc(place.borough?t('Borough','Arrondissement'):data.boroughs[place.b]):t('City overview','Vue d’ensemble')}</div><h2>${place?esc(place.name):'Montréal'}</h2></div>
 ${place?`<button id="bookmark" class="soft" aria-pressed="${!!isSaved}">${icon('save',isSaved)}${isSaved?t('Saved','Enregistré'):t('Save','Enregistrer')}</button>`:`<span class="cityIcon">${icon('map')}</span>`}</div>
 <div class="areaLine"><select id="area" aria-label="${t('Select area','Choisir un secteur')}">${near?`<option value="-2">${t('Nearby','À proximité')}</option>`:''}${areaOptions(place?.borough?place.b:-2)}</select>
 ${near&&mode!==3?`<select id="radius" aria-label="${t('Radius','Rayon')}">${[.25,.5,1,2,5].map(n=>`<option value="${n}" ${radius===n?'selected':''}>${n<1?n*1000+' m':n+' km'}</option>`).join('')}</select>`:''}</div>
 ${weekPanel(groups,near,delta,isSaved&&was?fresh.size:0)}`+(tool?'':`
 <div role="group" aria-labelledby="layerLabel">
  <div class="layerBar"><b id="layerLabel">${t('Map layers','Sur la carte')}</b>
   <button id="allLayers" aria-label="${t('All layers','Tout afficher')}">${t('All','Tout')}</button>
   <button id="noLayers" aria-label="${t('None — hide all layers','Rien — masquer toutes les catégories')}">${t('None','Rien')}</button>
  </div>
  <div class="filters">${cats.map((n,i)=>`<button data-k="${i}" aria-controls="map list"><span class="layerIcons" aria-hidden="true">${icon(glyph[i])}<i></i></span><strong>${num(display[i].length)}</strong><span>${n}</span></button>`).join('')}</div>
 </div>
 <h3 id="resultTitle"></h3><div id="resultHint" class="muted"></div>
 <div id="list"></div>`);
 if(place)$('bookmark').onclick=savePlace;
 if($('dropIn'))$('dropIn').onchange=e=>{
  dropIn=e.target.checked;eventPage=0;clearTip();dashboard();$('dropIn').focus({preventScroll:true});
  say($('eventList').querySelector('p').textContent);eventCode('event_filter');
 };
 if($('eventList'))$('eventList').onclick=e=>{
  const b=e.target.closest('button');if(!b||b.getAttribute('aria-disabled')==='true')return;
  const day=nowDay();
  eventPage+=b.id==='nextEvents'?1:-1;
  $('eventList').innerHTML=eventList(weeklyEvents(day,plusDays(day,6),near),day,near);
  ($(b.id)||$('weekToggle')||$('dropIn')).focus({preventScroll:true});
  say($('eventList').querySelector('p').textContent);eventCode('event_browse');
 };
 $('area').onchange=e=>{const b=+e.target.value;choose(b<0?null:borough(b));eventCode('select_area')};
 if($('radius'))$('radius').onchange=e=>{radius=+e.target.value;choose(place);eventCode('radius_change')};
 if(tool){atlas.draw();return}
 $('weekToggle').onclick=()=>{
  weekOpen=!weekOpen;$('weekBody').hidden=!weekOpen;$('weekToggle').setAttribute('aria-expanded',weekOpen);
  try{sessionStorage.setItem(weekKey,weekOpen?'open':'closed')}catch{}
  if(weekOpen)eventCode('week_open');
 };
 if(isSaved)$('delta').onclick=()=>{onlyNew=!onlyNew;limit=15;clearTip();dashboard();$('delta').focus({preventScroll:true});eventCode('see_all')};
 const buttons=side.querySelectorAll('.filters button');
 function setLayers(next){
  if(next.every((on,i)=>layers[i]===on))return;
  layers=next;limit=15;clearTip();
  try{sessionStorage.setItem(layerKey,JSON.stringify(layers))}catch{}
  refreshLayers();
  say(layers.some(Boolean)?`${num(rows.length)} ${t('results','résultats')} · ${cats.filter((_,i)=>layers[i]).join(', ')}`:$('resultTitle').textContent);
  eventCode('filter_change');
 }
 buttons.forEach((btn,k)=>btn.onclick=()=>setLayers(layers.map((on,i)=>i===k?!on:on)));
 $('allLayers').onclick=()=>setLayers(cats.map(()=>true));
 $('noLayers').onclick=()=>setLayers(cats.map(()=>false));
 function refreshLayers(){
  buttons.forEach((btn,k)=>btn.setAttribute('aria-pressed',layers[k]));
  $('allLayers').setAttribute('aria-disabled',layers.every(Boolean));
  $('noLayers').setAttribute('aria-disabled',!layers.some(Boolean));
  showLayers(display,near);
 }
 refreshLayers();
}
function showLayers(display,near){
 const enabled=display.filter((_,k)=>layers[k]);
 // Alternate categories so a large permit feed never buries notices or roadwork.
 rows=[];
 for(let i=0;enabled.some(group=>i<group.length);i++){
  for(const group of enabled)if(group[i])rows.push(group[i]);
 }
 const single=enabled.length===1,cat=layers.indexOf(true);
 const headings=[t('Permits issued','Permis délivrés'),t('Street impacts','Entraves prévues'),t('City notices','Avis municipaux')];
 const captions=[t('90 days to ','90 jours au ')+date(data.latest,true),t('Scheduled and upcoming','En cours ou à venir'),t('Published in the last 14 days · check status','Parus ces 14 derniers jours · à vérifier')];
 $('resultTitle').textContent=cat<0?t('Map only','Carte seule'):single?headings[cat]:t('Combined results','Résultats combinés')+' · '+num(rows.length);
 const hints=single?[captions[cat]]:[];
 if(near&&layers[2])hints.push(t('Notices cover the whole borough','Les avis concernent tout l’arrondissement'));
 const unmapped=rows.filter(r=>!r.p).length;
 if(unmapped)hints.push(num(unmapped)+t(' without a map pin',' sans repère sur la carte'));
 $('resultHint').textContent=hints.join(' · ');
 renderList();
 atlas.view={rows:rows.filter(r=>r.p),b:place?.borough?place.b:-1,place:near?place.p:null,radius:near?radius:0};
 $('note').textContent=cat<0?'':t('Records per cluster','Résultats par groupe');atlas.draw();
}
function borough(b){const [name,x,y]=atlas.city.boroughs[b];return {name,b,p:[x,y],borough:true}}
function areaOptions(b){return [t('All boroughs','Tous les arrondissements'),...data.boroughs].map((n,i)=>`<option value="${i-1}" ${i-1===b?'selected':''}>${esc(n)}</option>`).join('')}
function renderList(){
 const mixed=layers.filter(Boolean).length>1;
 if(!layers.some(Boolean)){
  $('list').innerHTML=`<p>${t('Choose one or more layers above to see activity.','Sélectionnez une ou plusieurs catégories ci-dessus pour afficher les résultats.')}</p>`;
  return;
 }
 $('list').innerHTML=rows.slice(0,limit).map((r,i)=>{
 const info=r.k===0?labels[r.type]:r.k===1?labels[r.reason]:t('Notice','Avis');
 const kind=mixed&&r.k!==2?cats[r.k]+' · ':'';
 return `<button data-row="${i}" data-k="${r.k}" class="row"><span class="rowIcon">${icon(glyph[r.k])}</span><span class="copy"><b ${r.k===2?'lang="fr"':''}>${r.k===2?esc(r.title):titleOf(r)}</b><small>${kind}${info} · ${date(r.date||r.start)}${r.k===1?' – '+date(r.end):''}${place&&!place.borough&&r.p&&r.k!==2?' · '+num(+km(r.p,place.p).toFixed(1))+' km':''}</small></span>${icon('arrow')}</button>`;
 }).join('')||`<p role="status">${t('No matching records. Try another category or a wider area.','Aucun résultat. Essayez une autre catégorie ou élargissez le secteur.')}</p>`;
 if(rows.length>limit)$('list').insertAdjacentHTML('beforeend',`<button class="soft" id="more">${t('Show more','Afficher la suite')}</button>`);
 $('list').onclick=e=>{
  let b=e.target.closest('[data-row]');if(b)detail(rows[+b.dataset.row]);
  if(e.target.id==='more'){let i=limit;limit+=20;renderList();side.querySelector('[data-row="'+i+'"]').focus();eventCode('more_results')}
 };
}

// Guess Montréal. Targets are interior reference points from Montréal’s open parks
// inventory, rounded to the same coordinate grid as the Atlas. Keep their order
// stable so the two languages and every visitor get the same daily puzzle.
const pulseQuiz = (() => {
 const places = [
  [37157,56284,'Parc Frédéric-Back','Rue D’Iberville','White spheres dot this former quarry and landfill.','Des sphères blanches parsèment cette ancienne carrière devenue décharge, puis parc.'],
  [44555,50844,'Place Vauquelin','Rue Notre-Dame Est','This little square sits right beside City Hall in Old Montréal.','Cette petite place jouxte l’hôtel de ville, dans le Vieux-Montréal.'],
  [43948,46580,'Parc Arthur-Therrien','Boulevard Gaétan-Laberge','Look for a waterfront park in Verdun, near the bridge to Île des Sœurs.','Cherchez un parc au bord du fleuve à Verdun, près du pont vers l’île des Sœurs.'],
  [43664,55992,'Jardin botanique de Montréal','Boulevard Pie-IX','This vast garden faces the Olympic Park across Sherbrooke.','Ce vaste jardin fait face au Parc olympique, de l’autre côté de la rue Sherbrooke.'],
  [43004,51697,'Square Saint-Louis','Avenue Laval','This leafy square sits just off Saint-Denis, near the pedestrian stretch of Prince-Arthur.','Ce square arboré se trouve tout près de la rue Saint-Denis, dans le prolongement de la partie piétonne de la rue Prince-Arthur.'],
  [39756,44221,'Parc Angrignon','Boulevard des Trinitaires','The western end of the green métro line is next to this huge park.','Ce grand parc longe le terminus ouest de la ligne verte du métro.'],
  [47555,51062,'Parc Jean-Drapeau · Île Notre-Dame','Circuit Gilles-Villeneuve','Find the island with a racing circuit, across the river from the Old Port.','Cherchez l’île qui abrite un circuit automobile en face du Vieux-Port.'],
  [40726,54904,'Parc Molson','Rue D’Iberville','Find the park across from the cinema on Beaubien Est.','Cherchez le parc en face du cinéma de la rue Beaubien Est.'],
  [33586,55578,'Parc Ahuntsic','Rue Lajeunesse','This park is close to Henri-Bourassa métro and shares its name with the neighbourhood.','Près du métro Henri-Bourassa, ce parc porte le nom du quartier.'],
  [43263,50747,'Place des Festivals','Rue Sainte-Catherine Ouest','Jazz crowds gather here in the heart of the Quartier des spectacles.','Les amateurs de jazz se retrouvent ici, au cœur du Quartier des spectacles.'],
  [45627,54744,'Place Simon-Valois','Rue Ontario Est','A small public square marks the junction of Ontario and Valois in Hochelaga.','Une petite place marque le croisement des rues Ontario et Valois à Hochelaga.'],
  [40781,50539,'Parc du Mont-Royal','Chemin Olmsted','Find the vast mountain park overlooking downtown.','Cherchez le grand parc de la montagne qui domine le centre-ville.'],
  [44276,50479,'Place d’Armes','Rue Saint-Jacques','In Old Montréal, find the square between Notre-Dame Ouest and Saint-Jacques.','Dans le Vieux-Montréal, cherchez la place entre les rues Notre-Dame Ouest et Saint-Jacques.'],
  [49061,60134,'Parc de la Promenade-Bellerive','Rue Bellerive','This long strip of green hugs the St. Lawrence in the east end.','Cette longue bande de verdure longe le Saint-Laurent dans l’est de la ville.'],
  [41821,52457,'Place Gérald-Godin','Rue Rivard','Find the square in front of Mont-Royal métro.','Retrouvez la place devant la station de métro Mont-Royal.'],
  [42917,49955,'Square Dorchester','Rue Peel','This downtown square faces Place du Canada across René-Lévesque.','Ce square du centre-ville fait face à la place du Canada, de l’autre côté du boulevard René-Lévesque.'],
  [37157,53529,'Parc Jarry','Boulevard Saint-Laurent','A major tennis stadium borders this park near Little Italy.','Un grand stade de tennis borde ce parc près de la Petite Italie.'],
  [32017,42913,'Parc René-Lévesque','Boulevard Saint-Joseph','This slender peninsula juts into Lac Saint-Louis at the end of the Lachine Canal.','Cette fine péninsule s’avance dans le lac Saint-Louis, au bout du canal de Lachine.'],
  [41656,51504,'Parc Jeanne-Mance','Avenue du Parc','This park faces the eastern slope of Mount Royal across avenue du Parc.','Ce parc fait face au versant est du mont Royal, de l’autre côté de l’avenue du Parc.'],
  [44001,51540,'Place Émilie-Gamelin','Rue Berri','Find the square just outside Berri-UQAM métro, between De Maisonneuve and Sainte-Catherine.','Cherchez la place à la sortie du métro Berri-UQAM, entre le boulevard De Maisonneuve et la rue Sainte-Catherine.'],
  [35604,49488,'Parc Nelson-Mandela','Rue Vézina','This park near Plamondon métro bears the name of a South African president.','Près du métro Plamondon, ce parc porte le nom d’un président sud-africain.'],
  [45152,50837,'Parc du Bassin-Bonsecours','Quai Jacques-Cartier','Head to the basin beside the big Ferris wheel in the Old Port.','Direction le bassin près de la grande roue du Vieux-Port.'],
  [43098,52633,'Parc La Fontaine','Avenue Calixa-Lavallée','Two ponds and a theatre make this park a favourite on the Plateau.','Deux étangs et un théâtre font le charme de ce parc du Plateau.'],
  [41990,48284,'Métro Lionel-Groulx','Avenue Atwater','Green and orange métro lines meet at this station near the Atwater Market.','Les lignes verte et orange se croisent dans cette station près du marché Atwater.'],
  [41220,53217,'Parc Sir-Wilfrid-Laurier','Avenue Laurier Est','A former prime minister gave his name to this park near the railway on the Plateau.','Un ancien Premier ministre a donné son nom à ce parc près de la voie ferrée sur le Plateau.'],
  [43638,51608,'Grande Bibliothèque','Rue Ontario Est','Find the vast public library on Berri near the bus terminal.','Cherchez la grande bibliothèque publique de la rue Berri, près de la gare routière.'],
  [39532,51800,'Parc Outremont','Avenue Saint-Viateur','A small park shares its name with its borough, between Champagneur and Outremont avenues.','Ce parc entre les avenues Champagneur et Outremont porte le nom de son arrondissement.'],
  [45641,50486,'Parc de Dieppe','Avenue Pierre-Dupuy','This point on the Cité du Havre looks back at the Old Port.','Cette pointe de la Cité du Havre offre une vue sur le Vieux-Port.'],
  [40819,52305,'Parc Lahaie','Avenue Laurier Est','Find the pocket of green where Saint-Laurent meets Saint-Joseph in Mile End.','Cherchez ce coin de verdure au croisement des boulevards Saint-Laurent et Saint-Joseph, dans le Mile End.'],
  [44494,50859,'Champ-de-Mars','Rue Saint-Antoine Est','This grassy space stretches behind City Hall along Saint-Antoine.','Cette pelouse s’étend derrière l’hôtel de ville, le long de la rue Saint-Antoine.'],
  [36056,60805,'Parc Aimé-Léonard','Boulevard Gouin Est','Follow Gouin Est to this park on the Rivière des Prairies in Montréal-Nord.','Suivez le boulevard Gouin Est jusqu’à ce parc au bord de la rivière des Prairies à Montréal-Nord.'],
  [41809,51037,'Stade Percival-Molson','Avenue des Pins Ouest','The Alouettes play at this stadium on the slope above McGill.','Les Alouettes jouent dans ce stade sur les hauteurs du campus de McGill.'],
  [43662,53472,'Parc Baldwin','Rue Fullum','Look for the park along Fullum between Rachel and Sherbrooke.','Cherchez le parc qui longe la rue Fullum entre les rues Rachel et Sherbrooke.'],
  [33345,43002,'Musée de Lachine','Chemin du Musée','This museum stands near the western entrance of the Lachine Canal.','Ce musée se trouve près de l’entrée ouest du canal de Lachine.'],
  [43883,50134,'Square Victoria','Rue Saint-Jacques','A queen gave her name to this narrow square near the World Trade Centre Montréal.','Une reine a donné son nom à ce square tout en longueur près du Centre de commerce mondial de Montréal.'],
  [40452,54055,'Parc du Père-Marquette','Rue De Drucourt','Look just across the railway from the Plateau for a park near Marquette and Fabre.','De l’autre côté de la voie ferrée qui borde le Plateau, cherchez le parc près des rues Marquette et Fabre.']
 ];

 const key='guess-v1';
 const dayNumber=()=>Math.floor(Date.parse(today+'T00:00:00Z')/86400000);
 const dailyIndex=()=>dayNumber()%places.length;
 const answerFor=i=>places[i].slice(0,2);
 const validMark=p=>Array.isArray(p)&&p.length===2&&p.every(n=>Number.isFinite(n)&&Math.abs(n)<250000);
 const fmt=(n,d=0)=>n.toLocaleString(t('en-CA','fr-CA'),{minimumFractionDigits:d,maximumFractionDigits:d});
 const range=n=>n<1?fmt(Math.round(n*1000))+' m':fmt(n,n>=10?1:2)+' km';
 const points=n=>Math.round(5000*Math.exp(-Math.max(n-.075,0)/3));
 const visit=()=> {
  let value=read(key,[]);
  return (Array.isArray(value)?value:[]).filter(r=>r&&/^\d{4}-\d{2}-\d{2}$/.test(r.day)&&validMark(r.pin)&&Number.isInteger(r.index)&&places[r.index]);
 };
 let practice=null,chosen=null,selected=null,revealed=false,preview,badSave=false;
 if(state?.game?.day===today){const g=state.game;practice=Number.isInteger(g.practice)&&places[g.practice]?g.practice:null;chosen=validMark(g.chosen)?g.chosen:null;selected=validMark(g.selected)?g.selected:null;revealed=!!g.revealed}
 function clear(){
  practice=chosen=selected=null;revealed=badSave=false;
 }
 function solved(){
  if(practice!==null)return selected;
  return visit().find(o=>o.day===today)?.pin||selected;
 }
 function current(){return practice??visit().find(o=>o.day===today)?.index??dailyIndex()}
 function pick(p){
  if(solved()||!validMark(p))return;
  chosen=p.map(Math.round);
  paint();
  $('announce').textContent=t('Pin placed. Choose Confirm guess or move the pin.','Repère posé. Confirmez votre choix ou déplacez le repère.');
 }
 function confirm(){
  if(!chosen||solved())return;
  selected=chosen.slice();chosen=null;
  if(practice===null){
   const rows=visit().filter(r=>r.day!==today).slice(-364);
   badSave=write(key,[...rows,{day:today,index:dailyIndex(),pin:selected}])===false;
  }
  paint(true);
  $('gameResult').focus();
 }
 function next(daily=false){
  if(!daily){
   const previous=current();
   do {practice=Math.floor(Math.random()*places.length)} while(practice===previous||practice===dailyIndex());
  }else practice=null;
  chosen=selected=null;revealed=false;
  paint(true);
  $('gameTitle').focus();
 }
 function paint(resetMap=false){
  const isDaily=practice===null,idx=current(),answer=answerFor(idx),result=solved(),pin=result||chosen;
  const [, ,name,street,en,fr]=places[idx],clue=t(en,fr);
  const date=new Date(today+'T16:00:00Z').toLocaleDateString(t('en-CA','fr-CA'),{day:'numeric',month:'long',timeZone:'America/Toronto'});
  const tag=isDaily?t('Daily challenge','Défi du jour')+' · '+date:t('Practice round','Entraînement');
  const d=result?km(result,answer):0,score=points(d);
  const tally=visit(),best=Math.max(0,...tally.map(r=>points(km(r.pin,answerFor(r.index)))));
  const title=t('Guess Montréal','Devinez le lieu');
  atlas.view={mark:pin,answer:result?answer:null};
  const side=$('side');
  side.innerHTML=`<div class="guess">
   <div class="eyebrow">${tag}</div>
   <h2 id="gameTitle" tabindex="-1">${title}</h2>
   ${result?`
    <section class="guess-score" id="gameResult" tabindex="-1">
     <strong>${fmt(score)} <small>/ ${fmt(5000)}</small></strong>
     <h3>${esc(name)}</h3>
     <p>${t('Your pin was','Votre repère était à')} <b>${range(d)}</b> ${t('from the target.','de la cible.')}</p>
    </section>
    <p class="guess-key"><span>${t('Your pin','Votre repère')}</span><span>${t('Target','Cible')}</span></p>
    <p>${esc(clue)}</p>
    ${isDaily?'<p class="muted">'+t('Next place at midnight in Montréal.','Nouveau lieu à minuit, heure de Montréal.')+'</p>':''}
    ${isDaily&&badSave?'<p role="alert">'+t('Could not save this result in this browser.','Impossible d’enregistrer ce résultat dans ce navigateur.')+'</p>':''}
    <div class="guess-actions">
     ${isDaily?'<button class="primary" id="gameShare">'+t('Share result','Partager le résultat')+'</button>':''}
     <button class="${isDaily?'soft':'primary'}" id="gamePractice">${isDaily?t('Play a practice round','S’entraîner'):t('Another place','Autre lieu')}</button>
    </div>
    <div id="gameCopy" role="status"></div>
   `:`
    <div class="guess-map" id="gameWindow" aria-hidden="true"></div>
    <p class="guess-clue">${esc(clue)}</p>
    <details id="gameHint" ${revealed?'open':''}>
     <summary>${t('Show a nearby street','Indice sur la rue voisine')}</summary>
     <p>${esc(street)}</p>
    </details>
    <p class="muted">${t('Place your pin on the large map. Use the arrow keys and Enter, or tap. Within 75 m earns 5,000 points.','Posez votre repère sur la grande carte en la touchant ou avec les flèches puis Entrée. À 75 m ou moins, vous gagnez 5 000 points.')}</p>
    <div class="guess-actions">
     <button class="primary" id="gameLock" ${pin?'':'disabled'}>${t('Confirm guess','Valider mon choix')}</button>
     <button class="soft" id="gameMove">${pin?t('Move pin','Déplacer'):t('Go to map','Voir la carte')}</button>
    </div>
   `}
   ${isDaily?'':'<button class="soft" id="gameDaily">'+t('Back to today’s puzzle','Retour au défi du jour')+'</button>'}
   ${tally.length?'<p class="muted">'+t('Daily puzzles played','Défis du jour terminés')+' · '+fmt(tally.length)+'<br>'+t('Best daily score','Meilleur score du jour')+' · '+fmt(best)+'</p>':''}
  </div>`;
  if(!result){
   const box=$('gameWindow'),mini=preview?.c||document.createElement('canvas');
   box.append(mini);
   if(!preview)preview=new Atlas(atlas.city,atlas.s,mini,()=>{});
   preview.view={mystery:true};preview.focus(answer,1600);
   $('gameHint').ontoggle=e=>{revealed=e.target.open};
   $('gameMove').onclick=()=>{$('map').focus();$('map').scrollIntoView({block:'center'})};
   $('gameLock').onclick=confirm;
  }else{
   $('gamePractice').onclick=()=>next();
   if(isDaily)$('gameShare').onclick=async()=>{
    const text=title+' · '+date+' · '+fmt(score)+' / '+fmt(5000)+'\n'+document.querySelector('link[rel="canonical"]').href;
    const box=$('gameCopy');
    try{
     if(navigator.share)await navigator.share({text});
     else{await navigator.clipboard.writeText(text);box.textContent=t('Copied.','Résultat copié.')}
    }catch(e){
     if(e.name==='AbortError')return;
     const input=document.createElement('textarea');
     input.readOnly=true;input.value=text;
     box.textContent=t('Select and copy your score.','Sélectionnez et copiez votre score.');
     input.setAttribute('aria-label',box.textContent);box.append(input);input.select();
    }
   };
  }
  if(!isDaily)$('gameDaily').onclick=()=>next(true);
  if(resetMap){
   side.scrollTop=0;
   if(result)atlas.focus(result.map((n,i)=>(n+answer[i])/2),Math.max(1200,d*1820));
   else{atlas.home();atlas.draw()}
  }else atlas.draw();
 }
 return {paint,pick,clear,state:()=>({day:today,chosen,selected,revealed,practice})};
})();
function gamePanel(resetMap=false){pulseQuiz.paint(resetMap)}
function gamePick(p){pulseQuiz.pick(p)}

function pause(){clearInterval(timer);timer=null}
function historyPanel(){
 const opts=years.map(({year},i)=>`<option value="${i}" ${compare===i?'selected':''}>${year}</option>`).join('');
 side.innerHTML=`<div class="eyebrow">${t('Time Machine','Voyage dans le temps')}</div>
 <div class="topline"><h2 id="year"></h2><button class="primary" id="play"></button></div>
 <select id="region" aria-label="${t('Borough','Arrondissement')}">${areaOptions(area)}</select>
 <div id="chart" aria-hidden="true"></div>
 <input id="scrub" type="range" min="0" max="${years.length-1}" value="${yearIdx}" aria-label="${t('Permit year','Année de délivrance')}">
 <div class="topline muted"><span>1990</span><span>${years.at(-1).year}</span></div>
 <div id="summary"></div>
 <div class="areaLine"><label for="compare">${t('Compare with','Comparer à')}</label><select id="compare">${opts}</select></div>
 <div id="diff" role="status"></div>
 <p class="muted">${t('Permit coverage varies by borough and year. Circles group mapped records into roughly 700 m cells. Totals include permits with no coordinates.','La couverture varie selon l’année et l’arrondissement. Les cercles regroupent les permis par maille d’environ 700 m. Les totaux incluent les permis sans coordonnées.')}</p>`;
 $('region').onchange=e=>{area=+e.target.value;paintHistory();frame();eventCode('select_area')};
 $('compare').onchange=e=>{compare=+e.target.value;paintHistory();eventCode('history_compare')};
 $('play').onclick=()=>{
  if(timer){pause();eventCode('history_pause')}
  else{
   if(yearIdx===years.length-1)yearIdx=0;
   timer=setInterval(()=>{yearIdx++;if(yearIdx>=years.length-1)pause();paintHistory()},matchMedia('(prefers-reduced-motion: reduce)').matches?1800:1000);
   eventCode('history_play');
  }
  paintHistory();
 };
 $('scrub').oninput=e=>{pause();yearIdx=+e.target.value;paintHistory()};
 $('scrub').onchange=()=>eventCode('history_year');
 $('summary').onclick=e=>{const btn=e.target.closest('button');if(!btn)return;series=series===+btn.dataset.i?-1:+btn.dataset.i;paintHistory();$('summary').querySelector('[data-i="'+btn.dataset.i+'"]').focus({preventScroll:true});eventCode('history_filter')};
 paintHistory();
}
function paintHistory(){
 clearTip();
 const y=years[yearIdx],sum=vals=>series<0?vals.reduce((n,x)=>n+x,0):vals[series];
 const totals=years.map(z=>area>=0?z.counts[area]:codes.map((_,i)=>z.counts.reduce((n,c)=>n+c[i],0)));
 const values=totals.map(sum),max=Math.max(1,...values),n=values[yearIdx],c=values[compare],start=totals.findIndex(row=>row.some(Boolean));
 $('year').textContent=y.year;
 $('play').textContent=timer?t('Ⅱ Pause','Ⅱ Pause'):t('▶ Play','▶ Lecture');
 $('chart').innerHTML=values.map((v,i)=>`<i style="height:${v?Math.max(2,100*v/max):0}%" class="${i===yearIdx?'current':i===compare?'base':''}"></i>`).join('');
 $('scrub').value=yearIdx;$('scrub').setAttribute('aria-valuetext',String(y.year));
 $('summary').innerHTML=`<h3>${yearIdx<start?t('No coverage','Données indisponibles'):num(n)+' '+(series<0?t('permits','permis'):labels[codes[series]].toLowerCase())}</h3>
 <div class="types">${codes.map((code,i)=>`<button data-i="${i}" aria-pressed="${series===i}">${labels[code]} <b>${yearIdx<start?'—':num(totals[yearIdx][i])}</b></button>`).join('')}</div>`;
 $('diff').textContent=(Math.min(yearIdx,compare)<start?t('Records begin in ','Les données commencent en ')+years[start].year:(n>c?'+':'')+num(n-c)+t(' permits vs. ',' permis par rapport à ')+years[compare].year)+(Math.max(yearIdx,compare)===years.length-1?t(' · Partial year to ',' · Année partielle au ')+date(data.latest,true):'');
 $('note').textContent=t('Larger circles = more permits','Grands cercles = plus de permis');
 atlas.view={history:y.bins.filter(r=>area<0||area===r[2]).map(r=>[pt(r[0],r[1]),sum(r.slice(3))]).filter(a=>a[1]),b:area};
 atlas.draw();
}
function sources(){
 const src=[['permis-construction',cats[0]],['info-travaux',cats[1]],['avis-alertes',cats[2]],['info-collectes',t('Waste pickup','Collectes')],['evenements-publics',t('Events','Événements')],['geobase',t('Streets','Voirie')],['limites-administratives-agglomeration',t('Boroughs','Arrondissements')],['limites-terrestres',t('Shorelines','Rives')],['grands-parcs-parcs-d-arrondissements-et-espaces-publics',t('Parks','Parcs')]];
 $('credits').innerHTML=`<p>${t('Adapted from','Données adaptées de')} Ville de Montréal · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></p>`+src.map(([u,name])=>`<a href="https://donnees.montreal.ca/dataset/${u}">${name}</a>`).join(' · ');
 const stamps=[data.updated.permits,data.updated.roads,data.updated.alerts,data.collections.updated,data.events.updated];
 $('fresh').innerHTML=stamps.map((s,i)=>src[i][1]+' · '+date(new Date(s).toLocaleDateString('en-CA',{timeZone:'America/Toronto'}),true)).join('<br>')+`<p>${t('Checked daily. The City publishes events daily, permits weekly and collection zones monthly. Notices and events use official French titles. Addresses are estimated from street ranges.','Vérification quotidienne. La Ville publie les événements chaque jour, les permis chaque semaine et les secteurs de collecte chaque mois. Les titres des avis et des événements sont ceux de la Ville. Les adresses sont estimées à partir des numéros de rue.')}</p>`;
}
$('info').onclick=()=>{$('about').showModal();eventCode('sources_open')};
$('closeInfo').onclick=()=>$('about').close();
$('clear').onclick=()=>{if(!confirm(t('Remove all saved places and game results from this browser?','Effacer vos lieux et vos scores dans ce navigateur ?')))return;
 try{clearing=true;Object.keys(localStorage).filter(k=>k.startsWith(prefix)).forEach(k=>localStorage.removeItem(k));sessionStorage.removeItem('pulseSwitch');Object.keys(sessionStorage).filter(k=>k.startsWith(prefix)).forEach(k=>sessionStorage.removeItem(k));pulseQuiz.clear();location.reload()}catch{clearing=false;$('clear').textContent=t('Storage unavailable','Stockage indisponible')}};
document.addEventListener('click',e=>{
 const link=e.target.closest('main a[href^="https://"]');
 if(link)eventCode(link.matches('.eventLink')?'event_open':link.id==='collectionSource'?'collection_source':'official_source');
});
function installData(d,h){
 data=d;years=h.years;
 [data.permits,data.roads,data.alerts].forEach((g,k)=>g.forEach(r=>{r.k=k;r.p=r.lat&&r.lon?pt(r.lat,r.lon):null}));
 sources();
}
function stamp(day){
 const late=day>plusDays(data.asOf,2);
 $('stamp').classList.toggle('late',late);
 $('message').textContent=late?t('Update overdue. Check city sources for current conditions.','Mise à jour en retard. Vérifiez les conditions auprès de la Ville.'):'';
 $('stamp').textContent=t('City data checked ','Données vérifiées le ')+date(data.asOf,true);
}
// Keep a long-lived dashboard current without interrupting a search, game
// or time comparison. Refresh dated listings even before the morning build.
let shownDay=today,lastCheck=0,checking=false;
function busy(){return document.hidden||tab!==0||!tip.hidden||$('about').open||!$('results')?.hidden}
async function refreshDay(){
 const day=nowDay();
 if(checking||busy())return;
 const redraw=()=>{
  const top=side.scrollTop,focus=side.contains(document.activeElement)?document.activeElement:null;
  const selector=focus?.matches('[data-k]')?'[data-k="'+focus.dataset.k+'"]':null;
  dashboard();stamp(day);shownDay=day;
  if(focus)($(focus.id)||(selector&&side.querySelector(selector))||$('weekToggle')||$('area')).focus({preventScroll:true});
  side.scrollTop=top;
 };
 if(day!==shownDay){eventPage=0;redraw()}
 if(day<=data.asOf||Date.now()-lastCheck<1800000)return;
 checking=true;
 try{
  const v=Math.floor(Date.now()/900000);
  const d=await loadData('now',v);
  const h=d.latest===data.latest?{years,latest:data.latest}:await loadData('history',v);
  if(busy())return;
  lastCheck=Date.now();
  if(d.asOf>data.asOf&&d.asOf<=day&&d.latest===h.latest&&d.events&&d.collections&&
     d.boroughs.every((name,i)=>name===data.boroughs[i])){
   installData(d,h);redraw();
  }
 }catch{lastCheck=Date.now();stamp(day)}
 finally{checking=false}
}
async function init(){
 try{
 const [d,h,city,streets]=await snapshots();
 installData(d,h);yearIdx=years.length-1;compare=Math.max(0,yearIdx-10);
 if(state){
  ({place,radius,limit,area,series,onlyNew}=state);eventPage=state.eventPage||0;restoreLayers(state.layers);yearIdx=state.yearIdx??yearIdx;compare=state.compare??compare;
 }else if(saved.length)place=saved[0];
 $('controls').innerHTML=[['plus','+',t('Zoom in','Zoom avant')],['minus','−',t('Zoom out','Zoom arrière')],['reset',icon('reset'),t('Recenter map','Recentrer la carte')]].map(([id,body,name])=>`<button id="${id}" title="${name}" aria-label="${name}">${body}</button>`).join('');
 $('controls').onclick=e=>{const id=e.target.closest('button')?.id;if(!id)return;clearTip();if(id==='reset'){frame()}else atlas.zoom(id==='plus'?.6:1.66);if(tab!==2)eventCode(id==='reset'?'map_reset':'map_zoom')};
 stamp(today);
 document.querySelector('.atlas').hidden=false;
 const view=state?.views?.[mode];
 const restore=view&&(mode===1||mode===2||(view.place===placeKey(place)&&view.radius===radius));
 if(mode!==state?.mode&&(mode===4||state?.mode===4))eventPage=0;
 atlas=new Atlas(city,streets,$('map'),pick);startView(tool?0:mode,!!restore);
 if(restore)atlas.focus(view.center,view.span);
 if(state?.q&&$('query'))$('query').value=state.q;
 if(restore&&view.scroll)side.scrollTop=view.scroll;
 if(restore&&view.sel&&rows){const r=rows.find(a=>a.id===view.sel);if(r)detail(r,true)}
 document.fonts.ready.then(()=>atlas.draw());
 lastCheck=Date.now();
 document.addEventListener('visibilitychange',refreshDay);
 setInterval(refreshDay,60000);
 }catch(error){
  console.error(error);pause();document.querySelector('.atlas').hidden=true;
  $('message').innerHTML=t('Couldn’t load a consistent city update. Check your connection. ','Impossible de charger les données. Vérifiez votre connexion. ')+`<button id="retry" class="primary">${t('Retry','Réessayer')}</button>`;
  eventCode('data_error');$('retry').onclick=()=>{eventCode('retry');location.reload()};
 }
}
init();

