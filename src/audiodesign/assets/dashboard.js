"use strict";
function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function norm(s){return String(s==null?"":s).toLowerCase()}
function filterRows(rows,q){
  var t=norm(q).split(/\s+/).filter(Boolean);
  if(!t.length)return rows.slice();
  return rows.filter(function(r){var h=norm(r.join(" "));return t.every(function(w){return h.indexOf(w)>=0})});
}
function sortRows(rows,col,dir){
  var k=dir==="desc"?-1:1;
  return rows.slice().sort(function(a,b){
    var x=a[col],y=b[col],nx=parseFloat(x),ny=parseFloat(y);
    if(!isNaN(nx)&&!isNaN(ny)&&String(nx)===String(x).trim()&&String(ny)===String(y).trim())return (nx-ny)*k;
    return norm(x)<norm(y)?-k:norm(x)>norm(y)?k:0;
  });
}
function filterFindings(list,level,q){
  return filterRows(list.filter(function(f){return level==="TODOS"||f.level===level}).map(function(f){return [f.level,f.area,f.message]}),q);
}
function clampScale(s){return Math.max(0.08,Math.min(8,s))}
function zoomAt(st,factor,px,py){
  var ns=clampScale(st.s*factor),r=ns/st.s;
  return {s:ns,x:px-(px-st.x)*r,y:py-(py-st.y)*r};
}
function fitState(vw,vh,cw,ch){
  var s=clampScale(Math.min((vw-24)/cw,(vh-24)/ch,1.6));
  return {s:s,x:(vw-cw*s)/2,y:Math.max(12,(vh-ch*s)/2)};
}
function toCsv(head,rows){
  var q=function(c){var s=String(c==null?"":c);return /[",\n\r;]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s};
  return [head].concat(rows).map(function(r){return r.map(q).join(",")}).join("\r\n");
}
var TABLE_LABELS={inputs:["Input list","tablas","t-inputs"],patch:["Patch list","tablas","t-patch"],speakers:["Altavoces","tablas","t-spk"],
  delays:["Retardos","tablas","t-delays"],cables:["Cables","tablas","t-cables"],bom:["BOM","tablas","t-bom"],catalog:["Equipos","equipos","t-cat"]};
function searchAll(D,q,limit){
  var t=norm(q).split(/\s+/).filter(Boolean),out=[];
  limit=limit||14;
  if(!t.length)return out;
  var has=function(s){var h=norm(s);return t.every(function(w){return h.indexOf(w)>=0})};
  Object.keys(D.titles).forEach(function(k){if(has(D.titles[k]))out.push({kind:"Vista",view:k,label:D.titles[k],detail:""})});
  D.findings.forEach(function(f){if(f.level!=="OK"&&has(f.level+" "+f.area+" "+f.message))out.push({kind:"Hallazgo",view:"hallazgos",find:true,label:f.area,detail:f.message})});
  Object.keys(TABLE_LABELS).forEach(function(k){
    var tb=D.tables[k],info=TABLE_LABELS[k],n=0;
    if(!tb||!D.titles[info[1]])return;
    tb.rows.forEach(function(r){if(n<4&&has(r.join(" "))){n++;out.push({kind:info[0],view:info[1],tab:info[2],label:String(r[0])+" "+String(r[1]==null?"":r[1]),detail:r.slice(2,6).join(" · ")})}});
  });
  return out.slice(0,limit);
}
if(typeof module!=="undefined")module.exports={esc:esc,filterRows:filterRows,sortRows:sortRows,filterFindings:filterFindings,zoomAt:zoomAt,fitState:fitState,clampScale:clampScale,toCsv:toCsv,searchAll:searchAll};
function badge(l){return '<span class="badge b-'+esc(l)+'">'+esc(l)+'</span>'}
function cell(c,i,badgeCols){return badgeCols.indexOf(i)>=0?badge(c):(String(c).indexOf("http")===0?'<a href="'+esc(c)+'" target="_blank" rel="noopener">'+esc(c)+'</a>':esc(c))}
if(typeof document!=="undefined"){(function(){
  var D=JSON.parse(document.getElementById("data").textContent);
  var E=D.edit||null,editing=false;
  var $=function(s,r){return (r||document).querySelector(s)},$$=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
  var tables={},pending=new Map();
  var TABLE_FOR={"t-inputs":"inputs","t-patch":"patch","t-spk":"speakers","t-delays":"delays","t-cables":"cables","t-bom":"bom","t-cat":"catalog"};
  function num(v){var x=String(v==null?"":v).trim().replace(",",".");if(x==="")return null;var n=Number(x);return isFinite(n)?n:NaN}
  function attrJson(el,k){try{return JSON.parse(el.getAttribute(k))}catch(e){return null}}
  function optList(t,row,src,def){
    var list=def.opts==="roles"?E.roles:def.opts==="tiposEntrada"?E.tiposEntrada:def.opts==="altIds"?[""].concat(E.altIds.filter(function(i){return i!==row[0]})):[];
    return list;
  }
  function editCell(t,cfg,row,src,ci,ri,v){
    var def=cfg.cols[ci];if(!def||!src)return null;
    if(def.cat&&src.ref)return '<span title="Viene del catálogo: cambia el modelo en la ficha del altavoz">'+esc(v)+'</span>';
    if(def.via==="edit"&&!src.edit)return null;
    if(cfg.cols===undefined||(def.f==="distancia_a_principal_m"&&src.i==null))return null;
    var dirty=t.dirty.get(row)&&t.dirty.get(row).has(ci)?" dirty":"";
    var base='class="ce'+dirty+'" data-ri="'+ri+'" data-c="'+ci+'" aria-label="'+esc(t.head[ci])+(row[0]!==""?" de "+esc(row[0]):"")+'"';
    if(def.t==="bool")return '<input type="checkbox" '+base+(v==="+48"||v===true?" checked":"")+'>';
    if(def.t==="select"){
      var cur=def.from?src[def.from]:v,o=optList(t,row,src,def);
      if(o.indexOf(cur)<0)o=o.concat([cur]);
      return '<select '+base+'>'+o.map(function(x){return '<option value="'+esc(x)+'"'+(x===cur?" selected":"")+'>'+(x===""?"(ninguno)":esc(x))+'</option>'}).join("")+'</select>';
    }
    var shown=def.from?src[def.from]:v;
    if(shown==="-")shown="";
    return '<input '+base+(def.list?' list="dl-'+def.list+'"':"")+(def.t==="int"||def.t==="num"||def.t==="point"?' inputmode="decimal"':"")+' value="'+esc(shown)+'">';
  }

  // ---- tablas ----------------------------------------------------------------------------------------------------
  function renderTable(id){
    var t=tables[id],rows=filterRows(t.rows,t.q);
    if(t.col!=null)rows=sortRows(rows,t.col,t.dir);
    t.shown=rows;
    var cfg=editing&&t.key&&E.tablas[t.key]?E.tablas[t.key]:null,withDel=!!(cfg&&cfg.del);
    var h="<table><thead><tr>"+t.head.map(function(x,i){return '<th data-c="'+i+'" tabindex="0" aria-sort="'+(t.col===i?(t.dir==="asc"?"ascending":"descending"):"none")+'">'+esc(x)+(t.col===i?(t.dir==="asc"?" &#9650;":" &#9660;"):"")+"</th>"}).join("")+(withDel?'<th class="noclick">Acciones</th>':"")+"</tr></thead><tbody>";
    h+=rows.length?rows.map(function(r){
      var ri=t.rows.indexOf(r),src=cfg&&t.srcs?t.srcs.get(r):null;
      return "<tr>"+r.map(function(c,i){var ec=cfg&&src?editCell(t,cfg,r,src,i,ri,c):null;return "<td"+(ec?' class="ed"':"")+">"+(ec!==null?ec:cell(c,i,t.badge))+"</td>"}).join("")+
        (withDel?'<td class="rowact">'+(t.key==="speakers"?'<button class="b sm" type="button" data-more="'+ri+'">Más datos</button> ':"")+'<button class="b sm" type="button" data-rm="'+ri+'">Quitar</button></td>':"")+"</tr>"}).join(""):'<tr><td colspan="'+(t.head.length+(withDel?1:0))+'" class="empty">Ningún resultado. Prueba con otra palabra o borra la búsqueda.</td></tr>';
    $("#"+id).innerHTML=h+"</tbody></table>";
    var n=$("#"+id+"-n");if(n)n.textContent=rows.length+" de "+t.rows.length;
    $$("#"+id+" th:not(.noclick)").forEach(function(th){
      var go=function(){var c=+th.getAttribute("data-c");t.dir=(t.col===c&&t.dir==="asc")?"desc":"asc";t.col=c;renderTable(id)};
      th.onclick=go;th.onkeydown=function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();go()}};
    });
  }
  function initTable(id,head,rows,badgeCols,src){
    var key=TABLE_FOR[id],srcs=null,sl=src||(D.tables[key]&&D.tables[key].src);
    if(sl){srcs=new Map();rows.forEach(function(r,i){srcs.set(r,sl[i])})}
    tables[id]={head:head,rows:rows,q:"",col:null,dir:"asc",badge:badgeCols||[],shown:rows,key:key,srcs:srcs,dirty:new Map()};renderTable(id);
  }
  var T=D.tables;
  initTable("t-inputs",T.inputs.head,T.inputs.rows);initTable("t-patch",T.patch.head,T.patch.rows);
  initTable("t-spk",T.speakers.head,T.speakers.rows);initTable("t-cables",T.cables.head,T.cables.rows);
  initTable("t-bom",T.bom.head,T.bom.rows);initTable("t-cat",T.catalog.head,T.catalog.rows,[3]);
  initTable("t-delays",T.delays.head,T.delays.rows);
  function setQuery(id,q){var i=$('input[data-t="'+id+'"]');if(i)i.value=q;if(id==="t-find"){fq=q;renderFindings()}else if(tables[id]){tables[id].q=q;renderTable(id)}}
  $$("[data-csv]").forEach(function(b){b.onclick=function(){
    var t=tables[b.getAttribute("data-csv")];if(!t)return;
    try{var blob=new Blob(["\ufeff"+toCsv(t.head,t.shown)],{type:"text/csv;charset=utf-8"}),a=document.createElement("a");
      a.href=URL.createObjectURL(blob);a.download=(b.getAttribute("data-name")||"tabla")+".csv";document.body.appendChild(a);a.click();a.remove();
      setTimeout(function(){URL.revokeObjectURL(a.href)},2000)}catch(e){}
  }});
  function showTab(tab){
    $$(".tabs button[data-tab]").forEach(function(b){var on=b.getAttribute("data-tab")===tab;b.classList.toggle("on",on);b.setAttribute("aria-selected",on)});
    $$(".tabpanel").forEach(function(p){p.hidden=p.getAttribute("data-panel")!==tab});
  }
  $$(".tabs button[data-tab]").forEach(function(b){b.onclick=function(){showTab(b.getAttribute("data-tab"))}});
  if($(".tabs button[data-tab]"))showTab($(".tabs button[data-tab]").getAttribute("data-tab"));

  // ---- hallazgos -----------------------------------------------------------------------------------------------------
  var level="TODOS",fq="";
  function renderFindings(){
    var rows=filterFindings(D.findings,level,fq);
    $("#t-find").innerHTML="<table><thead><tr><th>Nivel</th><th>Área</th><th>Detalle</th></tr></thead><tbody>"+(rows.length?rows.map(function(r){return "<tr><td>"+badge(r[0])+"</td><td>"+esc(r[1])+"</td><td>"+esc(r[2])+"</td></tr>"}).join(""):'<tr><td colspan="3" class="empty">Ningún hallazgo con ese filtro.</td></tr>')+"</tbody></table>";
    $("#find-n").textContent=rows.length+" de "+D.findings.length;
  }
  $$(".chip[data-l]").forEach(function(c){c.onclick=function(){level=c.getAttribute("data-l");$$(".chip[data-l]").forEach(function(x){var on=x===c;x.classList.toggle("on",on);x.setAttribute("aria-pressed",on)});renderFindings()}});
  renderFindings();

  // ---- visores con zoom y desplazamiento (raton, tacto y pellizco) -----------------------------------------------------
  var views={};
  function initViewer(v){
    var st={s:1,x:0,y:0},inner=$(".inner",v),drag=null,ptrs={},pinch=null;
    var apply=function(){inner.style.transform="translate("+st.x+"px,"+st.y+"px) scale("+st.s+")"};
    var fit=function(){var svg=$("svg",inner);if(!svg)return;var w=+svg.getAttribute("width"),h=+svg.getAttribute("height");if(!v.clientWidth||!v.clientHeight)return;st=fitState(v.clientWidth,v.clientHeight,w,h);apply()};
    var zoom=function(f,px,py){st=zoomAt(st,f,px==null?v.clientWidth/2:px,py==null?v.clientHeight/2:py);apply()};
    v.addEventListener("wheel",function(e){e.preventDefault();var r=v.getBoundingClientRect();zoom(e.deltaY<0?1.15:1/1.15,e.clientX-r.left,e.clientY-r.top)},{passive:false});
    v.addEventListener("pointerdown",function(e){
      if(e.target.closest(".tools,.info"))return;
      ptrs[e.pointerId]={x:e.clientX,y:e.clientY};
      var ids=Object.keys(ptrs);
      if(ids.length===1){drag={x:e.clientX-st.x,y:e.clientY-st.y};v.classList.add("drag")}
      else if(ids.length===2){var a=ptrs[ids[0]],b=ptrs[ids[1]];pinch=Math.hypot(a.x-b.x,a.y-b.y);drag=null}
    });
    window.addEventListener("pointermove",function(e){
      if(!ptrs[e.pointerId])return;
      ptrs[e.pointerId]={x:e.clientX,y:e.clientY};
      var ids=Object.keys(ptrs);
      if(ids.length>=2&&pinch){
        var a=ptrs[ids[0]],b=ptrs[ids[1]],d=Math.hypot(a.x-b.x,a.y-b.y),r=v.getBoundingClientRect();
        if(d>0){zoom(d/pinch,(a.x+b.x)/2-r.left,(a.y+b.y)/2-r.top);pinch=d}
      }else if(drag){st.x=e.clientX-drag.x;st.y=e.clientY-drag.y;apply()}
    });
    var up=function(e){delete ptrs[e.pointerId];pinch=null;var ids=Object.keys(ptrs);
      if(ids.length===1){var p=ptrs[ids[0]];drag={x:p.x-st.x,y:p.y-st.y}}else{drag=null;v.classList.remove("drag")}};
    window.addEventListener("pointerup",up);window.addEventListener("pointercancel",up);
    $$("[data-z]",v).forEach(function(b){b.onclick=function(){var z=b.getAttribute("data-z");z==="fit"?fit():z==="1"?(st={s:1,x:12,y:12},apply()):zoom(z==="in"?1.3:1/1.3)}});
    return {fit:fit};
  }
  $$(".viewer").forEach(function(v){views[v.id]=initViewer(v)});

  // ---- ficha de cada caja en la planta -----------------------------------------------------------------------------------
  var info=$("#plan-info"),plan=$("#v-planta");
  function clearPlan(){if(info)info.hidden=true;$$("#v-planta .sp.hl").forEach(function(x){x.classList.remove("hl")})}
  function selectSpeaker(id){
    var g=$('#v-planta .sp[data-id="'+id+'"]');if(!g||!info)return;
    var s=D.speakers[id];if(!s)return;
    clearPlan();g.classList.add("hl");
    info.innerHTML="<b>"+esc(id)+"</b><br>"+esc(s.modelo)+"<br>Rol: "+esc(s.rol)+(s.estado?" &middot; "+badge(s.estado):"")+"<br>"+esc(s.detalle)+
      (D.has3d||(E&&editing)?'<div class="acts">'+(D.has3d?'<button class="b" type="button" data-3d="'+esc(id)+'">Ver en 3D</button>':"")+(E&&editing?'<button class="b pri" type="button" data-ed="'+esc(id)+'">Editar</button>':"")+"</div>":"");
    info.hidden=false;
    var b=$("[data-3d]",info);if(b)b.onclick=function(e){e.stopPropagation();show("recorrido");setTimeout(function(){if(tour){tour.select(id);tour.focusOn(id)}},80)};
    var eb=$("[data-ed]",info);if(eb)eb.onclick=function(e){e.stopPropagation();editObject(id)};
  }
  if(plan&&info){
    $$("#v-planta .sp").forEach(function(g){g.addEventListener("click",function(e){e.stopPropagation();selectSpeaker(g.getAttribute("data-id"))})});
    plan.addEventListener("click",function(e){if(!e.target.closest(".sp,.info,.tools"))clearPlan()});
  }

  // ---- modo editor (solo existe cuando el dashboard lo sirve el editor local) -------------------------------------------------
  var dlg=null,bar=null,toastEl=null;
  function toast(msg,bad){
    if(!toastEl)return;toastEl.textContent=msg;toastEl.className="show"+(bad?" bad":"");
    clearTimeout(toast.t);toast.t=setTimeout(function(){toastEl.className=""},bad?7000:4200);
  }
  function api(method,url,body){
    if(E.modo!=="local")return Promise.resolve({status:0,json:{ok:false,errors:["Esta accion solo existe en el editor local."]}});
    return fetch(url,{method:method,headers:{"Content-Type":"application/json","X-Editor-Token":E.token},body:body?JSON.stringify(body):undefined,cache:"no-store"})
      .then(function(r){return r.json().then(function(j){return {status:r.status,json:j}})})
      .catch(function(){return {status:0,json:{ok:false,errors:["No se pudo hablar con el editor. ¿Sigue abierta la terminal donde lo iniciaste?"]}}});
  }
  function send(ops){return E.modo==="local"?api("POST","/api/ops",{ops:ops}):EDX.sendGithub(ops)}
  function reloadWith(msg){try{sessionStorage.setItem("ed.toast",msg)}catch(e){}pending.clear();location.reload()}
  function drawBar(errors){
    if(!bar)return;
    if(!pending.size&&!(errors&&errors.length)){bar.hidden=true;bar.textContent="";return}
    var n=pending.size;
    bar.hidden=false;
    bar.innerHTML='<div class="edmsg"><b>'+n+(n===1?" cambio":" cambios")+'</b> sin guardar'+(errors&&errors.length?'<ul class="eder">'+errors.slice(0,6).map(function(x){return "<li>"+esc(x)+"</li>"}).join("")+"</ul>":"")+'</div>'+
      '<button class="b" type="button" id="ed-discard">Descartar</button><button class="b pri" type="button" id="ed-save">Guardar</button>';
    $("#ed-save").onclick=function(){saveNow([])};
    $("#ed-discard").onclick=function(){pending.clear();location.reload()};
  }
  function saveNow(extra,onErr){
    var ops=Array.from(pending.values()).concat(extra||[]);
    if(!ops.length)return Promise.resolve();
    var sb=$("#ed-save");if(sb){sb.disabled=true;sb.textContent="Guardando…"}
    return send(ops).then(function(r){
      if(r.json.ok&&r.json.enviado){pending.clear();drawBar();toast(r.json.mensaje);if(sb){sb.disabled=false;sb.textContent="Guardar"}return}
      if(r.json.ok){reloadWith("Guardado. Se actualizaron las tablas, los gráficos, el informe y el 3D."+((r.json.avisos||[]).length?" "+r.json.avisos.join(" "):""));return}
      if(sb){sb.disabled=false;sb.textContent="Guardar"}
      var errs=r.json.errors||["No se pudo guardar."];
      if(onErr)onErr(errs);else{drawBar(errs);toast(errs[0],true)}
    });
  }
  function setPending(key,op,cellEl){
    pending.set(key,op);
    if(cellEl)cellEl.classList.add("dirty");
    drawBar();
  }
  function markDirty(t,row,ci){var s=t.dirty.get(row);if(!s){s=new Set();t.dirty.set(row,s)}s.add(ci)}

  // dialogos
  function closeDlg(){if(dlg.open)dlg.close()}
  function showDialog(title,content,buttons){
    dlg.textContent="";
    var h=document.createElement("h3");h.textContent=title;dlg.appendChild(h);
    var body=document.createElement("div");body.className="dbody";
    if(typeof content==="string"){var p=document.createElement("p");p.textContent=content;body.appendChild(p)}else body.appendChild(content);
    dlg.appendChild(body);
    var err=document.createElement("ul");err.className="eder derr";err.hidden=true;dlg.appendChild(err);
    var foot=document.createElement("div");foot.className="dfoot";
    buttons.forEach(function(b){
      var x=document.createElement("button");x.type="button";x.className="b"+(b.primary?" pri":"");x.textContent=b.label;
      x.onclick=function(){var r=b.cb?b.cb(x,function(list){err.hidden=!list.length;err.textContent="";list.forEach(function(m){var li=document.createElement("li");li.textContent=m;err.appendChild(li)})}):undefined;if(r!==false&&!b.keep)closeDlg()};
      foot.appendChild(x);
    });
    dlg.appendChild(foot);
    if(!dlg.open)dlg.showModal();
    var first=$("input:not([type=checkbox]),select,textarea",dlg);if(first)first.focus();
  }
  function confirmDialog(title,text,okLabel){
    return new Promise(function(res){
      var done=false;
      dlg.onclose=function(){if(!done){done=true;res(false)}};
      showDialog(title,text,[{label:"Cancelar"},{label:okLabel||"Aceptar",primary:true,cb:function(){done=true;res(true)}}]);
    });
  }
  function buildForm(fields){
    var form=document.createElement("form");form.className="dform";form.onsubmit=function(e){e.preventDefault()};
    var refs={};
    fields.forEach(function(f){
      var wrap=document.createElement("label");wrap.className="fld"+(f.type==="bool"?" chk":"")+(f.wide?" wide":"");
      var span=document.createElement("span");span.textContent=f.label;
      var el;
      if(f.type==="select"){el=document.createElement("select");f.options.forEach(function(o){var op=document.createElement("option");op.value=o.v;op.textContent=o.l;if(o.v===f.value)op.selected=true;el.appendChild(op)})}
      else if(f.type==="textarea"){el=document.createElement("textarea");el.rows=3;el.value=f.value==null?"":f.value}
      else{el=document.createElement("input");if(f.type==="bool"){el.type="checkbox";el.checked=!!f.value}else{el.type="text";el.value=f.value==null?"":f.value;if(f.type==="int"||f.type==="num")el.inputMode="decimal";if(f.list)el.setAttribute("list","dl-"+f.list)}}
      if(f.type==="bool"){wrap.appendChild(el);wrap.appendChild(span)}else{wrap.appendChild(span);wrap.appendChild(el)}
      if(f.hint){var hi=document.createElement("small");hi.textContent=f.hint;wrap.appendChild(hi)}
      form.appendChild(wrap);refs[f.name]={f:f,el:el,wrap:wrap};
    });
    function get(n){
      var r=refs[n],f=r.f,el=r.el;
      if(f.type==="bool")return el.checked;
      var v=el.value.trim();
      if(f.type==="int"||f.type==="num"){var x=num(v);return v===""?null:x}
      return v;
    }
    return {el:form,refs:refs,get:get};
  }

  var SPK_PROPS=["id","ref","rol","cantidad","alimentado_desde","distancia_a_principal_m","cable_m","notas","modelo","sensibilidad_db","potencia_rms_w","spl_max_db"];
  function openSpeaker(ri){
    var isNew=ri<0,src=isNew?null:T.speakers.src[ri],s=isNew?{cantidad:1,rol:"main"}:src.s,pos=s.pos_m||[null,null];
    var cat=E.catalogo.altavoces,others=E.altIds.filter(function(i){return !s.id||i!==s.id});
    var f=buildForm([
      {name:"id",label:"Identificador (por ejemplo MAIN-L)",type:"text",value:s.id||""},
      {name:"ref",label:"Modelo del catálogo",type:"select",value:s.ref||"",wide:true,options:[{v:"",l:"Sin catálogo (indicar las cifras a mano)"}].concat(cat.map(function(c){return {v:c.id,l:c.label+" · "+c.estado}}))},
      {name:"rol",label:"Función",type:"select",value:s.rol||"main",options:E.roles.map(function(r){return {v:r,l:r}})},
      {name:"cantidad",label:"Cantidad",type:"int",value:s.cantidad},
      {name:"x",label:"Posición X (m)",type:"num",value:pos[0],hint:"Desde la izquierda, vista desde la consola"},
      {name:"y",label:"Posición Y (m)",type:"num",value:pos[1],hint:"Desde la pared del escenario hacia el fondo"},
      {name:"alimentado_desde",label:"Recibe la señal de (cadena THRU)",type:"select",value:s.alimentado_desde||"",options:[{v:"",l:"(ninguno)"}].concat(others.map(function(i){return {v:i,l:i}}))},
      {name:"distancia_a_principal_m",label:"Distancia a la caja principal (m)",type:"num",value:s.distancia_a_principal_m},
      {name:"cable_m",label:"Cable hasta esta caja (m)",type:"num",value:s.cable_m},
      {name:"notas",label:"Notas",type:"textarea",value:s.notas||"",wide:true},
      {name:"modelo",label:"Nombre del modelo",type:"text",value:s.ref?"":(s.modelo||""),wide:true},
      {name:"sensibilidad_db",label:"Sensibilidad (dB)",type:"num",value:s.ref?null:s.sensibilidad_db},
      {name:"potencia_rms_w",label:"Potencia continua (W)",type:"num",value:s.ref?null:s.potencia_rms_w},
      {name:"spl_max_db",label:"Nivel máximo (dB SPL)",type:"num",value:s.ref?null:s.spl_max_db}
    ]);
    var manual=["modelo","sensibilidad_db","potencia_rms_w","spl_max_db"];
    function sync(){var none=!f.refs.ref.el.value;manual.forEach(function(n){f.refs[n].wrap.hidden=!none})}
    f.refs.ref.el.onchange=function(){var c=cat.filter(function(x){return x.id===f.refs.ref.el.value})[0];if(c&&c.rol&&E.roles.indexOf(c.rol)>=0&&isNew)f.refs.rol.el.value=c.rol;sync()};
    sync();
    showDialog(isNew?"Agregar altavoz":"Datos de "+s.id,f.el,[{label:"Cancelar"},{label:isNew?"Agregar":"Aplicar",primary:true,keep:true,cb:function(btn,showErr){
      var v={};SPK_PROPS.forEach(function(n){v[n]=f.get(n)});var x=f.get("x"),y=f.get("y"),errs=[];
      if(!v.id)errs.push("Escribe un identificador para el altavoz.");
      [["cantidad","La cantidad"],["x","La posición X"],["y","La posición Y"],["distancia_a_principal_m","La distancia"],["cable_m","El cable"],["sensibilidad_db","La sensibilidad"],["potencia_rms_w","La potencia"],["spl_max_db","El nivel máximo"]].forEach(function(p){
        var val=p[0]==="x"?x:p[0]==="y"?y:v[p[0]];if(typeof val==="number"&&isNaN(val))errs.push(p[1]+" debe ser un número.")});
      if((x==null)!==(y==null))errs.push("Escribe las dos coordenadas (X e Y) o deja ambas vacías.");
      if(!v.ref&&!isNew&&s.ref)manual.forEach(function(n){if(v[n]==null||v[n]==="")errs.push("Sin catálogo hay que indicar: "+f.refs[n].f.label+".")});
      if(!v.ref&&isNew)["potencia_rms_w","sensibilidad_db"].forEach(function(n){if(v[n]==null)errs.push("Sin catálogo hay que indicar: "+f.refs[n].f.label+".")});
      if(errs.length){showErr(errs);return false}
      var ops=[],base=["altavoces",isNew?null:src.i];
      if(isNew){
        var val={id:v.id,rol:v.rol,cantidad:v.cantidad||1};
        ["ref","alimentado_desde","distancia_a_principal_m","cable_m","notas"].forEach(function(n){if(v[n]!==""&&v[n]!=null)val[n]=v[n]});
        if(!v.ref)manual.forEach(function(n){if(v[n]!==""&&v[n]!=null)val[n]=v[n]});
        if(x!=null)val.pos_m=[x,y];
        ops.push({op:"insert",path:["altavoces"],value:val});
      }else{
        var set=function(n,val){ops.push({op:"set",path:base.concat([n]),value:val===""?null:val})};
        var refChanged=(v.ref||"")!==(s.ref||"");
        if(refChanged)set("ref",v.ref);
        ["id","rol","cantidad","alimentado_desde","distancia_a_principal_m","cable_m","notas"].forEach(function(n){
          var old=s[n]==null?"":s[n];if(String(v[n]==null?"":v[n])!==String(old))set(n,v[n])});
        if(!v.ref)manual.forEach(function(n){var old=s.ref?"":(s[n]==null?"":s[n]);if(refChanged||String(v[n]==null?"":v[n])!==String(old))set(n,v[n])});
        if(String(x)!==String(pos[0])||String(y)!==String(pos[1]))ops.push({op:"set",path:base.concat(["pos_m"]),value:x==null?null:[x,y]});
      }
      if(!ops.length){closeDlg();return false}
      btn.disabled=true;
      saveNow(ops,function(list){btn.disabled=false;showErr(list)});
      return false;
    }}]);
  }
  function openChannel(){
    var groups=E.grupos||[];
    var f=buildForm([
      {name:"fuente",label:"Fuente (por ejemplo Voz 3)",type:"text",value:"",wide:true},
      {name:"equipo",label:"Micrófono o caja DI",type:"text",value:"",list:"equipos",hint:"Elige uno del catálogo o escribe un nombre"},
      {name:"tipo",label:"Tipo",type:"select",value:"mic",options:E.tiposEntrada.map(function(r){return {v:r,l:r}})},
      {name:"grupo",label:"Grupo en el escenario",type:"text",value:groups[0]||"",list:"grupos"},
      {name:"stagebox",label:"Stagebox (vacío = el principal)",type:"text",value:"",list:"stageboxes"},
      {name:"stagebox_in",label:"Entrada del stagebox",type:"int",value:null,hint:"Vacío = la misma que el canal"},
      {name:"phantom",label:"Alimentación fantasma (+48 V)",type:"bool",value:false},
      {name:"notas",label:"Notas",type:"text",value:"",wide:true}
    ]);
    showDialog("Agregar canal",f.el,[{label:"Cancelar"},{label:"Agregar",primary:true,keep:true,cb:function(btn,showErr){
      var errs=[],fuente=f.get("fuente"),sin=f.get("stagebox_in");
      if(!fuente)errs.push("Escribe el nombre de la fuente.");
      if(typeof sin==="number"&&isNaN(sin))errs.push("La entrada del stagebox debe ser un número.");
      if(errs.length){showErr(errs);return false}
      var val={fuente:fuente,tipo:f.get("tipo")};
      ["grupo","stagebox","notas"].forEach(function(n){if(f.get(n))val[n]=f.get(n)});
      if(sin!=null)val.stagebox_in=sin;
      if(f.get("phantom"))val.phantom=true;
      var ops=[{op:"insert",path:["entradas"],value:val}];
      if(f.get("equipo"))ops.push({op:"equipo",index:D.tables.inputs.rows.length,value:f.get("equipo")});
      btn.disabled=true;saveNow(ops,function(list){btn.disabled=false;showErr(list)});return false;
    }}]);
  }
  function editObject(key){
    var row=T.speakers.rows.map(function(r){return r[0]}).indexOf(key);
    if(row>=0){openSpeaker(row);return}
    var panel={foh:"pj-posiciones",compact:"pj-posiciones",pulpito:"pj-posiciones",escenario:"pj-posiciones",musicos:"pj-posiciones",audiencia:"pj-local",stagebox:"pj-equipos"}[key];
    if(!panel){toast("Este elemento no se edita desde aquí: se define con el modelo del catálogo.");return}
    show("proyecto");setTimeout(function(){var p=document.getElementById(panel);if(p){p.scrollIntoView({behavior:"smooth",block:"start"});p.classList.add("flash");setTimeout(function(){p.classList.remove("flash")},1600)}},60);
  }

  function removeRow(t,ri){
    var cfg=E.tablas[t.key],src=t.srcs.get(t.rows[ri]),label=t.key==="speakers"?t.rows[ri][0]:("canal "+t.rows[ri][0]+" ("+t.rows[ri][1]+")");
    confirmDialog("Quitar "+label,"Se quitará del proyecto y se actualizarán tablas, gráficos, informe y 3D. Puedes recuperarlo con Deshacer.","Quitar").then(function(ok){
      if(ok)saveNow([{op:"delete",path:[cfg.array,src.i]}]);
    });
  }
  function onCell(el){
    var tid=el.closest(".tscroll").id,t=tables[tid],cfg=E.tablas[t.key],ri=+el.getAttribute("data-ri"),ci=+el.getAttribute("data-c");
    var row=t.rows[ri],src=t.srcs.get(row),def=cfg.cols[ci],prev=row[ci];
    var isBool=def.t==="bool",raw=isBool?el.checked:el.value,val,disp;
    if(def.t==="int"||def.t==="num"||def.t==="point"){
      val=num(raw);
      if(val!==null&&isNaN(val)){toast("Escribe un número en «"+t.head[ci]+"».",true);el.value=prev;return}
      if(val!==null&&val<0&&def.t!=="point"){toast("«"+t.head[ci]+"» no puede ser negativo.",true);el.value=prev;return}
      if(def.t==="int"&&val!==null&&Math.floor(val)!==val){toast("«"+t.head[ci]+"» debe ser un número entero.",true);el.value=prev;return}
      disp=val==null?"":val;
    }else if(isBool){val=!!raw;disp=val?"+48":""}
    else{val=String(raw).trim();disp=val;if((def.f==="fuente"||def.f==="id")&&!val){toast("«"+t.head[ci]+"» no puede quedar vacío.",true);el.value=prev;return}}
    var key,op;
    if(def.special==="equipo"){key="equipo:"+src.i;op={op:"equipo",index:src.i,value:val}}
    else if(def.via==="edit"){key=JSON.stringify(src.edit);op={op:"set",path:src.edit,value:val}}
    else if(def.t==="point"){
      var other=num(row[ci===8?9:8]),mine=val;
      var pair=ci===8?[mine,other]:[other,mine];
      if(pair[0]==null&&pair[1]==null){op={op:"set",path:["altavoces",src.i,"pos_m"],value:null}}
      else{pair=pair.map(function(z){return z==null?0:z});op={op:"set",path:["altavoces",src.i,"pos_m"],value:pair}}
      key=JSON.stringify(op.path);
    }else{
      var path=[cfg.array,src.i,def.f];key=JSON.stringify(path);
      var out=(isBool&&!val)||val===""?null:val;
      op={op:"set",path:path,value:out};
    }
    row[ci]=disp;markDirty(t,row,ci);setPending(key,op,el);
  }
  function onField(el){
    var t=el.getAttribute("data-t"),val,key,op,path;
    if(el.hasAttribute("data-pt")){
      path=attrJson(el,"data-pt");
      var attr=el.getAttribute("data-pt"),both=$$("[data-pt]").filter(function(i){return i.getAttribute("data-pt")===attr});
      var xs=both.map(function(i){return num(i.value)});
      if(xs.some(function(z){return z!==null&&isNaN(z)})){toast("Escribe números en las coordenadas.",true);return}
      if(xs[0]==null&&xs[1]==null)val=null;else if(xs[0]==null||xs[1]==null){toast("Escribe las dos coordenadas (x e y).",true);return}else val=xs;
      key=JSON.stringify(path);op={op:"set",path:path,value:val};
      both.forEach(function(i){i.classList.add("dirty")});
    }else{
      path=attrJson(el,"data-path");
      if(t==="bool")val=el.checked;
      else if(t==="int"||t==="num"){val=num(el.value);if(val!==null&&isNaN(val)){toast("Escribe un número.",true);return}if(val!==null&&val<0){toast("No puede ser negativo.",true);return}if(t==="int"&&val!==null&&Math.floor(val)!==val){toast("Debe ser un número entero.",true);return}}
      else val=el.value.trim();
      if(path[0]==="pendientes"&&!val){toast("Un pendiente no puede quedar vacío: usa Resuelto para quitarlo.",true);return}
      key=JSON.stringify(path);op={op:"set",path:path,value:val};el.classList.add("dirty");
    }
    setPending(key,op);
  }
  function paintEdit(){
    document.body.classList.toggle("edit",editing);
    var b=$("#edt");if(b){b.setAttribute("aria-pressed",String(editing));var l=$(".lbl",b);if(l)l.textContent=editing?"Salir de edicion":"Editar"}
    EDX.paint(editing);
    $$("[data-path],[data-pt]").forEach(function(i){i.disabled=!editing});
    Object.keys(tables).forEach(renderTable);
  }
  function publishFlow(){
    if(pending.size){toast("Guarda o descarta los cambios pendientes antes de publicar.",true);return}
    api("GET","/api/publish-info").then(function(r){
      var j=r.json,box=document.createElement("div");
      if(!j.ok){showDialog("No se puede publicar",j.error||(j.errors||["Error"])[0],[{label:"Cerrar",primary:true}]);return}
      var p1=document.createElement("p");p1.textContent="Se regenerarán los documentos y el sitio, y se subirán a GitHub los archivos que cambiaron. La web se actualiza en 1 o 2 minutos.";box.appendChild(p1);
      if(j.url){var p2=document.createElement("p");p2.innerHTML='Dirección pública: <b>'+esc(j.url)+'</b>';box.appendChild(p2)}
      if((j.videosDesactualizados||[]).length){var p3=document.createElement("p");p3.className="note";p3.textContent="Los videos MP4 ("+j.videosDesactualizados.join(", ")+") no se regeneran solos y pueden mostrar datos anteriores. Se vuelven a crear con el comando video.";box.appendChild(p3)}
      showDialog("Publicar en la web",box,[{label:"Cancelar"},{label:"Publicar ahora",primary:true,keep:true,cb:function(btn){
        btn.disabled=true;btn.textContent="Publicando…";
        api("POST","/api/publish").then(function(r2){
          var o=r2.json,out=document.createElement("div"),ul=document.createElement("ul");ul.className="plog";
          (o.log||[]).forEach(function(l){var li=document.createElement("li");li.textContent=l;ul.appendChild(li)});
          if(o.error){var e=document.createElement("p");e.className="note";e.textContent=o.error;out.appendChild(e)}
          out.appendChild(ul);
          if(o.url&&o.ok){var a=document.createElement("a");a.href=o.url;a.target="_blank";a.rel="noopener";a.textContent="Abrir la web publicada";out.appendChild(a)}
          showDialog(o.ok?(o.publicado===false?"Sin cambios nuevos":"Publicado"):"No se pudo publicar",out,[{label:"Cerrar",primary:true}]);
        });return false;
      }}]);
    });
  }
  function initEdit(){
    dlg=$("#dlg");bar=$("#edbar");toastEl=$("#toast");
    try{editing=sessionStorage.getItem("ed.on")==="1"&&(E.modo==="local"||EDX.session())}catch(e){}
    var cat=E.catalogo,dls=document.createElement("div");dls.hidden=true;
    function mk(id,items){var d=document.createElement("datalist");d.id="dl-"+id;items.forEach(function(x){var o=document.createElement("option");o.value=x;d.appendChild(o)});dls.appendChild(d)}
    mk("equipos",cat.microfonos.concat(cat.di).map(function(c){return c.label}));mk("stageboxes",E.stageboxes||[]);mk("grupos",E.grupos||[]);
    document.body.appendChild(dls);
    var undo=$("#undo");if(undo){undo.disabled=!E.puedeDeshacer;undo.onclick=function(){
      var go=function(){api("POST","/api/undo").then(function(r){if(r.json.ok)reloadWith("Se deshizo el último cambio guardado.");else toast((r.json.errors||["No se pudo deshacer."])[0],true)})};
      if(pending.size)confirmDialog("Deshacer","Hay cambios sin guardar que se perderán.","Deshacer igualmente").then(function(ok){if(ok)go()});else go();
    }}
    var pub=$("#pub");if(pub)pub.onclick=publishFlow;
    var lo=$("#logout");if(lo)lo.onclick=function(){EDX.logout();editing=false;try{sessionStorage.setItem("ed.on","0")}catch(e){}paintEdit();drawBar();toast("Sesion de administrador cerrada.")};
    function setEditing(on){editing=on;try{sessionStorage.setItem("ed.on",on?"1":"0")}catch(e){}paintEdit();if(!on)drawBar()}
    $("#edt").onclick=function(){
      if(editing){if(pending.size)confirmDialog("Salir de la edicion","Hay cambios sin guardar que se perderan.","Salir").then(function(ok){if(ok){pending.clear();setEditing(false)}});else setEditing(false);return}
      if(E.modo==="local"||EDX.session())setEditing(true);else EDX.login(function(){setEditing(true)});
    };
    document.addEventListener("change",function(e){
      var el=e.target;if(!editing)return;
      if(el.classList&&el.classList.contains("ce"))onCell(el);
      else if(el.hasAttribute&&(el.hasAttribute("data-path")||el.hasAttribute("data-pt")))onField(el);
    });
    document.addEventListener("keydown",function(e){
      if(e.key==="Enter"&&e.target.classList&&e.target.classList.contains("ce")&&e.target.tagName==="INPUT"){e.preventDefault();e.target.blur()}
      if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="s"&&pending.size){e.preventDefault();saveNow([])}
    });
    document.addEventListener("click",function(e){
      var b=e.target.closest&&e.target.closest("[data-add],[data-del],[data-rm],[data-more]");if(!b||!editing)return;
      if(b.hasAttribute("data-add")){
        var w=b.getAttribute("data-add");
        if(w==="canal")openChannel();else if(w==="altavoz")openSpeaker(-1);
        else{var ta=$("#newpend"),v=ta.value.trim();if(!v){toast("Escribe el pendiente antes de agregarlo.",true);ta.focus();return}saveNow([{op:"insert",path:["pendientes"],value:v}])}
      }else if(b.hasAttribute("data-del")){
        var path=attrJson(b,"data-del");confirmDialog("Pendiente resuelto","Se quitará este pendiente de la lista. Puedes recuperarlo con Deshacer.","Quitar").then(function(ok){if(ok)saveNow([{op:"delete",path:path}])});
      }else if(b.hasAttribute("data-rm")){removeRow(tables[b.closest(".tscroll").id],+b.getAttribute("data-rm"))}
      else if(b.hasAttribute("data-more")){openSpeaker(+b.getAttribute("data-more"))}
    });
    window.addEventListener("beforeunload",function(e){if(pending.size){e.preventDefault();e.returnValue=""}});
    EDX.gate();
    paintEdit();
    try{var m=sessionStorage.getItem("ed.toast");if(m){sessionStorage.removeItem("ed.toast");toast(m)}}catch(e){}
  }
  /*EDIT_MODULES*/
  if(E)initEdit();

  // ---- recorrido 3D (se monta la primera vez que se abre) ------------------------------------------------------------------
  var tour=null,tourFailed=false;
  function mountTour(){
    if(tour||tourFailed||!$("#tour3d"))return;
    try{
      if(!window.AudioTour){var s=document.createElement("script");s.text=$("#code3d").textContent;document.head.appendChild(s)}
      tour=window.AudioTour.mount($("#tour3d"),JSON.parse($("#data3d").textContent),{onNavigate:function(view,key){show(view);setTimeout(function(){selectSpeaker(key)},120)},onEdit:E?function(key){if(editing)editObject(key);else toast("Activa Editando en la barra superior para cambiar datos.")}:null});
    }catch(e){tourFailed=true;var m=$("#tour3d");m.textContent="";var p=document.createElement("p");p.className="note";p.textContent="No se pudo iniciar el recorrido 3D en este navegador: "+(e&&e.message?e.message:e);m.appendChild(p)}
  }

  // ---- navegación -----------------------------------------------------------------------------------------------------------------
  var current=null;
  function show(id){
    if(!D.titles[id])id="resumen";
    if(current==="recorrido"&&id!=="recorrido"&&tour)tour.deactivate();
    current=id;
    $$("section.view").forEach(function(s){s.classList.toggle("on",s.id==="s-"+id)});
    $$("button.nav").forEach(function(b){var on=b.getAttribute("data-v")===id;b.classList.toggle("on",on);if(on)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")});
    $("#title").textContent=(D.titles[id]||id);
    document.body.setAttribute("data-view",id);document.body.classList.remove("nav-open");
    try{location.hash=id}catch(e){}
    if(id==="recorrido"){mountTour();if(tour)tour.activate()}
    var vw=views["v-"+id];if(vw)setTimeout(vw.fit,30);
    if(window.scrollTo)try{window.scrollTo(0,0)}catch(e){}
  }
  $$("button.nav").forEach(function(b){b.onclick=function(){show(b.getAttribute("data-v"))}});
  $$("[data-go]").forEach(function(b){b.onclick=function(){show(b.getAttribute("data-go"))}});
  $$("input.q").forEach(function(i){i.oninput=function(){setQuery(i.getAttribute("data-t"),i.value)}});
  var menu=$("#menu");if(menu)menu.onclick=function(){document.body.classList.toggle("nav-open")};
  var scrim=$("#scrim");if(scrim)scrim.onclick=function(){document.body.classList.remove("nav-open")};

  // ---- tema -------------------------------------------------------------------------------------------------------------------------
  var dark=$("#dark");
  function isDark(){return document.body.classList.contains("dark")||(!document.body.classList.contains("light")&&!!(window.matchMedia&&window.matchMedia("(prefers-color-scheme: dark)").matches))}
  function paintTheme(){var d=isDark();dark.setAttribute("aria-pressed",String(d));dark.setAttribute("aria-label",d?"Cambiar a modo claro":"Cambiar a modo oscuro");dark.title=dark.getAttribute("aria-label");var l=$(".lbl",dark);if(l)l.textContent=d?"Modo claro":"Modo oscuro"}
  dark.onclick=function(){var d=!isDark();document.body.classList.toggle("dark",d);document.body.classList.toggle("light",!d);try{localStorage.setItem("dk",d?"1":"0")}catch(e){}paintTheme()};
  try{var pref=localStorage.getItem("dk");if(pref==="1")document.body.classList.add("dark");else if(pref==="0")document.body.classList.add("light")}catch(e){}
  paintTheme();
  $("#print").onclick=function(){window.print()};

  // ---- informe: índice con seguimiento de lectura ---------------------------------------------------------------------------------
  $$("[data-doc]").forEach(function(b){b.onclick=function(){var t=document.getElementById(b.getAttribute("data-doc"));if(t&&t.scrollIntoView)t.scrollIntoView({behavior:"smooth",block:"start"})}});
  if(typeof IntersectionObserver!=="undefined"){
    var seen={};
    var io=new IntersectionObserver(function(es){
      es.forEach(function(e){seen[e.target.id]=e.isIntersecting});
      var first=$$(".doc h2").filter(function(h){return seen[h.id]})[0];
      if(first)$$("[data-doc]").forEach(function(b){b.classList.toggle("on",b.getAttribute("data-doc")===first.id)});
    },{rootMargin:"-80px 0px -65% 0px"});
    $$(".doc h2").forEach(function(h){io.observe(h)});
  }

  // ---- búsqueda global (Ctrl+K o /) ---------------------------------------------------------------------------------------------------
  var gs=$("#gs"),res=$("#gs-res"),hits=[],sel=-1;
  function drawRes(){
    if(!hits.length){res.innerHTML=gs.value.trim()?'<div class="gs-empty">Sin resultados para «'+esc(gs.value)+'».</div>':"";res.hidden=!gs.value.trim();gs.setAttribute("aria-expanded",String(!res.hidden));return}
    res.innerHTML=hits.map(function(h,i){return '<button type="button" role="option" class="gs-item'+(i===sel?" on":"")+'" data-i="'+i+'"><span class="gs-kind">'+esc(h.kind)+'</span><span class="gs-main"><b>'+esc(h.label)+'</b><small>'+esc(h.detail)+'</small></span></button>'}).join("");
    res.hidden=false;gs.setAttribute("aria-expanded","true");
    $$(".gs-item",res).forEach(function(b){b.onclick=function(){go(hits[+b.getAttribute("data-i")])}});
  }
  function go(h){
    if(!h)return;
    show(h.view);
    if(h.find){level="TODOS";$$(".chip[data-l]").forEach(function(x){x.classList.toggle("on",x.getAttribute("data-l")==="TODOS")});setQuery("t-find",gs.value)}
    else if(h.tab){var panel=$('.tabpanel [id="'+h.tab+'"]');var tp=panel&&panel.closest(".tabpanel");if(tp)showTab(tp.getAttribute("data-panel"));setQuery(h.tab,gs.value)}
    gs.value="";hits=[];sel=-1;drawRes();gs.blur();
  }
  if(gs){
    gs.oninput=function(){hits=searchAll(D,gs.value);sel=hits.length?0:-1;drawRes()};
    gs.onkeydown=function(e){
      if(e.key==="ArrowDown"&&hits.length){e.preventDefault();sel=(sel+1)%hits.length;drawRes()}
      else if(e.key==="ArrowUp"&&hits.length){e.preventDefault();sel=(sel-1+hits.length)%hits.length;drawRes()}
      else if(e.key==="Enter"){e.preventDefault();go(hits[sel])}
      else if(e.key==="Escape"){gs.value="";hits=[];sel=-1;drawRes();gs.blur()}
    };
    gs.onfocus=function(){if(hits.length||gs.value)drawRes()};
    document.addEventListener("click",function(e){if(!e.target.closest(".gsbox")){res.hidden=true;gs.setAttribute("aria-expanded","false")}});
    document.addEventListener("keydown",function(e){
      var typing=/^(INPUT|TEXTAREA|SELECT)$/.test((e.target.tagName||""));
      if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();gs.focus();gs.select()}
      else if(e.key==="/"&&!typing&&!e.target.closest(".t3")){e.preventDefault();gs.focus()}
      else if(e.key==="Escape"&&document.body.classList.contains("nav-open"))document.body.classList.remove("nav-open");
    });
  }

  window.addEventListener("resize",function(){var on=$("section.view.on .viewer");if(on&&views[on.id])views[on.id].fit()});
  var h=(location.hash||"").slice(1);show(D.titles[h]?h:"resumen");
})()}
