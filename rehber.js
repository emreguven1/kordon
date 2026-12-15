'use strict';

// Yalnız paneldeki ölçümleri ve sabit yönlendirmeleri kullanır. Sorgular kaydedilmez.
const guideTopics = {
  kalite:['Veri kalitesi','Önce kaynak ile hedefin son tarihlerini karşılaştırın. Takvimde bir günü seçin. Alttaki kontrollerde hangi işin ne ürettiğini ve ölçüm sınırlarını bulacaksınız.','kalite eksik gün aktarım kayıt sayısı tazelik veri farkı kaynak hedef eşleşme takvim'],
  genel:['Genel bakış','Büyük başlık genel durumu söyler. Kordonda her ip bir alan, her düğüm bir kayıttır. Altta “Dikkat isteyenler” önce neye bakılacağını, “Son değişenler” son alarm hareketlerini gösterir.','ana sayfa özet başlangıç genel durum kordon düğüm dikkat'],
  devir:['Ne değişti','Son baktığınızdan beri ne değiştiğini gösterir. Süreyi seçin. Hangi alarmın açıldığını, hangisinin kapandığını ve eksik ölçümleri birlikte görebilirsiniz.','devir ne değişti değişim son saat önce dün gece nöbet vardiya kaynak izleme eksik sağlık'],
  alarmlar:['Açık alarmlar','Bir alarmı açın. İlk görülme saatiyle son gözlemi karşılaştırın. Sonra işin son başarısına ve çıkış koduna bakın.','alarm hata sorun kritik uyarı ne bozuk bozuldu arıza acil öncelik'],
  olaylar:['Alarm geçmişi','Burada açılan ve kapanan alarmlar saat sırasındadır. Haftalık raporu sağ üstteki düğmeden indirebilirsiniz.','geçmiş olay rapor hafta haftalık indir düzeldi kapandı çözüldü'],
  nobet:['Bildirimler','Telegram’a giden son bildirimleri buradan okuyun. Telegram onayı mesajın kabul edildiğini gösterir. Botlar aynı metinleri /api/metin uçlarından alabilir.','telegram bot bildirim mesaj gönderim sessiz saat'],
  sunucular:['Sunucular','Sunucunun Geçmiş düğmesini açın. İşlemci ve bellek ölçümlerini son 24 saat için görebilirsiniz. Geciken raporda önce saati kontrol edin.','cpu yük ram işlemci bellek sunucu makine teknik altyapı'],
  disk:['Diskler','Sürücüyü seçin. Boş alanı ve eşiği yan yana okuyun. Tahmin için en az 24 saatlik veri gerekir.','disk dolu dolacak kapasite yer alan gib gb depolama boş'],
  servis:['Servisler','Önce yeni ve önemli servis hatalarını inceleyin. Bilinen hatalarla eski kayıtlar ayrı gruplarda.','servis systemd kalıntı bilinen'],
  konteyner:['Konteynerler','Sorunlu filtresinden başlayın. Ayrıntıda yeniden başlama sayısı ve son çıkış kodu var. Envanterdeki bazı işler kısa süreli çalışır.','docker konteyner container oom durdu restart'],
  siteler:['Siteler','Siteye dokunun. Yanıt süresine ve kontrol kaynağına bakın. Bakım, erişim sorunu ve eski ölçüm ayrı gösterilir.','site kuma yanıt sertifika https tls ssl bakım 503 erişim'],
  isler:['Veri akışları','Sorunlu filtresini seçin. Bir işi açarak son başarıyı ve sıradaki çalışmayı kontrol edin. Kayıt sayılarını görmek için Veri kalitesini açın.','pipeline akış aktarım etl iş veri hat işleri'],
  plan:['İş takvimi','Zamanı bilinen bir sonraki çalışmalar Türkiye saatine göre sıralıdır. Henüz yeni saati gelmeyen işler en altta.','takvim plan zaman ne zaman saat kaçta sıradaki zamanlayıcı cron timer'],
  yedek:['Yedekler','Yedek işini açıp son başarılı çalışmaya bakın. Geri yükleme denemesi ayrı bir doğrulama gerektirir.','yedek backup kopya geri yükleme'],
  repolar:['Repolar','Son push her daldan gelebilir. Varsayılan daldaki son commit, açık PR sayısı ve varsa son kontrol sonucu için repoyu açın.','git github kod depo repo repolar commit pull pr push ci kontrol'],
};
// Beş bölümü sırayla gezer: genel durum, değişenler, alarmlar, veri (akış, kalite, yedek), siteler, teknik.
const guideStops = [
  ['genel','.hero'], ['devir','#handoff'], ['alarmlar','#view section'],
  ['isler','#view section'], ['kalite','#view section'], ['yedek','#view section'],
  ['siteler','#view section'], ['sunucular','#view .grid']
];
let tourIndex=-1, returnPage='', devirHours=8;

