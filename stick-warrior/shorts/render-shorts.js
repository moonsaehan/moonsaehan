// 막대 전사 잉크 → 세로 9:16 쇼츠 영상(1080x1920, 30fps, 1.5배속) 렌더러
// 사용법: node render-shorts.js [출력.mp4]   (playwright, ffmpeg 필요)
const {chromium}=require('playwright');
const {spawn}=require('child_process');
const fs=require('fs'),path=require('path');
const SPEED=1.5,FPS=30,OUT=path.resolve(process.argv[2]||path.join(__dirname,'stick-warrior-shorts.mp4'));
const PAGE='file://'+path.resolve(__dirname,process.env.PAGE||'../index.html');

(async()=>{
const b=await chromium.launch();const pg=await b.newPage();
pg.on('pageerror',e=>console.error('page error',e.message));
await pg.goto(PAGE);await pg.waitForFunction(()=>window.__SW);
await pg.evaluate(async()=>{
  const all=window.__SW.S.flatMap(s=>[s.t,...s.say.map(x=>x[3]),...s.fx.map(e=>(e[4]&&e[4].text)||'')]).join('')+'막대전사잉크제화끝시즌2를기다려주세요0123456789·해설결투';
  await Promise.all([document.fonts.load('80px "Black Han Sans"',all),document.fonts.load('700 60px Gaegu',all)]);
});

// 1) 사운드트랙(원속도) 오프라인 합성 → WAV
const wavB64=await pg.evaluate(async()=>{
  const buf=await window.__SW.offlineAudio(),n=buf.length,ch=[buf.getChannelData(0),buf.getChannelData(1)];
  const ab=new ArrayBuffer(44+n*4),v=new DataView(ab),w=(o,t)=>{for(let i=0;i<t.length;i++)v.setUint8(o+i,t.charCodeAt(i))};
  w(0,'RIFF');v.setUint32(4,36+n*4,true);w(8,'WAVEfmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,2,true);v.setUint32(24,44100,true);v.setUint32(28,44100*4,true);v.setUint16(32,4,true);v.setUint16(34,16,true);w(36,'data');v.setUint32(40,n*4,true);
  let o=44;for(let i=0;i<n;i++)for(let c=0;c<2;c++){const s=Math.max(-1,Math.min(1,ch[c][i]));v.setInt16(o,s*32767,true);o+=2}
  const u=new Uint8Array(ab);let bin='';for(let i=0;i<u.length;i+=32768)bin+=String.fromCharCode.apply(null,u.subarray(i,i+32768));return btoa(bin)});
const wav=path.join(__dirname,'.soundtrack.wav');fs.writeFileSync(wav,Buffer.from(wavB64,'base64'));
console.log('soundtrack ok');

// 2) 세로 프레임 합성 함수 설치
await pg.evaluate(()=>{
  window.__SHORTS=true;
  const VW=1080,VH=1920,world=document.createElement('canvas');world.width=1080;world.height=810;
  const out=document.createElement('canvas');out.width=VW;out.height=VH;const o=out.getContext('2d'),wc=world.getContext('2d');
  const SW=window.__SW,CROP=720,K=1080/CROP;
  const C=Object.fromEntries(Object.entries(SW.C).map(([k,v])=>[k,[v.n,v.c=='#ffffff'?'#5a6478':v.c]])),TITLE=SW.shortsTitle||'막대 전사 잉크';
  // 카메라: 쓰러지지 않은 인물들의 양 끝 가운데를 최근 0.6초 동안 부드럽게 따라감
  function camX(t){const si=SW.S.findIndex((s,i)=>t<SW.ST[i]+s.d);const i=si<0?SW.S.length-1:si,s=SW.S[i];let sum=0,n=0;
    for(let k=0;k<=6;k++){let lo=1e9,hi=-1e9;const lt=Math.max(0,t-SW.ST[i]-k*.1);for(const id in s.A){const kf=s.A[id];let x=kf[0][1],ps=kf[0][3];for(let j=0;j<kf.length;j++){if(kf[j][0]<=lt){x=kf[j][1];ps=kf[j][3]}if(j+1<kf.length&&kf[j][0]<=lt&&lt<kf[j+1][0]){const p=(lt-kf[j][0])/(kf[j+1][0]-kf[j][0]);x=kf[j][1]+(kf[j+1][1]-kf[j][1])*p}}
      const fd=s.fade&&s.fade[id];if(ps!='fallen'&&!(fd&&lt>fd[0])&&x>-20&&x<980){lo=Math.min(lo,x);hi=Math.max(hi,x)}}if(hi>=lo){sum+=(lo+hi)/2;n++}}
    const c=n?sum/n:480;return Math.max(CROP/2,Math.min(960-CROP/2,c))}
  function wrap(ctx,txt,maxW){const out=[];let line='';for(const ch of txt){if(ctx.measureText(line+ch).width>maxW&&line){out.push(line);line=ch}else line+=ch}if(line)out.push(line);return out}
  window.__frame=(t)=>{
    // 애니메이션(세계 960x540 중 720x540 영역을 1080x810으로)
    wc.setTransform(K,0,0,K,-(camX(t)-CROP/2)*K,0);SW.setCtx(wc);SW.render(t);
    // 배경
    const g=o.createLinearGradient(0,0,0,VH);g.addColorStop(0,'#141833');g.addColorStop(1,'#0c0e1f');o.fillStyle=g;o.fillRect(0,0,VW,VH);
    o.strokeStyle='rgba(150,180,255,.07)';o.lineWidth=2;for(let y=40;y<VH;y+=56){o.beginPath();o.moveTo(0,y);o.lineTo(VW,y);o.stroke()}
    // 제목
    o.textAlign='center';o.textBaseline='middle';o.font='120px "Black Han Sans"';o.lineJoin='round';o.lineWidth=14;o.strokeStyle='#000';
    o.strokeText(TITLE,VW/2,200);o.fillStyle='#fff';o.fillText(TITLE,VW/2,200);
    const tw=o.measureText(TITLE).width,last=TITLE.split(' ').pop();o.textAlign='right';o.fillStyle='#ff4458';o.fillText(last,VW/2+tw/2,200);
    const si=window.__si??0,ep=`제${si+1}화 · ${SW.S[si].t}`;o.textAlign='center';o.font='700 56px Gaegu';const ew=o.measureText(ep).width+70;
    o.fillStyle='#d7263d';o.beginPath();o.roundRect((VW-ew)/2,300,ew,84,42);o.fill();o.fillStyle='#fff';o.fillText(ep,VW/2,344);
    // 영상 창
    const Y=470;o.fillStyle='#000';o.fillRect(0,Y-8,VW,826);o.drawImage(world,0,Y);
    // 자막
    const ln=window.__line;if(ln){const [who,txt]=ln,c=who&&C[who];o.font='700 72px Gaegu';const rows=wrap(o,txt,960);let y=1420;
      const nm=c?c[0]:'해설';o.font='700 48px Gaegu';const nw=o.measureText(nm).width+56;o.fillStyle=c?c[1]:'#3a3a48';o.beginPath();o.roundRect((VW-nw)/2,y-110,nw,72,36);o.fill();o.strokeStyle='#fff';o.lineWidth=4;o.stroke();o.fillStyle='#fff';o.fillText(nm,VW/2,y-73);
      o.font='700 72px Gaegu';for(const r of rows){o.lineWidth=14;o.strokeStyle='#000';o.strokeText(r,VW/2,y);o.fillStyle=who=='smudge'?'#ffd1d6':'#fff';o.fillText(r,VW/2,y);y+=92}}
    // 진행 막대
    const p=t/SW.total;o.fillStyle='rgba(255,255,255,.18)';o.fillRect(90,1800,900,12);o.fillStyle='#ff4458';o.fillRect(90,1800,900*p,12);
    for(let i=0;i<SW.S.length;i++){const x=90+900*SW.ST[i]/SW.total;o.fillStyle=i<=si?'#ff4458':'#555a78';o.beginPath();o.arc(x,1806,14,0,7);o.fill()}
    return out.toDataURL('image/jpeg',.9)};
});

// 3) 프레임 → ffmpeg
const total=await pg.evaluate(()=>window.__SW.total),frames=process.env.FRAMES?+process.env.FRAMES:Math.ceil(total/SPEED*FPS);
const ff=spawn('ffmpeg',['-y','-loglevel','error','-f','image2pipe','-framerate',String(FPS),'-c:v','mjpeg','-i','-','-i',wav,
  '-filter:a',`atempo=${SPEED}`,'-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart',OUT],{stdio:['pipe','inherit','inherit']});
const BATCH=30;
for(let f=0;f<frames;f+=BATCH){
  const urls=await pg.evaluate(([f0,n,sp,fps,tot])=>{const r=[];for(let i=0;i<n;i++)r.push(window.__frame(Math.min(tot-.001,(f0+i)/fps*sp)));return r},[f,Math.min(BATCH,frames-f),SPEED,FPS,total]);
  for(const u of urls){if(!ff.stdin.write(Buffer.from(u.split(',')[1],'base64')))await new Promise(r=>ff.stdin.once('drain',r))}
  if(f%(BATCH*20)==0)console.log(`frame ${f}/${frames}`);
}
ff.stdin.end();await new Promise(r=>ff.on('close',r));fs.unlinkSync(wav);await b.close();
console.log('done',OUT);
})();
