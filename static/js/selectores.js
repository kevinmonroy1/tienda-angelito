// Busqueda reutilizable sin perder el identificador del registro.
window.selectorBuscable = function(select, opciones={}) {
    if(select.dataset.searchable) return;
    select.dataset.searchable='true';
    const wrap=document.createElement('div');wrap.className='search-picker';
    const input=document.createElement('input');input.type='search';input.className='pos-input';input.autocomplete='off';input.placeholder='Buscar por nombre o código...';input.setAttribute('aria-label',select.closest('label')?.firstChild?.textContent?.trim()||'Buscar registro');
    const list=document.createElement('div');list.className='search-picker-list';list.hidden=true;
    const note=document.createElement('small');note.className='search-picker-note';
    select.before(wrap);wrap.append(input,list,note);select.hidden=true;
    const required=select.required;select.required=false;
    const norm=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
    const entries=()=>Array.from(select.options).filter(o=>(o.value||!required)&&!o.disabled);
    function validate(){input.setCustomValidity((required||input.value.trim())&&!select.value?'Selecciona un registro de la lista.':'');}
    function choose(o){select.value=o?.value||'';input.value=o?.value?o.textContent:'';note.textContent=o?.value?'Seleccionado: '+o.textContent:'';list.hidden=true;validate();select.dispatchEvent(new Event('change',{bubbles:true}));}
    function draw(){list.replaceChildren();const q=norm(input.value);const opts=entries().filter(o=>norm(o.textContent).includes(q)||norm(o.dataset.search).includes(q));for(const o of opts){const b=document.createElement('button');b.type='button';b.textContent=o.textContent;b.onclick=()=>choose(o);list.append(b);}if(!opts.length){const t=document.createElement('p');t.textContent='Sin coincidencias.';t.className='muted';list.append(t);}if(opciones.nuevo&&q&&!entries().some(o=>norm(o.textContent)===q)){const b=document.createElement('button');b.type='button';b.className='search-picker-new';b.textContent='＋ '+(opciones.etiquetaNuevo||'Guardar proveedor')+': '+input.value.trim();b.onclick=()=>opciones.nuevo(input.value.trim(),choose,select,wrap);list.append(b);}list.hidden=false;}
    input.oninput=()=>{select.value='';note.textContent='';validate();draw();};input.onfocus=draw;
    input.onkeydown=e=>{if(e.key==='Escape'){list.hidden=true;}if(e.key==='ArrowDown'){e.preventDefault();list.querySelector('button')?.focus();}if(e.key==='Enter'&&!list.hidden){const exact=entries().find(o=>norm(o.textContent)===norm(input.value));if(exact){e.preventDefault();choose(exact);}}};
    wrap.addEventListener('focusout',()=>setTimeout(()=>{if(!wrap.contains(document.activeElement))list.hidden=true;},100));
    if(select.value)choose(select.selectedOptions[0]);else validate();
    return {choose,input};
};