function guideObservation(k){
  if(offline)return 'Toplayıcıyla bağlantı kesildi. Son kayıt '+date(D.ts)+' saatinden.';
  const failed=type=>J.filter(j=>j.tur===type&&j.iyi===false);
  const urgent=A.filter(a=>a.seviye==='kritik');
  const upcoming=J.filter(j=>j.sonraki>D.ts&&S.some(s=>s.ad===j.host&&!s.bayat)).sort((a,b)=>a.sonraki-b.sonraki)[0];
  const lowest=disks.filter(d=>!d.bayat&&d.bos_gb!=null).sort((a,b)=>a.bos_gb-a.alt_gb-b.bos_gb+b.alt_gb)[0];
  const w=D.devir?.[8];
  const pr=R.filter(r=>r.acik_pr!=null);
  const info={
    genel:`${S.filter(s=>!s.bayat).length} güncel sunucu raporu var. ${A.length} alarm açık.`,
    devir:w?`${w.kismi?'Kayıt başladığından beri':'Son 8 saatte'} ${w.acilan} alarm açıldı, ${w.kapanan} kapandı.`:'',
    alarmlar:urgent.length?urgent[0].metin:A.length?`İlk bakılacak kayıt · ${A[0].metin}`:'Şu an açık alarm yok.',
    olaylar:D.seyir.olaylar[0]?.metin||'Henüz bir alarm değişimi kaydedilmedi.',
    nobet:D.teslim?'Son Telegram onayı '+ago(D.teslim)+'.':'Henüz bir Telegram onayı yok.',
    sunucular:S.map(s=>server(s.ad)+' · '+(s.bayat?'rapor eski':ago(s.alinma_ts))).join(' / '),
    disk:lowest?`Eşiğe en yakın disk ${server(lowest.host)} ${lowest.yol} · ${num(lowest.bos_gb)} GiB boş, eşik ${num(lowest.alt_gb)} GiB.`:'Güncel disk ölçümü bekleniyor.',
    servis:`Son raporlarda ${S.reduce((a,s)=>a+s.servis_gruplari.yeni.length,0)} yeni servis hatası var.`,
    konteyner:`Son envanterde ${C.filter(c=>c.durum==='running').length} konteyner çalışıyor.`,
    siteler:D.siteler.hata?'Site ölçümünden yeni veri alınamadı.':T.map(t=>t.ad+' · '+t.durum_adi).join(' / '),
    kalite:D.kalite?.liste.find(x=>x.durum==='sorun')?.metin||D.kalite?.ozet,
    isler:`${failed('önemli').length} sorunlu veri akışı var.`,
    plan:upcoming?`Sırada ${upcoming.ad} var · ${date(upcoming.sonraki)}.`:'Yaklaşan bir çalışma bildirilmedi.',
    yedek:`${failed('yedek').length} sorunlu yedek işi var.`,
    repolar:pr.length?`Son özette ${pr.length} repoda toplam ${pr.reduce((a,r)=>a+r.acik_pr,0)} açık PR var.`:'PR özeti bekleniyor.'
  };
  return info[k]||'Yeni ölçüm bekleniyor.';
}
function guideHead(title,close){
  return `<div class="guideTop">
    <div class="grow"><span class="eyebrow">Rehber // Kordon</span><h2>${esc(title)}</h2></div>
    <button class="icon" aria-label="Kapat" data-guide="${close}">${ic('close')}</button></div>`;
}
function guideMatches(text){
  const keys=normalize(text).split(/[^a-z0-9]+/).filter(w=>w.length>1&&!['nerede','nerde','nasil','hangi','neden','icin','goster','istiyorum','var','mi','bir','bana','ile','bak'].includes(w));
  if(!keys.length)return Object.keys(guideTopics);
  return Object.entries(guideTopics).map(([k,[title,,terms]])=>{
    const words=normalize(title+' '+terms).split(' ');
    let score=0;
    for(const q of keys){
      if(words.includes(q))score+=4;
      else if(words.some(t=>t.length>=3&&q.length>=3&&(q.startsWith(t)||t.startsWith(q))))score+=2;
    }
    return [k,score];
  }).filter(x=>x[1]).sort((a,b)=>b[1]-a[1]).map(x=>x[0]);
}
function guideAnswers(value){
  const ids=guideMatches(value);
  const hint=value.trim()&&ids.length?`<div class="hint"><strong>${esc(guideObservation(ids[0]))}</strong><p>${esc(guideTopics[ids[0]][1])}</p></div>`:'';
  $('guideAnswers').innerHTML=hint+(ids.length?ids.map(k=>`<button class="line" data-route="${k}">${ic(k)}<span class="grow">${esc(guideTopics[k][0])}</span>${ic('right',14)}</button>`).join(''):
    `<div class="hint">Bu konu rehberde yok. Sunucu, iş veya repo adını panel aramasında deneyin.</div><button class="line ok" data-guide="search">${ic('search')}Panelde ara</button>`);
}
function guideHome(){
  if(!D)return;
  stopTour(false);closeAll();
  const el=$('guide');
  el.innerHTML=guideHead('Ne arıyorsunuz?','close')+`<div class="guideMain">
    <div class="hint"><span class="eyebrow">${esc(names[page])}</span><p>${esc(guideTopics[page][1])}</p>
    <strong>${esc(guideObservation(page))}</strong></div>
    <div class="row wrap"><button class="btn" data-guide="start">Tura başla ${ic('arrow',16)}</button>
    <button class="quiet" data-route="devir">Devir özeti</button></div>
    <label for="guideQuery">Neyi bulalım?</label>
    <input id="guideQuery" placeholder="Örn. Yedekler nerede?" autocomplete="off">
    <small>Arama bu tarayıcıda yapılır.</small></div><div id="guideAnswers"></div>`;
  guideAnswers('');
  el.showModal();el.scrollTop=0;
  $('guideQuery').oninput=e=>guideAnswers(e.target.value);
  $('guideQuery').onkeydown=e=>{
    if(e.key==='Enter'){e.preventDefault();$('guideAnswers').querySelector('button')?.click()}
    if(e.key==='ArrowDown')$('guideAnswers').querySelector('button')?.focus();
  };
}
function stopTour(restore){
  if(tourIndex<0)return;
  tourIndex=-1;
  $('tour').hidden=true;document.body.classList.remove('touring');
  document.querySelectorAll('.guideFocus').forEach(el=>el.classList.remove('guideFocus'));
  if(restore&&returnPage)location.hash=returnPage;
  $('guideLaunch').focus({preventScroll:true});
}
function showStep(index){
  if(index<0||index>=guideStops.length){stopTour(true);return}
  if(tourIndex===-1)returnPage=page;
  $('guide').close();closeAll();
  tourIndex=index;filter='';hours=24;
  const dest=guideStops[index][0];
  history.replaceState(null,'','#'+dest);
  render();
  $('tour').querySelector('[data-guide=next]').focus({preventScroll:true});
}
function paintStep(){
  if(tourIndex<0)return;
  const [k,selector]=guideStops[tourIndex];
  if(page!==k){stopTour(false);return}
  const focus=document.querySelector(selector)||view.firstElementChild;
  if(focus)focus.classList.add('guideFocus');
  $('tour').innerHTML=guideHead(guideTopics[k][0],'exit')+`<p>${esc(guideTopics[k][1])}</p>
    <small>${esc(guideObservation(k))}</small>
    <div class="row between"><button class="quiet" data-guide="prev">${tourIndex?'Geri':'Rehber'}</button>
    <span class="muted">${tourIndex+1} / ${guideStops.length}</span>
    <button class="btn" data-guide="next">${tourIndex===guideStops.length-1?'Bitir':'İleri'} ${ic('arrow',15)}</button></div>`;
  $('tour').hidden=false;document.body.classList.add('touring');
  if(focus){
    const padding=k==='genel'?(innerWidth<=600?150:84):innerWidth<=600?185:118;
    scrollTo({top:Math.max(0,scrollY+focus.getBoundingClientRect().top-padding),behavior:'instant'});
  }
}
function wireGuide(){
  $('guideLaunch').onclick=guideHome;
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&tourIndex>=0&&!detail.open&&!palette.open){stopTour(false);return}
    if(e.target.matches('input,textarea,select')||document.querySelector('dialog[open]'))return;
    if(e.key==='?')guideHome();
    if(tourIndex>=0&&['ArrowRight','ArrowLeft'].includes(e.key)){
      e.preventDefault();showStep(tourIndex+(e.key==='ArrowRight'?1:-1));
    }
  });
  document.addEventListener('click',e=>{
    const b=e.target.closest('button,a');
    if(!b)return;
    const action=b.dataset.guide;
    if(b.dataset.route){
      $('guide').close();stopTour(false);location.hash=b.dataset.route;scrollTo(0,0);
    }else if(action==='open')guideHome();
    else if(action==='close')$('guide').close();
    else if(action==='start')showStep(0);
    else if(action==='exit')stopTour(false);
    else if(action==='next')showStep(tourIndex+1);
    else if(action==='prev')tourIndex?showStep(tourIndex-1):guideHome();
    else if(action==='search'){
      const q=$('guideQuery').value;
      $('guide').close();quick();$('query').value=q;search();
    }else if(b.dataset.period){devirHours=Number(b.dataset.period);render()}
    else if(b.matches('a,[data-open],#search'))stopTour(false);
  });
}
window.addEventListener('DOMContentLoaded',wireGuide);

