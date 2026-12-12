import {evaluate,optimize} from './lineupOptimizer';
type Row={roster_id:number;matchup_id:number|null;points:number|null;players?:string[];starters?:string[];players_points?:Record<string,number>;starters_points?:number[]};

function lineupTotal(ids: string[], points: (id: string) => number) {
  // Add the source decimals before converting the total back to a number.
  // Binary addition can turn a scored tie, such as 0.10 + 0.20 vs 0.30, into a win.
  let total = 0n;
  let scale = 0;
  for (const id of ids) {
    if (id === '0') continue;
    const [mantissa, exponent = '0'] = points(id).toString().split('e');
    const [whole, fraction = ''] = mantissa.split('.');
    const places = fraction.length - Number(exponent);
    const nextScale = Math.max(scale, places);
    total = total * 10n ** BigInt(nextScale - scale)
      + BigInt(whole + fraction) * 10n ** BigInt(nextScale - places);
    scale = nextScale;
  }
  return Number(`${total}e-${scale}`);
}

export function swapWeekDetailed(slots:string[],rows:Row[],positions:Record<string,string[]>,a:{id:string;roster:number},b:{id:string;roster:number},mode:'swap'|'isolated'){
 const own=(id:number)=>rows.filter(r=>r.roster_id===id);
 const ar=own(a.roster),br=own(b.roster);
 if(a.roster===b.roster||ar.length!==1||br.length!==1)return null;
 const A=ar[0],B=br[0];
 const ids=(r:Row)=>[...new Set([...(r.players||[]),...(r.starters||[])].filter(x=>x&&x!=='0'))];
 if(!ids(A).includes(a.id)||!ids(B).includes(b.id)||rows.filter(r=>ids(r).includes(a.id)).length!==1||rows.filter(r=>ids(r).includes(b.id)).length!==1)return null;
 const pts=(r:Row,id:string)=>r.players_points?.[id]??r.starters_points?.[r.starters?.indexOf(id)??-1];
 const baseA=evaluate(slots,A,positions),baseB=evaluate(slots,B,positions);
 if(!baseA||!baseB)return null;
 const replace=(r:Row,old:string,incoming:string,source:Row)=>{
 const ps=ids(r).map(id=>({id:id===old?incoming:id,points:id===old?pts(source,incoming):pts(r,id),positions:positions[id===old?incoming:id]||[]}));
 if(ps.some(p=>p.points==null||!Number.isFinite(p.points)||!p.positions.length))return null;
 return optimize(slots,ps as {id:string;points:number;positions:string[]}[],r.starters!.filter(id=>id==='0').length);
 };
 const altA=replace(A,a.id,b.id,B),altB=mode==='swap'?replace(B,b.id,a.id,A):baseB;
 if(!altA||!altB)return null;
 const opponent=rows.filter(r=>r.matchup_id===A.matchup_id&&r!==A);
 if(A.matchup_id==null||opponent.length!==1||opponent[0].points==null||!Number.isFinite(opponent[0].points))return null;
 const base = lineupTotal(baseA.ids, id => pts(A,id)!);
 const otherBase = lineupTotal(baseB.ids, id => pts(B,id)!);
 const alternative = lineupTotal(altA.ids, id => id===b.id ? pts(B,id)! : pts(A,id)!);
 const otherAlternative = mode==='swap'
   ? lineupTotal(altB.ids, id => id===a.id ? pts(A,id)! : pts(B,id)!)
   : otherBase;
 const before=opponent[0]===B?otherBase:opponent[0].points;
 const after=opponent[0]===B?otherAlternative:opponent[0].points;
 const win=(x:number,y:number)=>x>y?1:x<y?0:.5;
 return {
   delta:alternative-base,base,alternative,wins:win(alternative,after)-win(base,before),
   baseline:{[a.roster]:base,[b.roster]:otherBase},
   changed:{[a.roster]:alternative,[b.roster]:otherAlternative},
 };
}

export function swapWeek(...args:Parameters<typeof swapWeekDetailed>){const x=swapWeekDetailed(...args);return x?{delta:x.delta,base:x.base,alternative:x.alternative,wins:x.wins}:null;}

type SwapWeek = NonNullable<ReturnType<typeof swapWeekDetailed>>;
type Comparison = {pick:number; weeks:number; delta:number; wins:number};

