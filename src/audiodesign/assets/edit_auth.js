  // ---- administrador: sesion de GitHub (solo el propietario del repositorio puede editar la web publicada) -----------------------
  var EDX={paints:[]};
  var GH="https://api.github.com";
  function ghHeaders(tok){return {"Authorization":"Bearer "+tok,"Accept":"application/vnd.github+json","Content-Type":"application/json"}}
  function ghToken(){try{return sessionStorage.getItem("ed.gh")||localStorage.getItem("ed.gh")||""}catch(e){return ""}}
  EDX.session=function(){return E&&E.modo==="local"?true:!!ghToken()};
  EDX.logout=function(){try{sessionStorage.removeItem("ed.gh");localStorage.removeItem("ed.gh");localStorage.removeItem("ed.admin")}catch(e){}var b=document.getElementById("edt");if(b&&E.modo!=="local")b.hidden=true};
  // Para los visitantes el boton Editar no existe: solo se muestra en un equipo que ya entro como administrador o al abrir la web con ?admin (o Ctrl+Alt+E).
  EDX.gate=function(){
    var b=document.getElementById("edt");if(!b||E.modo==="local")return;
    var known=false;try{known=!!(ghToken()||localStorage.getItem("ed.admin"))}catch(e){}
    var asked=/[?&]admin(=|&|$)/.test(location.search);
    b.hidden=!(known||asked);
    document.addEventListener("keydown",function(e){if(e.ctrlKey&&e.altKey&&String(e.key).toLowerCase()==="e"){e.preventDefault();b.hidden=false;if(!editing)b.click()}});
  };
  EDX.paint=function(on){EDX.paints.forEach(function(f){f(on)})};
  function ghCheck(tok){
    var repo=E.repo;
    if(!repo)return Promise.reject(new Error("Esta copia de la web no sabe a que repositorio de GitHub pertenece. Publicala de nuevo desde el editor local."));
    return fetch(GH+"/user",{headers:ghHeaders(tok)}).then(function(r){
      if(r.status===401)throw new Error("GitHub no reconoce ese token. Revisa que lo copiaste completo y que no ha caducado.");
      if(!r.ok)throw new Error("GitHub respondio "+r.status+".");
      return r.json();
    }).then(function(u){
      if(String(u.login).toLowerCase()!==String(repo.owner).toLowerCase())throw new Error("Solo el propietario del repositorio ("+repo.owner+") puede editar esta web. Ese token es de "+u.login+".");
      return fetch(GH+"/repos/"+repo.owner+"/"+repo.name,{headers:ghHeaders(tok)});
    }).then(function(r){
      if(!r.ok)throw new Error("El token no tiene acceso al repositorio "+repo.owner+"/"+repo.name+".");
      return r.json();
    }).then(function(j){
      if(!j.permissions||!j.permissions.push)throw new Error("El token puede ver el repositorio pero no escribir en el. Crea uno con permiso Contents: Read and write.");
      return true;
    });
  }
  EDX.login=function(done){
    var box=document.createElement("div"),repo=E.repo;
    var p=document.createElement("p");
    p.textContent=repo?"Para editar esta web identificate como administrador con un token de GitHub de "+repo.owner+". Se guarda solo en este navegador y nadie mas puede editar, aunque vea esta pagina.":"No se sabe a que repositorio pertenece esta web.";
    box.appendChild(p);
    var f=buildForm([{name:"tok",label:"Token de GitHub",type:"text",value:"",wide:true,hint:"GitHub > Settings > Developer settings > Fine-grained tokens: solo este repositorio, permiso Contents: Read and write."},
      {name:"rec",label:"Recordar en este equipo",type:"bool",value:false}]);
    f.refs.tok.el.type="password";f.refs.tok.el.autocomplete="off";
    box.appendChild(f.el);
    showDialog("Entrar como administrador",box,[{label:"Cancelar"},{label:"Entrar",primary:true,keep:true,cb:function(btn,showErr){
      var tok=f.get("tok");if(!tok){showErr(["Pega el token de GitHub."]);return false}
      btn.disabled=true;btn.textContent="Comprobando…";
      ghCheck(tok).then(function(){
        try{(f.get("rec")?localStorage:sessionStorage).setItem("ed.gh",tok);localStorage.setItem("ed.admin","1")}catch(e){}
        closeDlg();toast("Sesion de administrador iniciada.");done()
      }).catch(function(e){btn.disabled=false;btn.textContent="Entrar";showErr([e.message||String(e)])});
      return false;
    }}]);
  };
  function b64(s){return btoa(unescape(encodeURIComponent(s)))}
  EDX.sendGithub=function(ops){
    var tok=ghToken(),repo=E.repo;
    if(!tok||!repo)return Promise.resolve({status:0,json:{ok:false,errors:["Tu sesion de administrador no esta activa. Pulsa Editar para entrar de nuevo."]}});
    var name=".ediciones/"+new Date().toISOString().replace(/[-:.TZ]/g,"")+"-"+Math.random().toString(36).slice(2,6)+".json";
    return fetch(GH+"/repos/"+repo.owner+"/"+repo.name+"/contents/"+name,{method:"PUT",headers:ghHeaders(tok),
      body:JSON.stringify({message:"Edicion desde la web ("+ops.length+(ops.length===1?" cambio)":" cambios)"),content:b64(JSON.stringify({ops:ops}))})})
      .then(function(r){return r.json().then(function(j){
        if(r.ok)return {status:200,json:{ok:true,enviado:true,mensaje:"Enviado a GitHub. La web se actualiza sola en 2 o 3 minutos: recarga la pagina entonces."}};
        if(r.status===401||r.status===403||r.status===404){EDX.logout();return {status:r.status,json:{ok:false,errors:["GitHub no acepto el token ("+(j.message||r.status)+"). Pulsa Editar para entrar de nuevo."]}}}
        return {status:r.status,json:{ok:false,errors:["GitHub respondio: "+(j.message||r.status)]}};
      })}).catch(function(){return {status:0,json:{ok:false,errors:["No se pudo conectar con GitHub. Revisa tu conexion."]}}});
  };
