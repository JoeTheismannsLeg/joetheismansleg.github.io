import {type LineageTrade,type Observation,type PickAsset,type ResolvablePick,resolvePick,tradeAssets,tradeProduction} from './draftTradeAnalytics';

export type TradeTransaction = LineageTrade & {
  created?: number;
  leg?: number;
  roster_ids?: number[];
  draft_picks?: PickAsset[] | null;
  waiver_budget?: {sender:number;receiver:number;amount:number}[] | null;
};
export type DraftSelection = ResolvablePick & {
  picked_at?: number | null;
  draft_start_at?: number | null;
  draft_last_pick_at?: number | null;
};
export type TradeSeason = {
  year: string;
  owners: Record<string,string>;
  names: Record<string,string>;
  available: boolean;
  drafts: DraftSelection[];
  transactions: TradeTransaction[];
  tradedPicks?: PickAsset[];
  conflictingIds?: string[];
  rows: Observation[];
};
type SourceTrade = {season:TradeSeason; tx:TradeTransaction};
type PlayerAsset = {kind:'player'; id:string; from:number|null; to:number};
type DraftAsset = {kind:'pick'; pick:PickAsset};
type Asset = PlayerAsset | DraftAsset;
type PickMove = SourceTrade & {pick:PickAsset};
export type Chain = {
  year: string;
  asset: Asset;
  status: string;
  event?: string;
  at?: number;
  selection?: DraftSelection;
  transfers?: {year:string;from:string;to:string;at:number;returned?:Chain[]}[];
  children?: Chain[];
};
type Acquisition = {year:string; id:string; roster:number; at:number; after?:number; event?:string};

const timestamp = (value?:number|null): value is number => Number.isSafeInteger(value) && value! > 0;
const franchise = (season: TradeSeason, roster?: number) => roster == null ? undefined : season.owners[String(roster)];
const rosterName = (season:TradeSeason, roster:number) => season.names[String(roster)] || 'Roster '+roster;
const completed = (tx:TradeTransaction) => tx.status === 'complete';

function verifiedTime({season,tx}:SourceTrade) {
  return timestamp(tx.status_updated)
    && (!timestamp(tx.created) || tx.status_updated >= tx.created)
    && !season.conflictingIds?.includes(tx.transaction_id) ? tx.status_updated : null;
}

function pickKey(season:TradeSeason,pick:PickAsset) {
  const owner=franchise(season,pick.roster_id);
  return owner && /^\d{4}$/.test(pick.season) && Number.isInteger(pick.round) && pick.round>0
    ? JSON.stringify([pick.season,pick.round,owner]) : undefined;
}

function received(tx:TradeTransaction,roster:number): Asset[] {
  const assets = tradeAssets(tx);
  return [
    ...assets.players.filter(player=>player.to===roster).map(player=>({...player,kind:'player' as const})),
    ...assets.picks.filter(pick=>pick.owner_id===roster).map(pick=>({kind:'pick' as const,pick})),
  ];
}