export function summarizeSwap(pick: number, results: (SwapWeek | null)[]): Comparison {
  const matched = results.filter(result => result !== null);
  return {
    pick, weeks: matched.length,
    delta: matched.reduce((total, result) => total + result.delta, 0),
    wins: matched.reduce((total, result) => total + result.wins, 0),
  };
}

export function rankDraftAlternatives(comparisons: Comparison[], regularWeeks: number) {
  const fullSeason = comparisons.length > 0 && comparisons.every(result => result.weeks === regularWeeks)
    ? [...comparisons].sort((a,b) => b.delta-a.delta || a.pick-b.pick)[0]
    : null;
  const covered = comparisons.filter(result => result.weeks > 0);
  const matchedWeek = covered.sort((a,b) => b.delta/b.weeks-a.delta/a.weeks || b.weeks-a.weeks || a.pick-b.pick)[0];
  return {
    fullSeason: fullSeason && {
      ...fullSeason,
      advantage: -comparisons.reduce((total, result) => total + result.delta, 0) / comparisons.length,
    },
    matchedWeek: matchedWeek && matchedWeek.delta > 0 ? {
      ...matchedWeek,
      pointsPerWeek: matchedWeek.delta / matchedWeek.weeks,
      winsPerWeek: matchedWeek.wins / matchedWeek.weeks,
      compared: covered.length,
    } : null,
  };
}

export function replayFullSeason(
  weeks: Row[][], regularWeeks: number, ids: string[], divisions: Record<string,string>,
  results: (SwapWeek | null)[],
) {
  if (weeks.length !== regularWeeks || results.length !== regularWeeks || !results.every(result => result !== null)) return null;
  const baseline = replayStandings(weeks, ids, divisions, results.map(result => result.baseline));
  const changed = replayStandings(weeks, ids, divisions, results.map(result => result.changed));
  return baseline && changed ? {baseline, changed} : null;
}

export function replayStandings(weeks:Row[][],ids:string[],divisions:Record<string,string>,overrides:Record<number,number>[]){
 const records=Object.fromEntries(ids.map(id=>[id,{id,w:0,l:0,pf:0,pa:0}]));
 const h2h:Record<string,number>={};
 for(let i=0;i<weeks.length;i++){
 const rows=weeks[i];if(rows.length!==ids.length||new Set(rows.map(r=>String(r.roster_id))).size!==ids.length||rows.some(r=>!records[String(r.roster_id)]||r.matchup_id==null))return null;
 for(const r of rows){const id=String(r.roster_id),pair=rows.filter(x=>x.matchup_id===r.matchup_id&&x!==r);if(pair.length!==1)return null;
 const o=pair[0],x=overrides[i]?.[r.roster_id]??r.points,y=overrides[i]?.[o.roster_id]??o.points;
 if(x==null||y==null||!Number.isFinite(x)||!Number.isFinite(y))return null;
 if(x===y)return null;
 const rec=records[id];rec.pf+=x;rec.pa+=y;rec.w+=Number(x>y);rec.l+=Number(x<y);
 const key=id+':'+o.roster_id;h2h[key]=(h2h[key]||0)+(x>y?1:-1);
 }}
 const rank=(pool:string[])=>{const out:string[]=[];while(pool.length){const max=Math.max(...pool.map(id=>records[id].w));const tied=pool.filter(id=>records[id].w===max);const leader=tied.filter(id=>tied.every(other=>other===id||(h2h[id+':'+other]||0)>0));const rest=tied.filter(id=>!leader.includes(id)).sort((a,b)=>records[b].pf-records[a].pf||records[b].pa-records[a].pa);if(rest.some((id,i)=>i>0&&records[id].pf===records[rest[i-1]].pf&&records[id].pa===records[rest[i-1]].pa))return null;out.push(...leader,...rest);pool=pool.filter(id=>!tied.includes(id));}return out;};
 const ds=[...new Set(ids.map(id=>divisions[id]))];if(ds.length!==2||ds.some(d=>d==null))return null;
 const ranked=ds.map(d=>rank(ids.filter(id=>divisions[id]===d)));if(ranked.some(x=>!x))return null;
 const champs=rank(ranked.map(x=>x![0]));if(!champs)return null;const others=rank(ids.filter(id=>!champs.includes(id)));if(!others)return null;
 return [...champs,...others].map((id,i)=>({...records[id],seed:i+1}));
}
