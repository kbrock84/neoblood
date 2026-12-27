// The only synchronous wait is here, off the page's UI thread. Each worker
// owns one Blood workspace. Resetting it drops every buffer and undo record.
self.onmessage = async ({data:{canvas,buffer,cols,seed,motion}}) => {
  const queue = new Int32Array(buffer);
  const ctx = canvas.getContext('2d',{alpha:false});
  const tile = new OffscreenCanvas(1,1);
  const art = tile.getContext('2d');
  const decoder = new TextDecoder();
  const glyphs = [];
  const color = n => '#'+(n & 0xffffff).toString(16).padStart(6,'0');
  let memory, info, report, cells, hasFrame = false;
  const text = (p,n) => decoder.decode(new Uint8Array(memory.buffer,p,n));
  const env = {
    // No directory handles, external processes or persistent recovery files.
    nb_directory:()=>1, nb_release(){}, nb_reserve:()=>-1, nb_start:()=>-1, nb_stop(){},
    nb_paused:()=>Atomics.load(queue,2),
    nb_now:()=>BigInt(Math.floor(performance.now()*1e6)+1),
    nb_glyph(i,p,n){ glyphs[i]=text(p,n); },
    nb_info(p,n,mode,dirty,rev,split){ info={file:text(p,n),mode,dirty,rev,split}; },
    nb_inspect(p,n,b,bn,a,an,line){
      info.guard={source:text(p,n),before:text(b,bn),after:text(a,an),line};
    },
    nb_grid(a,n,b,count,caret,columns=cols){
      if(canvas.width!==columns*16 || canvas.height!==n/columns*32){
        canvas.width=columns*16;
        canvas.height=n/columns*32;
      }
      const fg = new Uint32Array(memory.buffer,a,2*n);
      const ink = new Uint32Array(memory.buffer,b,2*count);
      ctx.font='26px monospace';
      ctx.textBaseline='middle';
      ctx.imageSmoothingEnabled=false;
      const rows=[];
      for(let y=0;y<n/columns;y++){
        let row='';
        for(let x=0;x<columns;x++){
          const i=y*columns+x, code=fg[2*i];
          const ch=code>>>31 ? glyphs[code&0x7fffffff] : String.fromCodePoint(code||32);
          row+=ch;
          ctx.fillStyle=i===caret ? '#ff465b' : color(ink[2*i+1]);
          ctx.fillRect(x*16,y*32,16,32);
          if(ch!==' '){
            ctx.fillStyle=i===caret ? '#080507' : color(ink[2*i]);
            ctx.fillText(ch,x*16,y*32+17,16);
          }
        }
        rows.push(row.trimEnd());
      }
      report=rows.join('\n');
      hasFrame=true;
    },
    nb_art(p,n,width,x,y,w,h){
      const height=n/3/width;
      if(tile.width!==width || tile.height!==height){
        tile.width=width;
        tile.height=height;
        cells=art.createImageData(width,height);
        cells.data.fill(255);
      }
      const rgb=new Uint8Array(memory.buffer,p,n);
      for(let i=0,j=0;i<n;i+=3,j+=4){
        cells.data[j]=rgb[i];
        cells.data[j+1]=rgb[i+1];
        cells.data[j+2]=rgb[i+2];
      }
      art.putImageData(cells,0,0);
      ctx.drawImage(tile,x*16,y*32,w*16,h*32);
    },
    nb_next(delay){
      // Slots 0/1 are monotonic write/read positions. Slot 2 pauses idle frames.
      const read=Atomics.load(queue,1);
      if(hasFrame && info){
        postMessage({...info,report,read});
        info=null;
      }
      // A synchronous WASM loop never yields a task to the worker event loop.
      // Present each completed frame explicitly before waiting for input.
      if(hasFrame){
        const bitmap=canvas.transferToImageBitmap();
        postMessage({bitmap},[bitmap]);
        hasFrame=false;
      }
      if(Atomics.load(queue,0)===read){
        const timeout=delay<0 || Atomics.load(queue,2) ? Infinity : delay;
        Atomics.wait(queue,0,read,timeout);
      }
      if(Atomics.load(queue,0)===read) return 0;
      const key=queue[3+read%(queue.length-3)];
      Atomics.store(queue,1,read+1);
      return key;
    }
  };
  try{
    const {instance:{exports:api}}=await WebAssembly.instantiateStreaming(fetch('/neoblood.wasm'),{env});
    memory=api.memory;
    api.__wasm_call_ctors?.();
    api.nb_play(cols,seed,motion);
    postMessage({error:'The workspace closed.'});
  }catch(error){
    postMessage({error:String(error)});
  }
};
