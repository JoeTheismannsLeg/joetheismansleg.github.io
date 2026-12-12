import {describe,it,expect} from 'vitest';
import {calculateLuck,validLuckWeek,pointsStandings,cutoffShare,historyStats,topRecords,seasonStrength} from './analytics';
const ids=['1','2','3','4'];
const rows=[{roster_id:1,matchup_id:1,points:100},{roster_id:2,matchup_id:1,points:90},{roster_id:3,matchup_id:2,points:120},{roster_id:4,matchup_id:2,points:80}];
describe('Cue Ball',()=>{
 it('calculates actual and all-play wins independently',()=>{expect(validLuckWeek(ids,rows)).toBe(true);const a=calculateLuck(ids,[rows],1)[0];expect(a.actual).toBe(1);expect(a.truePct).toBeCloseTo(2/3);expect(a.luck).toBeCloseTo(1/3);expect(a.alt).toBe(1);});
 it('rejects incomplete weeks and splits score ties',()=>{expect(validLuckWeek(ids,rows.slice(1))).toBe(false);const tied=rows.map(r=>({...r,points:100}));expect(calculateLuck(ids,[tied],1).every(r=>r.actual===.5&&r.truePct===.5&&r.luck===0)).toBe(true);});
});
describe('Cronin',()=>{
 it('includes every supplied week and preserves owner IDs',()=>{const result=pointsStandings(ids,[rows,rows],{'1':'A','2':'B','3':'C','4':'D'},{'3':'owner'});expect(result[0]).toMatchObject({id:'3',owner:'owner',points:240});});
 it('splits tied cutoff places without creating extra spots',()=>{const entries=[{points:100},{points:90},{points:90},{points:80}];expect(cutoffShare(entries,90,2)).toBe(.5);expect(cutoffShare(entries,100,1)).toBe(1);expect(cutoffShare(entries,80,2)).toBe(0);});
});

describe('Historical records',()=>{it('ranks in either direction and preserves ties at the fifth rank',()=>{
 expect(topRecords([20,12,19,15,17,12.001,1],x=>x)).toEqual([
  {row:20,rank:1},{row:19,rank:2},{row:17,rank:3},{row:15,rank:4},{row:12,rank:5},{row:12.001,rank:5},
 ]);
 expect(topRecords([100,90,90,110],x=>x,false)).toEqual([{row:90,rank:1},{row:90,rank:1},{row:100,rank:3},{row:110,rank:4}]);
});it('normalizes dominance against the league scoring environment',()=>{expect(seasonStrength(120,[{scores:[120,80]}])).toBeCloseTo(.2);expect(seasonStrength(100,[])).toBeNull();});it('counts wins, losses and streaks across ordered games',()=>{const games=['a','a','b',null,'a'].map(winner=>({owners:['a','b'],scores:[100,90],winner}));expect(historyStats('a',games)).toMatchObject({w:3,l:1,t:1,best:2,n:5,winPct:.7,pf:500,pa:450});});});
