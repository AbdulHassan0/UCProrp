"use strict";
(()=>{
const $=id=>document.getElementById(id), el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}, fmt=n=>n.toLocaleString("en-US"), money=n=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(n/100), words=s=>s.replaceAll("_"," "), pcent=n=>(100*n).toFixed(1)+"%", round=n=>Math.sign(n)*Math.round(Math.abs(n)+1e-8);
const routes=["today","leads","case","review","roster","score","explorer","pipeline","compliance","settings"], source=window.SPRINT5_TEST;
const state={rows:[],ranked:[],visible:[],page:0,reviewPage:0,selected:null,reviewSelected:null,route:"today",decisions:new Map(),walk:new Map(),packet:new Map(),manualEvidence:new Map(),roster:[],response:1,approval:1};
function badge(s){const b=el("span",s,"badge");b.dataset.state=s;return b}
function button(text,fn){const b=el("button",text);b.type="button";b.addEventListener("click",fn);return b}
function metrics(node,entries){node.replaceChildren(...entries.map(([label,value])=>{const n=el("div",undefined,"metric");n.append(el("span",label),el("strong",value));return n}))}
function status(r){const c=r.contact;if(state.manualEvidence.get(r.group_id)?.size&&c.route==="verified_draft_queue")return "review";if(c.route==="verified_draft_queue")return "verified";if(c.route==="owner_intake")return "consent-only";if(c.route==="human_review")return "review";return c.route==="abstain"?"abstain":"blocked"}
function calc(r){const m=r.model,config=source.assumptions.segments[r.segment],c=Number(m.contact_probability),response=Math.min(1,Number(m.response_probability)*state.response),approval=Math.min(1,Number(m.approval_probability)*state.approval),gross=r.amount_cents*Number(source.assumptions.fee_rate)*c*response*approval,research=config.research_cents,outreach=c*config.outreach_cents,support=c*response*config.support_cents;
return {c,response,approval,gross,research,outreach,support,ev:round(gross-research-outreach-support),raw:gross-research-outreach-support}}
function rerank(){const eligible=[],held=[];for(const r of state.rows){r.result=calc(r);(r.model.eligible_for_ranking?eligible:held).push(r)}eligible.sort((a,b)=>b.result.ev-a.result.ev||(b.model.v2_max??-1)-(a.model.v2_max??-1)||a.group_id.localeCompare(b.group_id));held.sort((a,b)=>a.group_id.localeCompare(b.group_id));eligible.forEach((r,i)=>{r.rank=i+1;r.tier="ABCD"[Math.min(3,Math.floor(i*4/eligible.length))]});held.forEach(r=>{r.rank=null;r.tier="Held"});state.ranked=eligible.concat(held)}
function filters(){const floor=Number($("minValue").value||0);if(!Number.isFinite(floor)||floor<0||floor>1e9){$("leadCount").textContent="Enter a valid minimum between zero and one billion dollars.";return []}return state.ranked.filter(r=>(!$("segment").value||r.segment===$("segment").value)&&r.amount_cents>=floor*100&&(!$("contactFilter").value||status(r)===$("contactFilter").value)&&(!$("tierFilter").value||r.tier===$("tierFilter").value))}
function leads(){state.visible=filters();const total=state.visible.length,last=Math.max(0,Math.ceil(total/25)-1);state.page=Math.max(0,Math.min(last,state.page));$("leadCount").textContent=fmt(total)+" TEST groups · eligible EV rank, then held";$("leadRows").replaceChildren();for(const r of state.visible.slice(state.page*25,state.page*25+25)){const tr=el("tr");tr.dataset.group=r.group_id;tr.dataset.ev=String(r.result.ev);tr.dataset.rank=String(r.rank??"held");const a=el("td");a.append(button(r.display_name,()=>openCase(r.group_id)));tr.append(a,el("td",words(r.segment)),el("td",money(r.amount_cents)),el("td",r.rank===null?"Held":money(r.result.ev)));for(const v of [r.tier,status(r)]){const td=el("td");td.append(badge(v));tr.append(td)}$("leadRows").append(tr)}$("leadEmpty").hidden=total!==0;$("pageLabel").textContent="Page "+(state.page+1)+" of "+(last+1);$("prevPage").disabled=state.page===0;$("nextPage").disabled=state.page===last}
function current(){return state.rows.find(r=>r.group_id===state.selected)}
function openCase(id){if(!state.rows.some(r=>r.group_id===id))return;state.selected=id;$("evidenceURL").value=$("evidenceMailbox").value="";$("evidenceStatus").textContent="";go("case")}
function navigate(delta){const list=state.visible;if(!list.length){notify("No matching leads. Clear a filter to navigate.");return}let i=list.findIndex(r=>r.group_id===state.selected);i=i<0?(delta>0?0:list.length-1):Math.max(0,Math.min(list.length-1,i+delta));openCase(list[i].group_id)}
function engineStages(r){const c=r.contact,reg=c.evidence.filter(e=>["registry","reviewed_roster"].includes(e.kind)),site=c.evidence.filter(e=>e.kind==="company_site"),consent=c.evidence.filter(e=>e.kind==="owner_consent"),s=status(r),individual=r.segment==="individual";
const item=(label,state,reason,evidence)=>({label,state,reason,evidence});
return [
item("1 · Entity",individual?"consent-only":reg.length===1&&reg[0].kind==="registry"?"verified":reg.length?"review":"abstain",individual?"No external personal identity search.":reg.length===1&&reg[0].kind==="registry"?"One simulated registry match.":"Entity match needs independent evidence.",individual?consent:reg),
item("2 · Authority",individual?"consent-only":c.authority_recorded?"verified":"review",individual?"Owner-led intake only.":c.authority_recorded?"Simulated authority record present; not legal authorization.":"Authority not established.",individual?consent:reg),
item("3 · Channels",individual?"consent-only":site.length?"review":"abstain",individual?"No third-party contact channel.":site.length?"Simulated official-site channel candidate.":"No official site channel evidence.",individual?consent:site),
item("4 · Verification",s==="verified"?"verified":individual?"consent-only":s==="review"?"review":"abstain",s==="verified"?"Two independent TEST publishers and matching entity.":individual?"Consent fixture only.":"Independent verification incomplete.",individual?consent:reg.concat(site)),
item("5 · Routing",r.status==="blocked"?"blocked":s,r.status==="blocked"?"Hard eligibility or draft checks prevent action.":s==="verified"?"TEST draft review only; delivery disabled.":s==="consent-only"?"Owner-led consent intake; no delivery.":"Evidence review or abstention.",c.evidence)]}
function stageViews(r){
    const stages=engineStages(r),items=[...(state.manualEvidence.get(r.group_id)||new Map()).values()];
    if(!items.length)return stages;
    const supplemental=items.map(x=>({kind:x.kind,url:x.url,observed_at:x.date,confidence:null}));
    const add=(i,entries)=>{if(!entries.length)return;stages[i].evidence=stages[i].evidence.concat(entries);if(!["blocked","consent-only"].includes(stages[i].state))stages[i].state="review";stages[i].reason+=" Operator-recorded TEST evidence pending independent review."};
    add(0,supplemental.filter(x=>x.kind==="sos"));add(1,supplemental.filter(x=>x.kind==="sos"));add(2,supplemental.filter(x=>x.kind==="website"||x.kind==="mailbox"));add(3,supplemental);add(4,supplemental);
    return stages;
}
function renderStages(node,r){node.replaceChildren(...stageViews(r).map(x=>{const d=el("div",undefined,"stage"),head=el("div",undefined,"stagehead");head.append(el("strong",x.label),badge(x.state));d.append(head,el("p",x.reason));const conf=x.evidence.length&&x.evidence.every(e=>e.confidence!==null)?Math.min(...x.evidence.map(e=>Number(e.confidence))):null;d.append(el("small",conf===null?"Confidence: unmeasured / no source":"Minimum TEST evidence confidence: "+pcent(conf)));for(const e of x.evidence)d.append(el("small",words(e.kind)+" · "+e.url+" · "+e.observed_at.slice(0,10)));return d}))}
function waterfall(r){
const x=r.result,entries=[["Expected fee",x.gross],["Research",-x.research],["Expected outreach",-x.outreach],["Expected support",-x.support],["Net EV",x.raw]];
let running=0;const bars=entries.map(([label,value],i)=>{const start=i===4?0:running,end=i===4?value:running+value;if(i!==4)running=end;return {label,value,start,end}});
const lo=Math.min(0,...bars.flatMap(b=>[b.start,b.end])),hi=Math.max(1,...bars.flatMap(b=>[b.start,b.end])),span=hi-lo,ns="http://www.w3.org/2000/svg";
$("waterfall").replaceChildren(...bars.map(b=>{const line=el("div",undefined,"waterrow"),svg=document.createElementNS(ns,"svg"),zero=document.createElementNS(ns,"line"),rect=document.createElementNS(ns,"rect");svg.setAttribute("viewBox","0 0 200 16");svg.setAttribute("role","img");svg.setAttribute("aria-label",b.label+" "+money(round(b.value)));const px=v=>200*(v-lo)/span;zero.setAttribute("x1",px(0));zero.setAttribute("x2",px(0));zero.setAttribute("y1","0");zero.setAttribute("y2","16");zero.setAttribute("class","zero");rect.setAttribute("x",px(Math.min(b.start,b.end)));rect.setAttribute("y","2");rect.setAttribute("width",Math.max(0,Math.abs(px(b.end)-px(b.start))));rect.setAttribute("height","12");rect.setAttribute("rx","2");rect.setAttribute("class",b.label==="Net EV"?"net":b.value<0?"deduct":"gain");svg.append(zero,rect);line.append(el("span",b.label),svg,el("strong",money(round(b.value))));return line}));$("waterfall").append(el("p","Running balance; net calculated before rounding.","subtle"))
}
function canApprove(r){return r&&!(state.manualEvidence.get(r.group_id)?.size)&&r.status==="pending"&&r.model.eligible_for_ranking&&r.result.ev>0&&status(r)==="verified"&&r.digest&&Object.values(r.checks).every(Boolean)}
function reviewDraft(decision){const r=current();if(!r||r.status!=="pending"||!r.digest||(decision==="approve"&&!canApprove(r))){notify("Draft cannot be approved or rejected in this state.");return}if(!window.confirm("Record "+decision+" for this exact TEST draft? No activity occurs."))return;r.status=decision==="approve"?"approved_TEST":"rejected_TEST";notify("TEST draft decision recorded. Delivery remains disabled.");refresh()}
function renderCase(){const r=current();$("caseBody").hidden=!r;$("caseEmpty").hidden=!!r;$("prevLead").disabled=!state.visible.length;$("nextLead").disabled=!state.visible.length;if(!r){$("caseTitle").textContent="Select a TEST lead";return}
$("caseTitle").textContent=r.display_name;$("caseSubtitle").textContent=r.group_id+" · "+words(r.segment)+" · "+(r.rank===null?"Held":"Rank "+fmt(r.rank)+" / Tier "+r.tier);
metrics($("caseMetrics"),[[r.group_id.startsWith("TEST-IMPORT-")?"Listed cash (unverified)":"Cash lower bound",money(r.amount_cents)],["Modeled net EV",money(r.result.ev)],["v2 max",String(r.model.v2_max??"N/A")],["Contact status",status(r)]]);
$("reason").textContent=(r.rank===null?"Not eligible for ranking; hard holds remain. ":"Eligible in this synthetic model. ")+ "Contact "+pcent(r.result.c)+", response given contact "+pcent(r.result.response)+", approval given response "+pcent(r.result.approval)+". "+r.model.reason_codes.map(words).join("; ");
$("factors").textContent="Largest modeled factors: "+(r.model.top_factors.map(f=>words(f.factor)+" × "+f.multiplier).join(" · ")||"none");waterfall(r);renderStages($("stages"),r);
$("caseProperties").replaceChildren(...r.properties.map(p=>el("p",p.property_id+" · "+(p.current_cash_cents===null?"unknown cash":money(p.current_cash_cents))+" · v2 "+(p.v2_score??"N/A"))));const checks=["Inspect fictional listing","Review evidence and hard holds","Review exact TEST draft","Record local decision only"];let done=state.walk.get(r.group_id)||new Set();state.walk.set(r.group_id,done);
$("walkthrough").replaceChildren(...checks.map((s,i)=>{const label=el("label"),cb=el("input");cb.type="checkbox";cb.checked=done.has(i);cb.addEventListener("change",()=>{cb.checked?done.add(i):done.delete(i)});label.append(cb,document.createTextNode(" "+s));return label}));$("draft").textContent=r.draft||"No draft: held or consent-only.";$("draftDiff").textContent=r.diff||"No draft difference.";$("approve").disabled=!canApprove(r);$("reject").disabled=r.status!=="pending"||!r.digest;$("draftState").textContent=words(r.status)+" · no message will be sent";$("reviewCase").disabled=!isReview(r);renderEvidence(r);renderPacket(r)}
function isReview(r){return ["review","abstain"].includes(status(r))||Boolean(state.manualEvidence.get(r.group_id)?.size)}
function reviewRows(){return state.ranked.filter(r=>{if(!isReview(r))return false;const d=state.decisions.get(r.group_id)||"open",f=$("reviewFilter").value;return f==="all"||(f==="open"?["open","needs-more-evidence"].includes(d):f===d)})}
function openReview(id){state.reviewSelected=id;go("review")}
function reviews(){const rows=reviewRows(),last=Math.max(0,Math.ceil(rows.length/15)-1);state.reviewPage=Math.min(last,Math.max(0,state.reviewPage));$("reviewCount").textContent=fmt(rows.length)+" ambiguous or abstained TEST groups";$("reviewPage").textContent="Page "+(state.reviewPage+1)+" of "+(last+1);$("reviewPrev").disabled=state.reviewPage===0;$("reviewNext").disabled=state.reviewPage===last;$("reviewList").replaceChildren(...rows.slice(state.reviewPage*15,state.reviewPage*15+15).map(r=>{const d=el("div",undefined,"reviewrow");d.append(button(r.display_name+" · "+words(r.segment),()=>{state.reviewSelected=r.group_id;reviews()}),badge(status(r)),el("span",state.decisions.get(r.group_id)||"open"));return d}));if(!rows.length)$("reviewList").append(el("p","No cases match this review state. Change the filter.","empty"));const r=state.rows.find(x=>x.group_id===state.reviewSelected&&isReview(x));$("reviewDetail").hidden=!r;if(r){$("reviewTitle").textContent=r.display_name+" · "+(state.decisions.get(r.group_id)||"open");renderStages($("reviewEvidence"),r)}}
function decide(d){const r=state.rows.find(x=>x.group_id===state.reviewSelected&&isReview(x));if(!r)return;state.decisions.set(r.group_id,d);notify("Local assessment saved. Contact verification and eligibility unchanged.");reviews();pipeline()}
function explorer(){const f=Number($("floor").value);if($("floor").value===""||!Number.isFinite(f)||f<0||f>1e9){$("floorNote").textContent="Enter a valid floor between zero and one billion dollars.";$("bounds").replaceChildren();$("bands").replaceChildren();return}let lo=0,hi=0;const rows=source.historical_bands.map(b=>{const full=f<=b.min_usd,none=b.max_exclusive_usd!==null&&f>=b.max_exclusive_usd;if(full)lo+=b.count;if(!none)hi+=b.count;const tr=el("tr");tr.append(el("td",money(b.min_usd*100)+" – "+(b.max_exclusive_usd===null?"and above":"under "+money(b.max_exclusive_usd*100))),el("td",fmt(b.count)),el("td",money(b.display_cash_usd*100)),el("td",full?"Entire band":none?"Below floor":"Straddles floor"));return tr});$("bands").replaceChildren(...rows);metrics($("bounds"),[["Definitely at/above floor",fmt(lo)],["At most at/above floor",fmt(hi)],["Owner-group count","Unknown"]]);$("floorNote").textContent="Floor "+money(round(f*100))+" · "+($("preset").value==="custom"?"custom assumption":words($("preset").value)+" base screening assumption")+". No segment-specific count inferred."}
function pipeline(){const counts={};for(const r of state.rows)counts[r.status]=(counts[r.status]||0)+1;metrics($("pipelineCounts"),[...Object.entries(counts).map(([k,v])=>[words(k),fmt(v)]),["Local contact assessments",fmt(state.decisions.size)]])}
function today(){metrics($("metrics"),[["TEST owner groups",fmt(state.rows.length)],["Eligible ranked",fmt(state.ranked.filter(r=>r.rank!==null).length)],["Evidence review",fmt(reviewRows().length)],["Real activity","Disabled"]]);$("priority").replaceChildren(...state.ranked.filter(r=>r.rank!==null).slice(0,5).map(r=>{const d=el("div",undefined,"priorityrow");d.append(button(r.display_name+" · "+words(r.segment),()=>openCase(r.group_id)),badge(r.tier),el("strong",money(r.result.ev)));return d}))}
function notify(s){$("toast").textContent=s}
function refresh(){rerank();leads();today();renderCase();reviews();explorer();pipeline()}
function go(route){if(!routes.includes(route))route="today";state.route=route;history.replaceState(null,"","#"+route);for(const s of routes)$(s).hidden=s!==route;for(const b of $("nav").querySelectorAll("button"))b.setAttribute("aria-current",b.dataset.route===route?"page":"false");if(route==="case")renderCase();if(route==="review")reviews();if(route==="roster")renderRoster()}
function resetAssumptions(){state.response=state.approval=1;$("response").value=$("approval").value="100";$("responseOut").textContent=$("approvalOut").textContent="100%";state.page=0;refresh()}
function resetFilters(){for(const id of ["segment","contactFilter","tierFilter"])$(id).value="";$("minValue").value="0";state.page=0;leads()}

function restoreDataset(rows){state.rows=structuredClone(rows);state.selected=null;state.reviewSelected=null;state.decisions.clear();state.walk.clear();state.packet.clear();state.manualEvidence.clear();state.page=0;state.reviewPage=0;resetFilters();resetAssumptions();go("leads")}
function canonical(v){if(Array.isArray(v))return v.map(canonical);if(v&&typeof v==="object")return Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])]));return v}
function importMatches(d){
    $("realNotice").hidden=true;
    if(!d||typeof d!=="object"||Array.isArray(d))throw Error("Expected matcher JSON object.");
    if(d.label!=="TEST"||d.source!=="TEST synthetic reviewed business matches"){
        $("realNotice").hidden=false;
        restoreDataset(source.rows);
        $("importStatus").textContent="Non-TEST file refused. Real-data gate CLOSED; no records retained.";
        return;
    }
    if(d.version!=="procovery-reviewed-business-list-v1")throw Error("Unsupported matcher version.");
    if(JSON.stringify(canonical(d))!==JSON.stringify(canonical(source.reviewed_sample)))throw Error("Only the exact fixed TEST matcher output is accepted; missing, unexpected or nonconforming fields refused.");
    const groups=new Map();
    for(const p of d.claims){const k=JSON.stringify([p.name,p.city,p.state]);if(!groups.has(k))groups.set(k,[]);groups.get(k).push(p)}
    const segment={small:"small_business",large:"large_business",unknown:"unknown",agency:"institutional"};
    const rows=[...groups.values()].map((ps,i)=>{
        const p=ps[0],s=segment[p.size],a=source.assumptions.segments[s],amount=ps.reduce((n,x)=>n+x.cents,0);
        return {group_id:"TEST-IMPORT-"+String(i+1).padStart(4,"0"),display_name:p.name,segment:s,amount_cents:amount,status:"blocked",draft:"",digest:"",diff:"",checks:{},
            model:{fee_rate:source.assumptions.fee_rate,contact_probability:"0",response_probability:a.response,approval_probability:a.approved,eligible_for_ranking:false,v2_max:10,tier:null,reason_codes:["MATCH_ONLY_PUBLICATION_POSSESSION_AND_CHANNEL_UNVERIFIED"],top_factors:[],ev_cents:-a.research_cents,expected_fee_cents:0,expected_cost_cents:a.research_cents},
            properties:ps.map(x=>({property_id:"TEST-IMPORT-P-"+x.id,current_cash_cents:x.cents,v2_score:x.score})),
            contact:{route:"human_review",authority_recorded:false,entity_status:"unknown",reason_codes:["MATCH_NOT_AUTHORITY"],evidence:[{kind:"reviewed_roster",url:p.entity_source,observed_at:p.reviewed_on,confidence:null}]}};
    });
    restoreDataset(rows);$("importStatus").textContent="Loaded "+rows.length+" TEST owner groups / "+d.claims.length+" TEST properties in memory. All held: matching is not eligibility.";notify("TEST matches loaded; no file upload.");
}
async function readReviewed(){const input=$("reviewedFile"),file=input.files[0];if(!file)return;try{if(file.size>5*1024*1024)throw Error("File exceeds 5 MB.");let d;try{d=JSON.parse(await file.text())}catch{throw Error("Invalid JSON.")}importMatches(d)}catch(e){$("importStatus").textContent=e.message;notify("Import rejected; no new records retained.")}finally{input.value=""}}

