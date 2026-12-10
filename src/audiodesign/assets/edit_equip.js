  // ---- equipamiento: amplificadores, consolas, stageboxes, UPS, accesorios y conexiones manuales -------------------------------------
  function collOptions(def,cfg){
    if(def.t==="ref")return [{v:"",l:"Sin catálogo (indicar las cifras a mano)"}].concat((E.catalogo[cfg.cat]||[]).map(function(c){return {v:c.id,l:c.label+" · "+c.estado}}));
    if(def.t==="cat:cables")return (E.catalogo.cables||[]).map(function(c){return {v:c.id,l:c.label}});
    if(def.t==="vistas")return [{v:"senal",l:"Señal"},{v:"red",l:"Red"},{v:"potencia",l:"Potencia"}];
    return null;
  }
  function openColl(sect,idx){
    var cfg=E.colecciones[sect],isNew=idx<0,item=isNew?{}:(E.col[sect][idx]||{});
    var fields=cfg.campos.map(function(c){
      var o=collOptions(c,cfg),t=o?"select":(c.t==="textarea"?"textarea":c.t);
      var v=item[c.f];
      if(c.f==="fisico")v=item.fisico!==false;
      if(c.f==="cantidad"&&isNew)v=1;
      if(c.f==="vista"&&isNew)v="senal";
      if(c.f==="cable"&&isNew&&o&&o.length)v=o[0].v;
      return {name:c.f,label:c.l,type:t,value:v==null?"":v,options:o,wide:!!c.w,_def:c};
    });
    var f=buildForm(fields);
    var hasRef=cfg.campos.some(function(c){return c.t==="ref"});
    function sync(){var none=!hasRef||!f.refs.ref.el.value;cfg.campos.forEach(function(c){if(c.m==="sinref")f.refs[c.f].wrap.hidden=!none})}
    if(hasRef)f.refs.ref.el.onchange=sync;
    sync();
    showDialog((isNew?"Agregar ":"Datos de ")+cfg.uno,f.el,[{label:"Cancelar"},{label:isNew?"Agregar":"Aplicar",primary:true,keep:true,cb:function(btn,showErr){
      var errs=[],vals={};
      cfg.campos.forEach(function(c){
        var v=f.get(c.f);
        if((c.t==="int"||c.t==="num")&&typeof v==="number"&&isNaN(v))errs.push(c.l+" debe ser un número.");
        vals[c.f]=v;
      });
      if(errs.length){showErr(errs);return false}
      var noRef=!vals.ref,ops=[];
      if(isNew){
        var val={};
        cfg.campos.forEach(function(c){
          var v=vals[c.f];
          if(c.m==="sinref"&&!noRef)return;
          if(c.t==="bool"){if(c.f==="fisico"&&v===false)val.fisico=false;return}
          if(v!==""&&v!=null)val[c.f]=v;
        });
        ops.push({op:"insert",path:[sect],value:val});
      }else{
        if((vals.ref||"")!==(item.ref||""))ops.push({op:"set",path:[sect,idx,"ref"],value:vals.ref||null});
        cfg.campos.forEach(function(c){
          if(c.f==="ref")return;
          if(c.m==="sinref"&&!noRef)return;
          var v=vals[c.f],old=item[c.f];
          if(c.t==="bool"){var ob=c.f==="fisico"?item.fisico!==false:!!old;if(v!==ob)ops.push({op:"set",path:[sect,idx,c.f],value:c.f==="fisico"?v:(v||null)});return}
          if(String(v==null?"":v)!==String(old==null?"":old))ops.push({op:"set",path:[sect,idx,c.f],value:v===""?null:v});
        });
      }
      if(!ops.length){closeDlg();return false}
      btn.disabled=true;saveNow(ops,function(list){btn.disabled=false;showErr(list)});
      return false;
    }}]);
  }
  document.addEventListener("click",function(e){
    var b=e.target.closest&&e.target.closest("[data-addc],[data-editc],[data-rmc]");
    if(!b||!editing||!E)return;
    if(b.hasAttribute("data-addc"))openColl(b.getAttribute("data-addc"),-1);
    else if(b.hasAttribute("data-editc"))openColl(b.getAttribute("data-editc"),+b.getAttribute("data-i"));
    else{
      var s=b.getAttribute("data-rmc"),i=+b.getAttribute("data-i"),cfg=E.colecciones[s];
      confirmDialog("Quitar "+cfg.uno,"Se quitará del proyecto y se actualizarán tablas, diagramas, BOM, informe y 3D. Puedes recuperarlo con Deshacer.","Quitar").then(function(ok){if(ok)saveNow([{op:"delete",path:[s,i]}])});
    }
  });
