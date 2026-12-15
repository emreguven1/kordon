'use strict';
const $=id=>document.getElementById(id);
const icons={
 kalite:'M3 5h18v14H3zM3 10h18M9 10v9m3-5 2 2 4-4',
 devir:'M4 5h16v16H4zM9 3h6v4H9zM8 12h8M8 16h5',
 plan:'M3 5h18v16H3zM7 3v4m10-4v4M3 10h18M7 14h2m3 0h2m3 0h.1M7 17h2m3 0h2',
 genel:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 sunucular:'M3 3h18v7H3zM3 14h18v7H3zM6 6.5h1M6 17.5h1',
 disk:'M3 14h18v6H3zM3 14l3-10h12l3 10M6 17h1m3 0h1',
 isler:'M3 3h6v6H3zM15 15h6v6h-6zM9 6h5q4 0 4 4v5M6 9v6q0 3 3 3h2',
 yedek:'M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0M4 6v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0',
 siteler:'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0M2 12h20M12 2q-9 10 0 20 9-10 0-20',
 konteyner:'M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5',
 repolar:'M5 4v12m0-12a2 2 0 1 0 .01 0M5 16a3 3 0 1 0 .01 0M18 3a3 3 0 1 0 .01 0M18 9q0 9-10 9',
 alarmlar:'M4 17h16l-2-3V9a6 6 0 0 0-12 0v5zM10 20q2 2 4 0M12 2v1',
 olaylar:'M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v5l4 2',
 nobet:'M22 2 11 13M22 2l-7 20-4-9-9-4z',
 servis:'M2 12h5l3-9 4 18 3-9h5',
 search:'M3 10a7 7 0 1 0 14 0 7 7 0 1 0-14 0M16 16l5 5',
 refresh:'M20 9a8.5 8.5 0 0 0-15-3l-2 4m0-6v6h6M4 15a8.5 8.5 0 0 0 15 3l2-4m0 6v-6h-6',
 menu:'M3 6h18M3 12h18M3 18h18',right:'M9 5l7 7-7 7',arrow:'M4 12h16m-6-6 6 6-6 6',
 close:'M6 6l12 12M18 6 6 18',warn:'M12 3 2 20h20zM12 9v5m0 3v.1',
 help:'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0M9.5 9.2a2.6 2.6 0 1 1 3.6 2.4c-.7.3-1.1.9-1.1 1.6v.5M12 17v.1',
 up:'M5 19 19 5M6 5h13v13',down:'M12 3v13m-5-5 5 5 5-5M4 18v3h16v-3',
 check:'M4 12l5 5L20 6'
};
const esc=x=>String(x??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ic=(n,z=18)=>`<svg width="${z}" height="${z}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="${icons[n]}"/></svg>`;
const mark=(n,c='ok')=>`<span class="mark ${c}">${ic(n,19)}</span>`;
const badge=(s,c='muted')=>`<span class="badge ${c}">${esc(s)}</span>`;
const link=(k,s='Tümünü gör')=>`<a class="link" href="#${k}">${s} ${ic('arrow',15)}</a>`;
const head=(s,x='')=>`<div class="head"><h2>${esc(s)}</h2>${x}</div>`;
const block=(s,x,end='')=>`<section>${head(s,end)}${x||empty('Kayıt yok')}</section>`;
// Başlıkta yol/iş adı gibi kimlikler büyük harfe çevrilmez (Türkçe İ dönüşümü adları bozar)
const blockId=(s,id,x,end='')=>`<section><div class="head"><h2>${esc(s)} · <span class="id">${esc(id)}</span></h2>${end}</div>${x||empty('Kayıt yok')}</section>`;
const pair=(s,x)=>`<div class="pair"><span>${esc(s)}</span><strong>${esc(x)}</strong></div>`;
const empty=s=>`<div class="empty">${esc(s)}</div>`;
const bar=(x,c)=>x==null?'':`<svg class="bar ${c}" aria-hidden="true"><rect width="${Math.min(100,Math.max(0,+x))}%" height="6" rx="3"/></svg>`;
const num=(x,n=1)=>x==null?'—':Number(x).toLocaleString('tr-TR',{maximumFractionDigits:n});
const date=(t,day=true)=>t?new Date(typeof t==='number'?t*1000:t).toLocaleString('tr-TR',{timeZone:'Europe/Istanbul',day:day?'2-digit':undefined,month:day?'short':undefined,hour:'2-digit',minute:'2-digit'}):'—';
const duration=t=>t==null?'—':t<60?'1 dk altı':t<3600?Math.floor(t/60)+' dk':t<86400?Math.floor(t/3600)+' sa':Math.floor(t/86400)+' gün';
const ago=t=>t?D.ts-t<60?'şimdi':duration(D.ts-t)+' önce':'kayıt yok';
const names={genel:'Genel bakış',devir:'Ne değişti',alarmlar:'Açık alarmlar',olaylar:'Alarm geçmişi',nobet:'Bildirimler',isler:'Veri akışları',kalite:'Veri kalitesi',yedek:'Yedekler',plan:'İş takvimi',siteler:'Siteler',sunucular:'Sunucular',disk:'Diskler',konteyner:'Konteynerler',servis:'Servisler',repolar:'Repolar'};
// Beş bölüm: [ad, kısa ad, simge, sekmeler]. Eski adresler (#kalite, #disk…) bölüm içinde sekme olarak çalışır.
const sections=[
 ['Genel bakış','Genel','genel',[['genel','Özet'],['devir','Ne değişti']]],
 ['Alarmlar','Alarmlar','alarmlar',[['alarmlar','Açık'],['olaylar','Geçmiş'],['nobet','Bildirimler']]],
 ['Veri','Veri','yedek',[['isler','Akışlar'],['kalite','Kalite'],['yedek','Yedekler'],['plan','Takvim']]],
 ['Siteler','Siteler','siteler',[['siteler','Siteler']]],
 ['Teknik','Teknik','sunucular',[['sunucular','Sunucular'],['disk','Diskler'],['konteyner','Konteynerler'],['servis','Servisler'],['repolar','Repolar']]]];
const sectionOf=p=>sections.find(s=>s[3].some(([k])=>k===p))||sections[0];
const lev={kritik:['Kritik','bad'],onemli:['Önemli','warn'],ozet:['Bilgi','info']};
const server=x=>x;
// Sunucunun kendi sağlığı: rapor, disk eşiği, konteyner. İş sonuçları Veri bölümünde sayılır.
const serverState=s=>s.bayat?'bad':s.diskler.some(d=>d.bos_gb!=null&&d.bos_gb<d.alt_gb)||s.konteyner.eksik.length||s.konteyner.sagliksiz.length?'warn':'ok';
// Bir sekmede ilgi isteyen kayıt sayısı ve rengi; menü ve sekme rozetleri bunu kullanır.
function need(p){
 if(p==='alarmlar')return [A.length,A.some(a=>a.seviye==='kritik')?'bad':A.some(a=>a.seviye==='onemli')?'warn':'muted'];
 if(p==='isler'||p==='yedek')return [J.filter(j=>j.tur===(p==='yedek'?'yedek':'önemli')&&j.iyi===false).length,'warn'];
 if(p==='kalite')return [(D.kalite?.liste||[]).filter(x=>x.durum==='sorun').length,'bad'];
 if(p==='siteler')return D.siteler.hata?[0,'muted']:[T.filter(t=>t.durum!==1).length,T.some(t=>t.durum===0)?'bad':'warn'];
 if(p==='sunucular')return [S.filter(s=>serverState(s)!=='ok').length,S.some(s=>s.bayat)?'bad':'warn'];
 if(p==='disk')return [disks.filter(d=>!d.bayat&&d.bos_gb!=null&&d.bos_gb<d.alt_gb).length,'warn'];
 if(p==='konteyner')return [C.filter(c=>c.problem).length,'warn'];
 if(p==='servis')return [S.reduce((n,s)=>n+s.servis_gruplari.yeni.length,0),'muted'];
 return [0,'muted'];
}
// Menü rozeti: sessiz (muted) kayıtlar yalnız Alarmlar'da sayılır, diğer bölümlerde gürültü yapmaz.
function sectionNeed(sec){
 const parts=sec[3].map(([p])=>need(p)).filter(([n,c])=>n&&(c!=='muted'||sec[2]==='alarmlar'));
 return [parts.reduce((a,[n])=>a+n,0),parts.some(x=>x[1]==='bad')?'bad':parts.some(x=>x[1]==='warn')?'warn':'muted'];
}
const chip=([n,c])=>n?`<em class="${c}">${n}</em>`:'';
let D,S,J,A,T,F,R,C,disks,page,selected='',filter='',hours=24,offline=false,chartId=0;
const content=$('content'),view=$('view'),detail=$('detail'),palette=$('palette');
const button=(action,html,cls='line')=>`<button class="${cls}" data-open="${esc(action)}">${html}</button>`;
function row(action,icon,color,title,sub='',tail=''){
 const html=mark(icon,color)+`<div><strong>${esc(title)}</strong>${sub?`<small>${esc(sub)}</small>`:''}</div>`+tail;
 return action?button(action,html+ic('right',14)):`<div class="line">${html}</div>`;
}
const tile=(p,c,title,a,b,note,nc=c,icon=p)=>`<a class="tile" href="#${p}"><span>${title}</span>${mark(icon,c)}<div class="big">${a}${b==null?'':`<small> / ${b}</small>`}</div><span class="sub"><i class="dot ${nc}"></i>${esc(note)}</span></a>`;
function alarm(a){
 const [type,host,item]=a.anahtar.split(':');
 const [label,color]=lev[a.seviye];
 if(type==='kalite')return row('a'+A.indexOf(a),'kalite',color,'Veri kalitesi · '+item,a.metin,badge(label,color));
 return row('a'+A.indexOf(a),type==='is'&&item?.includes('yedek')?'yedek':type==='is'?'isler':'warn',color,item||host||a.anahtar,`${item?server(host)+' · ':''}${ago(a.ilk)}`,badge(label,color));
}
function host(s){
 const c=serverState(s);
 return row('s'+S.indexOf(s),'sunucular',c,server(s.ad),s.bayat?'Rapor gecikti':`CPU %${num(s.cpu_yuzde)}  ·  RAM %${num(s.bellek_yuzde)}  ·  ${s.cekirdek} çekirdek`,badge(ago(s.alinma_ts),s.bayat?'bad':'ok'));
}
function site(t){
 const c=D.siteler.hata?'muted':t.durum===1?'ok':t.durum===0?'bad':'warn';
 return row('t'+T.indexOf(t),'siteler',c,t.ad,[t.kaynak,t.http?'HTTP '+t.http:'',t.yanit_ms!=null?t.yanit_ms+' ms':''].filter(Boolean).join(' · '),badge(D.siteler.hata?'Eski veri':t.durum_adi,c));
}
function job(j){
 const c=j.iyi==null?'info':j.iyi?'ok':'warn';
 return row('j'+J.indexOf(j),j.tur==='yedek'?'yedek':'isler',c,j.ad,server(j.host)+' · '+j.metin,badge(j.iyi==null?'Bekleniyor':j.iyi?'Başarılı':'Sorun',c));
}
function chart(data,unit,limit=4200){
 const series=data.filter(p=>p[1]!=null&&Number.isFinite(p[1]));
 if(series.length<2)return empty('Grafik için en az iki ölçüm gerekiyor.');
 const W=innerWidth<520?340:550,H=157,L=42,B=129,lo=Math.min(...series.map(p=>p[1])),hi=Math.max(...series.map(p=>p[1]));
 const margin=Math.max(.4,(hi-lo)*.11),max=hi+margin,min=Math.max(0,lo-margin);
 const x=t=>L+(W-L-12)*(t-series[0][0])/(series.at(-1)[0]-series[0][0]||1);
 const y=v=>B-(B-10)*(v-min)/(max-min);
 const id='g'+(++chartId);
 let body=`<defs><linearGradient id="${id}" x2="0%" y2="100%"><stop stop-color="#1B4B9E" stop-opacity=".12"/><stop offset="1" stop-color="#1B4B9E" stop-opacity="0"/></linearGradient></defs>`;
 for(let k=0;k<5;k++){
  const v=min+(max-min)*k/4;
  body+=`<path d="M${L} ${y(v)}H${W-10}" stroke="${k?'#D8DFE8':'#15212E'}" ${k?'stroke-dasharray="2 4"':''}/><text x="0" y="${y(v)+4}">${num(v)}</text>`;
 }
 const chunks=[[]];series.forEach((p,i)=>{if(i&&p[0]-series[i-1][0]>limit)chunks.push([]);chunks.at(-1).push(p)});
 for(const ch of chunks){
  const d=ch.map(([t,v],i)=>(i?'L':'M')+x(t)+' '+y(v)).join(' ');
  body+=`<path d="${d} V${B} H${x(ch[0][0])} Z" fill="url(#${id})"/><path d="${d}" fill="none" stroke="#1B4B9E" stroke-linejoin="round" stroke-width="1.8"/>`;
 }
 const a=series[0][0],b=series.at(-1)[0];
 const ticks=W<500&&b-a>86400?2:4;
 for(let i=0;i<=ticks;i++){
  let t=a+(b-a)*i/ticks;
  body+=`<text x="${x(t)}" y="151" text-anchor="${!i?'start':i===ticks?'end':'middle'}">${esc(date(t,b-a>86400))}</text>`;
 }
 series.forEach(([t,v],i)=>{
  const X=x(t),Y=y(v),label=`${date(t)} · ${num(v)} ${unit}`,tw=Math.round(label.length*6.5+18),dx=Math.min(W-tw-2,Math.max(2,X-tw/2)),dy=Y<53?Y+9:Y-37;
  const last=i===series.length-1;
  body+=(last?`<rect x="${X-4}" y="${Y-4}" width="8" height="8" rx="1" fill="#1B4B9E" stroke="#FFFFFF" stroke-width="1.5"/>`:`<circle cx="${X}" cy="${Y}" r="1.5" fill="#1B4B9E"/>`)+`<g class="point" tabindex="0" opacity="0" aria-label="${esc(date(t))} ${num(v)} ${unit}"><rect x="${X-250/series.length}" y="0" width="${500/series.length+1}" height="130" fill="transparent"/><g pointer-events="none"><path d="M${X} 6V130" stroke="#1B4B9E" stroke-dasharray="2 3"/><rect x="${X-4}" y="${Y-4}" width="8" height="8" rx="1" fill="#1B4B9E" stroke="#FFFFFF" stroke-width="1.5"/><rect x="${dx}" y="${dy}" width="${tw}" height="27" rx="2" fill="#15212E"/><text class="tip" x="${dx+9}" y="${dy+18}">${esc(label)}</text></g></g>`;
 });
 return `<div class="chart"><svg viewBox="0 0 ${W} ${H}" role="group" aria-label="Zaman serisi · ${unit}">${body}</svg></div>`;
}
const key=d=>d.host+':'+d.yol;
function diskSeries(d){
 const a=(D.seyir.diskler[d.host]?.[d.yol]||[]).filter(x=>x[0]>=D.ts-hours*3600);
 if(d.bos_gb!=null&&d.ts>(a.at(-1)?.[0]||0))a.push([d.ts,d.bos_gb]);
 return a;
}
function graph(){
 if(!disks.length)return empty('Disk raporu yok');
 const d=disks.find(x=>key(x)===selected)??disks[0];
 const list=diskSeries(d),delta=list.length>1?list.at(-1)[1]-list[0][1]:null;
 const pick=`<select id="diskPick" aria-label="Disk seç">${disks.map(v=>`<option value="${esc(key(v))}" ${v===d?'selected':''}>${esc(server(v.host))} · ${esc(v.yol)}</option>`).join('')}</select>`;
 return block('Boş disk alanı',`<div class="pad"><div class="total"><span class="big">${num(d.bos_gb)} <small>GiB</small></span>${delta==null?'':badge((delta>0?'+':'')+num(delta)+' GiB',delta<0?'warn':'ok')}<span class="sub">${d.bayat?'Eski veri':hours===24?'Son 24 saat':'Son 7 gün'}</span></div>${chart(list,'GiB',4800)}<div class="row between"><small>${list.length} ölçüm · Eşik ${num(d.alt_gb)} GiB</small>${link('disk','Kapasite')}</div></div>`,pick);
}
function overview(){
 const hour=+new Date().toLocaleString('en-GB',{hour:'2-digit',timeZone:'Europe/Istanbul'});
 const greet=hour<6?'İyi geceler':hour<12?'Günaydın':hour<18?'İyi günler':'İyi akşamlar';
 const important=A.filter(a=>a.seviye!=='ozet').length,critical=A.filter(a=>a.seviye==='kritik').length;
 const headline=offline?'Bağlantı <em>kesildi.</em>':critical?`<em>${critical} kritik</em> alarm açık.`:important?`<em class="warn">${important} önemli</em> alarm açık.`:'Her şey <em class="ok">yolunda.</em>';
 const w=D.devir?.[8];
 const change=offline?'Son kayıt gösteriliyor.':w?`Son 8 saatte ${w.acilan} alarm açıldı, ${w.kapanan} alarm kapandı.`:'Değişim kaydı bekleniyor.';
 const worst=(...c)=>c.includes('bad')?'bad':c.includes('warn')?'warn':'ok';
 const jobs=J.filter(j=>j.tur==='önemli'),ok=jobs.filter(j=>j.iyi).length,backups=J.filter(j=>j.tur==='yedek'),bok=backups.filter(j=>j.iyi).length;
 const qbad=need('kalite')[0],bbad=need('yedek')[0];
 const dataNote=[jobs.length>ok?jobs.length-ok+' akış sorunlu':'Akışlar başarılı',D.kalite?(qbad?'kalite '+qbad+' sorun':'kalite uygun'):'kalite ölçümü yok','yedek '+bok+'/'+backups.length].join(' · ');
 const up=T.filter(t=>t.durum===1).length,dead=T.filter(t=>t.durum===0),care=T.filter(t=>t.durum===3);
 const siteNote=D.siteler.hata?'Ölçüm alınamadı':dead.length?dead.map(t=>t.ad).join(', ')+' erişilemiyor':care.length?care.map(t=>t.ad).join(', ')+' bakımda':up===T.length&&up?'Tümü erişilebilir':'Ölçüm bekleniyor';
 const healthy=S.filter(s=>serverState(s)==='ok').length,stale=S.filter(s=>s.bayat).length,low=need('disk')[0],cont=need('konteyner')[0];
 const techNote=!S.length?'Rapor bekleniyor':stale?stale+' sunucu rapor vermiyor':low?low+' disk eşiğin altında':cont?cont+' konteyner sorunlu':'Rapor, disk ve konteynerler iyi';
 return `<div class="hero"><div class="heroMain"><div class="heroLead">
 <div><div class="eyebrow">${greet} · ${esc(date(D.ts))} TRT</div><h1>${headline}</h1><p>${change}</p></div></div>
 <div class="heroActions row"><a class="btn" href="#devir">Ne değişti ${ic('arrow',16)}</a><button class="quiet" data-guide="open">Panel rehberi</button></div></div>${kordon()}</div>
 <div class="stats">${tile('isler','ok','Veri akışları',ok,jobs.length,dataNote,worst(jobs.length>ok?'warn':'ok',qbad?'bad':'ok',bbad?'warn':'ok'),'yedek')}
 ${tile('siteler','info','Siteler',D.siteler.hata?'—':up,T.length,siteNote,dead.length?'bad':care.length||!up||D.siteler.hata?'warn':'ok')}
 ${tile('sunucular','ok','Sunucular',healthy,S.length,techNote,stale?'bad':healthy<S.length?'warn':'ok')}
 ${tile('alarmlar',critical?'bad':'warn','Açık alarm',A.length,null,critical?critical+' kritik':important+' önemli · '+(A.length-important)+' bilgi',critical?'bad':important?'warn':'ok')}</div>
 <div class="duo">${block('Dikkat isteyenler',brief())}${block('Son değişenler',cord(D.seyir.olaylar.slice(0,6).map(eventKnot).join(''))||empty('Kayıt başladığından beri değişim yok.'),link('olaylar','Tüm geçmiş'))}</div>`;
}
// Durum kordonu: her sarkan ip bir alan, her düğüm bir kayıt.
const stateOf={iyi:'ok',sorun:'bad',bekle:'warn',bilgi:'info',yok:'muted'};
function kordon(){
 const flow=t=>J.filter(j=>j.tur===t).map(j=>[j.ad,j.iyi==null?'muted':j.iyi?'ok':'warn']);
 const cords=[
  ['SUNUCU','sunucular',S.map(s=>[server(s.ad),serverState(s)])],
  ['SİTE','siteler',T.map(t=>[t.ad,D.siteler.hata?'muted':t.durum===1?'ok':t.durum===0?'bad':'warn'])],
  ['AKIŞ','isler',flow('önemli')],
  ['YEDEK','yedek',flow('yedek')],
  ['KALİTE','kalite',(D.kalite?.liste||[]).map(x=>[x.ad,stateOf[x.durum]||'muted'])],
  ['ALARM','alarmlar',A.map(a=>[a.metin,lev[a.seviye][1]])]];
 const G=62,X0=31,Y=34,K0=53,ST=14,MAX=12;
 const W=X0*2+G*(cords.length-1),tall=Math.max(1,...cords.map(c=>Math.min(MAX,c[2].length)));
 const H=K0+ST*(tall-1)+(cords.some(c=>c[2].length>MAX)?26:14);
 const tie=(x,y,c)=>{
  const w=c==='bad'?15:11,h=c==='bad'?6.5:5.5;
  return (c==='bad'?`<rect class="k-mark" x="${x-w/2-3}" y="${y-h/2-2.5}" width="${w+6}" height="${h+5}" rx="1.5"/>`:'')+`<rect class="k ${c}" x="${x-w/2}" y="${y-h/2}" width="${w}" height="${h}" rx="1.2"/>`;
 };
 let s=`<path class="cord" d="M4 ${Y}H${W-4}"/>`;
 cords.forEach(([label,route,items],i)=>{
  const x=X0+G*i,n=Math.min(items.length,MAX),good=items.filter(v=>v[1]==='ok').length;
  s+=`<text class="lbl" x="${x}" y="11">${label}</text><text class="cnt" x="${x}" y="24">${route==='alarmlar'?items.length+' açık':good+'/'+items.length}</text>`;
  s+=`<path class="pend" d="M${x} ${Y}V${K0+ST*Math.max(n-1,0)+(n?9:2)}"/><path class="tick" d="M${x} ${Y-3.5}v7"/>`;
  items.slice(0,MAX).forEach(([name,c],j)=>{s+=`<a href="#${route}" aria-label="${esc(label+' · '+name)}"><title>${esc(name)}</title>${tie(x,K0+ST*j,c)}</a>`});
  if(items.length>MAX)s+=`<text class="more" x="${x}" y="${K0+ST*MAX+4}">+${items.length-MAX}</text>`;
 });
 return `<figure class="kordon"><svg viewBox="0 0 ${W} ${H}" role="group" aria-label="Durum kordonu: her düğüm bir kayıt">${s}</svg><figcaption><span><b>Durum kordonu</b></span><span class="ok"><i></i>İyi</span><span class="warn"><i></i>Dikkat</span><span class="bad"><i></i>Sorun</span><span class="info"><i></i>Bilgi</span></figcaption></figure>`;
}
// İp üstünde düğüm satırı (olay günlüğü, devir özeti)
const knot=(color,title,sub,tail='')=>`<div class="line"><i class="kn ${color}"></i><div><strong>${esc(title)}</strong>${sub?`<small>${esc(sub)}</small>`:''}</div>${tail}</div>`;
const cord=rows=>rows?`<div class="cord">${rows}</div>`:'';
function schedule(){
 const fresh=new Set(S.filter(s=>!s.bayat).map(s=>s.ad));
 const list=J.filter(j=>!filter||filter===j.tur);
 const next=list.filter(j=>fresh.has(j.host)&&j.sonraki>D.ts).sort((a,b)=>a.sonraki-b.sonraki);
 const rest=list.filter(j=>!next.includes(j));
 const days=new Map();
 for(const j of next){
  const day=new Date(j.sonraki*1000).toLocaleDateString('tr-TR',{timeZone:'Europe/Istanbul',weekday:'long',day:'numeric',month:'long'});
  if(!days.has(day))days.set(day,[]);
  days.get(day).push(j);
 }
 const rows=Array.from(days,([name,jobs])=>block(name,jobs.map(j=>
   button('j'+J.indexOf(j),`<strong class="slot">${date(j.sonraki,false)}</strong><i class="dot ${j.iyi===false?'warn':j.iyi?'ok':'info'}"></i><div><strong>${esc(j.ad)}</strong><small>${esc(server(j.host))} · ${j.tur==='yedek'?'Yedek':'Veri akışı'}</small></div>${badge(j.iyi===false?'Sorunlu':duration(j.sonraki-D.ts)+' sonra',j.iyi===false?'warn':'muted')}${ic('right',14)}`)
 ).join(''))).join('');
 return intro('Her işin bildirilen bir sonraki çalışması · Türkiye saati. Renkler son sonucu gösterir.',tabs([['','Tümü'],['önemli','Veri akışları'],['yedek','Yedekler']],filter))+
  (rows||empty('Yaklaşan çalışma kaydı yok.'))+(rest.length?block('Yeni tetikleme zamanı bekleniyor',rest.map(job).join('')):'');
}
function weekly(){
 const w=D.seyir.hafta;
 return `<div class="block"><div class="row between"><h2>Son 7 gün</h2>${badge(w.kismi?'Kısmi kayıt':'Tam dönem',w.kismi?'warn':'ok')}</div><p>${esc(date(w.baslangic))} itibarıyla ${w.acilan} alarm açıldı, ${w.kapanan} alarm kapandı. ${w.kritik} kritik açılış.</p>${pair('Ortanca çözüm süresi',duration(w.medyan_sure_sn))}${w.en_sik.map(x=>pair(x.anahtar,x.adet+' kez')).join('')}</div>`;
}
const eventKnot=o=>knot(o.tur==='kapandi'?'ok':lev[o.seviye][1],o.metin,date(o.ts)+(o.sure_sn!=null?' · '+duration(o.sure_sn)+' sürdü':''),badge(o.tur==='kapandi'?'Kapandı':'Açıldı',o.tur==='kapandi'?'ok':'muted'));
function timeline(){
 return cord(D.seyir.olaylar.map(eventKnot).join(''))||empty('Kayıt başladığından beri alarm değişimi yok. Önceden açılanlar Açık sekmesinde.');
}
function brief(){
 return D.oneri.map(b=>`<a class="line" href="#${b.yol}">${mark(b.yol,lev[b.seviye][1])}<div><strong>${esc(b.ad)}</strong><small>${esc(b.neden)}</small></div>${ic('right',15)}</a>`).join('')||empty(S.length?'Şu an dikkat isteyen bir şey yok.':'Rapor bekleniyor.');
}
const metrics=(s)=>`<div class="pad">${pair('Son rapor',date(s.alinma_ts))}${pair('Çalışma süresi',num(s.calisma_gun)+' gün')}${pair('Yük · 1 dk',num(s.yuk1,2)+' / '+s.cekirdek+' çekirdek')}${pair('CPU · 1 sn örnek',s.cpu_yuzde==null?'Bekleniyor':'%'+num(s.cpu_yuzde))}${bar(s.cpu_yuzde,'ok')}${pair('Bellek','%'+num(s.bellek_yuzde))}${bar(s.bellek_yuzde,'info')}${pair('Çalışan konteyner',s.konteyner.calisan)}${s.uyarilar.map(x=>`<small class="warn">${esc(x)}</small>`).join('')}</div>`;
function diskCard(d){
 const speed=D.seyir.hizlar[d.host]?.[d.yol];
 return blockId(server(d.host),d.yol,`<div class="pad">${pair('Boş alan',num(d.bos_gb)+' GiB')}${bar(d.yuzde,d.bos_gb<d.alt_gb?'bad':'info')}${pair('Alarm eşiği',d.alt_gb+' GiB')}${pair('Net tüketim',speed==null?'Veri bekleniyor':num(speed,2)+' GiB/gün')}${pair('Dolma tahmini',d.bayat?'Rapor eski':d.dolma_gun!=null?'~'+num(d.dolma_gun)+' gün':speed==null?'En az 24 saat gerekli':'Belirgin artış yok')}<div class="pair"><small>${ago(d.ts)}</small><button class="link" data-disk="${esc(key(d))}">Grafiği aç ${ic('up',15)}</button></div></div>`,badge(d.bayat?'Rapor eski':'%'+num(d.yuzde)+' dolu',d.bayat||d.bos_gb<d.alt_gb?'warn':'info'));
}
const tabs=(arr,current,attr='filter')=>`<div class="tabs">${arr.map(([k,v])=>`<button data-${attr}="${k}" class="${String(current)===k?'active':''}">${esc(v)}</button>`).join('')}</div>`;
const intro=(s,end='')=>`<div class="page"><p>${esc(s)}</p>${end}</div>`;
// Bölüm başlığı ve sekmeler. Genel bakışta başlığı karşılama alanı taşır.
function secHead(sec){
 const t=sec[3].length>1?`<nav class="subnav" aria-label="${esc(sec[0])}">${sec[3].map(([p,l])=>`<a href="#${p}" ${p===page?'class="current" aria-current="page"':''}>${esc(l)}${chip(need(p))}</a>`).join('')}</nav>`:'';
 return page==='genel'?t:`<div class="secHead"><h1>${esc(sec[0])}</h1>${t}</div>`;
}
const rowRepo=r=>row('r'+R.indexOf(r),'repolar',r.erisim?'info':'muted',r.kisa_ad,
 [r.amac||r.repo,r.erisim?'Push · '+date(r.son_hareket):'Erişim yok'].join(' · '),
 (r.acik_pr?badge(r.acik_pr+' PR','info'):'')+badge(ciLabels[r.kontrol]||'Sonuç yok',r.kontrol==='SUCCESS'?'ok':r.kontrol?'warn':'muted'));
const state=c=>c.bayat?'Eski veri':c.oom?'Bellek sınırı':c.saglik==='unhealthy'?'Sağlıksız':c.durum==='running'?'Çalışıyor':c.durum==='exited'?'Durdu':c.durum;
const containerRow=c=>row('c'+C.indexOf(c),'konteyner',c.problem?'warn':c.durum==='running'?'ok':'muted',c.ad,server(c.host)+(c.expected?' · İzleniyor':' · Envanter')+(c.yeniden?' · '+c.yeniden+' yeniden başlama':''),badge(state(c),c.problem?'warn':'muted'));
function render(){
 if(!D)return;
 page=Object.hasOwn(names,location.hash.slice(1))?location.hash.slice(1):location.pathname==='/repolar'?'repolar':'genel';
 const sec=sectionOf(page),no='0'+(sections.indexOf(sec)+1);
 $('title').innerHTML=esc(sec[0])+(sec[3].length>1?'<span class="tabn"> / '+esc(sec[3].find(([k])=>k===page)[1])+'</span>':'');document.title=names[page]+' · Kordon';
 $('pageNo').textContent=no;
 $('nav').innerHTML='<div class="grp"><label>Bölümler</label>'+sections.map((x,n)=>`<a href="#${x[3][0][0]}" ${x===sec?`class="current" aria-current="${x[3].length>1?'true':'page'}"`:''}><i>0${n+1}</i><span>${x[0]}</span>${chip(sectionNeed(x))}</a>`).join('')+'</div>';
 $('tabbar').innerHTML=sections.map(x=>`<a href="#${x[3][0][0]}" ${x===sec?'class="current"':''}>${ic(x[2],20)}<span>${x[1]}</span>${chip(sectionNeed(x))}</a>`).join('');
 $('watch').textContent=D.sessiz?'Sessiz saatler':'Anında gönderim';
 status();
 let html='';
 if(page==='genel')html=overview();
 if(page==='devir')html=handoff();
 if(page==='kalite')html=qualityPage();
 if(page==='plan')html=schedule();
 if(page==='alarmlar'){
  const a=A.filter(x=>!filter||x.seviye===filter);
  html=intro('Kritik alarmlar her saatte, önemli alarmlar sessiz saatler dışında iletilir.',tabs([['','Tümü'],['kritik','Kritik'],['onemli','Önemli'],['ozet','Bilgi']],filter))+block('Açık alarmlar · '+a.length,a.map(alarm).join('')||empty('Bu grupta açık alarm yok.'));
 }
 if(page==='olaylar')html=intro('Açılış ve kapanış saatleri Türkiye saatidir. Son 100 değişim gösterilir.','<button class="quiet" id="export">Haftalık raporu indir</button>')+weekly()+block('Değişim kaydı',timeline());
 if(page==='nobet')html=intro('Telegram’a giden son bildirimler. “Gitti”, Telegram’ın mesajı kabul ettiğini gösterir; okundu bilgisi alınmaz.')+
 `<div class="grid">${block('Telegram · gönderimler',D.giden.slice().reverse().map(g=>row('','nobet',g.durum==='gitti'?'ok':'warn',g.ilk_satir,date(g.ts),badge(g.durum))).join(''),badge(D.sessiz?'Sessiz saatler':'Anında','info'))}`+
 block('Bot metinleri · /api/metin',[['/durum','Genel durum'],['/alarmlar','Açık alarmlar'],['/kalite','Veri tazeliği ve aktarım farkı'],['/nobet','Öncelikli bulgular'],['/olaylar','Son açılan ve kapanan alarmlar'],['/hafta','Haftalık özet']].map(([a,b])=>row('','nobet','ok',a,b)).join(''))+'</div>';
 if(page==='sunucular')html=intro('Raporlar beş dakikada bir gelir. On beş dakikayı aşan raporlar eski sayılır.')+`<div class="grid">${S.map((s,i)=>block(server(s.ad),metrics(s),button('s'+i,'Geçmiş '+ic('arrow',14),'link'))).join('')||empty('Sunucu raporu yok.')}</div>`;
 if(page==='disk')html=intro('Saatlik boş alan ölçümleri ve son rapor. Negatif tüketim, boş alanın arttığını gösterir.',tabs([['24','24 saat'],['168','7 gün']],hours,'hours'))+`<div class="trip">${disks.map(diskCard).join('')}</div><div class="duo">${graph()}<div class="block"><h2>Ölçüm yöntemi</h2><p>En az 24 saatlik ölçümden sonra Theil–Sen eğimi kullanılır. Üç gün boyunca yeterli veri biriktiğinde aynı saatler arasındaki günlük farkların ortancası alınır. Anlık boş alan eşiği ayrıca izlenir.</p></div></div>`;
 if(page==='siteler')html=intro('Son kontrol · '+date(D.siteler.guncelleme)+' TRT')+(D.siteler.hata?'<div class="notice">Site ölçümü alınamadı. Son kayıtlar gösteriliyor.</div>':'')+block('Yayın kontrolleri',T.map(site).join(''))+`<div class="grid">${T.map(t=>block(t.ad+' · yanıt süresi',`<div class="pad">${chart((D.site_seri[t.ad]||[]).map(([a,,v])=>[a,v]),'ms',150)}${pair('Sertifika',t.sertifika_gun==null?'Ölçüm yok':t.sertifika_gun+' gün kaldı')}${pair('Kaynak',t.kaynak)}</div>`)).join('')}</div>`;
 if(page==='isler'||page==='yedek'){
  let list=J.filter(j=>j.tur===(page==='yedek'?'yedek':'önemli')).sort((a,b)=>Number(a.iyi)-Number(b.iyi));
  if(filter)list=list.filter(j=>filter==='kotu'?j.iyi===false:filter==='bekle'?j.iyi==null:j.iyi===true);
  html=intro(page==='yedek'?'Zamanlayıcı sonuçları gösterilir. Geri yüklenebilirlik ayrıca doğrulanmalıdır.':'Son çalışma ve başarı zamanı. Üretilen kayıtları Veri kalitesi bölümünde inceleyin.',tabs([['','Tümü'],['kotu','Sorunlu'],['bekle','Bekleyen'],['iyi','Başarılı']],filter))+block('İzlenen işler · '+list.length,list.map(job).join(''));
 }
 if(page==='repolar')html=repoView();
 if(page==='servis')html=intro('Hatalı systemd birimleri önceliğine göre gruplandı.')+`<div class="grid">${S.map(s=>block(server(s.ad),Object.entries(s.servis_gruplari).map(([k,v])=>`<details ${['yeni','önemli','yedek'].includes(k)?'open':''}><summary class="line">${ic('right',14)}${esc(k)} · ${v.length}</summary>${v.map(n=>row('','servis',k==='önemli'?'warn':'muted',n,ago(s.servisler.find(x=>x.ad===n+'.service'||x.ad===n)?.zaman))).join('')}</details>`).join(''),badge(s.bayat?'Eski veri':s.hatali_servis+' kayıt'))).join('')}</div>`;
 if(page==='konteyner'){
  const list=C.filter(c=>!filter||(filter==='running'?c.durum==='running':filter==='watch'?c.expected:filter==='problem'?c.problem:c.durum!=='running'));
  html=intro('Envanter tek seferlik işleri de kapsar. Yalnız beklenen birimlerin durması ve sağlık sorunları alarm üretir.',tabs([['','Tümü'],['watch','İzlenen'],['problem','Sorunlu'],['running','Çalışan'],['stop','Duran']],filter))+S.filter(s=>s.konteynerler==null||s.bayat).map(s=>`<div class="notice">${esc(server(s.ad))} · Güncel envanter yok.</div>`).join('')+block('Konteynerler · '+list.length,list.map(containerRow).join(''));
 }
 view.innerHTML=secHead(sec)+html;
 $('guideLaunch').disabled=false;
 paintStep();
}
// Alt telemetri: SYS_STATUS çubuğu
function status(){
 if(!D)return;
 const fresh=S.filter(s=>!s.bayat).length,crit=A.some(a=>a.seviye==='kritik');
 $('sys').innerHTML=`DURUM: <b class="${offline?'r':'g'}">${offline?'Çevrimdışı':'Canlı'}</b> · Sunucu <b class="${fresh<S.length?'r':''}">${fresh}/${S.length}</b> · Alarm <b class="${crit?'r':''}">${A.length}</b> · Son bildirim <b>${D.teslim?esc(ago(D.teslim)):'—'}</b>`;
 $('stamp').innerHTML=`Son veri <b>${esc(date(D.ts))}</b> TRT`;
}
function openCard(id){
 const i=Number(id.slice(1)),k=id[0];
 let name,body='',goto;
 if(k==='q'){
  const x=D.kalite.liste[i], j=J.find(v=>v.host===D.kalite.sunucu&&v.ad===x.is_ad);
  name=x.ad;
  body='<div class="pad">'+badge(...qualityLabels[x.durum])+'<p>'+esc(x.metin)+'</p><p>'+esc(x.detay)+'</p>'+pair('Ölçüm',date(D.kalite.ts))+pair('İlgili iş',x.is_ad)+(j?pair('Servis sonucu',j.metin)+jobInfo(j):'')+'</div>';
  goto='isler';
 }else if(k==='a'){
  const a=A[i],[kind,h,n]=a.anahtar.split(':'),j=J.find(x=>x.ad===n&&x.host===h);
  name=n||h;
  body=`<div class="pad">${badge(...lev[a.seviye])}<p>${esc(a.metin)}</p>${pair('Açıldı',date(a.ilk))}${pair('Son gözlem',date(a.son_gorulme))}${pair('Telegram',a.gonderim?date(a.gonderim):a.seviye==='ozet'?'Sabah özetinde':'Onay yok')}${j?jobInfo(j):''}</div>`;
  goto=kind==='kalite'?'kalite':j?(j.tur==='yedek'?'yedek':'isler'):({site:'siteler',sertifika:'siteler',konteyner:'konteyner',saglik:'konteyner',disk:'disk',dolma:'disk',servis:'servis'})[kind]||'sunucular';
 }else if(k==='j'){const j=J[i];name=j.ad;body=`<div class="pad"><p>${esc(j.metin)}</p>${jobInfo(j)}</div>`;goto=j.tur==='yedek'?'yedek':'isler'}
 else if(k==='s'){
  const s=S[i];name=server(s.ad);const data=D.seyir.gecmis[s.ad]||[];
  body=metrics(s)+['cpu_yuzde','bellek_yuzde'].map((m,z)=>`<div class="pad"><h3>${z?'Bellek':'CPU'} · 24 saat</h3>${chart(data.map(p=>[p.ts,p[m]]),'%',650)}</div>`).join('');goto='disk';
 }else if(k==='t'){
  const t=T[i];name=t.ad;body=`<div class="pad">${pair('Durum',D.siteler.hata?'Eski veri':t.durum_adi)}${pair('Kaynak',t.kaynak)}${pair('Son yanıt',t.yanit_ms==null?'—':t.yanit_ms+' ms')}${pair('Sertifika',t.sertifika_gun==null?'Ölçülmüyor':t.sertifika_gun+' gün kaldı')}${t.http?pair('HTTP',t.http):''}${chart((D.site_seri[t.ad]||[]).map(([a,,v])=>[a,v]),'ms',150)}<p>Uptime Kuma’dan alınan son ölçümler.</p></div>`;goto='siteler';
 }else if(k==='c'){
  const c=C[i];name=c.ad;body=`<div class="pad">${pair('Sunucu',server(c.host))}${pair('Durum',state(c))}${pair('Sağlık',c.saglik||'Ölçülmüyor')}${pair('Yeniden başlama',c.yeniden)}${pair('Yeniden başlatma politikası',c.politika)}${pair('Son çıkış kodu',c.durum==='running'?'—':c.cikis)}${pair('Beklenen',c.expected?'Evet':'Hayır')}</div>`;goto='konteyner';
 }else if(k==='r'){
  const r=R[i];name=r.kisa_ad;body=`<div class="pad"><p>${esc(r.amac||r.aciklama||r.repo)}</p>${pair('Sorumlu',r.sahip||'Atanmamış')}${pair('Son push',date(r.son_hareket))}${pair('Varsayılan dal · son commit',date(r.son_commit))}${pair('Açık PR',r.acik_pr)}${pair('Son commit kontrolleri',ciLabels[r.kontrol]||'Sonuç yok')}${pair('Dil',r.dil)}${pair('Push ölçümü',date(r.olcum_ts))}${pair('PR ve kontrol ölçümü',date(r.ozet_ts))}</div>`;
  if(/^[\w.-]+\/[\w.-]+$/.test(r.repo)&&r.acik_pr>0)body+=`<a class="line" href="https://github.com/${esc(r.repo)}/pulls" rel="noreferrer noopener" target="_blank">Açık PR’lara git ${ic('up')}</a>`;
  if(/^[\w.-]+\/[\w.-]+$/.test(r.repo))body+=`<a class="line" href="https://github.com/${esc(r.repo)}" rel="noreferrer noopener" target="_blank">GitHub’da aç ${ic('up')}</a>`;
 }
 if(!name)return;
 content.innerHTML=head(name,`<button class="icon" data-close aria-label="Kapat">${ic('close')}</button>`)+body+(goto?`<a class="line ok" href="#${goto}">${names[goto]} ${ic('arrow')}</a>`:'');
 detail.showModal();detail.scrollTop=0;
}
function jobInfo(j){
 const b=D.oneri.find(x=>x.ad===j.ad);
 return pair('Sunucu',server(j.host))+pair('Sorumlu',j.sahip||'Atanmamış')+pair('Son başarı',date(j.son_basari))+pair('Sıradaki tetikleme',date(j.sonraki))+pair('Çıkış kodu',j.cikis)+(b?`<div class="notice">${esc(b.neden)}</div>`:'');
}
function normalize(s){return s.toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replaceAll('ı','i')}
function search(){
 const q=normalize($('query').value).trim();
 const list=Object.entries(names).map(([k,s])=>[s,`<a class="line" href="#${k}">${ic(k)}${s}</a>`]);
 for(const [data,show] of [[S,host],[J,job],[T,site],[A,alarm],[R,rowRepo],[C,containerRow]]){
  for(const x of data){
   if(!q)break;
   if(normalize([x.ad,x.host,x.anahtar,x.metin,x.repo,x.amac,server(x.ad)].filter(Boolean).join(' ')).includes(q))list.push([q,show(x)]);
  }
 }
 $('results').innerHTML=list.filter(([s])=>normalize(s).includes(q)).slice(0,60).map(x=>x[1]).join('')||empty('Sonuç bulunamadı.');
}
function report(){
 const w=D.seyir.hafta;
 const text=['Kordon · Haftalık durum raporu',date(w.baslangic)+' – '+date(D.ts)+' TRT'+(w.kismi?' (kısmi)':''),'Açılan '+w.acilan+' · kapanan '+w.kapanan+' · kritik açılış '+w.kritik,'Ortanca çözüm süresi '+duration(w.medyan_sure_sn),'','Açık alarmlar',...A.map(a=>date(a.ilk)+' · '+a.metin),'','Son durum',...D.oneri.map(b=>b.ad+' · '+b.neden),'','Veri kalitesi',...(D.kalite?.liste||[]).map(x=>x.ad+' · '+qualityLabels[x.durum][0]+' · '+x.metin),'','Sunucular',...S.map(s=>s.ad+' · '+s.etiket),'','Siteler',...T.map(t=>t.ad+' · '+t.durum_adi)].join('\n');
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));a.download='kordon-hafta-'+D.ts+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
}
function closeAll(){detail.close();palette.close();$('guide').close()}
function quick(){if(!D)return;closeAll();$('query').value='';search();palette.showModal();$('query').focus()}
$('search').onclick=quick;$('query').oninput=search;
document.addEventListener('keydown',e=>{
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();quick()}
 if(e.target===$('query')&&e.key==='Enter'){e.preventDefault();$('results').querySelector('.line')?.click()}
 if(palette.open&&['ArrowDown','ArrowUp'].includes(e.key)){
  e.preventDefault();const options=[$('query'),...$('results').querySelectorAll('.line')],i=options.indexOf(document.activeElement);options[(i+(e.key==='ArrowDown'?1:-1)+options.length)%options.length].focus();
 }
});
document.addEventListener('click',e=>{
 const t=e.target.closest('button,a,dialog');if(!t)return;
 if(t.tagName==='DIALOG'&&t===e.target){const r=t.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)t.close();return}
 if(t.tagName==='A'||t.hasAttribute('data-close'))closeAll();
 if(t.dataset.open){palette.close();openCard(t.dataset.open)}
 if(t.hasAttribute('data-filter')){filter=t.dataset.filter;render()}
 if(t.dataset.hours){hours=Number(t.dataset.hours);render()}
 if(t.dataset.disk){selected=t.dataset.disk;render();$('diskPick')?.scrollIntoView({block:'center'})}
 if(t.id==='export')report();
});
document.addEventListener('change',e=>{if(e.target.id==='diskPick'){selected=e.target.value;render();$('diskPick')?.focus({preventScroll:true})}});
window.onhashchange=()=>{filter='';hours=24;closeAll();render();scrollTo(0,0)};
function ingest(p){
 D=p;S=p.sunucular;A=p.alarmlar;T=p.siteler.liste;R=p.repolar.liste;
 J=S.flatMap(s=>s.izlenen_isler.map(j=>({...j,host:s.ad})));
 disks=S.flatMap(s=>s.diskler.map(d=>({...d,host:s.ad,ts:s.alinma_ts,bayat:s.bayat})));
 C=S.flatMap(s=>{
  const all=[...(s.konteynerler||[])];
  for(const ad of s.konteyner.eksik)if(!all.some(c=>c.ad===ad))all.push({ad,durum:'Eksik'});
  return all.map(c=>({...c,host:s.ad,bayat:s.bayat,expected:s.konteyner.izlenen?.includes(c.ad),problem:s.konteyner.eksik.includes(c.ad)||s.konteyner.sagliksiz.includes(c.ad)||c.oom}));
 }).sort((a,b)=>Number(b.problem)-Number(a.problem)||a.ad.localeCompare(b.ad));
 render();
}
let loading=false;
async function load(manual=false){
 if(loading)return;
 if(!manual&&D&&(document.hidden||detail.open||palette.open||$('guide').open||tourIndex>=0||document.activeElement?.tagName==='SELECT'))return;
 loading=true;$('refresh').disabled=true;
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),10000);
 try{
  const response=await fetch('/api/panel',{cache:'no-store',redirect:'error',signal:controller.signal});
  if(!response.ok)throw Error();
  const p=await response.json();
  if(detail.open||palette.open||$('guide').open||tourIndex>=0)return;
  offline=false;ingest(p);$('live').className='ok';$('live').textContent='Canlı';$('warning').hidden=true;
 }catch{
  offline=true;$('live').className='bad';$('live').textContent='Çevrimdışı';$('warning').hidden=false;
  $('warning').textContent=D?'Bağlantı kesildi. '+date(D.ts)+' tarihli son kayıt gösteriliyor.':'Panel verisi alınamadı. Ağ bağlantısını kontrol edip yenileyin.';
  if(!D){view.innerHTML=empty('Yeniden bağlantı bekleniyor.');$('sys').textContent='DURUM: Çevrimdışı'}else if(page==='genel')render();else status();
 }finally{clearTimeout(timer);loading=false;$('refresh').disabled=false}
}
$('refresh').innerHTML=ic('refresh',18);
$('tg').innerHTML=ic('nobet',19);
$('guideLaunch').insertAdjacentHTML('afterbegin',ic('help',16));
$('search').innerHTML=ic('search',16)+'<span>Panelde ara</span><kbd>Ctrl K</kbd>';
$('refresh').onclick=()=>load(true);
const tick=()=>{$('clock').textContent=new Date().toLocaleTimeString('tr-TR',{timeZone:'Europe/Istanbul'})};
tick();setInterval(tick,1000);load();setInterval(()=>load(),30000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)load()});

