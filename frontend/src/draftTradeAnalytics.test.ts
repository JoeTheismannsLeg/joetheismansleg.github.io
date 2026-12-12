import {it,expect} from 'vitest';
import {observedProduction,pickBenchmark,tradeAssets} from './draftTradeAnalytics';
it('separates observed, owned and starter production and excludes conflicting weeks',()=>{const rows=[{week:1,id:'p',roster:'1',points:10,starter:true},{week:2,id:'p',roster:'1',points:0,starter:false},{week:3,id:'p',roster:'2',points:20,starter:true},{week:4,id:'p',roster:'1',points:99,starter:true},{week:4,id:'p',roster:'2',points:99,starter:true},{week:5,id:'p',roster:'1',points:null,starter:true}];expect(observedProduction(rows,'p','1')).toEqual({weeks:3,scored:2,points:10,starter:10,conflicts:1});expect(observedProduction(rows,'p').points).toBe(30);});
it('benchmarks only complete observations and preserves unknown trade source',()=>{expect(pickBenchmark([{pick:1,points:10,complete:true},{pick:1,points:100,complete:false}],1)).toEqual({n:1,mean:10});expect(tradeAssets({adds:{p:2}}).players[0]).toEqual({id:'p',to:2,from:null});});

import {draftValue,tradeProduction} from './draftTradeAnalytics';
it('excludes the evaluated season from draft expectation',()=>{const row={year:'2025',pick:3,points:30,complete:true};expect(draftValue([row,{year:'2024',pick:3,points:10,complete:true}],row)).toEqual({n:1,mean:10,delta:20});});
it('excludes transaction boundary weeks and unknown chronology',()=>{const rows=[1,2,3,4].map(week=>({week,id:'p',roster:'1',points:10,starter:true}));expect(tradeProduction(rows,'p','1',1,4)?.points).toBe(20);expect(tradeProduction(rows,'p','1',null,null)).toBeNull();});

import {resolvePick} from './draftTradeAnalytics';
it('preserves the original roster on traded draft picks', () => {
  const pick = {season: '2026', round: 2, owner_id: 1, previous_owner_id: 2, roster_id: 3};
  expect(tradeAssets({draft_picks: [pick]}).picks[0].roster_id).toBe(3);
});
it('resolves traded picks by original slot rather than selecting roster',()=>{const p={player_id:'p',round:2,original_roster_id:1,roster_id:3,pick_no:12};const asset={season:'2025',round:2,owner_id:3,previous_owner_id:2,roster_id:1};expect(resolvePick(asset,[p])).toEqual(p);expect(resolvePick(asset,[p,p])).toBeNull();});