const packetItems=["Check official listing and property identifier (TEST rehearsal)","Confirm owner identity / legal entity documentation","Confirm authority of authorized representative, if applicable","Gather proof of entitlement and requested address documentation","Obtain applicable owner signature (required; do not upload it here)","Review complete packet against official requirements"];
function todayISO(){return new Date().toISOString().slice(0,10)}
function testURL(value){
    if(value.length>160)throw Error("Use a short fictional evidence URL.");
    let u;try{u=new URL(value)}catch{throw Error("Use a clean HTTPS TEST evidence URL.")}
    if(u.protocol!=="https:"||u.username||u.password||u.search||u.hash||u.port||!["example.com","example.org","example.net"].includes(u.hostname)&&!u.hostname.endsWith(".test")||!/^\/[A-Za-z0-9/_-]*$/.test(u.pathname))throw Error("Only clean reserved TEST source URLs are allowed.");
    return u.href;
}
function dateOK(v){const d=new Date(v+"T00:00:00Z"),now=new Date(todayISO()+"T00:00:00Z");return /^\d{4}-\d{2}-\d{2}$/.test(v)&&Number.isFinite(+d)&&d.toISOString().slice(0,10)===v&&d<=now&&now-d<=90*86400000}
function downloadText(name,text,type){
    const url=URL.createObjectURL(new Blob([text],{type})),a=el("a");a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function renderRoster(){
    $("rosterRows").replaceChildren(...state.roster.map((x,i)=>{const d=el("div",undefined,"reviewrow");d.append(el("span",x.record.name+" · "+x.entity_id+" · "+x.verifier+" · "+x.record.reviewed_on),button("Remove",()=>{state.roster.splice(i,1);renderRoster()}));return d}));
    if(!state.roster.length)$("rosterRows").append(el("p","No TEST businesses yet. Fill the example or add a fictional reviewed business.","empty"));
    $("exportRoster").disabled=$("exportRosterLog").disabled=state.roster.length===0;
}
function rosterAdd(e){
    e.preventDefault();
    try{
        const nm=$("rosterName").value.trim(),entity=$("rosterEntity").value.trim(),city=$("rosterCity").value.trim(),st=$("rosterState").value.trim(),verifier=$("rosterVerifier").value.trim(),day=$("rosterDate").value;
        if(!/^TEST Owner \d{4}$/.test(nm)||!/^TEST-ENTITY-\d{4}$/.test(entity)||city!=="TEST City"||st!=="CA"||!/^TEST-[A-Z]{2,4}$/.test(verifier)||!dateOK(day)||!$("rosterConfirmed").checked)throw Error("Use numbered TEST identity, TEST City, CA, fictional verifier and a review date within 90 days.");
        const entityURL=testURL($("rosterEntityURL").value),sizeURL=testURL($("rosterSizeURL").value);
        if(new URL(entityURL).hostname===new URL(sizeURL).hostname)throw Error("Use two distinct fictional source hosts for entity and size evidence.");
        if(state.roster.length>=100||state.roster.some(x=>x.entity_id===entity||x.record.name===nm))throw Error("Duplicate TEST entity or roster limit reached.");
        state.roster.push({entity_id:entity,verifier,record:{name:nm,city,state:st,size:"small",entity_source:entityURL,size_source:sizeURL,reviewed_on:day,entity_reviewed:true}});
        $("rosterForm").reset();$("rosterDate").value=todayISO();$("rosterStatus").textContent="TEST review added. No real identity verification occurred.";renderRoster();
    }catch(err){$("rosterStatus").textContent=err.message}
}
function fillRoster(){
    let i=1;while(state.roster.some(x=>x.entity_id==="TEST-ENTITY-"+String(i).padStart(4,"0")))i++;
    const id=String(i).padStart(4,"0");$("rosterName").value="TEST Owner "+id;$("rosterEntity").value="TEST-ENTITY-"+id;$("rosterCity").value="TEST City";$("rosterState").value="CA";$("rosterEntityURL").value="https://example.com/entity/"+id;$("rosterSizeURL").value="https://example.org/size/"+id;$("rosterVerifier").value="TEST-AB";$("rosterDate").value=todayISO();$("rosterConfirmed").checked=true;
}
function renderEvidence(r){
    const items=state.manualEvidence.get(r.group_id)||new Map();
    $("recordedEvidence").replaceChildren(...[...items.values()].map(x=>{const d=el("div",undefined,"stage");d.append(el("strong",words(x.kind)+" · TEST pending review"),el("small",x.url+(x.mailbox?" · "+x.mailbox:"")),button("Remove",()=>{items.delete(x.kind);refresh()}));return d}));
    if(!items.size)$("recordedEvidence").append(el("p","No operator-recorded evidence. Existing synthetic resolver evidence is shown above.","subtle"));
    $("clearEvidence").disabled=!items.size;
    for(const b of ["addEvidence","exportEvidence"])$(b).disabled=!["small_business","large_business","unknown"].includes(r.segment);
    if($("addEvidence").disabled)$("evidenceStatus").textContent="This segment is held or consent-only. Business evidence entry is disabled.";
}
function addEvidence(){
    const r=current();if(!r||!["small_business","large_business","unknown"].includes(r.segment))return;
    try{
        const kind=$("evidenceKind").value,url=testURL($("evidenceURL").value),mailbox=$("evidenceMailbox").value.trim();
        if(!["sos","website","mailbox"].includes(kind))throw Error("Choose a supported TEST evidence type.");
        if(kind==="mailbox"){
            if(!/^(?:info|claims|finance|accounts|support)@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.test$/i.test(mailbox)||mailbox.split("@")[1].toLowerCase()!==new URL(url).hostname)throw Error("Use a fictional role mailbox on the same .test host as its source.");
        }else if(mailbox)throw Error("Only mailbox evidence may include a mailbox.");
        const items=state.manualEvidence.get(r.group_id)||new Map();items.set(kind,{kind,url,mailbox,date:todayISO()});state.manualEvidence.set(r.group_id,items);$("evidenceURL").value=$("evidenceMailbox").value="";refresh();$("evidenceStatus").textContent="TEST evidence recorded; stage review updated. No verification or eligibility upgrade.";
    }catch(err){$("evidenceStatus").textContent=err.message}
}
function exportEvidence(){
    const r=current();if(!r||!["small_business","large_business","unknown"].includes(r.segment))return;
    const stages=stageViews(r),items=[...(state.manualEvidence.get(r.group_id)||new Map()).values()];
    const lines=["PROCOVERY | TEST EVIDENCE SUMMARY","TEST DATA - NOT REAL OWNERS - NO ACTIVITY OCCURS",r.display_name+" · "+r.group_id,"Generated "+todayISO(),"","Five-stage assessment",...stages.map(x=>x.label+" | "+x.state),"","Operator-recorded TEST sources (not verified)",...items.map(x=>x.kind+" | "+x.url+(x.mailbox?" | "+x.mailbox:"")),"","No legal authority, channel verification, eligibility or consent established.","No outreach or claim submission. Independent review required."];
    downloadText("TEST-evidence-summary.txt",lines.join("\n")+"\n","text/plain;charset=utf-8");
}
function renderPacket(r){
    const checked=state.packet.get(r.group_id)||new Set();state.packet.set(r.group_id,checked);
    const update=()=>{$("packetProgress").textContent=checked.size+" of "+packetItems.length+" TEST preparation steps marked. Submission remains manual and unperformed."};
    $("packetList").replaceChildren(...packetItems.map((item,i)=>{const l=el("label",undefined,"checkline"),cb=el("input");cb.type="checkbox";cb.checked=checked.has(i);cb.addEventListener("change",()=>{cb.checked?checked.add(i):checked.delete(i);update()});l.append(cb,document.createTextNode(" "+item));return l}));update();
}
function exportLeads(){
    const n=Number($("topN").value);if(!Number.isInteger(n)||n<1||n>1800){$("exportStatus").textContent="Choose a whole number from 1 to 1800.";return}
    const rows=state.visible.slice(0,n);if(!rows.length){$("exportStatus").textContent="No matching leads to export.";return}
    const quote=x=>{let s=String(x??"");if(/^[=+\-@\t\r]/.test(s)&&typeof x!=="number")s="'"+s;return '"'+s.replaceAll('"','""')+'"'};
    const columns=["data_mode","group_id","display_name","segment","listed_cash_cents","modeled_ev_cents","rank","tier","contact_status","response_multiplier","approval_multiplier"];
    const lines=[columns.join(","),...rows.map(r=>["TEST",r.group_id,r.display_name,r.segment,r.amount_cents,r.rank===null?"":r.result.ev,r.rank??"",r.tier,status(r),state.response,state.approval].map(quote).join(","))];
    downloadText("TEST-top-leads.csv",lines.join("\r\n")+"\r\n","text/csv;charset=utf-8");$("exportStatus").textContent="Downloaded "+rows.length+" TEST rows in filtered rank order.";
}
function init(){if(!source||source.mode!=="TEST"||source.production_activation!==false||source.rows.length!==1800)throw Error("Fixed TEST bundle missing or invalid");if(source.real_import_allowed!==false)throw Error("Unexpected real import configuration");state.rows=structuredClone(source.rows);for(const r of state.rows)if(calc(r).ev!==r.model.ev_cents)throw Error("Scoring projection mismatch");for(const b of document.querySelectorAll("[data-route],[data-go]"))b.addEventListener("click",()=>go(b.dataset.route||b.dataset.go));for(const id of ["segment","minValue","contactFilter","tierFilter"])$(id).addEventListener(id==="minValue"?"input":"change",()=>{state.page=0;leads()});for(const id of ["response","approval"])$(id).addEventListener("input",()=>{state[id]=Number($(id).value)/100;$(id+"Out").textContent=$(id).value+"%";state.page=0;refresh()});$("resetAssume").onclick=resetAssumptions;$("clearFilters").onclick=resetFilters;$("prevPage").onclick=()=>{state.page--;leads()};$("nextPage").onclick=()=>{state.page++;leads()};$("prevLead").onclick=()=>navigate(-1);$("nextLead").onclick=()=>navigate(1);$("approve").onclick=()=>reviewDraft("approve");$("reject").onclick=()=>reviewDraft("reject");$("reviewCase").onclick=()=>{const r=current();if(r&&isReview(r))openReview(r.group_id)};$("reviewFilter").onchange=()=>{state.reviewPage=0;reviews()};$("reviewPrev").onclick=()=>{state.reviewPage--;reviews()};$("reviewNext").onclick=()=>{state.reviewPage++;reviews()};for(const b of document.querySelectorAll("[data-decision]"))b.onclick=()=>decide(b.dataset.decision);$("floor").oninput=()=>{$("preset").value="custom";explorer()};$("preset").onchange=()=>{if($("preset").value!=="custom")$("floor").value=(source.floor_presets_cents[$("preset").value]/100).toFixed(2);explorer()};$("theme").onclick=()=>{const dark=document.documentElement.dataset.theme!=="dark";document.documentElement.dataset.theme=dark?"dark":"light";$("theme").setAttribute("aria-pressed",String(dark));$("theme").textContent=dark?"Light mode":"Dark mode"};$("resetAll").onclick=()=>location.reload();$("exportLeads").onclick=exportLeads;$("rosterForm").onsubmit=rosterAdd;$("rosterExample").onclick=fillRoster;$("rosterDate").value=todayISO();$("clearRoster").onclick=()=>{state.roster=[];renderRoster();$("rosterStatus").textContent="TEST roster cleared."};$("exportRoster").onclick=()=>{if(state.roster.length)downloadText("reviewed-roster.json",JSON.stringify(state.roster.map(x=>x.record),null,2)+"\n","application/json")};$("exportRosterLog").onclick=()=>{if(state.roster.length)downloadText("TEST-roster-review-log.json",JSON.stringify({label:"TEST",entries:state.roster},null,2)+"\n","application/json")};$("addEvidence").onclick=addEvidence;$("exportEvidence").onclick=exportEvidence;$("clearEvidence").onclick=()=>{const r=current();if(r){state.manualEvidence.delete(r.group_id);refresh();$("evidenceStatus").textContent="Recorded TEST evidence cleared."}};window.addEventListener("pagehide",()=>{state.roster=[];state.packet.clear();state.manualEvidence.clear();$("rosterForm").reset();$("evidenceURL").value=$("evidenceMailbox").value="";$("reviewedFile").value=""});$("reviewedFile").onchange=readReviewed;$("loadReviewedTest").onclick=()=>{try{importMatches(structuredClone(source.reviewed_sample))}catch(e){$("importStatus").textContent="TEST sample unavailable."}};$("clearReviewed").onclick=()=>{$("realNotice").hidden=true;restoreDataset(source.rows);$("importStatus").textContent="Returned to fixed TEST workspace."};
document.addEventListener("keydown",e=>{if(e.ctrlKey||e.altKey||e.metaKey||e.repeat||/^(INPUT|SELECT|TEXTAREA|BUTTON|A)$/.test(e.target.tagName)||e.target.isContentEditable)return;if(e.key==="j"){e.preventDefault();navigate(1)}else if(e.key==="k"){e.preventDefault();navigate(-1)}else if(e.key==="a"&&state.route==="case"){e.preventDefault();reviewDraft("approve")}else if(e.key==="r"){e.preventDefault();const r=current();if(r&&isReview(r))openReview(r.group_id);else go("review")}});window.addEventListener("hashchange",()=>go(location.hash.slice(1)));refresh();go(location.hash.slice(1));$("loading").hidden=true}
try{init()}catch(e){$("loading").hidden=true;$("error").hidden=false;$("error").textContent="Unable to load the fixed TEST bundle. Reload the page or obtain a verified bundle."}
})();
