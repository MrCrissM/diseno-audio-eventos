"use strict";
function clamp(x,a,b){return Math.max(a,Math.min(b,x))}
function seg(t,a,b){return b<=a?(t>=b?1:0):clamp((t-a)/(b-a),0,1)}
function ease(x){x=clamp(x,0,1);return x<0.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2}
function pickCaption(list,t){var r=null;for(var i=0;i<list.length;i++){if(list[i][0]<=t)r={t0:list[i][0],text:list[i][1]}}return r}
function sceneAt(scenes,t){var k=0;for(var i=0;i<scenes.length;i++){if(t>=scenes[i].t0)k=i}return k}
function layerTime(L,maxL,t0,span){return t0+(maxL<=0?0:L*span/maxL)}
function fmtTime(t){var m=Math.floor(t/60),s=Math.floor(t%60);return m+":"+(s<10?"0":"")+s}
if(typeof module!=="undefined")module.exports={clamp:clamp,seg:seg,ease:ease,pickCaption:pickCaption,sceneAt:sceneAt,layerTime:layerTime,fmtTime:fmtTime};
if(typeof document!=="undefined"){(function(){
  var D=JSON.parse(document.getElementById("data").textContent);
  var scenes=D.scenes,total=D.duration;
  var $=function(s,r){return (r||document).querySelector(s)};
  var $$=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
  var stage=$("#stage"),ttl=$("#ttl"),stp=$("#step"),cap=$("#cap"),prog=$("#prog i");
  scenes.forEach(function(s){s.el=document.getElementById("sc-"+s.id);s.cache=null;s.bdur=s.bdur||s.dur;s.k=s.k||1});
  function op(el,v){if(el)el.style.opacity=String(v)}
  function fade(el,t,a,b){var e=ease(seg(t,a,b));op(el,e);return e}
  function fadeAll(list,t,a,b){list.forEach(function(el){fade(el,t,a,b)})}
  function pop(el,t,a,b){var e=ease(seg(t,a,b));el.style.opacity=String(e);el.style.transformBox="fill-box";el.style.transformOrigin="center";el.style.transform="scale("+(0.5+0.5*e)+")";return e}
  function rise(el,t,a,b){var e=ease(seg(t,a,b));el.style.opacity=String(e);el.style.transform="translateY("+((1-e)*16).toFixed(1)+"px)"}
  function planCache(s){
    var r=s.el;
    var c={svg:$("svg",r),aud:$(".aud",r),rings:$$(".ring",r).concat($$(".ringlbl",r)),stage:$(".stage",r),zone:$(".zone",r),pulpit:$(".pulpit",r),
      sps:$$(".sp",r),chains:$$(".chain",r),foh:$$(".foh",r),fohline:$$(".fohline",r),audlbl:$$(".audlbl",r),zlbl:$$(".zlbl",r),chips:$$(".chip",r)};
    c.chains.forEach(function(l){["x1","y1","x2","y2"].forEach(function(k){l["_"+k]=+l.getAttribute(k)})});
    c.when={};
    return c;
  }
  function drawChains(c,t,delay,dur){
    c.chains.forEach(function(l){
      var a=c.when[l.getAttribute("data-from")],b=c.when[l.getAttribute("data-to")];
      var st=Math.max(a==null?0:a,b==null?0:b)+delay;
      var u=ease(seg(t,st,st+dur));
      l.style.opacity=u>0?"1":"0";
      l.setAttribute("x2",String(l._x1+(l._x2-l._x1)*u));l.setAttribute("y2",String(l._y1+(l._y2-l._y1)*u));
    });
  }
  function planScene(s,t){
    var c=s.cache||(s.cache=planCache(s));
    fade(c.svg,t,0,0.6);
    fade(c.aud,t,0.6,1.6);fadeAll(c.rings,t,1.0,2.0);fadeAll(c.audlbl,t,1.2,2.0);
    fade(c.stage,t,1.8,2.6);fade(c.zone,t,2.2,3.0);fade(c.pulpit,t,2.8,3.4);
    var n=c.sps.length,step=n?Math.min(0.34,3.0/n):0.3,st=3.6;
    c.sps.forEach(function(g,i){var id=g.getAttribute("data-id"),a=st+i*step;c.when[id]=a+0.4;pop(g,t,a,a+0.4)});
    drawChains(c,t,0.05,0.5);
    fadeAll(c.foh,t,st+n*step+0.4,st+n*step+1.2);fadeAll(c.fohline,t,st+n*step+1.0,st+n*step+1.9);
  }
  function detailScene(s,t){
    var c=s.cache||(s.cache=planCache(s));
    fade(c.svg,t,0,0.5);
    fade(c.aud,t,0.2,0.8);fade(c.stage,t,0.6,1.4);fade(c.zone,t,1.0,1.8);fade(c.pulpit,t,1.8,2.4);
    c.zlbl.forEach(function(el){fade(el,t,1.6,2.4)});
    c.chips.forEach(function(g,i){fade(g,t,2.6+i*0.38,2.6+i*0.38+0.35)});
    var base=2.6+c.chips.length*0.38+0.5,n=c.sps.length,step=n?Math.min(0.32,2.6/n):0.3;
    c.sps.forEach(function(g,i){var id=g.getAttribute("data-id"),a=base+i*step;c.when[id]=a+0.4;pop(g,t,a,a+0.4)});
    drawChains(c,t,0.05,0.5);
    fadeAll(c.fohline,t,base+n*step+0.6,base+n*step+1.4);
  }
  function flowCache(root){
    var c={nodes:$$(".n",root),edges:$$(".e",root),labels:$$(".el",root),maxL:0};
    c.nodes.concat(c.edges,c.labels).forEach(function(el){var l=+el.getAttribute("data-l");if(l>c.maxL)c.maxL=l});
    c.edges.forEach(function(e){e._m=e.getAttribute("marker-end");e.style.strokeDasharray="1"});
    return c;
  }
  function flowReveal(c,t,t0,span){
    c.nodes.forEach(function(g){var tl=layerTime(+g.getAttribute("data-l"),c.maxL,t0,span);fade(g,t,tl-0.15,tl+0.35)});
    c.edges.forEach(function(e){
      var tl=layerTime(+e.getAttribute("data-l"),c.maxL,t0,span),p=ease(seg(t,tl-0.6,tl-0.05));
      e.style.opacity=p>0?"0.9":"0";e.style.strokeDashoffset=String(1-p);
      e.setAttribute("marker-end",p>0.98?e._m:"none");
    });
    c.labels.forEach(function(el){var tl=layerTime(+el.getAttribute("data-l"),c.maxL,t0,span);fade(el,t,tl-0.3,tl+0.1)});
  }
  function flowScene(s,t){
    if(!s.cache)s.cache=[flowCache(s.el)];
    flowReveal(s.cache[0],t,0.4,Math.max(1,s.bdur-3.4));
  }
  function dualScene(s,t){
    if(!s.cache)s.cache=$$(".half",s.el).map(flowCache);
    var halves=$$(".half",s.el);
    s.cache.forEach(function(c,i){var a=0.4+i*(s.bdur*0.46);flowReveal(c,t,a+0.4,Math.max(1,s.bdur*0.3));fade(halves[i],t,a,a+0.5)});
  }
  function barsScene(s,t){
    if(!s.cache)s.cache=$$(".bar",s.el);
    s.cache.forEach(function(b,i){
      var a=0.4+i*0.95,e=ease(seg(t,a+0.15,a+1.15)),used=+b.getAttribute("data-used"),cp=+b.getAttribute("data-cap");
      op(b,ease(seg(t,a,a+0.4)));
      $(".fill",b).style.width=(Math.min(100,100*used/cp)*e).toFixed(1)+"%";
      $(".cnt",b).textContent=Math.round(used*e)+" de "+cp;
    });
  }
  function sumScene(s,t){
    if(!s.cache)s.cache={items:$$(".li",s.el),state:$(".state",s.el)};
    s.cache.items.forEach(function(el,i){var a=0.4+i*0.5;el.style.opacity=String(ease(seg(t,a,a+0.4)))});
    if(s.cache.state)fade(s.cache.state,t,0.4+s.cache.items.length*0.5+0.3,0.4+s.cache.items.length*0.5+0.9);
  }
  function titleScene(s,t){
    if(!s.cache)s.cache=$$(".r",s.el);
    s.cache.forEach(function(el,i){rise(el,t,0.3+i*0.35,0.9+i*0.35)});
  }
  var KINDS={title:titleScene,plan:planScene,detail:detailScene,flow:flowScene,dual:dualScene,bars:barsScene,summary:sumScene};
  function setTime(t){
    t=clamp(t,0,total-1e-6);
    var i=sceneAt(scenes,t),s=scenes[i],lt=t-s.t0;
    scenes.forEach(function(x,j){x.el.style.display=(j===i)?(x.kind==="title"?"flex":"block"):"none"});
    stage.classList.toggle("title",s.kind==="title");
    ttl.textContent=s.title||"";stp.textContent=s.kind==="title"?"":(i+" / "+(scenes.length-1));
    var last=i===scenes.length-1;
    s.el.style.opacity=String(Math.min(seg(lt,0,0.3),last?1:1-seg(lt,s.dur-0.25,s.dur)));
    (KINDS[s.kind]||function(){})(s,lt/s.k);
    var c=pickCaption(s.captions||[],lt);
    cap.textContent=c?c.text:"";cap.style.opacity=c?String(ease(seg(lt-c.t0,0,0.35))):"0";
    prog.style.width=(100*t/total).toFixed(2)+"%";
    var tl=$("#tl"),sl=$("#slider");if(tl)tl.textContent=fmtTime(t)+" / "+fmtTime(total);if(sl&&document.activeElement!==sl)sl.value=String(Math.round(t*100));
  }
  window.__DURATION=total;window.__setTime=setTime;
  var render=/render/.test(location.hash);
  if(render){document.body.classList.add("render");stage.style.transform="none"}
  else{
    var fit=function(){var k=Math.min(window.innerWidth/1280,(window.innerHeight-46)/720);stage.style.transform="scale("+k+")"};
    window.addEventListener("resize",fit);fit();
    var playing=false,cur=0,last=null,btn=$("#play"),sl=$("#slider");
    sl.max=String(Math.round(total*100));
    var tick=function(ts){if(playing){if(last!=null)cur+=(ts-last)/1000;last=ts;if(cur>=total){cur=total-0.001;playing=false;btn.textContent="Reproducir"}setTime(cur)}else last=null;requestAnimationFrame(tick)};
    btn.onclick=function(){if(cur>=total-0.01)cur=0;playing=!playing;btn.textContent=playing?"Pausa":"Reproducir"};
    sl.oninput=function(){cur=+sl.value/100;setTime(cur)};
    requestAnimationFrame(tick);
  }
  setTime(0);
  window.__ready=true;
})()}
