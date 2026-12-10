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
function badge(l){return '<span class="badge b-'+esc(l)+'">'+esc(l)+'</span>'}
function cell(c,i,badgeCols){return badgeCols.indexOf(i)>=0?badge(c):(String(c).indexOf("http")===0?'<a href="'+esc(c)+'" target="_blank" rel="noopener">'+esc(c)+'</a>':esc(c))}
if(typeof module!=="undefined")module.exports={esc:esc,filterRows:filterRows,sortRows:sortRows,filterFindings:filterFindings,zoomAt:zoomAt,fitState:fitState,clampScale:clampScale};
if(typeof document!=="undefined"){(function(){
  var D=JSON.parse(document.getElementById("data").textContent);
  var $=function(s,r){return (r||document).querySelector(s)},$$=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
  var tables={};
  function renderTable(id){
    var t=tables[id],rows=filterRows(t.rows,t.q);
    if(t.col!=null)rows=sortRows(rows,t.col,t.dir);
    var h="<table><thead><tr>"+t.head.map(function(x,i){return '<th data-c="'+i+'">'+esc(x)+(t.col===i?(t.dir==="asc"?" &#9650;":" &#9660;"):"")+"</th>"}).join("")+"</tr></thead><tbody>";
    h+=rows.map(function(r){return "<tr>"+r.map(function(c,i){return "<td>"+cell(c,i,t.badge)+"</td>"}).join("")+"</tr>"}).join("");
    $("#"+id).innerHTML=h+"</tbody></table>";
    var n=$("#"+id+"-n");if(n)n.textContent=rows.length+" de "+t.rows.length;
    $$("#"+id+" th").forEach(function(th){th.onclick=function(){var c=+th.getAttribute("data-c");t.dir=(t.col===c&&t.dir==="asc")?"desc":"asc";t.col=c;renderTable(id)}});
  }
  function initTable(id,head,rows,badgeCols){tables[id]={head:head,rows:rows,q:"",col:null,dir:"asc",badge:badgeCols||[]};renderTable(id)}
  var T=D.tables;
  initTable("t-inputs",T.inputs.head,T.inputs.rows);initTable("t-patch",T.patch.head,T.patch.rows);
  initTable("t-spk",T.speakers.head,T.speakers.rows);initTable("t-cables",T.cables.head,T.cables.rows);
  initTable("t-bom",T.bom.head,T.bom.rows);initTable("t-cat",T.catalog.head,T.catalog.rows,[3]);
  initTable("t-delays",T.delays.head,T.delays.rows);
  var level="TODOS",fq="";
  function renderFindings(){
    var rows=filterFindings(D.findings,level,fq);
    $("#t-find").innerHTML="<table><thead><tr><th>Nivel</th><th>Area</th><th>Detalle</th></tr></thead><tbody>"+rows.map(function(r){return "<tr><td>"+badge(r[0])+"</td><td>"+esc(r[1])+"</td><td>"+esc(r[2])+"</td></tr>"}).join("")+"</tbody></table>";
    $("#find-n").textContent=rows.length+" de "+D.findings.length;
  }
  $$(".chip[data-l]").forEach(function(c){c.onclick=function(){level=c.getAttribute("data-l");$$(".chip[data-l]").forEach(function(x){x.classList.toggle("on",x===c)});renderFindings()}});
  renderFindings();
  var views={};
  function initViewer(v){
    var st={s:1,x:0,y:0},inner=$(".inner",v),drag=null;
    var apply=function(){inner.style.transform="translate("+st.x+"px,"+st.y+"px) scale("+st.s+")"};
    var fit=function(){var svg=$("svg",inner);if(!svg)return;var w=+svg.getAttribute("width"),h=+svg.getAttribute("height");st=fitState(v.clientWidth,v.clientHeight,w,h);apply()};
    var zoom=function(f,px,py){st=zoomAt(st,f,px==null?v.clientWidth/2:px,py==null?v.clientHeight/2:py);apply()};
    v.addEventListener("wheel",function(e){e.preventDefault();var r=v.getBoundingClientRect();zoom(e.deltaY<0?1.15:1/1.15,e.clientX-r.left,e.clientY-r.top)},{passive:false});
    v.addEventListener("mousedown",function(e){if(e.target.closest(".tools,.info"))return;drag={x:e.clientX-st.x,y:e.clientY-st.y};v.classList.add("drag")});
    window.addEventListener("mousemove",function(e){if(!drag)return;st.x=e.clientX-drag.x;st.y=e.clientY-drag.y;apply()});
    window.addEventListener("mouseup",function(){drag=null;v.classList.remove("drag")});
    $$("[data-z]",v).forEach(function(b){b.onclick=function(){var z=b.getAttribute("data-z");z==="fit"?fit():z==="1"?(st={s:1,x:12,y:12},apply()):zoom(z==="in"?1.3:1/1.3)}});
    return {fit:fit};
  }
  $$(".viewer").forEach(function(v){views[v.id]=initViewer(v)});
  var info=$("#plan-info"),plan=$("#v-planta");
  function clearPlan(){if(info)info.hidden=true;$$("#v-planta .sp.hl").forEach(function(x){x.classList.remove("hl")})}
  if(plan&&info){
    $$("#v-planta .sp").forEach(function(g){g.addEventListener("click",function(e){
      e.stopPropagation();var s=D.speakers[g.getAttribute("data-id")];if(!s)return;
      clearPlan();g.classList.add("hl");
      info.innerHTML="<b>"+esc(g.getAttribute("data-id"))+"</b><br>"+esc(s.modelo)+"<br>Rol: "+esc(s.rol)+(s.estado?" &middot; "+badge(s.estado):"")+"<br>"+esc(s.detalle);info.hidden=false})});
    plan.addEventListener("click",function(e){if(!e.target.closest(".sp,.info"))clearPlan()});
  }
  function show(id){
    $$("section.view").forEach(function(s){s.classList.toggle("on",s.id==="s-"+id)});
    $$("button.nav").forEach(function(b){b.classList.toggle("on",b.getAttribute("data-v")===id)});
    $("#title").textContent=(D.titles[id]||id);location.hash=id;
    var vw=views["v-"+id];if(vw)setTimeout(vw.fit,30);
  }
  $$("button.nav").forEach(function(b){b.onclick=function(){show(b.getAttribute("data-v"))}});
  $$("input.q").forEach(function(i){i.oninput=function(){var id=i.getAttribute("data-t");if(id==="t-find"){fq=i.value;renderFindings()}else{tables[id].q=i.value;renderTable(id)}}});
  $("#dark").onclick=function(){document.body.classList.toggle("dark");try{localStorage.setItem("dk",document.body.classList.contains("dark")?"1":"")}catch(e){}};
  try{if(localStorage.getItem("dk"))document.body.classList.add("dark")}catch(e){}
  $("#print").onclick=function(){window.print()};
  window.addEventListener("resize",function(){var on=$("section.view.on .viewer");if(on&&views[on.id])views[on.id].fit()});
  var h=(location.hash||"").slice(1);show(D.titles[h]?h:"resumen");
})()}
