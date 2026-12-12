export type Observation={week:number;id:string;roster:string;points:number|null;starter:boolean};
export function observedProduction(rows:Observation[],id:string,roster?:string,after=0){
 const relevant=rows.filter(r=>r.id===id&&r.week>after);
 const counts=new Map<number,number>();for(const r of relevant)counts.set(r.week,(counts.get(r.week)||0)+1);
 const valid=relevant.filter(r=>counts.get(r.week)===1&&(!roster||r.roster===roster));
 const scored=valid.filter(r=>r.points!=null&&Number.isFinite(r.points));
 return {weeks:valid.length,scored:scored.length,points:scored.length?scored.reduce((n,r)=>n+r.points!,0):null,starter:scored.length?scored.reduce((n,r)=>n+(r.starter?r.points!:0),0):null,conflicts:[...counts.values()].filter(n=>n>1).length};
}
export function pickBenchmark(rows:{pick:number;points:number|null;complete:boolean}[],pick:number){
 const values=rows.filter(r=>r.pick===pick&&r.complete&&r.points!=null).map(r=>r.points!);
 return {n:values.length,mean:values.length?values.reduce((a,b)=>a+b,0)/values.length:null};
}
export function tradeAssets(t:{adds?:Record<string,number>;drops?:Record<string,number>;draft_picks?:PickAsset[]|null}){
 return {players:Object.entries(t.adds||{}).map(([id,to])=>({id,to,from:t.drops?.[id]??null})),picks:t.draft_picks||[]};
}

export function draftValue(rows:{year:string;pick:number;points:number|null;complete:boolean}[],row:{year:string;pick:number;points:number|null;complete:boolean}){
 const baseline=pickBenchmark(rows.filter(r=>r.year!==row.year),row.pick);
 return {...baseline,delta:row.complete&&row.points!=null&&baseline.mean!=null?row.points-baseline.mean:null};
}
export function tradeProduction(rows:Observation[],id:string,roster:string,week:number|null,nextWeek:number|null){
 if(week==null)return null;
 return observedProduction(rows.filter(r=>nextWeek==null||r.week<nextWeek),id,roster,week);
}

export type PickAsset={season:string;round:number;owner_id:number;previous_owner_id:number;roster_id?:number};
export type ResolvablePick={player_id:string;round:number;original_roster_id?:number|null;roster_id:number;pick_no:number};
export function resolvePick<T extends ResolvablePick>(asset:PickAsset,picks:T[]){
 if(asset.roster_id==null)return null;
 const matches=picks.filter(p=>p.round===asset.round&&p.original_roster_id===asset.roster_id);
 return matches.length===1?matches[0]:null;
}
export type LineageTrade={transaction_id:string;status:string;type:string;status_updated?:number;adds?:Record<string,number>;drops?:Record<string,number>};
