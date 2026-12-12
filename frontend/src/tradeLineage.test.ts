import {expect,it} from 'vitest';
import {createTradeHistory,type TradeSeason,type TradeTransaction} from './tradeLineage';

const trade=(transaction_id:string,status_updated:number,fields:Partial<TradeTransaction>={})=>({
  transaction_id,status_updated,status:'complete',type:'trade',...fields,
});
const origin={season:'2026',round:2,roster_id:1,previous_owner_id:1,owner_id:2};
const acquired=trade('initial',100,{adds:{p:2,q:1},drops:{p:1,q:2},draft_picks:[origin]});
const renewedPick={...origin,roster_id:8,previous_owner_id:7,owner_id:9};
const transferred=trade('later',200,{
  adds:{h:7},drops:{h:9},draft_picks:[renewedPick],
});
const draftedTrade=trade('drafted-player',500,{adds:{d:8,v:9},drops:{d:9,v:8}});
const season=(year:string,data:Partial<TradeSeason>={}):TradeSeason=>({
  year,available:true,owners:{1:'A',2:'B',3:'C'},names:{1:'A',2:'B',3:'C'},drafts:[],transactions:[],rows:[],...data,
});
const source=season('2025',{transactions:[acquired]});
const draft=season('2026',{
  owners:{7:'B',8:'A',9:'C'},names:{7:'B',8:'A',9:'C'},transactions:[draftedTrade,transferred],
  drafts:[{player_id:'d',round:2,original_roster_id:8,roster_id:9,pick_no:19,draft_start_at:300,draft_last_pick_at:400}],
});

it('follows a mixed trade through a roster renumbering, its return bundle, and the drafted player',()=>{
  const [player,pick]=createTradeHistory([draft,source]).trace(source,acquired,2);
  expect(player).toMatchObject({asset:{kind:'player',id:'p'},status:'No later departure recorded'});
  expect(pick).toMatchObject({
    selection:{player_id:'d',pick_no:19},
    transfers:[{year:'2025',from:'A',to:'B',at:100},{year:'2026',from:'B',to:'C',at:200,
      returned:[{year:'2026',asset:{kind:'player',id:'h'}}]}],
    children:[{asset:{kind:'player',id:'d'},event:'drafted-player',children:[{asset:{kind:'player',id:'v'}}]}],
  });
});

it('withholds draft lineage when a transfer sender disagrees with the prior holder',()=>{
  const wrong={...transferred,draft_picks:[{...renewedPick,previous_owner_id:8}]};
  const [,pick]=createTradeHistory([source,{...draft,transactions:[wrong]}]).trace(source,acquired,2);
  expect(pick.status).toContain('conflicts');
  expect(pick.selection).toBeUndefined();
  expect(pick.transfers).toHaveLength(1);
});

it('withholds draft lineage on tied times, conflicting duplicates or uncertain in-draft chronology',()=>{
  const withinDraft={...transferred,status_updated:350};
  const [,pick]=createTradeHistory([source,{...draft,transactions:[withinDraft]}]).trace(source,acquired,2);
  expect(pick).toMatchObject({selection:{player_id:'d'},status:expect.stringContaining('uncertain')});
  expect(pick.children).toBeUndefined();
  const [,duplicate]=createTradeHistory([source,{...draft,conflictingIds:['later']}]).trace(source,acquired,2);
  expect(duplicate.status).toContain('Unverified pick transfer timestamp');
  const [,sameTime]=createTradeHistory([source,{...draft,transactions:[{...transferred,status_updated:100}]}]).trace(source,acquired,2);
  expect(sameTime.status).toContain('Ambiguous pick transfer order');
  const [,draftWindow]=createTradeHistory([source,{...draft,transactions:[transferred,{...draftedTrade,status_updated:350}]}]).trace(source,acquired,2);
  expect(draftWindow.children?.[0]).toMatchObject({status:'Ambiguous transaction order'});
});

it('flags an ambiguous player departure and renders a shared return once',()=>{
  const root=trade('root',100,{adds:{p:2,q:2},drops:{p:1,q:1}});
  const later=trade('return',200,{adds:{p:3,q:3,r:2},drops:{p:2,q:2,r:3}});
  const s=season('2025',{transactions:[root,later,trade('failed',150,{status:'failed',drops:{p:2}})]});
  const [p,q]=createTradeHistory([s]).trace(s,root,2);
  expect(p.children).toMatchObject([{asset:{id:'r'}}]);
  expect(q.children).toEqual([]);
  const unknown=season('2025',{transactions:[root,{...later,status_updated:undefined}]});
  expect(createTradeHistory([unknown]).trace(unknown,root,2)[0].status).toContain('Unverified transaction timestamp');
});

it('ranks only matched player-only trade-weeks and groups franchises across roster changes',()=>{
  const direct=trade('direct',100,{leg:1,adds:{p:2,q:1},drops:{p:1,q:2}});
  const drop=trade('drop',200,{type:'free_agent',leg:4,drops:{p:2}});
  const scored=(week:number,id:string,roster:string,points:number)=>({week,id,roster,points,starter:true});
  const first=season('2025',{transactions:[direct,drop],rows:[
    scored(1,'p','2',999),scored(1,'q','1',0),
    scored(2,'p','2',20),scored(2,'q','1',8),
    scored(3,'p','2',100),
    scored(4,'p','2',999),scored(4,'q','1',0),
  ]});
  const budget=trade('budget',100,{leg:1,waiver_budget:[{sender:7,receiver:8,amount:10}]});
  const second={...draft,transactions:[transferred,budget]};
  expect(createTradeHistory([first,second]).rankings(new Set(['2025','2026']))).toMatchObject([
    {owner:'B',trades:3,scored:1,weeks:1,net:12,rate:12},
    {owner:'A',trades:2,scored:1,weeks:1,net:-12,rate:-12},
    {owner:'C',trades:1,scored:0,weeks:0,rate:null},
  ]);
});

it('reconciles an undrafted future pick against the traded-pick snapshot',()=>{
  const pending={...source,tradedPicks:[origin]};
  expect(createTradeHistory([pending]).trace(pending,acquired,2)[1].status).toContain('agrees');
  const conflict={...source,tradedPicks:[{...origin,owner_id:3}]};
  expect(createTradeHistory([conflict]).trace(conflict,acquired,2)[1].status).toContain('conflicts');
});
