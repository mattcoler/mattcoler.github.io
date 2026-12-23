const SPELL=["chh","ch'","ch","ph","p'","th","t'","kh","k'","qh","q'","ll","p","t","k","q","m","n","ñ","l","r","s","j","x","w","y","a","i","u"];
function g2p(word){
  const w=word.toLowerCase().normalize('NFC').replace(/[’‘´ʼ`]/g,"'").replace(/[áíú]/g,c=>({á:'a',í:'i',ú:'u'}[c]));
  const out=[];
  for(let i=0;i<w.length;){
    const g=SPELL.find(g=>w.startsWith(g,i));
    if(!g)return {bad:w[i]};
    out.push(g==='chh'?'chh':g);i+=g.length;
  }
  // j is [χ] in a word with a uvular, otherwise [h]
  const uv=out.some(p=>p[0]==='q'||p==='x');
  for(let i=0;i<out.length;i++)if(out[i]==='j')out[i]=uv?'x':'h';
  // i, u lower next to a uvular, also across one l, ll, n or r
  const isUv=p=>p!==undefined&&(p[0]==='q'||p==='x'),across=['l','ll','n','r'];
  const lowered=out.map((p,i)=>{
    if(p!=='i'&&p!=='u')return p;
    const near=[-1,1].some(d=>isUv(out[i+d])||(across.includes(out[i+d])&&isUv(out[i+2*d])));
    return near?(p==='i'?'e':'o'):p;
  });
  // stress the penultimate vowel of the full form. A word ending in a consonant
  // has lost its final vowel, so there the stress is on the last vowel left
  const v=lowered.flatMap((p,i)=>'aiueo'.includes(p)?[i]:[]);
  if(v.length){const s=v[Math.max(v.length-('aiueo'.includes(lowered.at(-1))?2:1),0)];lowered[s]={a:'á',i:'í',u:'ú',e:'é',o:'ó'}[lowered[s]]}
  return {phones:lowered};
}
const EXAMPLES=[['qala','stone'],["q'ala",'all'],['kusa','good'],["k'usa",'chicha'],['lapha','light'],['laphi','leaf'],["p'iqi",'head'],["lik'i",'fat'],["q'illu",'yellow'],["t'ant'a",'bread'],["ch'akha",'bone'],['jaqi','person'],['jayu','salt'],['sillu','nails']];
