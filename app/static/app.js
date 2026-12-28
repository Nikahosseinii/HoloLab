"use strict";
const $ = id => document.getElementById(id);
const texts = {
  papers: ["Ask your papers", "Find a passage, check its source or run a comparison."],
  experiment: ["Compare two policies", "Explore the tradeoff between data use and distortion."],
  history: ["Run history", "Reopen one of your last 100 synthetic comparisons."]
};
let selected = null, lastQuestionRun = null;
function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value != null) node.textContent = value;
  if (className) node.className = className;
  return node;
}
function svg(tag, attrs) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const key in attrs) e.setAttribute(key, attrs[key]);
  return e;
}
function drawWave() {
  // A wireframe surface constructed from two offset wave packets.
  function point(i,j) {
    const x = i/58, y = j/42;
    const z = 72*Math.exp(-19*((x-0.64)**2+(y-0.52)**2))
              -32*Math.exp(-26*((x-0.30)**2+(y-0.5)**2))
              +12*Math.sin(x*11+y*3);
    return [(x*367+y*123-10).toFixed(2), (73+y*94-x*22-z).toFixed(2)].join(",");
  }
  for (let axis=0;axis<2;axis++) {
    const n=axis?58:42, m=axis?42:58;
    for (let i=0;i<=n;i++) {
      const points=Array.from({length:m+1},(_,j)=>axis?point(i,j):point(j,i));
      $("wave").append(svg("polyline",{fill:"none",points:points.join(" "),
        stroke:axis?"#73dcd3":"#b0ffc9","stroke-width":axis?.55:.85,
        opacity:axis?.38:.25+.65*i/n}));
    }
  }
}
async function api(url, method="GET", data) {
  const config = {method};
  if (data instanceof FormData) config.body=data;
  else if (data) {
    config.headers={"Content-Type":"application/json"};
    config.body=JSON.stringify(data);
  }
  const response=await fetch(url,config);
  if (!response.ok) {
    const detail=(await response.json().catch(()=>({}))).detail;
    throw new Error(Array.isArray(detail)?detail[0].msg:detail||"Request failed. Check your server.");
  }
  return response.json();
}
function showError(error) {
  $("error").textContent=error.message || "Unexpected error";
  $("error").hidden=false;
  $("error").scrollIntoView({block:"nearest"});
}
async function route() {
  const hash=location.hash.slice(1);
  const page=Object.hasOwn(texts,hash)?hash:"papers";
  $("error").hidden=true;
  for (const name in texts) {
    $(name).hidden=name!==page;
    const link=document.querySelector('nav a[href="#'+name+'"]');
    if(name===page) link.setAttribute("aria-current","page");
    else link.removeAttribute("aria-current");
  }
  $("title").textContent=texts[page][0];
  $("subtitle").textContent=texts[page][1];
  if (page==="history") await historyList();
  scrollTo(0,0);
}
function settings() {
  return {seed:$("seed").valueAsNumber,steps:$("steps").valueAsNumber,budget_kb:$("budget").valueAsNumber};
}
function mode() {
  $("modeInfo").textContent=$("ai").checked?"Ollama in Ubuntu · Verify any generated claims":"Direct excerpts · No model required";
}
function clearAnswer() {
  $("answerBox").hidden=true;
  $("answer").textContent="";
  $("sourceList").replaceChildren();
}
async function library() {
  const {items,demo_only}=await api("/documents");
  $("library").replaceChildren();
  $("count").textContent=items.length;
  if (!items.some(d=>d.id===selected)) selected=null;
  if(demo_only) {
    $("upload").hidden=true;
    $("uploadStatus").textContent="Shared demo · Primer only";
    $("ai").parentNode.hidden=true;
    $("workspace").textContent="Temporary demo storage";
    document.querySelector("#papers .tip p").textContent="Try the first question, then open Experiment and compare two budgets.";
  }
  const all=[{id:null,name:"All sources"},...items];
  for (const d of all) {
    const line=element("div",null,"option");
    const radio=element("input");
    Object.assign(radio,{type:"radio",id:"src-"+d.id,name:"document",checked:d.id===selected});
    radio.onchange=()=>{selected=d.id;clearAnswer();};
    const label=element("label",d.name);
    label.htmlFor=radio.id;
    if(d.id) label.append(element("small",(d.id==="guide"?"Included · ":d.pages+" pg · ")+d.chunks+
      (d.chunks===1?" passage":" passages")+(d.indexed===d.chunks?" · Embedded":"")));
    line.append(radio,label);
    if(d.id && d.id!=="guide") {
      const remove=element("button","×","remove");
      remove.setAttribute("aria-label","Remove "+d.name);
      remove.onclick=async()=>{
        if(!confirm("Remove "+d.name+" and its indexed text from HoloLab?")) return;
        try {
          await api("/documents/"+d.id,"DELETE");
          clearAnswer(); await library();
          $("uploadStatus").textContent="Document removed.";
        } catch(e){showError(e);}
      };
      line.append(remove);
    }
    $("library").append(line);
  }
}
$("upload").onclick=()=>$("file").click();
$("file").onchange=async()=>{
  const file=$("file").files[0];
  if(!file) return;
  $("upload").disabled=true;
  $("error").hidden=true;
  $("uploadStatus").textContent="Reading your file…";
  try {
    if(file.size>15*1024*1024) throw new Error("Choose a file smaller than 15 MiB.");
    const form=new FormData();
    form.append("file",file);
    const info=await api("/upload","POST",form);
    selected=info.id; clearAnswer();
    await library();
    $("uploadStatus").textContent=info.created?"Added and selected. Ask about this file.":"Already indexed. File selected.";
    $("question").value="";
    $("question").focus();
  } catch(e){
    showError(e);
    $("uploadStatus").textContent="Try a searchable PDF or UTF-8 text file.";
  } finally {
    $("file").value="";
    $("upload").disabled=false;
  }
};
$("ai").onchange=mode;
for(const button of document.querySelectorAll(".suggest")) {
  button.onclick=()=>{
    $("question").value=button.textContent;
    $("questionForm").requestSubmit();
  };
}
$("questionForm").onsubmit=async(event)=>{
  event.preventDefault();
  if($("askBtn").disabled) return;
  if(!$("params").checkValidity()) {
    showError(new Error("Check your settings in Experiment before continuing."));return;
  }
  $("error").hidden=true;
  $("askBtn").disabled=true;
  $("askBtn").textContent=$("ai").checked?"Asking Ollama…":"Searching…";
  clearAnswer();
  try {
    const a=await api("/ask","POST",{question:$("question").value,local_ai:$("ai").checked,
                                    document_id:selected,settings:settings()});
    $("answerBox").hidden=false;
    $("answerTag").textContent=a.mode;
    $("answerTitle").textContent=a.run?"Comparison":"Answer";
    $("warnings").replaceChildren(...a.warnings.map(w=>element("p",w)));
    $("answer").textContent=a.answer;
    lastQuestionRun=a.run;
    $("seeRun").hidden=!a.run;
    for (const s of a.sources) {
      const d=element("details");
      const page=s.name.endsWith(".txt")||s.name==="Holography primer"?"":" · PDF page "+s.page;
      d.append(element("summary","["+s.ref+"] "+s.name+page),element("p",s.text));
      $("sourceList").append(d);
    }
    $("trace").textContent=a.trace.join("  →  ");
    $("answerBox").scrollIntoView({block:"nearest"});
  } catch(e){showError(e);}
  finally {
    $("askBtn").disabled=false;
    $("askBtn").replaceChildren("Ask HoloLab ",element("span","↑"));
  }
};
function pct(x){return (100*x).toFixed(1)+"%";}
function plot(run) {
  const chart=$("chart");
  chart.replaceChildren();
  const max=Math.max(.1,Math.ceil(Math.max(...run.fixed.errors,...run.adaptive.errors)*10)/10);
  const x=i=>42+545*i/(run.steps-1),y=v=>168-v/max*154;
  function label(txt,xx,yy,anchor) {
    const e=svg("text",{x:xx,y:yy,"text-anchor":anchor});
    e.textContent=txt;
    chart.append(e);
  }
  const ticks=[0,.05,max];
  for(const v of ticks) {
    const special=v===.05;
    chart.append(svg("line",{x1:42,x2:587,y1:y(v),y2:y(v),
      stroke:special?"#b46f2e":"#dbe4df","stroke-dasharray":special?"5 4":"none"}));
    label(v.toFixed(2),34,y(v)+4,"end");
  }
  for(const [key,stroke] of [["fixed","#7158ac"],["adaptive","#037c67"]]) {
    const points=run[key].errors.map((value,i)=>x(i)+","+y(value)).join(" ");
    chart.append(svg("polyline",{points,stroke,fill:"none","stroke-width":1.7,"stroke-linejoin":"round"}));
  }
  for (const i of [0,Math.floor(run.steps/2)-1,run.steps-1]) label(i+1,x(i),189,"middle");
}
function showRun(run) {
  $("intro").hidden=true;
  $("results").hidden=false;
  $("budget").value=run.budget_kb;
  $("steps").value=run.steps;
  $("seed").value=run.seed;
  $("runTitle").textContent="Run #"+run.id;
  $("config").textContent=[run.budget_kb+" kB per step",run.steps+" steps","Seed "+run.seed].join(" · ");
  const table=element("table");
  function addRow(cells,type) {
    const tr=element("tr");
    tr.append(...cells.map(value=>element(type,value)));
    table.append(tr);
  }
  addRow(["Metric","Fixed","Adaptive"],"th");
  const metrics=[
    ["Mean kB / step",p=>p.mean_kb.toFixed(2)],
    ["Mean error",p=>p.mean_error.toFixed(4)],
    ["Outage rate",p=>pct(p.outage_rate)],
    ["Over budget",p=>pct(p.over_budget_rate)],
    ["Reuse / View / Refresh",p=>[p.actions.reuse,p.actions.view,p.actions.refresh].join(" / ")]
  ];
  for(const [name,format] of metrics) addRow([name,format(run.fixed),format(run.adaptive)],"td");
  $("metrics").replaceChildren(table);
  plot(run);
  const f=run.fixed,a=run.adaptive;
  const failures=p=>p.errors.filter(e=>e>.05).length;
  $("interpretation").textContent="Error exceeded 0.05 on "+failures(f)+" fixed steps and "+failures(a)+
    " adaptive steps. The adaptive policy went over budget on "+Math.round(a.over_budget_rate*run.steps)+
    " of "+run.steps+" steps.";
  $("note").textContent=run.note;
  $("reportLink").href="/results/"+run.id+"/report";
  $("csvLink").href="/results/"+run.id+"/csv";
}
$("params").onsubmit=async(event)=>{
  event.preventDefault();
  $("runBtn").disabled=true;
  $("error").hidden=true;
  try {
    showRun(await api("/run-experiment","POST",settings()));
    $("results").scrollIntoView({block:"nearest"});
  } catch(e){showError(e);}
  finally{$("runBtn").disabled=false;}
};
$("seeRun").onclick=()=>{showRun(lastQuestionRun);location.hash="experiment";};
async function historyList() {
  const runs=await api("/results");
  $("past").replaceChildren();
  if (!runs.length) $("past").append(element("p","No comparisons yet. Start with the default settings."));
  for (const r of runs) {
    const btn=element("button",null,"pastRun");
    btn.append(element("b","Run #"+r.id),element("span",r.budget_kb+" kB · "+r.steps+" steps · Seed "+r.seed),
      element("span","Adaptive outage "+pct(r.outage_rate)),element("small",new Date(r.created).toLocaleString()));
    btn.onclick=async()=>{
      try {showRun(await api("/results/"+r.id));location.hash="experiment";}
      catch(e){showError(e);}
    };
    $("past").append(btn);
  }
}
drawWave();
window.onhashchange=()=>route().catch(showError);
route().catch(showError);
library().catch(showError);
