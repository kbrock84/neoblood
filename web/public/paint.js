// Draw into two reusable surfaces. The synchronous WASM loop never returns
// to the worker event loop to release transferred GPU resources.
export function renderer(canvas) {
  const ctx = canvas.getContext('2d',{alpha:false});
  const tile = document.createElement('canvas');
  const art = tile.getContext('2d');
  const color = n => '#'+(n & 0xffffff).toString(16).padStart(6,'0');
  let cells;
  return ({fg,ink,caret,columns,glyphs,overlay},report) => {
    const n=fg.length/2;
    if(canvas.width!==columns*16 || canvas.height!==n/columns*32){
      canvas.width=columns*16;
      canvas.height=n/columns*32;
    }
    ctx.font='26px monospace';
    ctx.textBaseline='middle';
    ctx.imageSmoothingEnabled=false;
    const rows=[];
    for(let y=0;y<n/columns;y++){
      let row='';
      for(let x=0;x<columns;x++){
        const i=y*columns+x, code=fg[2*i];
        const ch=code>>>31 ? glyphs[code&0x7fffffff] : String.fromCodePoint(code||32);
        if(report)row+=ch;
        ctx.fillStyle=i===caret ? '#ff465b' : color(ink[2*i+1]);
        ctx.fillRect(x*16,y*32,16,32);
        if(ch!==' '){
          ctx.fillStyle=i===caret ? '#080507' : color(ink[2*i]);
          ctx.fillText(ch,x*16,y*32+17,16);
        }
      }
      if(report)rows.push(row.trimEnd());
    }
    if(overlay){
      const {rgb,width,x,y,w,h}=overlay;
      const height=rgb.length/3/width;
      if(tile.width!==width || tile.height!==height){
        tile.width=width;
        tile.height=height;
        cells=art.createImageData(width,height);
        cells.data.fill(255);
      }
      for(let i=0,j=0;i<rgb.length;i+=3,j+=4){
        cells.data[j]=rgb[i];
        cells.data[j+1]=rgb[i+1];
        cells.data[j+2]=rgb[i+2];
      }
      art.putImageData(cells,0,0);
      ctx.drawImage(tile,x*16,y*32,w*16,h*32);
    }
    return rows.join('\n');
  };
}
