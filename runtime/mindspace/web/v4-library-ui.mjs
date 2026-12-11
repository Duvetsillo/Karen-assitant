export function installLibrary(api){
  const dialog=document.getElementById('library-dialog');if(!dialog)return;
  const sourceList=document.getElementById('library-sources'),preview=document.getElementById('library-preview');
  let epoch=0,query='';
  function node(tag,text){const n=document.createElement(tag);if(text)n.textContent=text;return n;}
  async function page(section,source,offset=0){
    const current=epoch;section.setAttribute('aria-busy','true');
    try{
      const data=await api('/api/library?source='+source+'&q='+encodeURIComponent(query)+'&offset='+offset);
      if(current!==epoch||!dialog.open)return;
      const title=node('h3',source==='archive'?'Archivo Mindspace':'Obsidian');
      const status=node('p',({not_connected:'No conectada',denied:'Sin acceso',connected:'Fuente conectada · solo lectura'})[data.state]??'Fuente no disponible');
      status.setAttribute('role','status');section.replaceChildren(title,status);
      if(data.state!=='connected')return;
      if(!data.items.length)section.append(node('p','Sin registros autorizados para esta búsqueda.'));
      for(const item of data.items){
        const row=node('article');row.append(node('strong',item.title),node('p',item.provenance));
        row.append(node('p',[item.path,item.date,item.author].filter(Boolean).join(' · ')));
        const open=node('button','Ver vista previa');open.type='button';
        open.onclick=async()=>{
          const requestEpoch=epoch;preview.textContent='Cargando…';
          try{const result=await api('/api/library/preview?source='+source+'&id='+encodeURIComponent(item.id));
            if(requestEpoch===epoch&&dialog.open){document.getElementById('library-preview-source').textContent=item.provenance+' · '+item.title;preview.textContent=result.text;}}
          catch{if(requestEpoch===epoch)preview.textContent='Sin acceso a la vista previa.';}
        };
        row.append(open);section.append(row);
      }
      const previous=node('button','Anterior');previous.type='button';previous.disabled=offset===0;previous.onclick=()=>page(section,source,Math.max(0,offset-20));
      const next=node('button','Siguiente');next.type='button';next.disabled=data.next===null;next.onclick=()=>page(section,source,data.next);
      section.append(previous,next);
    }catch{if(current===epoch)section.replaceChildren(node('h3',source==='archive'?'Archivo Mindspace':'Obsidian'),node('p','Fuente no disponible. No se consultó ningún modelo.'));}
    finally{if(current===epoch)section.removeAttribute('aria-busy');}
  }
  function search(){epoch++;query=document.getElementById('library-query').value.trim();preview.textContent='';document.getElementById('library-preview-source').textContent='';
    sourceList.replaceChildren(...['archive','obsidian'].map(source=>{const section=node('section');void page(section,source);return section;}));}
  window.addEventListener('mindspace:library-open',()=>{if(!document.getElementById('workspace').hidden){dialog.showModal();search();document.getElementById('library-query').focus();}});
  document.getElementById('library-search').onsubmit=event=>{event.preventDefault();search();};
  document.getElementById('library-close').onclick=()=>dialog.close();
  dialog.addEventListener('close',()=>{epoch++;document.getElementById('world-actors').focus();});
  window.addEventListener('mindspace:logout',()=>{epoch++;dialog.close();sourceList.replaceChildren();preview.textContent='';document.getElementById('library-query').value='';document.getElementById('library-preview-source').textContent='';});
}
