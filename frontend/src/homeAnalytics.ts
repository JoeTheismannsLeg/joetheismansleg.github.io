import {calculateLuck,validLuckWeek,recordHolders} from './analytics';
type Row={roster_id:number;matchup_id:number|null;points:number|null};
export function homeStage(s:{complete:boolean;current_week:number;completed_week:number},end:number,offseason=false){return s.complete?(offseason?'Offseason':'Season complete'):s.current_week<=0?'Preseason':s.current_week>end?'Playoffs':'Regular season';}
export function weeklyAwards(ids:string[],rows:Row[]){
 if(ids.length<2||!validLuckWeek(ids,rows))return [];
 const luck=calculateLuck(ids,[rows],1);
 const pairs=rows.filter((r,i)=>rows.findIndex(x=>x.matchup_id===r.matchup_id)===i).map(r=>{const o=rows.find(x=>x!==r&&x.matchup_id===r.matchup_id)!;return {ids:[String(r.roster_id),String(o.roster_id)],value:Math.abs(r.points!-o.points!)}});
 const scores=rows.map(r=>({ids:[String(r.roster_id)],value:r.points!}));
 const lucky=luck.map(r=>({ids:[r.id],value:r.luck*100}));
 return [{label:'Highest scorer',rows:recordHolders(scores,r=>r.value),unit:'pts'},{label:'Lowest scorer',rows:recordHolders(scores,r=>r.value,false),unit:'pts'},{label:'Luckiest team',rows:recordHolders(lucky.filter(r=>r.value>0),r=>r.value),unit:'pp'},{label:'Unluckiest team',rows:recordHolders(lucky.filter(r=>r.value<0),r=>r.value,false),unit:'pp'},{label:'Biggest blowout',rows:recordHolders(pairs,r=>r.value),unit:'pts'},{label:'Closest matchup',rows:recordHolders(pairs,r=>r.value,false),unit:'pts'}];
}
export function recentCompleted<T extends {status:string;created:number;status_updated?:number;type:string}>(rows:T[],limit=5){return rows.filter(t=>t.status==='complete'&&['trade','waiver','free_agent'].includes(t.type)).sort((a,b)=>(b.status_updated??b.created)-(a.status_updated??a.created)).slice(0,limit);}

export function seasonAwards(ids:string[],weeks:Row[][],end:number){
 if(ids.length<2||weeks.length!==end||!weeks.every(w=>validLuckWeek(ids,w)))return [];
 const totals=ids.map(id=>({ids:[id],value:weeks.reduce((sum,w)=>sum+w.find(r=>String(r.roster_id)===id)!.points!,0)}));
 const luck=calculateLuck(ids,weeks,end).map(x=>({ids:[x.id],value:x.luck*100}));
 return [{label:'Most regular-season points',rows:recordHolders(totals,r=>r.value),unit:'pts'},{label:'Fewest regular-season points',rows:recordHolders(totals,r=>r.value,false),unit:'pts'},{label:'Luckiest regular season',rows:recordHolders(luck.filter(x=>x.value>0),r=>r.value),unit:'pp'},{label:'Unluckiest regular season',rows:recordHolders(luck.filter(x=>x.value<0),r=>r.value,false),unit:'pp'}];
}
export function postseasonAwards(games:{teams:(string|null)[];scores:(number|null)[];status:string;weeks:number[];winner:string|null}[],completed:number){
 const valid=games.filter(g=>g.status==='complete'&&g.winner&&g.teams.length===2&&g.teams.every(Boolean)&&g.scores.length===2&&g.scores.every(x=>x!=null&&Number.isFinite(x))&&g.weeks.length&&Math.max(...g.weeks)<=completed);
 if(!valid.length)return [];
 const latest=Math.max(...valid.map(g=>Math.max(...g.weeks)));
 const round=valid.filter(g=>Math.max(...g.weeks)===latest);
 const margins=round.map(g=>({ids:g.teams as string[],value:Math.abs(g.scores[0]!-g.scores[1]!)}));
 return [{label:'Largest completed series margin',rows:recordHolders(margins,x=>x.value),unit:'pts'},{label:'Closest completed series',rows:recordHolders(margins,x=>x.value,false),unit:'pts'}];
}
export function careerMilestones(prior:{points:number;win:boolean}[],leagueScores:number[],points:number,win:boolean,outcomes:('W'|'L'|'T')[]){
 const result:string[]=[];
 if(leagueScores.length&&points>Math.max(...leagueScores))result.push('set a new league scoring record: '+points.toFixed(2));
 else if(prior.length&&points>Math.max(...prior.map(x=>x.points)))result.push('set a franchise scoring record: '+points.toFixed(2));
 const wins=prior.filter(x=>x.win).length+1;
 if(win&&wins%25===0)result.push('reached '+wins+' regular-season career wins');
 const last=outcomes.at(-1);let streak=0;for(let i=outcomes.length-1;i>=0&&outcomes[i]===last;i--)streak++;
 if(streak>=5&&last!=='T')result.push(streak+' consecutive regular-season '+(last==='W'?'wins':'losses'));
 return result;
}
