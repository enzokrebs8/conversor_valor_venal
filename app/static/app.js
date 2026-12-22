function parseBR(v){let s=(v||"").replace(/R\$/g,"").replace(/\s/g,"");if(s.includes(","))s=s.replace(/\./g,"").replace(",",".");let n=Number(s);return Number.isFinite(n)?n:0}
function brl(n){return n.toLocaleString("pt-BR",{style:"currency",currency:"BRL"})}
const ed=document.getElementById("edificada"),ter=document.getElementById("terreno"),total=document.getElementById("total-preview");
function updateTotal(){if(ed&&ter&&total)total.textContent=brl(parseBR(ed.value)+parseBR(ter.value))}
[ed,ter].forEach(x=>x&&x.addEventListener("input",updateTotal));
