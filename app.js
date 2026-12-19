const $ = id => document.getElementById(id);
let masterItems = [], batchResults = [], running = false, completedMode = "";
const notifyStatus = message => $("statusToast").textContent = message;
const esc = value => String(value ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
async function api(path, payload) {
  const response = await fetch("/api/"+path, payload === undefined ? {} : {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || response.status);
  return data;
}
function switchSlide(n) {
  for (const i of [1,2]) {
    $("slide"+i).classList.toggle("hidden",i!==n);
    $("btnSlide"+i).style.backgroundColor = i===n?"#1b4332":"#e6f3ea";
    $("btnSlide"+i).style.color = i===n?"white":"#1b4332";
  }
}
function renderRawTable() {
  $("rawTableBody").innerHTML=masterItems.map(r=>"<tr>"+[r.idx,r.hospitalCode,r.category,r.preprocessed? r.cleanedName+" ← "+r.rawName:r.rawName,r.maker+" · "+r.importer,r.price,r.preprocessed?"정제됨":"원본"].map(v=>"<td class='p-2'>"+esc(v)+"</td>").join("")+"</tr>").join("");
  const n=masterItems.filter(r=>r.preprocessed).length;
  $("statTotalRows").textContent=masterItems.length+" 건";
  $("statCleanedCount").textContent=n+" / "+masterItems.length;
  $("statPrepStatus").textContent=n?"정제 완료":"Raw (정제 대기)";
  $("prepBadge").textContent=n?"정규화 적용됨":"원본 텍스트";
  $("statCategories").textContent=new Set(masterItems.map(r=>r.category).filter(Boolean)).size+"개";
}
function download(name, rows) {
  const csv="\uFEFF"+rows.map(r=>r.map(x=>{let s=String(x??""); if (/^[=+@-]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"'}).join(",")).join("\r\n");
  const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
  const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function loadSampleMasterData(){
  download("hospital_template.csv",[["병원품목코드","분류군","품목명","제조사","수입처","상한가","정답수가코드","규격","재질"]]);
}
function resetBatch(){
  batchResults=[];completedMode="";renderBatchTable();
}
async function handleFileUpload(event){
  const file=event.target.files[0];if(!file||running)return;
  running=true;notifyStatus("파일 읽는 중...");
  try{
    if(file.size>10000000)throw Error("최대 10 MB");
    const bytes=new Uint8Array(await file.arrayBuffer());
    const hex=Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join("");
    masterItems=(await api("upload",{name:file.name,hex})).rows;
    resetBatch();renderRawTable();
    $("uploadedFileName").textContent=file.name+" ("+masterItems.length+"건)";
    notifyStatus("업로드 완료");
  }catch(e){notifyStatus(e.message)}finally{running=false;event.target.value=""}
}
async function runPreprocessing(){
  if(running||!masterItems.length)return notifyStatus("파일을 먼저 업로드하세요.");
  running=true;
  try{masterItems=(await api("preprocess",{rows:masterItems})).rows;resetBatch();renderRawTable();notifyStatus("기본 문자 정규화 완료");}
  catch(e){notifyStatus(e.message)}finally{running=false}
}
function fillSampleManualInput(){
  const r=masterItems[0];if(!r)return notifyStatus("파일을 먼저 업로드하세요.");
  for(const [id,key] of Object.entries({mItemName:"rawName",mHospitalCode:"hospitalCode",mMaker:"maker",mImporter:"importer",mPrice:"price",mSpec:"spec",mMaterial:"material",mUnit:"unit",mCategory:"category"}))$(id).value=r[key]??"";
}
async function runManualMatching(){
  if(running)return;running=true;
  $("candidateEvidence").innerHTML="";
  ["manualMatchedCode","manualMatchedName","manualScoreBadge","manualMatchedSub"].forEach(id=>$(id).textContent="—");
  try{
    notifyStatus("조회 중...");
    const r=await api("search",{mode:$("matchingModeSelect").value,rawName:$("mItemName").value,hospitalCode:$("mHospitalCode").value,maker:$("mMaker").value,importer:$("mImporter").value,price:$("mPrice").value,spec:$("mSpec").value,material:$("mMaterial").value,unit:$("mUnit").value,category:$("mCategory").value});
    const first=r.results[0];
    $("candidateEvidence").innerHTML=r.results.map((c,i)=> "<div class='border rounded-lg p-2 text-xs'><b>Top-"+(i+1)+" "+esc(c.code)+" · "+esc(c.name)+"</b><div>"+Object.entries(c.comparison||{}).map(([k,v])=>esc(k)+" : "+esc(({match:"일치",different:"불일치",unknown:"미확인"})[v.status]||v.status)+" ("+esc(v.input)+" / "+esc(v.reference)+")").join("<br>")+"</div><div>"+(c.category_path||[]).map(x=>esc(x.code)+" "+esc(x.label)).join(" → ")+"</div><div>"+esc(c.source?.file)+" / "+esc(c.source?.sheet)+" / "+esc(c.source?.row)+"</div></div>").join("");
    $("manualMatchedCode").textContent=first?.code??"검색 결과 없음";
    $("manualMatchedName").textContent=first?.name??"";
    $("manualScoreBadge").textContent=first?.score==null?"Top-1":String(first.score);
    $("manualMatchedSub").textContent=r.backend+" · "+r.results.map((c,i)=>"Top-"+(i+1)+" "+c.code).join(" / ");
    notifyStatus("조회 완료");
  }catch(e){notifyStatus(e.message);$("manualMatchedSub").textContent=e.message}finally{running=false}
}
function renderBatchTable(){
  $("batchTableBody").innerHTML=batchResults.map(r=>"<tr>"+[r.no,r.hospitalCode,r.itemName,r.gtCode||"—",r.top1||"—",r.top3List||"—",r.error?"Error":!r.gtCode?"미평가":r.rank?"Top-"+r.rank:"Miss"].map(v=>"<td class='p-2'>"+esc(v)+"</td>").join("")+"</tr>").join("");
  $("batchRowCountBadge").textContent="표시: "+batchResults.length+"행";
  const eligible=batchResults.filter(r=>r.gtCode);
  const n=eligible.length;
  for(const [id,fn] of [["metricTop1",r=>+(r.rank===1)],["metricTop3",r=>+(r.rank>0)],["metricMrr3",r=>r.rank?1/r.rank:0]]){
    const avg=n?eligible.reduce((s,r)=>s+fn(r),0)/n:null;
    $(id).textContent=avg==null?"—":id==="metricMrr3"?avg.toFixed(4):(avg*100).toFixed(2)+"%";
  }
  $("batchTableTitle").textContent="매칭 결과 · "+({semantic:"품명 기반 매칭",attribute:"속성 기반 매칭",ontology:"온톨로지 기반 매칭"}[completedMode]||"대기")+" · 평가 "+n+"/"+masterItems.length+"건 · 오류 "+batchResults.filter(r=>r.error).length+"건";
}
async function runBatchMatching(){
  if(running||!masterItems.length)return notifyStatus("파일을 먼저 업로드하세요.");
  running=true;resetBatch();
  const mode=$("matchingModeSelect").value;completedMode=mode;
  try{
    const status=await api("status");
    if(!status[mode])throw Error(mode+" backend not configured");
    for(const item of masterItems){
      const row={no:item.idx,hospitalCode:item.hospitalCode,itemName:item.cleanedName||item.rawName,gtCode:item.gtCode,top1:"",top3List:"",rank:0,error:""};
      try{
        const {gtCode,...input}=item;
        const result=await api("search",{...input,mode});
        const codes=result.results.map(r=>r.code);
        row.top1=codes[0]||"";row.top3List=codes.join(", ");
        row.rank=item.gtCode?codes.indexOf(item.gtCode.trim())+1:0;
      }catch(e){row.error=e.message}
      batchResults.push(row);renderBatchTable();
      notifyStatus(batchResults.length+" / "+masterItems.length+" 처리");
    }
    notifyStatus("처리 완료 · 오류 "+batchResults.filter(r=>r.error).length+"건");
  }catch(e){notifyStatus(e.message)}finally{running=false}
}
function exportMatchingCsv(){
  if(running||!batchResults.length)return notifyStatus("매칭 결과가 없습니다.");
  download("hira_"+completedMode+".csv",[["No","병원코드","품목명","정답수가코드","Top1","Top3","Rank","Error"],...batchResults.map(r=>[r.no,r.hospitalCode,r.itemName,r.gtCode,r.top1,r.top3List,r.gtCode&&!r.error?r.rank:"",r.error])]);
}
renderRawTable();renderBatchTable();
api("status").then(s=>notifyStatus("데이터 출처 · "+s.source)).catch(e=>notifyStatus(e.message));