function handoff(){
  const windowData=D.devir?.[devirHours];
  const start=windowData?.baslangic??Math.max(D.seyir.hafta.baslangic,D.ts-3600*devirHours);
  const changes=D.seyir.olaylar.filter(e=>e.ts>=start);
  const opened=windowData?.acilan??changes.filter(e=>e.tur==='acildi').length;
  const closed=windowData?.kapanan??changes.filter(e=>e.tur==='kapandi').length;
  const coverage=windowData?.kismi??(start>D.ts-3600*devirHours);
  const upcoming=J.filter(j=>j.sonraki>D.ts&&j.sonraki<=D.ts+3600&&S.some(s=>s.ad===j.host&&!s.bayat)).sort((a,b)=>a.sonraki-b.sonraki);
  const sources=[];
  function source(k,label,ts,maxAge,err=false){
    const note=err?'Alınamadı':!ts?'Bekleniyor':D.ts-ts>maxAge?'Gecikti':'Güncel';
    sources.push(`<a class="line" href="#${k}">${mark(k,note==='Güncel'?'ok':'warn')}<div><strong>${esc(label)}</strong>
      <small>${ts?esc(date(ts))+' · '+ago(ts):'Henüz ölçüm yok'}</small></div>${badge(note,note==='Güncel'?'ok':'warn')}</a>`);
  }
  for(const n of D.beklenen_sunucular||S.map(s=>s.ad)){
    const s=S.find(x=>x.ad===n);
    source('sunucular',server(n)+' raporu',s?.alinma_ts,900,!s);
  }
  source('alarmlar','Alarm değerlendirmesi',D.alarm_turu_ts,180);
  source('siteler','Site kontrolleri',Date.parse(D.siteler.guncelleme)/1000,180,!!D.siteler.hata||!T.length);
  source('repolar','GitHub · yerel özet',D.repolar.yerel_ts,2700);
  source('nobet','Telegram API onayı',D.teslim,25*3600,D.giden.at(-1)?.durum?.startsWith('hata'));
  const rows=cord(changes.slice(0,8).map(e=>knot(e.tur==='kapandi'?'ok':'warn',e.metin,date(e.ts),badge(e.tur==='kapandi'?'Kapandı':'Açıldı',e.tur==='kapandi'?'ok':'muted'))).join(''));
  return intro('Panele döndüğünüzde açık alarmları ve ölçüm saatlerini birlikte kontrol edin.',
      tabs([['1','1 saat'],['8','8 saat'],['24','24 saat']],devirHours,'period'))+
    `<section id="handoff"><div class="head"><h2>${date(start)} – ${date(D.ts,false)}</h2>${badge(coverage?'Kısmi kayıt':'Tam dönem',coverage?'warn':'ok')}</div>
    <div class="handoffCounts"><div>${opened}<small>Açılan alarm</small></div><div class="ok">${closed}<small>Kapanan alarm</small></div><div class="warn">${A.length}<small>Şu an açık</small></div></div></section>
    <div class="grid"><div class="stack">${block('Önce bunlara bakın',brief())}${block('Önümüzdeki saat',upcoming.map(j=>row('j'+J.indexOf(j),'plan','info',j.ad,server(j.host),badge(date(j.sonraki,false),'info'))).join('')||empty('Bildirilmiş bir çalışma yok.'),link('plan','Takvim'))}</div>
    ${block('Ölçümler güncel mi?',sources.join(''))}</div>`+
    block('Son değişimler',rows||empty('Seçilen kayıt aralığında alarm açılmadı veya kapanmadı.'),link('olaylar','Geçmiş'));
}
const ciLabels={SUCCESS:'Başarılı',FAILURE:'Başarısız',ERROR:'Hata',PENDING:'Sürüyor',EXPECTED:'Bekleniyor'};
function repoView(){
  const t=D.repolar.yerel_ts,stale=!t||D.ts-t>2700;
  const list=R.filter(r=>!filter||(filter==='pr'?r.acik_pr>0:filter==='ci'?['FAILURE','ERROR'].includes(r.kontrol):!r.kontrol));
  const total=R.filter(r=>r.acik_pr!=null);
  return intro(t?'Yerel özet · '+date(t)+' TRT · '+ago(t):'GitHub yerel özeti bekleniyor.',
    tabs([['','Tümü'],['pr','Açık PR'],['ci','Kontrol hatası'],['none','Sonuç yok']],filter))+
    (stale?'<div class="notice">Yerel özetten yeni kayıt gelmedi. PR ve kontrol durumları eski veya eksik olabilir.</div>':'')+
    block('Repo kataloğu · '+list.length,list.map(rowRepo).join('')||empty('Bu filtreye uyan repo yok.'),
       badge(total.length?total.reduce((n,r)=>n+r.acik_pr,0)+' açık PR · '+total.length+'/'+R.length+' özet':'Özet bekleniyor','info'));
}
