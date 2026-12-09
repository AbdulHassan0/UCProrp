"use strict";
// Local simulation only; no backend, network access or persistent storage.
(()=>{
  const source=window.PROCOVERY_TEST_DATA;
  if(!source||source.mode!=="TEST"||source.production_activation!==false||source.rows.length!==1800)throw Error("Invalid TEST bundle");
  let rows=structuredClone(source.rows),views=[];
  const byId=id=>{const row=rows.find(x=>x.group_id===id);if(!row)throw Error("Unknown TEST case");return row};
  const fields=["group_id","segment","tier","amount_cents","ev_cents","status","digest","display_name"];
  function summary(){const counts={};for(const r of rows)counts[r.status]=(counts[r.status]||0)+1;return {mode:"TEST",production_activation:false,total:rows.length,counts,views:structuredClone(views)}}
  function list(q){
    const sort=q.get("sort")==="amount"?"amount_cents":"ev_cents";
    let selected=rows.filter(r=>["segment","status","tier"].every(k=>!q.has(k)||String(r[k])===q.get(k))
      &&(!q.has("min_amount")||r.amount_cents>=Number(q.get("min_amount")))
      &&(!q.has("max_amount")||r.amount_cents<=Number(q.get("max_amount"))));
    selected.sort((a,b)=>b[sort]-a[sort]||a.group_id.localeCompare(b.group_id));
    if(q.has("after_id")){const value=Number(q.get("after_value")),id=q.get("after_id");selected=selected.filter(r=>r[sort]<value||(r[sort]===value&&r.group_id>id))}
    const limit=Math.max(1,Math.min(100,Number(q.get("limit")||50))),more=selected.length>limit;
    selected=selected.slice(0,limit);const last=selected.at(-1);
    return {mode:"TEST",rows:selected.map(r=>Object.fromEntries(fields.map(k=>[k,r[k]]))),next:more?{after_value:last[sort],after_id:last.group_id}:null};
  }
  function action(d){
    if(d.action==="seed_TEST"){rows=structuredClone(source.rows);views=[];return {mode:"TEST",inserted:1800}}
    if(d.action==="save_view"){if(!/^TEST-[A-Za-z0-9 _-]{1,40}$/.test(d.name))throw Error("Use a TEST-prefixed view name");views=views.filter(v=>v.name!==d.name);views.push({name:d.name,filters:structuredClone(d.filters)});return {mode:"TEST",saved:true}}
    if(d.action==="review"){
      if(d.confirmed!==true||!["approve","reject"].includes(d.decision)||!Array.isArray(d.items)||d.items.length<1||d.items.length>50)throw Error("Explicit TEST review required");
      const selected=d.items.map(x=>{const r=byId(x.group_id);if(r.status!=="pending"||!r.digest||r.digest!==x.digest)throw Error("Draft changed or not pending");return r});
      if(new Set(selected.map(r=>r.group_id)).size!==selected.length)throw Error("Duplicate TEST review");
      for(const r of selected){r.status=d.decision==="approve"?"approved_TEST":"rejected_TEST";r.timeline.push({action:r.status,created_at:"TEST in-memory simulation"});r.next_action="TEST decision simulated; delivery disabled"}
      return {mode:"TEST",recorded:selected.length,delivery_allowed:false};
    }
    throw Error("Unsupported TEST action");
  }
  window.demoApi=async(path,data)=>{
    const u=new URL(path,"https://demo.test");
    if(u.origin!=="https://demo.test")throw Error("External access disabled");
    if(data!==undefined){if(u.pathname!=="/api/phase2/action")throw Error("Unsupported TEST action");return action(data)}
    if(u.pathname==="/api/phase2/summary")return summary();
    if(u.pathname==="/api/phase2/leads")return list(u.searchParams);
    if(u.pathname==="/api/phase2/case")return structuredClone(byId(u.searchParams.get("id")));
    throw Error("Unsupported TEST route");
  };
})();
