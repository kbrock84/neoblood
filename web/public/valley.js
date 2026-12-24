// Draw the valley once at a fixed pixel pitch. Only the sparks move.
const canvas = document.querySelector('#valley');
const ctx = canvas.getContext('2d', {alpha:false});
const W = canvas.width, H = canvas.height;
let seed = 8771;
function rand() { seed = seed * 16807 % 2147483647; return seed / 2147483647; }
const floor = Math.floor;
function box(x, y, w, h, ink) {
  ctx.fillStyle = ink;
  ctx.fillRect(floor(x), floor(y), Math.ceil(w), Math.ceil(h));
}
function scarlet(v) {
  return 'rgb('+floor(v)+','+floor(v*.039)+','+floor(v*.115)+')';
}
const X = 725, Y = 225, R = 140, shore = 409;
const sky = ctx.createRadialGradient(X, Y+63, 50, X,Y+65,435);
['#fe0d29','#b3051b','#6f0412','#36040d','#120307','#050405'].forEach((c,i)=>sky.addColorStop(i/5,c));
box(0,0,W,H,sky);
for(let i=0;i<970;i++){
  const x=rand()*W, y=rand()*370;
  box(x,y,1,1,rand()>.92?'#ff3a43':'#fd384648');
}
// A striated red moon with bands of cloud.
for(let y=-R;y<=R;y++){
  const r=Math.sqrt(R*R-y*y);
  box(X-r,Y+y,r*2,1,'rgb(255,'+floor(32-18*y/R)+','+floor(47-19*y/R)+')');
}
for(let i=0;i<660;i++){
  const x=rand()*W, y=rand()*405;
  const span=rand()**3*190;
  const ink=rand()<.66?'#13010719':'#ff202013';
  for(let j=0;j<7;j++) box(x+rand()*span*.6, y+rand()*10, rand()*span,rand()*2,ink);
}
for(let i=0;i<19000;i++){
  const x=X+(rand()-.5)*R*2, y=Y+(rand()-.5)*R*2;
  if(Math.hypot(x-X,y-Y)<R) box(x,y,rand()**6*5,1,'#6e00001c');
}
function ridge(points, color, jag, forest, reflection=false) {
  let detail=0;
  for (let i=1;i<points.length;i++) {
    const [a,b]=points[i-1], [c,d]=points[i];
    for(let x=a;x<c;x++){
      detail=detail*.91+(rand()-.5)*jag;
      const y=floor(b+(x-a)/(c-a)*(d-b)+detail);
      if(reflection) { box(x,y,1,H-y,color); continue; }
      box(x,y,1,shore-y,color);
      if(forest && rand()<.27) {
        const h=rand()**2*forest;
        for(let t=0;t<h;t++) {
          const w=t*.23*rand();
          box(x-w,y-h+t,2*w+1,1,color);
        }
      }
    }
  }
}
ridge([[0,350],[400,165],[497,275],[532,210],[597,298],[647,270],[792,305],[852,242],[870,261],[960,151]],'#820312',6,8);
ridge([[0,320],[430,276],[522,316],[571,280],[636,346],[714,310],[773,344],[859,285],[880,310],[946,222],[960,211]],'#55020e',4,13);
ridge([[0,310],[454,236],[525,327],[597,345],[636,375],[727,368],[848,328],[889,336],[960,285]],'#29030a',3,25);
const fog=ctx.createLinearGradient(0,330,0,shore);
fog.addColorStop(0,'#e9031300'); fog.addColorStop(1,'#fb021da0');
box(0,330,W,shore-330,fog);
// Citadel. The fine spires are individually stepped, including pinnacles and windows.
const black='#090306';
function tower(x, foot, w, h, roof, ink) {
  const y=foot-h;
  box(x-w/2,y,w,h,ink);
  box(x-w/2-1,y,w+2,3,ink);
  for(let t=0;t<roof;t++){
    const r=floor((w/2+2)*(t/roof)**1.6);
    box(x-r,y-roof+t,2*r+1,1,ink);
  }
  box(x,y-roof-7,1,11,ink);
  if(w>8) {
    for(const side of [-1,1]){
      box(x+side*floor(w/2),y-13,1,16,ink);
      box(x+side*floor(w/2)-1,y-6,3,9,ink);
    }
    for(let j=5;j<h-4;j+=8) for(let k=-1;k<=1;k++)
      if(rand()>.66) box(x+floor(k*w*.27),y+j,1,rand()*4+1,rand()>.6?'#ff1825':'#810013');
  }
}
for(let j=0;j<50;j++) tower(657+rand()*127,330,3+rand()*9,20+rand()*62,rand()*52,'#37020a');
for(const t of [[695,313,15,84,54],[714,309,22,113,83],[733,305,12,77,52],
  [747,323,17,117,72],[724,323,22,71,58],[680,336,12,64,49],[761,333,10,76,43],
  [697,325,14,51,36],[780,340,9,46,32],[657,350,9,53,37]]) tower(...t,black);
for(let j=0;j<40;j++) tower(667+rand()*100,337,3+rand()*8,18+rand()*32,rand()*25,black);
ridge([[0,402],[587,402],[635,380],[660,330],[684,314],[702,307],[735,296],[751,313],[783,324],[800,372],[831,380],[875,404],[960,407]],black,3,13);
for(let i=0;i<260;i++){
  const x=650+rand()*142, y=320+rand()*80;
  box(x,y,rand()*3,rand()*16,rand()>.97?'#b90716':'#31051161');
}
for(let i=0;i<23;i++) {
  const x=590+rand()*86,y=164+rand()*87,w=rand()*4+1;
  for(let t=-floor(w);t<=w;t++) box(x+t,y-Math.abs(t)*.6,1,1,black);
}
// Ripples sample the skyline in irregular horizontal strips.
const face=ctx.getImageData(0,0,W,shore);
for(let y=shore;y<H;y++) {
  const depth=y-shore;
  box(0,y,W,1,'#1a0208');
  for(let x=0;x<W;) {
    const n=rand()*(4+depth*.22)+1;
    const u=floor(x+(rand()-.5)*(18+depth*.94));
    const v=floor(shore-1-depth*1.2-rand()*6);
    let red=(face.data[4*(v*W+u)]||4)*.47;
    red+=(rand()**5*200+7)*Math.max(0,1-Math.abs(x-X)/154);
    box(x,y,n,1,scarlet(red));
    x+=floor(n);
  }
}
ridge([[0,320],[416,305],[500,353],[554,391],[613,410],[635,419]],'#070306',1,38);
ridge([[835,410],[877,384],[914,330],[960,289]],'#080306',2,61);
ridge([[0,336],[462,400],[505,455],[559,472],[634,514],[710,584],[739,600],[808,600],[845,532],[892,494],[925,423],[960,398]],'#050405',5,0,true);
const dark=ctx.createLinearGradient(0,0,W,0);
dark.addColorStop(0,'#040405');dark.addColorStop(.34,'#050405f5');dark.addColorStop(.62,'#04040500');dark.addColorStop(.91,'#04040500');dark.addColorStop(1,'#04040577');
box(0,0,W,H,dark);
const shade=ctx.createLinearGradient(0,0,0,H);
shade.addColorStop(0,'#050405b0');shade.addColorStop(.27,'#05040500');shade.addColorStop(.7,'#05040500');shade.addColorStop(1,'#050405');
box(0,0,W,H,shade);
