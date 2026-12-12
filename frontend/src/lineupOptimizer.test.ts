import {describe,it,expect} from 'vitest';
import {optimize,evaluate,seasonPositions} from './lineupOptimizer';
describe('lineup optimizer',()=>{
 it('assigns flex globally without duplicating players',()=>{expect(optimize(['RB','FLEX'],[{id:'a',points:20,positions:['RB']},{id:'b',points:19,positions:['WR']},{id:'c',points:10,positions:['RB']}])).toEqual({points:39,ids:['a','b']});});
 it('handles negative scores and impossible lineups',()=>{expect(optimize(['QB'],[{id:'a',points:-2,positions:['QB']}])?.points).toBe(-2);expect(optimize(['QB','QB'],[{id:'a',points:10,positions:['QB']}])).toBeNull();});
 it('rejects missing scores and reconciles actual points',()=>{const row={players:['a','b'],starters:['a'],players_points:{a:10,b:20},points:10};expect(evaluate(['QB'],row,{a:['QB'],b:['QB']})?.left).toBe(10);expect(evaluate(['QB'],{...row,players_points:{a:10}},{a:['QB'],b:['QB']})).toBeNull();expect(evaluate(['QB'],{...row,points:11},{a:['QB'],b:['QB']})).toBeNull();});
});

it('supports observed empty slots without inventing extra vacancies',()=>{expect(evaluate(['QB','RB'],{players:['a'],starters:['a','0'],players_points:{a:10},points:10},{a:['QB']})?.ids).toEqual(['a','0']);expect(optimize(['QB'],[{id:'a',points:-2,positions:['QB']}])?.points).toBe(-2);});
it('matches exhaustive enumeration on deterministic varied fixtures',()=>{for(let seed=0;seed<100;seed++){const slots=['RB','WR','FLEX'];const players=Array.from({length:6},(_,i)=>({id:String(i),points:(seed*13+i*7)%31-10,positions:[i%2?'RB':'WR']}));let best=-Infinity;for(const a of players)for(const b of players)for(const c of players)if(new Set([a.id,b.id,c.id]).size===3&&a.positions.includes('RB')&&b.positions.includes('WR'))best=Math.max(best,a.points+b.points+c.points);expect(optimize(slots,players)?.points).toBe(best);}});

it('preserves multi-position metadata and scopes confirmed historical exceptions',()=>{
 const players={p:{name:'Cordarrelle Patterson',position:'RB'},h:{name:'Travis Hunter',position:'DB'},m:{name:'Multi',position:'RB',fantasy_positions:['RB','WR']}};
 expect(seasonPositions('2019',players).OAK).toEqual(['DEF']);
 expect(seasonPositions('2021',players).p).toEqual(['RB','WR']);
 expect(seasonPositions('2025',players).h).toContain('WR');
 expect(seasonPositions('2026',players).p).toEqual(['RB']);
 expect(seasonPositions('2026',players).h).toEqual(['DB']);
 expect(seasonPositions('2026',players).OAK).toBeUndefined();
 expect(seasonPositions('2026',players).m).toEqual(['RB','WR']);
 for(const [year,id,slot] of [['2019','OAK','DEF'],['2021','p','WR'],['2025','h','WR']])expect(evaluate([slot],{players:[id],starters:[id],players_points:{[id]:10},points:10},seasonPositions(year,players))?.optimal).toBe(10);
});
