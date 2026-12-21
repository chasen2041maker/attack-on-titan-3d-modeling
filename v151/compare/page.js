"use strict";
const find = id=>document.getElementById(id);
const album=JSON.parse(find("data").textContent);
const padded=n=>String(n).padStart(2,"0");
let current=0, state="closed", sequence=0;
const menus=[];

function showMode(mode) {
  find("stage").className=mode;
  for (const id of ["compare","twice","whole"]) find(id).setAttribute("aria-pressed",String(id===mode));
}
function imageReady(id,src) {
  const el=find(id);
  el.src=src;
  return el.decode();
}
async function showFrame() {
  const seq=++sequence;
  const row=album[current];
  const paired=state==="both";
  const left=paired?row.after:row.before;
  const right=state==="closed"?row.after:row.open;
  find("a").textContent=paired?"闭闸 · V15.1":"改前 · V15";
  find("b").textContent=row.open?(state==="closed"?"闭闸 · V15.1":"开闸 · V15.1"):"改后 · V15.1";
  find("linkA").href=left;
  find("linkA").textContent=paired?"闭闸原图":"原版大图";
  find("linkB").href=right;
  find("linkB").textContent=paired?"开闸原图":"新版大图";
  for(const id of ["closed","open","both"]) find(id).setAttribute("aria-pressed",String(id===state));
  find("loading").hidden=false;
  find("error").hidden=true;
  try{
    await Promise.all([imageReady("before",left),imageReady("after",right)]);
  }catch(error){
    if(seq===sequence) {
      find("error").hidden=false;
      console.error("读取照片失败",error);
    }
  }finally{ if(seq===sequence)find("loading").hidden=true; }
}
function select(i) {
  current=(i+album.length)%album.length;
  state="closed";
  const row=album[current];
  menus.forEach((item,j)=>item.setAttribute("aria-current",String(j===current)));
  menus[current].scrollIntoView({block:"nearest",inline:"nearest"});
  find("number").textContent=padded(current+1);
  find("title").textContent=row.title;
  find("spec").textContent=row.key+"　 /　"+row.lens+" mm　 /　"+row.width+" × "+row.height;
  find("caption").textContent=row.caption;
  find("switch").hidden=!row.open;
  find("slider").value=45;
  split();
  showFrame();
}
function split() {
  find("stage").style.setProperty("--val",find("slider").value+"%");
}
function setup(){
  let last;
  for(const [index,row] of album.entries()){
    if(row.group!==last){
      const heading=document.createElement("h3");
      last=row.group;
      heading.textContent=last;
      find("list").append(heading);
    }
    const button=document.createElement("button");
    const n=document.createElement("em");
    n.textContent=padded(index+1);
    button.append(n,document.createTextNode(row.title));
    button.addEventListener("click",()=>select(index));
    find("list").append(button);
    menus.push(button);
  }
  find("total").textContent=album.length+" 组";
  find("prev").onclick=()=>select(current-1);
  find("next").onclick=()=>select(current+1);
  find("slider").oninput=split;
  find("retry").onclick=showFrame;
  for(const mode of ["compare","whole","twice"]) find(mode).onclick=()=>showMode(mode);
  for(const id of ["open","closed","both"]){
    find(id).onclick=()=>{
      state=id;
      if(state==="both"&&find("stage").className==="whole")showMode("twice");
      showFrame();
    };
  }
  document.addEventListener("keydown",e=>{
    if(e.target===find("slider"))return;
    if(e.key==="ArrowRight")select(current+1);
    if(e.key==="ArrowLeft")select(current-1);
  });
  showMode("compare");
  const i=album.findIndex(row=>row.key===location.hash.slice(1));
  select(i<0?0:i);
}
function failed(e){
  console.error("对照页加载失败",e);
  find("loading").hidden=true;
  find("error").hidden=false;
  find("retry").onclick=()=>location.reload();
}
window.addEventListener("error",failed);
window.addEventListener("unhandledrejection",failed);
setup();
