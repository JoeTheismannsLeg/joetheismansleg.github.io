type Row={roster_id:number;matchup_id:number|null;points:number|null};
export function validLuckWeek(ids:string[],rows:Row[]){return rows.length===ids.length&&new Set(rows.map(r=>String(r.roster_id))).size===ids.length&&ids.every(id=>rows.some(r=>String(r.roster_id)===id))&&rows.every(r=>r.points!=null&&Number.isFinite(r.points)&&r.matchup_id!=null&&rows.filter(x=>x.matchup_id===r.matchup_id).length===2);}
export function calculateLuck(ids:string[],weeks:Row[][],n:number){return ids.map(id=>{let wins=0,all=0,top=0;const ranks:number[]=[], outcomes:('W'|'L'|'T')[]=[];for(const rows of weeks.slice(0,n)){const own=rows.find(r=>String(r.roster_id)===id)!;const p=own.points!;const other=rows.find(r=>r.matchup_id===own.matchup_id&&r!==own)!;outcomes.push(p>other.points!?'W':p===other.points?'T':'L');wins+=p>other.points!?1:p===other.points?0.5:0;const rank=rows.filter(r=>r!==own).reduce((a,r)=>a+(p>r.points!?1:p===r.points?0.5:0),0);ranks.push(rank);all+=rank;const sorted=rows.map(r=>r.points!).sort((a,b)=>a-b),median=(sorted[Math.floor((sorted.length-1)/2)]+sorted[Math.floor(sorted.length/2)])/2;top+=p>median?1:p===median?0.5:0}const actual=wins/n,truePct=all/(n*(ids.length-1)),alt=(wins+top)/(2*n);return {id,wins,ranks,outcomes,actual,truePct,alt,luck:actual-truePct,newLuck:alt-truePct}});}
export function pointsStandings(ids:string[],weeks:Row[][],names:Record<string,string>,owners?:Record<string,string>){return ids.map(id=>({id,owner:owners?.[id],name:names[id],points:Math.round(weeks.reduce((a,rows)=>a+rows.find(r=>String(r.roster_id)===id)!.points!,0)*100)/100})).sort((a,b)=>b.points-a.points||a.name.localeCompare(b.name));}
export function cutoffShare(entries:{points:number}[],points:number,cutoff:number){const above=entries.filter(x=>x.points>points).length,tied=entries.filter(x=>x.points===points).length;return tied?Math.max(0,Math.min(tied,cutoff-above))/tied:0;}

export function historyStats(owner:string,gs:{owners:string[];scores:number[];winner:string|null}[]){let w=0,l=0,t=0,pf=0,pa=0,streak=0,best=0;for(const g of gs){const i=g.owners.indexOf(owner);if(i<0)continue;pf+=g.scores[i];pa+=g.scores[1-i];if(g.winner===owner){w++;streak++;best=Math.max(best,streak)}else{streak=0;if(g.winner)l++;else t++;}}const n=w+l+t;return {w,l,t,pf,pa,best,n,winPct:n?(w+t*.5)/n:null};}
export function recordHolders<T>(rows:T[],value:(row:T)=>number,highest=true){if(!rows.length)return [];const rounded=(row:T)=>Math.round(value(row)*100);const target=(highest?Math.max:Math.min)(...rows.map(rounded));return rows.filter(row=>rounded(row)===target);}
export function topRecords<T>(rows:T[],value:(row:T)=>number,highest=true,precision=2){
 const sorted=rows.map(row=>({row,score:Number(value(row).toFixed(precision))}))
  .filter(entry=>Number.isFinite(entry.score))
  .sort((a,b)=>highest?b.score-a.score:a.score-b.score);
 let rank=1;
 const result:{row:T;rank:number}[]=[];
 for(const [index,entry] of sorted.entries()){
  if(index>0&&entry.score!==sorted[index-1].score)rank=index+1;
  if(rank>5)break;
  result.push({row:entry.row,rank});
 }
 return result;
}

export function performanceHeat(value:number,center:number,range:number){
 const difference=Math.max(-1,Math.min(1,(value-center)/range));
 return {background:difference>=0
  ?`rgba(48,160,91,${.12+.58*difference})`
  :`rgba(210,65,65,${.12-.58*difference})`};
}
export function seasonStrength(ppg:number,games:{scores:number[]}[]){const scores=games.flatMap(g=>g.scores);const mean=scores.reduce((a,b)=>a+b,0)/scores.length;return mean>0?ppg/mean-1:null;}
