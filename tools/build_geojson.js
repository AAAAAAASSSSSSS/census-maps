// Writes map.geojson: every polygon of the app, one Feature per polygon.
// properties = { name: dialect/language name, description: "dispersed" | "" }  (nothing else)
// Run:  node tools/build_geojson.js    (tools/bundle.py runs it for you, so the file is rebuilt every time you add polygons)
const vm=require("vm"),fs=require("fs"),path=require("path");const root=path.join(__dirname,"..");
const ctx={};ctx.window=ctx;vm.createContext(ctx);
for(const f of["tree","native","areas","edits","edits2","edits3"])vm.runInContext(fs.readFileSync(path.join(root,"data",f+".js"),"utf8"),ctx);
const E3=[ctx.EDITS,ctx.EDITS2,ctx.EDITS3].map(x=>x||{}),ED={};["remove","add"].forEach(k=>ED[k]=E3.flatMap(e=>e[k]||[]));["rename","parent","flags","note"].forEach(k=>ED[k]=Object.assign({},...E3.map(e=>e[k]||{})));
const rows=ctx.TREE.filter(t=>!ED.remove.includes(t[0])).map(t=>t.slice()).concat(ED.add.map(t=>t.slice())),RB={};rows.forEach(t=>RB[t[0]]=t);
for(const[k,i]of[["rename",1],["parent",2],["flags",3]])Object.entries(ED[k]).forEach(([id,v])=>RB[id]&&(RB[id][i]=v));
const N={};rows.forEach(([id,name,p,f])=>N[id]={id,name,p,f});
const anc=n=>{const o=[];while(N[n.p]){n=N[n.p];o.push(n)}return o};
const disp=n=>n.f.includes("s")||anc(n).some(x=>x.f.includes("s"));   // dialects of a dispersed language are dispersed too
const ring=r=>{const o=[];for(let i=0;i<r.length;i+=2)o.push([r[i],r[i+1]]);const f=o[0],l=o[o.length-1];if(f[0]!==l[0]||f[1]!==l[1])o.push([f[0],f[1]]);return o};   // AREAS rings are flat lng,lat
const feats=[],dp=ctx.DISPP||{};
const add=(name,po,d)=>feats.push({type:"Feature",properties:{name,description:d?"dispersed":""},geometry:{type:"Polygon",coordinates:po.map(ring)}});
Object.keys(ctx.AREAS).forEach(id=>{const n=N[id];if(!n)return;(ctx.AREAS[id]||[]).forEach((po,k)=>add(n.name,po,disp(n)||(dp[id]||[]).includes(k)))});
(ctx.MIXED||[]).forEach(m=>{const ns=m.ids.map(id=>N[id]).filter(Boolean);if(!ns.length)return;m.area.forEach(po=>add(ns.map(n=>n.name).sort().join(" + "),po,ns.some(disp)))});   // zones shared by several dialects
fs.writeFileSync(path.join(root,"map.geojson"),JSON.stringify({type:"FeatureCollection",features:feats}));console.log("map.geojson: "+feats.length+" polygons");
