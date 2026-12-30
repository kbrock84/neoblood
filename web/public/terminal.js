// The only synchronous wait is here, off the page's UI thread. Each worker
// owns one Blood workspace. Resetting it drops every buffer and undo record.
self.onmessage = async ({data:{buffer,cols,seed,motion}}) => {
  const queue = new Int32Array(buffer);
  const decoder = new TextDecoder();
  const glyphs = [];
  let memory, info, frame;
  const text = (p,n) => decoder.decode(new Uint8Array(memory.buffer,p,n));
  const env = {
    // No directory handles, external processes or persistent recovery files.
    nb_directory:()=>1, nb_release(){}, nb_reserve:()=>-1, nb_start:()=>-1, nb_stop(){},
    nb_pty_open:()=>-1, nb_pty_stop(){}, nb_unpin(){},
    nb_paused:()=>Atomics.load(queue,2),
    nb_now:()=>BigInt(Math.floor(performance.now()*1e6)+1),
    nb_glyph(i,p,n){ glyphs[i]=text(p,n); },
    nb_info(p,n,mode,dirty,rev,split){ info={file:text(p,n),mode,dirty,rev,split}; },
    nb_leave(){
      // Discard queued typeahead after Enter. Keep this instance for resume.
      Atomics.store(queue,1,Atomics.load(queue,0));
      postMessage({quit:true});
    },
    nb_grid(a,n,b,count,caret,columns=cols){
      // Copy only the two packed cell lanes and any overlay. WASM owns its
      // heap, so transferring a view of that heap directly isn't possible.
      frame={caret,columns,glyphs,
        fg:new Uint32Array(memory.buffer,a,2*n).slice(),
        ink:new Uint32Array(memory.buffer,b,2*count).slice()};
    },
    nb_art(p,n,width,x,y,w,h){
      frame.overlay={rgb:new Uint8Array(memory.buffer,p,n).slice(),width,x,y,w,h};
    },
    nb_next(delay){
      // Slots 0/1 are write/read positions, 2 pauses motion, 3 bounds
      // the number of frames in flight even when the browser is busy.
      const read=Atomics.load(queue,1);
      if(frame){
        const transfer=[frame.fg.buffer,frame.ink.buffer];
        if(frame.overlay)transfer.push(frame.overlay.rgb.buffer);
        Atomics.wait(queue,3,1);
        Atomics.store(queue,3,1);
        postMessage({frame,info},transfer);
        frame=null;
        info=null;
      }
      if(Atomics.load(queue,0)===read){
        const timeout=delay<0 || Atomics.load(queue,2) ? Infinity : delay;
        Atomics.wait(queue,0,read,timeout);
      }
      if(Atomics.load(queue,0)===read) return 0;
      const key=queue[4+read%(queue.length-4)];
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
