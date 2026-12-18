// Compiles data/words-input.txt -> data/worddata3.js (one line per entry; see the header of that file).
const fs=require("fs"),path=require("path"),R=path.join(__dirname,"..");
const out={},sp=s=>{const i=s.indexOf(":");return[s.slice(0,i).trim(),s.slice(i+1).trim()]};
const L="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";
const step=s=>{s=s.trim();let d=0,b=0;if(s.endsWith("?")){d=1;s=s.slice(0,-1)}if(s.endsWith("!")){b=1;s=s.slice(0,-1)}const[l,f]=sp(s);return d?[l,f,b,1]:b?[l,f,1]:[l,f]};
for(const raw of fs.readFileSync(path.join(R,"data","words-input.txt"),"utf8").split(/\r?\n/)){
 if(!raw.trim()||raw.trim()[0]==="#")continue;
 const[key,node,form,root,chain,bor,url,tip,extra]=raw.split(" | ").map(x=>(x||"").trim());
 const ex=extra?JSON.parse(extra):{};
 const d=out[key]=out[key]||{clusters:{},entries:[]};
 let rl,rf;if(ex.ne){rl="No etymology given";rf=ex.grp||form}else[rl,rf]=sp(root);
 const same=c=>c.lang===rl&&c.form===rf&&!!c.ne===!!ex.ne;
 let letter=Object.keys(d.clusters).find(l=>same(d.clusters[l])&&(!ex.ne||ex.grp||d.clusters[l].node===node));
 if(!letter){letter=[...L].find(l=>!d.clusters[l]);d.clusters[letter]=ex.ne?{lang:rl,form:rf,ne:1,node}:{lang:rl,form:rf}}
 const ch=chain?chain.split(" > ").map(step):[];
 const x={};if(ex.ne)x.ne=1;if(ex.dl)x.dl=1;if(ex.more)x.more=ex.more;
 if(ex.alts){x.alts=ex.alts.map(a=>({root:a.root,chain:(a.chain||[]).map(c=>c.d?[c.l,c.f,c.b?1:0,1]:c.b?[c.l,c.f,1]:[c.l,c.f]),b:a.b?1:0}));x.tag=ex.tag||"disputed"}
 const e=[node,form,letter,ch,+bor||0,[new URL(url).href,tip]];if(Object.keys(x).length)e.push(x);
 d.entries.push(e);
}
for(const d of Object.values(out))for(const l of Object.keys(d.clusters)){if(!d.entries.some(e=>e[2]===l))delete d.clusters[l];else delete d.clusters[l].node}
fs.writeFileSync(path.join(R,"data","worddata3.js"),"// WORDDATA3: generated from data/words-input.txt by tools/import_words.js. Do not edit by hand.\nwindow.WORDDATA3="+JSON.stringify(out,null,0).replace(/\},"/g,'},\n"')+";\n");
console.log("worddata3.js:",Object.keys(out).length,"words,",Object.values(out).reduce((a,d)=>a+d.entries.length,0),"entries");
