'use strict';
// City coordinates in 1e-5 degrees. Local equirectangular projection in metres.
const pt=(lat,lon)=>[(lon+74)*1e5,(lat-45)*1e5];
const km=(p,q)=>Math.hypot((p[0]-q[0])*.78,(p[1]-q[1])*1.112)/1000;
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,' ').trim().replace(/\bst\b/g,'saint').replace(/\bste\b/g,'sainte').replace(/\b(boul|blvd)\b/g,'boulevard').replace(/\bav\b/g,'avenue');
class Atlas {
 constructor(city,streets,c,choose){
  this.city=city;this.s=streets;this.c=c;this.view={};this.g=c.getContext('2d');this.choose=choose;
  this.index=streets.names.map(n=>[norm(n),[]]);
  for(let r of streets.segments)this.index[r[0]][1].push(r);
  this.home();new ResizeObserver(()=>this.draw()).observe(c);
  matchMedia('(prefers-color-scheme:dark)').addEventListener('change',()=>this.draw());
  let drag;
  c.onpointerdown=e=>{
   if(e.button||!e.isPrimary)return;
   c.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,...this.center];
  };
  c.onpointermove=e=>{
   if(!drag||!e.isPrimary)return;
   const dx=e.clientX-drag[0],dy=e.clientY-drag[1];
   if(Math.hypot(dx,dy)>5||drag.moved){
    drag.moved=true;
    this.center=[drag[2]-dx/this.u/.78,drag[3]+dy/this.u/1.112];this.queue();
   }
  };
  c.onpointercancel=()=>drag=null;
  c.onpointerup=e=>{
   if(!drag||!e.isPrimary)return;
   let moved=drag.moved;drag=null;
   if(!moved)this.pick(e.offsetX,e.offsetY);
   else this.draw();
  };
  c.onkeydown=e=>{
   const d={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]}[e.key];
   if(d){this.center=this.center.map((v,i)=>v+d[i]*this.span*.09/(i?1.112:.78));this.draw()}
   else if(e.key==='Enter'||e.key===' ')this.pick(this.w/2,this.h/2);
   else if(['+','=','-'].includes(e.key))this.zoom(e.key==='-'?1.6:.625);
   else return;
   e.preventDefault();
  };
 }
 search(query){
  let q=norm(query).replace(/ montreal( qc)?$/,'');if(q.length<2)return [];
  const m=q.match(/^(\d{1,6})[a-z]? (.+)$/),n=m&&+m[1];
  if(m)q=m[2];
  const out=[];
  if(!m)this.city.boroughs.forEach(([name,x,y],b)=>{if(norm(name).includes(q))out.push({name,b,p:[x,y],borough:true})});
  const matches=[];
  this.index.forEach(([key,segments],i)=>{
   const start=key.indexOf(q);if(start<0)return;
   const byArea=new Map();
   for(const r of segments){
    if(m){
     for(const a of [2,4]){
      let l=r[a],h=r[a+1];
      if(!l||!h||n<Math.min(l,h)||n>Math.max(l,h)||(l%2===h%2&&n%2!==l%2))continue;
      byArea.set(r[1],[r,l===h?.5:(n-l)/(h-l)]);
     }
    }else{
     if(!byArea.has(r[1]))byArea.set(r[1],[]);
     byArea.get(r[1]).push(r);
    }
   }
   for(const [b,list] of byArea){
    const [r,a]=m?list:[list[list.length>>1],.5];
    const p=[7,8].map((j,k)=>Math.round(r[j]*(1-a)+r[r.length-2+k]*a));
    matches.push({p,b,name:(m?n+' ':'')+this.s.names[i],rank:key.length+(start===0||key.endsWith(' '+q)?0:18)});
   }
  });
  return out.concat(matches.sort((a,b)=>a.rank-b.rank)).slice(0,12);
 }
 home(){this.center=pt(45.531,-73.585);this.span=17800}
 focus(p,span){this.center=p.slice();this.span=span;this.draw()}
 zoom(f){this.span=Math.min(65000,Math.max(450,this.span*f));this.draw()}
 xy(p){return [this.w/2+(p[0]-this.center[0])*.78*this.u,this.h/2-(p[1]-this.center[1])*1.112*this.u]}
 pick(x,y){
  let hit=this.hits.find(h=>Math.hypot(h.x-x,h.y-y)<=h.r+5);
  this.choose([this.center[0]+(x-this.w/2)/this.u/.78,this.center[1]-(y-this.h/2)/this.u/1.112],hit);
 }
 queue(){if(!this.frame)this.frame=requestAnimationFrame(()=>{this.frame=0;this.draw()})}
 draw(){
  const c=this.c,g=this.g,w=this.w=c.clientWidth,h=this.h=c.clientHeight;
  if(!w||!h)return;
  this.center=[Math.min(53500,Math.max(3500,this.center[0])),Math.min(73500,Math.max(39100,this.center[1]))];
  const d=Math.min(devicePixelRatio,2),u=this.u=Math.min(w,h*1.38)/this.span;
  const v=this.view,D=matchMedia('(prefers-color-scheme:dark)').matches;
  if(c.width!==Math.round(w*d)||c.height!==Math.round(h*d)){c.width=Math.round(w*d);c.height=Math.round(h*d)}
  g.setTransform(d,0,0,d,0,0);g.fillStyle=D?'#0a2543':'#a8d9f4';g.fillRect(0,0,w,h);
  g.beginPath();
  for(let y=0;y<h;y+=15)for(let x=-10+(y%2)*26;x<w;x+=52){g.moveTo(x,y);g.quadraticCurveTo(x+6,y-3,x+12,y);g.quadraticCurveTo(x+18,y+3,x+24,y)}
  g.strokeStyle=D?'#153854':'#c6e8fa';g.lineWidth=1;g.stroke();
  const sx=.78*u,sy=-1.112*u,X=w/2-this.center[0]*sx,Y=h/2-this.center[1]*sy;
  function line(r,i=0){
   g.moveTo(X+r[i]*sx,Y+r[i+1]*sy);
   for(let j=i+2;j<r.length;j+=2)g.lineTo(X+r[j]*sx,Y+r[j+1]*sy);
  }
  function pass(paths,fill,stroke,width){
   g.beginPath();for(let p of paths)line(p);
   if(fill){g.fillStyle=fill;g.fill('evenodd')}
   if(stroke){g.lineWidth=width;g.strokeStyle=stroke;g.stroke()}
  }
  const {land,parks,roads,boroughs}=this.city;
  pass(land,D?'#273b53':'#edece4',D?'#384c67':'#8cc9e4',1.4);
  g.save();g.clip('evenodd');
  if(v.b>=0)pass(boroughs[v.b][3],D?'#364e69':'#dee8ff');
  pass(parks.map(p=>p[1]),D?'#225551':'#b1dfba');
  const labels=[];
  const drawRoads=(major)=>{
   g.beginPath();
   for(const r of this.s.segments){
    if(Boolean(r[6])!==major)continue;
    let x=X+sx*r[7],y=Y+sy*r[8];if(x< -200||x>w+200||y< -200||y>h+200)continue;
    line(r,7);
    if(major&&u>.095&&r.length>=11)labels.push([this.s.names[r[0]],x,y,Math.atan2(sy*(r[10]-r[8]),sx*(r[9]-r[7]))]);
   }
   g.strokeStyle=D?'#51627a':'#ffffff';g.lineWidth=major?Math.max(1.8,Math.min(11,u*18)):Math.max(.55,Math.min(7,u*9));g.stroke();
  };
  if(u>.016)drawRoads(false);
  pass(roads,null,D?'#586f87':'#fff',Math.min(13,Math.max(1.8,u*20)));
  if(u>.04)drawRoads(true);
  if(v.b>=0){g.setLineDash([5,5]);pass(boroughs[v.b][3],null,D?'#a8d8fc':'#335cb6',2);g.setLineDash([])}
  g.restore();
  function dot(x,y,r,fill,border,lw=2){
   g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.fillStyle=fill;g.fill();
   if(border){g.strokeStyle=border;g.lineWidth=lw;g.stroke()}
  }
  this.hits=[];
  if(v.history){
   for(const [p,n] of v.history){let [x,y]=this.xy(p);dot(x,y,Math.min(28,1.3+Math.sqrt(n)*Math.min(1.85,u*23)),D?'#ffc068af':'#1645b5a8',D?'#ffdeac':'#113eab',.8)}
  }
  if(v.radius){let [x,y]=this.xy(v.place);dot(x,y,v.radius*1000*u,'#1645b510',D?'#accffe':'#194cb7')}
  const used=[],seen=new Set();
  function label(name,x,y,size=12,color=D?'#f4f6fc':'#344767',angle=0){
   if(x<8||x>w-8||y<(v.rows?68:12)||y>h-25||seen.has(name))return;
   g.font='bold '+size+'px "AJ DM Sans",sans-serif';g.textAlign='center';g.textBaseline='middle';
   const a=g.measureText(name).width/2;
   if(x<a-3||x>w-a+3||used.some(([i,j,k])=>Math.abs(i-x)<a+k+7&&Math.abs(y-j)<(angle?70:29)))return;
   seen.add(name);used.push([x,y,a]);g.save();g.translate(x,y);g.rotate(Math.abs(angle)>Math.PI/2?angle+Math.PI:angle);
   g.lineWidth=3;g.lineJoin='round';g.strokeStyle=D?'#243850':'#ffffffea';g.strokeText(name,0,0);g.fillStyle=color;g.fillText(name,0,0);g.restore();
  }
  const districts=[['MONTRÉAL',45.502,-73.568],['Le Plateau',45.524,-73.578],['Rosemont',45.554,-73.587],['Verdun',45.46,-73.568],['Mile End',45.526,-73.603],['Villeray',45.552,-73.625],['Hochelaga',45.544,-73.541],['Outremont',45.519,-73.613],['Ahuntsic',45.555,-73.667],['Saint-Henri',45.477,-73.586],['Saint-Laurent',45.506,-73.683],['Côte-des-Neiges',45.498,-73.63],['Anjou',45.606,-73.558],['LaSalle',45.434,-73.629],['Lachine',45.44,-73.69],['Saint-Léonard',45.584,-73.592],['Pointe-aux-Trembles',45.657,-73.5],['Griffintown',45.49,-73.565]];
  function placeLabels(){if(!v.mystery){
   if(u<.22)for(let [name,lat,lon] of districts){let [x,y]=this.xy(pt(lat,lon)),size=name==='MONTRÉAL'?17:13;for(let dy of [0,-32,32])label(name,x,y+dy,size)}
   if(u>.07)for(let [name,r] of parks){
    if(name&&r.length>12)label(name,...this.xy([r[0],r[1]]),11,D?'#a2edd5':'#206650')
   }
   for(let [name,x,y,a] of labels)label(name,x,y,11,D?'#c2d5e6':'#48566a',a);
  }
  }
  const cell=u>.4?48:Math.min(122,Math.max(78,w/6));
  const clusters=v.rows?.length?this.clusters(v,cell):[];
  const colors=['#1645b5','#ae4012','#7042a0'];
  for(const {rows,x,y,center} of clusters){
   const kinds=new Set(rows.map(row=>row.k));
   const mixed=kinds.size>1,r=(rows.length>99?20:rows.length>9?17:14)+(mixed?3:0);
   const [cx,cy]=this.xy(center);
   if(Math.hypot(x-cx,y-cy)>r+3){
    g.beginPath();g.moveTo(cx,cy);g.lineTo(x,y);
    g.lineWidth=1.5;g.strokeStyle=D?'#d8e7ff':'#46556e';g.stroke();
   }
   const color=mixed?'#0b1833':colors[rows[0].k];
   g.shadowBlur=5;g.shadowOffsetY=2;g.shadowColor='#122c5544';dot(x,y,r,color,'#fff',2.5);g.shadowBlur=g.shadowOffsetY=0;
   // The ring identifies which layers are present. The number is their combined count.
   if(mixed){
    const arc=2*Math.PI/kinds.size;
    let start=-Math.PI/2;
    for(const k of [...kinds].sort()){
     g.beginPath();g.arc(x,y,r-3,start+.035,start+arc-.035);
     g.strokeStyle=['#659fff','#ff9c55','#d19aff'][k];g.lineWidth=4;g.stroke();
     start+=arc;
    }
   }
   g.fillStyle='#fff';g.font='800 13px "AJ DM Sans",sans-serif';g.textAlign='center';g.textBaseline='middle';g.fillText(rows.length,x,y);
   this.hits.push({x,y,r,rows,center});used.push([x,y,r]);
  }
  placeLabels.call(this);
  if(v.mark&&v.answer){g.beginPath();g.moveTo(...this.xy(v.mark));g.lineTo(...this.xy(v.answer));g.strokeStyle='#0b1833';g.setLineDash([5,4]);g.lineWidth=3;g.stroke();g.setLineDash([])}
  for(const [p,col] of [[v.place,'#0b1833'],[v.mark,'#db482a'],[v.answer,'#087358']])if(p){
   const [x,y]=this.xy(p);dot(x,y,17,col+'38');dot(x,y,9,col,'white',3);
  }
  const scale=[25,50,100,200,500,1000,2000,5000,10000].filter(n=>n*u<85).pop()||10;
  g.fillStyle=D?'#0B1833ee':'#ffffffed';g.fillRect(8,h-28,Math.max(45,scale*u)+12,22);
  g.fillStyle=D?'white':'#0b1833';g.fillRect(14,h-10,scale*u,2);g.font='bold 11px Arial';g.textAlign='left';g.fillText(scale>=1000?scale/1000+' km':scale+' m',14,h-17);
 }
 // Give the controls and selected address room. A tap still zooms to the
 // coordinates of the records, even when the count has been moved aside.
 clusters(view,cell){
  const {w,h}=this,origin=this.c.getBoundingClientRect();
  const boxes=[...this.c.parentElement.querySelectorAll('.box,#controls,#note')].map(el=>{
   const b=el.getBoundingClientRect();
   return [b.left-origin.left,b.top-origin.top,b.right-origin.left,b.bottom-origin.top];
  });
  boxes.push([0,h-29,100,h]);
  const pins=[view.place,view.mark].filter(Boolean).map(p=>this.xy(p));
  const groups=new Map(),placed=[];
  const visible=(x,y,r)=>x>=r&&x<=w-r&&y>=r&&y<=h-r&&
   boxes.every(([l,t,right,b])=>x<l-r||x>right+r||y<t-r||y>b+r);
  for(const row of view.rows){
   const [x,y]=this.xy(row.p);
   if(!visible(x,y,0))continue;
   const key=Math.floor(x/cell)+','+Math.floor(y/cell);
   if(!groups.has(key))groups.set(key,[]);
   groups.get(key).push(row);
  }
  const average=rows=>[0,1].map(i=>rows.reduce((sum,row)=>sum+row.p[i],0)/rows.length);
  for(const rows of groups.values()){
   const center=average(rows),[cx,cy]=this.xy(center);
   const close=placed.find(p=>Math.hypot(cx-p.x,cy-p.y)<48);
   if(close){close.rows.push(...rows);close.center=average(close.rows);continue}
   let found=false;
   search:for(let d=0;d<=60;d+=6)for(let i=0;i<(d?16:1);i++){
    const a=i*Math.PI/8,x=cx+Math.cos(a)*d,y=cy+Math.sin(a)*d;
    if(!visible(x,y,27)||pins.some(([px,py])=>Math.hypot(x-px,y-py)<39)||
       placed.some(p=>Math.hypot(x-p.x,y-p.y)<51))continue;
    placed.push({x,y,rows,center});found=true;break search;
   }
   if(!found&&placed.length){
    const distance=p=>Math.hypot(cx-p.x,cy-p.y);
    const nearest=placed.reduce((a,b)=>distance(a)<distance(b)?a:b);
    nearest.rows.push(...rows);nearest.center=average(nearest.rows);
   }
  }
  return placed;
 }
}
