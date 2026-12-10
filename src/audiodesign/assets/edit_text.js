  // ---- textos: doble clic en cualquier titulo, nombre o descripcion para cambiarlo -------------------------------------------------
  function askText(title,label,value,long,onOk,onReset){
    var f=buildForm([{name:"v",label:label,type:long?"textarea":"text",value:value,wide:true}]);
    var btns=[{label:"Cancelar"}];
    if(onReset)btns.push({label:"Restaurar el original",cb:function(){onReset()}});
    btns.push({label:"Aplicar",primary:true,cb:function(){onOk(f.get("v"))}});
    showDialog(title,f.el,btns);
    var el=f.refs.v.el;if(el.select)el.select();
  }
  function textEdit(el){
    var key=el.getAttribute("data-tx"),orig=(E.textos||{})[key],cur=el.textContent.trim();
    if(orig==null)orig=cur;
    askText("Cambiar texto","Texto",cur,cur.length>70,function(v){
      if(!v){toast("El texto no puede quedar vacio.",true);return}
      if(v===cur)return;
      el.textContent=v;setPending("tx:"+key,{op:"texto",key:key,value:v===orig?null:v},el);
    },cur!==orig?function(){el.textContent=orig;setPending("tx:"+key,{op:"texto",key:key,value:null},el)}:null);
  }
  function fieldEdit(path,label,value,long){
    askText(label,label,value==null?"":value,long,function(v){
      if(v===(value==null?"":value))return;
      var p=path[0]==="meta"&&!v?null:v;
      if(p===null){toast("Este dato no puede quedar vacio.",true);return}
      setPending(JSON.stringify(path),{op:"set",path:path,value:v});
    });
  }
  function dbl(e){
    if(!editing||!E)return;
    var t=e.target.closest&&e.target.closest("[data-tx]");
    if(t&&!t.closest("dialog,#edbar")){e.preventDefault();e.stopPropagation();window.getSelection&&window.getSelection().removeAllRanges();textEdit(t);return}
    var b=e.target.closest&&e.target.closest(".brand b");
    if(b){e.preventDefault();fieldEdit(["meta","nombre"],"Nombre del proyecto",b.textContent,false);return}
    var pr=e.target.closest&&e.target.closest(".prose");
    if(pr){e.preventDefault();fieldEdit(["recinto","notas"],"Descripcion del local y el evento",pr.textContent,true)}
  }
  document.addEventListener("dblclick",dbl,true);
  EDX.paints.push(function(on){
    $$("[data-tx],.brand b,.prose").forEach(function(x){x.classList.toggle("tx-ed",on);if(on)x.title="Doble clic para cambiar este texto";else x.removeAttribute("title")});
  });