const qualityLabels={iyi:['Uygun','ok'],sorun:['Sorun','bad'],bekle:['Bekliyor','warn'],bilgi:['Plansız','info'],yok:['Bilinmiyor','muted']};
const dayLabels=['İki tarafta da kayıt yok','Seriler ve değerler eşit','Hedefte gün eksik','Seri veya değer farklı','Yalnız hedefte var'];
let selectedDay='';
function qualityPage(){
 const q=D.kalite;
 if(!q||!q.ts)return intro('Kalite ölçümü bekleniyor.');
 const days=q.gunler||[], pick=days.find(([d])=>d===selectedDay)||days.find(([,v])=>v>1)||days.at(-1);
 const cells=days.map(([d,v])=>'<button class="qday qv'+v+'" data-day="'+esc(d)+'" aria-pressed="'+(pick[0]===d)+'" aria-label="'+esc(d+' · '+dayLabels[v])+'">'+d.slice(0,2)+'<small>'+['–','✓','!','≠','+'][v]+'</small></button>').join('');
 const chart=pick?'<div class="qdays">'+cells+'</div><p id="qread" aria-live="polite">'+esc(pick[0]+' · '+dayLabels[pick[1]])+'</p>':'';
 const mismatch=days.filter(([,v])=>v>1).length;
 const summary='<div class="pad">'+pair(q.kaynak_ad||'Kaynak',q.kaynak)+pair(q.hedef_ad||'Hedef',q.hedef)+chart+'</div>';
 const groups=[...new Set(q.liste.map(x=>x.grup||'Kontroller'))];
 const list=g=>q.liste.map((x,i)=>[x,i]).filter(([x])=>(x.grup||'Kontroller')===g).map(([x,i])=>row('q'+i,'kalite',qualityLabels[x.durum][1],x.ad,x.metin,badge(...qualityLabels[x.durum]))).join('');
 return intro(server(q.sunucu)+' · '+date(q.ts)+' · '+q.ozet)+
  (q.takvim_ad?block(q.takvim_ad,summary,badge(!pick?'Ölçüm yok':mismatch?mismatch+' gün farklı':days.length+' gün tarandı',!pick?'muted':mismatch?'warn':'ok')):'')+
  '<div class="grid">'+groups.map(g=>block(g,list(g))).join('')+'</div>';
}
view.addEventListener('click',event=>{
 const el=event.target.closest('[data-day]');
 if(!el)return;
 selectedDay=el.dataset.day;
 view.querySelectorAll('[data-day]').forEach(b=>b.setAttribute('aria-pressed',String(b===el)));
 $('qread').textContent=el.getAttribute('aria-label');
});