export function createTradeHistory(seasons:TradeSeason[]) {
  const byYear = new Map(seasons.map(season=>[season.year,season]));
  const picks = new Map<string,PickMove[]>();
  const playerEvents = new Map<string,SourceTrade[]>();
  for (const season of seasons.filter(season=>season.available)) {
    for (const tx of season.transactions.filter(completed)) {
      for (const id of new Set([...Object.keys(tx.adds||{}),...Object.keys(tx.drops||{})])) {
        const key=season.year+':'+id;
        const events=playerEvents.get(key)||[];
        events.push({season,tx});
        playerEvents.set(key,events);
      }
      for (const pick of tx.draft_picks||[]) {
        const key=pickKey(season,pick);
        if (!key) continue;
        const moves=picks.get(key)||[];
        moves.push({season,tx,pick});
        picks.set(key,moves);
      }
    }
  }

  function nextPlayer({year,id,roster,at,after=at,event}:Acquisition) {
    const candidates=(playerEvents.get(year+':'+id)||[])
      .filter(({tx})=>tx.transaction_id!==event)
      .map(source=>({...source,at:verifiedTime(source)}))
      .filter(source=>source.at===null||source.at>=after)
      .sort((a,b)=>(a.at??0)-(b.at??0));
    const first=candidates[0];
    if (!first) return {status:'No later departure recorded'};
    if (first.at===null) return {status:'Unverified transaction timestamp'};
    if (first.at<=at||candidates[1]?.at===first.at) return {status:'Ambiguous transaction order'};
    if (first.tx.drops?.[id]!==roster) return {status:'Recorded sender conflicts with the last known holder'};
    if (first.tx.type==='trade' &&
      (!franchise(first.season,first.tx.adds?.[id])||first.tx.adds?.[id]===roster)) {
      return {status:'Unverified player trade recipient'};
    }
    return {status:first.tx.type==='trade'?'Traded again':'Dropped',next:first,at:first.at};
  }

  function followPlayer(asset:PlayerAsset,acquisition:Acquisition,seen:Set<string>):Chain {
    const node:Chain={year:acquisition.year,asset,status:''};
    const next=nextPlayer(acquisition);
    if (!next.next) return {...node,status:next.status};
    const {season,tx}=next.next;
    return {
      ...node,status:next.status,event:tx.transaction_id,at:next.at,
      children:tx.type==='trade'?followBundle({season,tx},asset.to,seen):undefined,
    };
  }

  function followPick(source:SourceTrade,asset:DraftAsset,seen:Set<string>):Chain {
    const {season,tx}=source;
    const {pick}=asset;
    const node:Chain={year:season.year,asset,status:'',transfers:[]};
    const key=pickKey(season,pick);
    if (!key) return {...node,status:'Original pick owner is unknown'};
    const target=byYear.get(pick.season);
    const original=franchise(season,pick.roster_id);
    const moves=(picks.get(key)||[]).map(move=>({...move,at:verifiedTime(move)}));
    if (moves.some(move=>move.at===null)) return {...node,status:'Unverified pick transfer timestamp'};
    moves.sort((a,b)=>a.at!-b.at!);
    let holder=original;
    let lastAt=0;
    let lastSeason='';
    let sawSource=false;
    for (const move of moves) {
      const at=move.at!;
      const from=franchise(move.season,move.pick.previous_owner_id);
      const to=franchise(move.season,move.pick.owner_id);
      if (at===lastAt) return {...node,status:'Ambiguous pick transfer order'};
      if (move.season.year<lastSeason || move.season.year>pick.season || !from || !to || from!==holder || to===from)
        return {...node,status:'Pick transfer conflicts with the last known holder'};
      if (move.season.year===season.year && move.tx.transaction_id===tx.transaction_id) sawSource=true;
      if (sawSource) node.transfers!.push({
        year:move.season.year,from:rosterName(move.season,move.pick.previous_owner_id),
        to:rosterName(move.season,move.pick.owner_id),at,
      });
      holder=to;
      lastAt=at;
      lastSeason=move.season.year;
    }
    if (!sawSource) return {...node,status:'Source transfer is missing'};
    const latest=seasons.filter(s=>s.year<=pick.season).sort((a,b)=>b.year.localeCompare(a.year))[0];
    for (let year=Number(moves[0].season.year);year<=Number(latest?.year);year++) {
      if (!byYear.get(String(year))?.available) return {...node,status:'Some season transaction history is unavailable'};
    }
    const laterMoves=moves.filter(move=>move.at!>node.transfers![0].at);
    const traceReturns=(before:number) => {
      for (const [index,move] of laterMoves.entries()) {
        if (move.at!>=before) break;
        node.transfers![index+1].returned=followBundle(move,move.pick.previous_owner_id,seen);
      }
    };
    if (!target?.drafts.length) {
      const snapshot=latest?.tradedPicks?.filter(p=>pickKey(latest,p)===key);
      if (snapshot?.length && (snapshot.length!==1 || franchise(latest,snapshot[0].owner_id)!==holder))
        return {...node,status:'Transfer history conflicts with Sleeper’s traded-pick snapshot'};
      traceReturns(Infinity);
      return {...node,status:snapshot?.length?'Recorded holder agrees with Sleeper’s snapshot; draft pending':'Draft and final holder remain unverified'};
    }

    const originals=Object.entries(target.owners).filter(([,owner])=>owner===original);
    if (originals.length!==1) return {...node,status:'Original owner has no unique roster in the draft season'};
    const selection=resolvePick({...pick,roster_id:Number(originals[0][0])},target.drafts);
    if (!selection) {
      const draftStarts=target.drafts.map(p=>p.draft_start_at);
      if (draftStarts.every(timestamp)) traceReturns(Math.min(...draftStarts));
      return {...node,status:'Original draft slot could not be resolved uniquely'};
    }
    const known=timestamp(selection.picked_at)?selection.picked_at:null;
    const earliest=known??selection.draft_start_at;
    const latestPick=known??selection.draft_last_pick_at;
    if (timestamp(earliest)) traceReturns(earliest);
    if (franchise(target,selection.roster_id)!==holder)
      return {...node,status:'Draft recipient conflicts with the last known pick holder'};
    if (!timestamp(earliest)||!timestamp(latestPick)||latestPick<earliest||lastAt>=earliest)
      return {...node,selection,status:'Selection matched; transfer order relative to the draft is uncertain'};

    const drafted:PlayerAsset={kind:'player',id:selection.player_id,from:null,to:selection.roster_id};
    return {
      ...node,selection,status:known?'Drafted after verified transfers':'Drafted after verified transfers; selection time bounded by the draft',
      children:[followPlayer(drafted,{year:target.year,id:drafted.id,roster:drafted.to,at:latestPick,after:earliest},seen)],
    };
  }

  function followBundle(source:SourceTrade,roster:number,seen:Set<string>):Chain[] {
    const key=JSON.stringify([source.season.year,source.tx.transaction_id,roster]);
    if (seen.has(key)) return [];
    seen.add(key);
    const at=verifiedTime(source);
    return received(source.tx,roster).map(asset=>{
      if (at===null) return {year:source.season.year,asset,status:'Acquisition timestamp is unverified'};
      if (asset.kind==='pick') return followPick(source,asset,seen);
      if (asset.from===null||asset.from===asset.to||!franchise(source.season,asset.from)||!franchise(source.season,asset.to))
        return {year:source.season.year,asset,status:'Player transfer endpoints are unverified'};
      return followPlayer(asset,{year:source.season.year,id:asset.id,roster:asset.to,at,event:source.tx.transaction_id},seen);
    });
  }

  function playerWindow(source:SourceTrade, player:{id:string;to:number;from:number|null}) {
    const {season,tx}=source;
    const {id,to,from}=player;
    const at=verifiedTime(source);
    if (at===null || !Number.isInteger(tx.leg) || tx.leg!<0
      || from===null||from===to||!franchise(season,from)||!franchise(season,to)) return null;
    const result=nextPlayer({year:season.year,id,roster:to,at,event:tx.transaction_id});
    if (result.next) {
      const leg=result.next.tx.leg;
      return Number.isInteger(leg)&&leg!>=tx.leg! ? leg! : null;
    }
    return result.status==='No later departure recorded'?Infinity:null;
  }

  function matchedProduction(source:SourceTrade) {
    const {season,tx}=source;
    const assets=tradeAssets(tx);
    if (!assets.players.length || assets.picks.length || tx.waiver_budget?.length
      || Object.keys(tx.drops||{}).some(id=>tx.adds?.[id]==null)) return [];
    const window=assets.players.map(player=>playerWindow(source,player));
    if (window.some(end=>end===null)) return [];
    const last=Math.min(...window.map(end=>end!));
    const weeks=new Map<number,Map<string,Observation[]>>();
    const moved=new Set(assets.players.map(player=>player.id));
    for (const row of season.rows) {
      if (row.week<=tx.leg!||row.week>=last||!moved.has(row.id)) continue;
      const observations=weeks.get(row.week)||new Map<string,Observation[]>();
      observations.set(row.id,[...(observations.get(row.id)||[]),row]);
      weeks.set(row.week,observations);
    }
    return [...weeks.values()].flatMap(week=>{
      const scores=assets.players.map(player=>{
        const rows=week.get(player.id);
        const score=rows?.[0].points;
        return rows?.length===1&&rows[0].roster===String(player.to)&&score!=null&&Number.isFinite(score)?score:null;
      });
      if (scores.some(score=>score===null)) return [];
      const points=new Map<number,number>();
      assets.players.forEach(({to,from},i)=>{
        points.set(to,(points.get(to)||0)+scores[i]!);
        points.set(from!,(points.get(from!)||0)-scores[i]!);
      });
      return [points];
    });
  }

  function rankings(years:ReadonlySet<string>) {
    const rankings=new Map<string,{owner:string;name:string;trades:number;scored:number;weeks:number;net:number}>();
    for (const season of [...seasons].sort((a,b)=>a.year.localeCompare(b.year))) {
      if (!years.has(season.year)||!season.available) continue;
      for (const tx of season.transactions.filter(tx=>completed(tx)&&tx.type==='trade')) {
        const source={season,tx};
        const weeks=matchedProduction(source);
        const assets=tradeAssets(tx);
        const participants=new Set([...(tx.roster_ids||[]),...assets.players.flatMap(p=>p.from===null?[p.to]:[p.from,p.to]),
          ...assets.picks.flatMap(p=>[p.previous_owner_id,p.owner_id]),...(tx.waiver_budget||[]).flatMap(p=>[p.sender,p.receiver])]);
        const seen=new Set<string>();
        for (const roster of participants) {
          const owner=franchise(season,roster);
          if (!owner||seen.has(owner)) continue;
          seen.add(owner);
          const total=rankings.get(owner)||{owner,name:'',trades:0,scored:0,weeks:0,net:0};
          total.name=rosterName(season,roster);
          total.trades++;
          if (weeks.length && weeks[0].has(roster)) {
            total.scored++;
            total.weeks+=weeks.length;
            total.net+=weeks.reduce((sum,week)=>sum+(week.get(roster)??0),0);
          }
          rankings.set(owner,total);
        }
      }
    }
    return [...rankings.values()].map(row=>({...row,rate:row.weeks?row.net/row.weeks:null}))
      .sort((a,b)=>(b.rate??-Infinity)-(a.rate??-Infinity)||b.weeks-a.weeks||a.name.localeCompare(b.name));
  }

  return {
    trace:(season:TradeSeason,tx:TradeTransaction,roster:number)=>followBundle({season,tx},roster,new Set()),
    production:(season:TradeSeason,tx:TradeTransaction,player:{id:string;to:number;from:number|null})=>{
      const end=playerWindow({season,tx},player);
      return end===null?null:tradeProduction(season.rows,player.id,String(player.to),tx.leg!,end);
    },
    rankings,
  };
}
