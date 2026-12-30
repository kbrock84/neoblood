// Draw into two reusable surfaces. The synchronous WASM loop never returns
// to the worker event loop to release transferred GPU resources.
export function renderer(canvas) {
  const ctx = canvas.getContext('2d',{alpha:false});
  const tile = document.createElement('canvas');
  const art = tile.getContext('2d');
  const color = n => '#'+(n & 0xffffff).toString(16).padStart(6,'0');
  let cells;
  // Match the compositor at fractional zoom as well as on Retina displays.
  // Round shared edges, never each cell width, so the last cell still fits.
  const pixels=(a,b)=>Math.round(b*devicePixelRatio)-Math.round(a*devicePixelRatio);
  return ({fg,ink,caret,columns,glyphs,overlay},report) => {
    const n=fg.length/2;
    const rect=canvas.getBoundingClientRect();
    if(!rect.width || !rect.height)return '';
    const width=pixels(rect.left,rect.right), height=pixels(rect.top,rect.bottom);
    if(canvas.width!==width)canvas.width=width;
    if(canvas.height!==height)canvas.height=height;
    const count=n/columns;
    const cw=width/columns, cellHeight=height/count;
    const xAt=x=>Math.round(x*cw), yAt=y=>Math.round(y*cellHeight);
    const size=Math.round(Math.min(cw*1.62,cellHeight*.82));
    ctx.font=`${size}px ui-monospace, "Cascadia Mono", Consolas, "Liberation Mono", monospace`;
    const metrics=ctx.measureText('M');
    const dx=Math.round((cw-metrics.width)/2);
    const baseline=Math.round(cellHeight/2+metrics.actualBoundingBoxAscent/2);
    const rows=[];
    for(let y=0;y<n/columns;y++){
      const top=yAt(y);
      // Fill complete runs first. Wide glyphs may cover more than one cell.
      for(let x=0;x<columns;){
        const i=y*columns+x, bg=ink[2*i+1];
        let end=x+1;
        while(end<columns && i!==caret && y*columns+end!==caret && ink[2*(y*columns+end)+1]===bg)end++;
        ctx.fillStyle=i===caret?'#ff465b':color(bg);
        ctx.fillRect(xAt(x),top,xAt(end)-xAt(x),yAt(y+1)-top);
        x=end;
      }
      let row='';
      for(let x=0;x<columns;x++){
        const i=y*columns+x, code=fg[2*i];
        const ch=code>>>31 ? glyphs[code&0x7fffffff] : String.fromCodePoint(code||32);
        if(report)row+=ch;
        if(ch!==' '){
          ctx.fillStyle=i===caret ? '#080507' : color(ink[2*i]);
          ctx.fillText(ch,xAt(x)+dx,top+baseline);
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
      ctx.imageSmoothingEnabled=width>xAt(x+w)-xAt(x);
      ctx.drawImage(tile,xAt(x),yAt(y),xAt(x+w)-xAt(x),yAt(y+h)-yAt(y));
    }
    return rows.join('\n');
  };
}
