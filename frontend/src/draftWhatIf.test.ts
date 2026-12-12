import {it,expect} from 'vitest';
import {rankDraftAlternatives,replayFullSeason,replayStandings,summarizeSwap,swapWeek,swapWeekDetailed} from './draftWhatIf';
it('compares matched optimized scores and swaps head-to-head opponents',()=>{const row=(roster_id:number,id:string,points:number)=>({roster_id,matchup_id:1,points,players:[id],starters:[id],players_points:{[id]:points}});const rows=[row(1,'a',10),row(2,'b',20)];expect(swapWeek(['RB'],rows,{a:['RB'],b:['RB']},{id:'a',roster:1},{id:'b',roster:2},'swap')).toEqual({delta:10,base:10,alternative:20,wins:1});expect(swapWeek(['RB'],rows,{a:['RB'],b:['RB']},{id:'a',roster:1},{id:'b',roster:1},'swap')).toBeNull();});

it('replays both divisions and rejects unresolved score ties',()=>{const rows=[{roster_id:1,matchup_id:1,points:20},{roster_id:2,matchup_id:1,points:10},{roster_id:3,matchup_id:2,points:30},{roster_id:4,matchup_id:2,points:5}];const ids=['1','2','3','4'],d={'1':'a','2':'a','3':'b','4':'b'};expect(replayStandings([rows],ids,d,[{}])?.map(x=>x.id)).toEqual(['3','1','2','4']);expect(replayStandings([rows],ids,d,[{1:10}])).toBeNull();});

const ids = ['1','2','3','4'];
const divisions = {'1':'a','2':'a','3':'b','4':'b'};
const rows: Parameters<typeof swapWeekDetailed>[1] = [
  {roster_id:1,matchup_id:1,points:100.001,players:['a'],starters:['a'],players_points:{a:100.001}},
  {roster_id:2,matchup_id:1,points:100.002,players:['b'],starters:['b'],players_points:{b:100.002}},
  {roster_id:3,matchup_id:2,points:100.003},
  {roster_id:4,matchup_id:2,points:10},
];

it('uses sub-cent scores for matchup outcomes, points tiebreaks and focal wins', () => {
  const result = swapWeekDetailed(['RB'],rows,{a:['RB'],b:['RB']},{id:'a',roster:1},{id:'b',roster:2},'swap');
  expect(result?.wins).toBe(1);
  expect(replayStandings([rows],ids,divisions,[{}])?.[1]).toMatchObject({id:'2',w:1,pf:100.002,pa:100.001});
  expect(replayStandings([rows],ids,divisions,[result!.changed])?.map(row=>row.id)).toEqual(['3','1','2','4']);
});

it('does not turn decimal lineup ties into wins through binary addition', () => {
  const teams: Parameters<typeof swapWeekDetailed>[1] = [
    {roster_id:1,matchup_id:1,points:0.3,players:['a','c'],starters:['a','c'],players_points:{a:0.1,c:0.2}},
    {roster_id:2,matchup_id:1,points:0.3,players:['b','d'],starters:['b','d'],players_points:{b:0.3,d:0}},
  ];
  const result = swapWeekDetailed(['RB','WR'],teams,{a:['RB'],b:['RB'],c:['WR'],d:['WR']},
    {id:'a',roster:1},{id:'b',roster:2},'swap');
  expect(result?.baseline).toEqual({1:0.3,2:0.3});
  expect(result?.wins).toBe(0.5);
});

it('ranks partial comparisons by gain per matched week and reports their coverage', () => {
  const results = [
    {pick:8,weeks:0,delta:0,wins:0},
    {pick:9,weeks:6,delta:30,wins:2},
    {pick:10,weeks:2,delta:16,wins:1},
  ];
  expect(rankDraftAlternatives(results,6)).toEqual({
    fullSeason:null,
    matchedWeek:{...results[2],pointsPerWeek:8,winsPerWeek:0.5,compared:2},
  });
  expect(rankDraftAlternatives([results[1]],6).fullSeason).toMatchObject({pick:9,advantage:-30});
  expect(rankDraftAlternatives([{pick:9,weeks:4,delta:0,wins:0}],6).matchedWeek).toBeNull();
});

it('keeps matched-week evidence when seeding is withheld for incomplete coverage', () => {
  const result = swapWeekDetailed(['RB'],rows,{a:['RB'],b:['RB']},{id:'a',roster:1},{id:'b',roster:2},'swap');
  expect(summarizeSwap(2,[result,null])).toMatchObject({weeks:1,wins:1});
  expect(replayFullSeason([rows],2,ids,divisions,[result])).toBeNull();
  expect(replayFullSeason([rows,rows],2,ids,divisions,[result,null])).toBeNull();
  expect(replayFullSeason([rows],1,ids,divisions,[result])?.changed[1].id).toBe('1');
});
