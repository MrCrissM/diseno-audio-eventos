  // ---- diagramas: arrastrar piezas en la planta, clic en un cable o en un bloque para editarlo ---------------------------------------
  function meters(svg,cx,cy){
    var pt=svg.createSVGPoint();pt.x=cx;pt.y=cy;var m=svg.getScreenCTM();if(!m)return null;
    var q=pt.matrixTransform(m.inverse()),sc=+svg.getAttribute("data-scale")||1;
    return [(q.x-(+svg.getAttribute("data-ox")||0))/sc,(q.y-(+svg.getAttribute("data-oy")||0))/sc,sc];
  }
  function r1(v){return Math.round(v*10)/10}
  function dragTarget(el){
    var sp=el.closest(".sp");
    if(sp){
      var id=sp.getAttribute("data-id"),row=T.speakers.rows.map(function(r){return r[0]}).indexOf(id);
      if(row<0)return null;
      var pos=T.speakers.src[row].pos||[0,0];
      return {node:sp,key:"spk:"+id,start:pos.slice(),ops:function(d){var x=Math.max(0,r1(pos[0]+d[0])),y=Math.max(0,r1(pos[1]+d[1]));return [{op:"set",path:["altavoces",T.speakers.src[row].i,"pos_m"],value:[x,y]}]}};
    }
    var k=el.closest("[data-k]");if(!k||!E.geo)return null;
    var key=k.getAttribute("data-k"),g=E.geo;
    if((key==="pulpito"||key==="foh"||key==="compact"||key==="stagebox")&&g[key]){
      var path=["recinto",key==="foh"?"foh_m":key==="compact"?"compact_m":key==="stagebox"?"stagebox_m":"pulpito_m"],v0=g[key];
      return {node:k,key:key,group:key==="foh"?".foh":null,ops:function(d){return [{op:"set",path:path,value:[Math.max(0,r1(v0[0]+d[0])),Math.max(0,r1(v0[1]+d[1]))]}]}};
    }
    if(key==="escenario"&&g.escenario)return {node:k,key:key,ops:function(d){return [{op:"set",path:["recinto","escenario","x_m"],value:Math.max(0,r1(g.escenario.x_m+d[0]))}]},xOnly:true};
    if(key==="musicos"&&g.zona_musicos){var z=g.zona_musicos;return {node:k,key:key,ops:function(d){return [{op:"set",path:["recinto","zona_musicos","x_m"],value:Math.max(0,r1(z.x_m+d[0]))},{op:"set",path:["recinto","zona_musicos","y_m"],value:Math.max(0,r1(z.y_m+d[1]))}]}}}
    return null;
  }
  var dragging=null,justDragged=null;
  document.addEventListener("pointerdown",function(e){
    if(!editing||!E||e.button>0)return;
    var svg=e.target.closest&&e.target.closest(".viewer svg[data-scale]");if(!svg)return;
    var tg=dragTarget(e.target);if(!tg)return;
    var m=meters(svg,e.clientX,e.clientY);if(!m)return;
    e.stopPropagation();
    var k=tg.node.getAttribute("data-k");
    var nodes=k?Array.prototype.slice.call(svg.querySelectorAll('[data-k="'+k+'"]')):[tg.node];
    dragging={svg:svg,tg:tg,nodes:nodes,from:m,x0:e.clientX,y0:e.clientY,moved:false,d:[0,0],sc:m[2]};
  },true);
  window.addEventListener("pointermove",function(e){
    if(!dragging)return;
    if(!dragging.moved&&Math.hypot(e.clientX-dragging.x0,e.clientY-dragging.y0)<4)return;
    var m=meters(dragging.svg,e.clientX,e.clientY);if(!m)return;
    dragging.moved=true;
    var d=[m[0]-dragging.from[0],dragging.tg.xOnly?0:m[1]-dragging.from[1]];dragging.d=d;
    var tr="translate("+d[0]*dragging.sc+","+d[1]*dragging.sc+")";
    dragging.nodes.forEach(function(n){n.setAttribute("transform",tr)});
  });
  window.addEventListener("pointerup",function(){
    var d=dragging;dragging=null;if(!d||!d.moved)return;
    justDragged=d.nodes;setTimeout(function(){justDragged=null},300);
    var ops=d.tg.ops(d.d);
    ops.forEach(function(op){setPending(JSON.stringify(op.path),op)});
    toast("Pieza movida. Pulsa Guardar para actualizar el resto del proyecto.");
  });
  document.addEventListener("click",function(e){if(justDragged&&justDragged.some(function(n){return n.contains(e.target)})){e.stopPropagation();e.preventDefault()}},true);

  function viewOf(el){var v=el.closest(".viewer");return v?v.id.replace("v-",""):""}
  function openConn(view,i){
    var list=(D.diag&&D.diag[view]||[])[i];if(!list||!list.length)return;
    var cables=(E.catalogo.cables||[]),body=document.createElement("div"),forms=[];
    list.forEach(function(c,n){
      var h=document.createElement("h4");h.textContent=c.t;h.style.margin=n?"16px 0 6px":"0 0 6px";body.appendChild(h);
      var f=buildForm([
        {name:"cable",label:"Tipo de cable",type:"select",value:c.c,wide:true,options:cables.map(function(x){return {v:x.id,l:x.label}}).concat(cables.some(function(x){return x.id===c.c})?[]:[{v:c.c,l:c.m}])},
        {name:"l",label:"Longitud (m)",type:"num",value:c.l},{name:"u",label:"Unidades",type:"int",value:c.u},
        {name:"n",label:"Nota adicional",type:"text",value:c.n,wide:true},
        {name:"o",label:"Ocultar de la lista de cables y el BOM",type:"bool",value:c.o,wide:true}]);
      body.appendChild(f.el);forms.push({f:f,c:c});
    });
    showDialog("Editar conexion",body,[{label:"Cancelar"},{label:"Aplicar",primary:true,keep:true,cb:function(btn,showErr){
      var ops=[],errs=[];
      forms.forEach(function(x){
        var f=x.f,c=x.c,l=f.get("l"),u=f.get("u"),set={};
        if((typeof l==="number"&&isNaN(l))||(typeof u==="number"&&isNaN(u))){errs.push(c.t+": longitud y unidades deben ser numeros.");return}
        if(l==null){errs.push(c.t+": escribe la longitud.");return}
        if(f.get("cable")!==c.c)set.cable=f.get("cable");
        if(u!=null&&u!==c.u)set.uds=u;
        if(f.get("n")!==c.n)set.notas=f.get("n")||null;
        if(f.get("o")!==c.o)set.omitir=f.get("o")||null;
        if(l!==c.l){if(c.e)ops.push({op:"set",path:c.e,value:l});else set.longitud_m=l}
        if(Object.keys(set).length)ops.push({op:"conn",key:c.k,set:set});
      });
      if(errs.length){showErr(errs);return false}
      if(!ops.length){closeDlg();return false}
      btn.disabled=true;saveNow(ops,function(list){btn.disabled=false;showErr(list)});return false;
    }}]);
  }
  function openNode(label){
    var t=(D.nodes||{})[label];
    if(!t){toast("Este bloque se calcula del proyecto (por ejemplo el procesador o el switch): cambia los equipos que lo originan.");return}
    if(t.k==="altavoz")openSpeaker(t.i);
    else if(t.k==="lista")openColl(t.s,t.i);
    else fieldEdit(t.path,t.l,t.v,false);
  }
  document.addEventListener("click",function(e){
    if(!editing||!E)return;
    var ed=e.target.closest&&e.target.closest(".viewer .eh, .viewer text.el");
    if(ed&&ed.getAttribute("data-i")!=null){e.stopPropagation();openConn(viewOf(ed),+ed.getAttribute("data-i"));return}
    var nd=e.target.closest&&e.target.closest(".viewer g.n");
    if(nd&&nd.hasAttribute("data-n")){e.stopPropagation();openNode(nd.getAttribute("data-n"))}
  },true);
  function hitAreas(){
    $$(".viewer path.e").forEach(function(p){
      if(p.nextSibling&&p.nextSibling.classList&&p.nextSibling.classList.contains("eh"))return;
      var h=p.cloneNode(false);h.setAttribute("class","eh");h.setAttribute("stroke","transparent");h.setAttribute("stroke-width","14");h.removeAttribute("marker-end");h.removeAttribute("opacity");h.removeAttribute("pathLength");
      p.parentNode.insertBefore(h,p.nextSibling);
    });
  }
  EDX.paints.push(function(on){if(on)hitAreas();$$(".viewer").forEach(function(v){v.classList.toggle("diag-ed",on)})});
