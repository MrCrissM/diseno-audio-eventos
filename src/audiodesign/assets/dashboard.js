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
  var $=function(s,r){return (r||document).querySelector(s)},$$=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
  var tables={};

  // ---- tablas ----------------------------------------------------------------------------------------------------
  function renderTable(id){
    var t=tables[id],rows=filterRows(t.rows,t.q);
    if(t.col!=null)rows=sortRows(rows,t.col,t.dir);
    t.shown=rows;
    var h="<table><thead><tr>"+t.head.map(function(x,i){return '<th data-c="'+i+'" tabindex="0" aria-sort="'+(t.col===i?(t.dir==="asc"?"ascending":"descending"):"none")+'">'+esc(x)+(t.col===i?(t.dir==="asc"?" &#9650;":" &#9660;"):"")+"</th>"}).join("")+"</tr></thead><tbody>";
    h+=rows.length?rows.map(function(r){return "<tr>"+r.map(function(c,i){return "<td>"+cell(c,i,t.badge)+"</td>"}).join("")+"</tr>"}).join(""):'<tr><td colspan="'+t.head.length+'" class="empty">Ningún resultado. Prueba con otra palabra o borra la búsqueda.</td></tr>';
    $("#"+id).innerHTML=h+"</tbody></table>";
    var n=$("#"+id+"-n");if(n)n.textContent=rows.length+" de "+t.rows.length;
    $$("#"+id+" th").forEach(function(th){
      var go=function(){var c=+th.getAttribute("data-c");t.dir=(t.col===c&&t.dir==="asc")?"desc":"asc";t.col=c;renderTable(id)};
      th.onclick=go;th.onkeydown=function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();go()}};
    });
  }
  function initTable(id,head,rows,badgeCols){tables[id]={head:head,rows:rows,q:"",col:null,dir:"asc",badge:badgeCols||[],shown:rows};renderTable(id)}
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
      (D.has3d?'<div class="acts"><button class="b" type="button" data-3d="'+esc(id)+'">Ver en 3D</button></div>':"");
    info.hidden=false;
    var b=$("[data-3d]",info);if(b)b.onclick=function(e){e.stopPropagation();show("recorrido");setTimeout(function(){if(tour){tour.select(id);tour.focusOn(id)}},80)};
  }
  if(plan&&info){
    $$("#v-planta .sp").forEach(function(g){g.addEventListener("click",function(e){e.stopPropagation();selectSpeaker(g.getAttribute("data-id"))})});
    plan.addEventListener("click",function(e){if(!e.target.closest(".sp,.info,.tools"))clearPlan()});
  }

  // ---- recorrido 3D (se monta la primera vez que se abre) ------------------------------------------------------------------
  var tour=null,tourFailed=false;
  function mountTour(){
    if(tour||tourFailed||!$("#tour3d"))return;
    try{
      if(!window.AudioTour){var s=document.createElement("script");s.text=$("#code3d").textContent;document.head.appendChild(s)}
      tour=window.AudioTour.mount($("#tour3d"),JSON.parse($("#data3d").textContent),{onNavigate:function(view,key){show(view);setTimeout(function(){selectSpeaker(key)},120)}});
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
