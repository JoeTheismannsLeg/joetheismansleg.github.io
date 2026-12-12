type Player={id:string;points:number;positions:string[]};
const allowed:Record<string,string[]>={QB:['QB'],RB:['RB'],WR:['WR'],TE:['TE'],K:['K'],DEF:['DEF'],FLEX:['RB','WR','TE'],SUPER_FLEX:['QB','RB','WR','TE'],REC_FLEX:['WR','TE'],WRRB_FLEX:['WR','RB']};
export function optimize(slots:string[],players:Player[],empty=0){
 if(!slots.length||slots.length>15||slots.some(s=>!allowed[s])||players.some(p=>!Number.isFinite(p.points))||new Set(players.map(p=>p.id)).size!==players.length)return null;
 type State={points:number;ids:string[]};
 let dp=new Map<number,State>([[0,{points:0,ids:Array(slots.length).fill('')} ]]);
 for(const p of [...players,...Array.from({length:empty},(_,i)=>({id:'__empty'+i,points:0,positions:Object.keys(allowed).flatMap(k=>allowed[k])}))]){const next=new Map(dp);for(const [mask,v] of dp)for(let i=0;i<slots.length;i++){if(mask&(1<<i)||!p.positions.some(pos=>allowed[slots[i]].includes(pos)))continue;const m=mask|(1<<i),points=v.points+p.points;if(!next.has(m)||next.get(m)!.points<points){const ids=[...v.ids];ids[i]=p.id;next.set(m,{points,ids});}}dp=next;}
 const best=dp.get((1<<slots.length)-1);return best?{...best,ids:best.ids.map(id=>id.startsWith('__empty')?'0':id)}:null;
}
export function evaluate(slots:string[],row:{players?:string[];starters?:string[];players_points?:Record<string,number>;starters_points?:number[];points:number|null},positions:Record<string,string[]>){
 const ids=[...new Set([...(row.players||[]),...(row.starters||[])].filter(id=>id&&id!=='0'))];
 if(!row.players||!row.starters||row.starters.length!==slots.length||row.starters.some(id=>!id)||new Set(row.starters.filter(id=>id!=='0')).size!==row.starters.filter(id=>id!=='0').length||row.points==null||!Number.isFinite(row.points))return null;
 const players=ids.map(id=>({id,positions:positions[id]||[],points:row.players_points?.[id]??(row.starters!.includes(id)?row.starters_points?.[row.starters!.indexOf(id)]:undefined)}));
 if(players.some(p=>!p.positions.length||p.points==null||!Number.isFinite(p.points)))return null;
 const actual=row.starters.reduce((n,id)=>n+(id==='0'?0:players.find(p=>p.id===id)!.points!),0);
 if(Math.abs(actual-row.points)>.011)return null;
 if(row.starters.some((id,i)=>id!=='0'&&!players.find(p=>p.id===id)!.positions.some(pos=>allowed[slots[i]]?.includes(pos))))return null;
 const best=optimize(slots,players as Player[],row.starters.filter(id=>id==='0').length);if(!best||best.points<actual-.011)return null;
 return {actual:row.points,optimal:best.points,left:Math.max(0,best.points-row.points),ids:best.ids};
}

/** Explicit historical exceptions confirmed by the league owner; other eligibility remains provisional. */
export function seasonPositions(year:string,players:Record<string,{name:string;position?:string|null;fantasy_positions?:string[]|null}>){
 const result:Record<string,string[]>=Object.fromEntries(Object.entries(players).map(([id,p])=>[id,[...new Set([...(p.fantasy_positions||[]),...(p.position?[p.position]:[])])]]));
 if(Number(year)<=2019)result.OAK=['DEF'];
 for(const [id,p] of Object.entries(players)){
  const name=p.name.trim().toLowerCase();
  if(year==='2021'&&name==='cordarrelle patterson')result[id]=['RB','WR'];
  if(year==='2025'&&name==='travis hunter')result[id]=[...new Set([...result[id],'WR','DB'])];
 }
 return result;
}
