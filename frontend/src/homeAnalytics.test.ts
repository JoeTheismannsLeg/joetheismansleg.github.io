import {describe,it,expect} from 'vitest';
import {homeStage,weeklyAwards,recentCompleted,seasonAwards,postseasonAwards,careerMilestones} from './homeAnalytics';
describe('league home',()=>{
 it('distinguishes season stages',()=>{expect(homeStage({complete:false,current_week:0,completed_week:0},13)).toBe('Preseason');expect(homeStage({complete:false,current_week:14,completed_week:13},13)).toBe('Playoffs');expect(homeStage({complete:true,current_week:17,completed_week:17},13)).toBe('Season complete');});
 it('rejects incomplete weeks and preserves tied award holders',()=>{const rows=[{roster_id:1,matchup_id:1,points:100},{roster_id:2,matchup_id:1,points:90},{roster_id:3,matchup_id:2,points:100},{roster_id:4,matchup_id:2,points:80}];expect(weeklyAwards(['1','2','3','4'],rows)[0].rows.length).toBe(2);expect(weeklyAwards(['1','2','3','4'],rows.slice(0,3))).toEqual([]);expect(weeklyAwards(['1','2','3','4'],rows)[4].rows[0].value).toBe(20);});
 it('filters and orders completed transactions',()=>{expect(recentCompleted([{status:'complete',type:'trade',created:1},{status:'failed',type:'waiver',created:3},{status:'complete',type:'free_agent',created:2}]).map(x=>x.created)).toEqual([2,1]);});
});

it('labels completed latest offseason separately',()=>expect(homeStage({complete:true,current_week:17,completed_week:17},13,true)).toBe('Offseason'));
it('season awards require all weeks',()=>{const rows=[{roster_id:1,matchup_id:1,points:100},{roster_id:2,matchup_id:1,points:80}];expect(seasonAwards(['1','2'],[rows],2)).toEqual([]);expect(seasonAwards(['1','2'],[rows,rows],2)[0].rows[0].value).toBe(200);});
it('postseason awards exclude unfinished series',()=>{const g={teams:['1','2'],scores:[200,180],status:'complete',weeks:[14,15],winner:'1'};expect(postseasonAwards([g,{...g,status:'in_progress',scores:[300,100]}],15)[0].rows[0].value).toBe(20);expect(postseasonAwards([g],14)).toEqual([]);});
it('recognizes career milestones and breaks streak on ties',()=>{const prior=Array.from({length:24},()=>({points:100,win:true}));expect(careerMilestones(prior,[110],120,true,['W','W','W','W','W'])).toEqual(['set a new league scoring record: 120.00','reached 25 regular-season career wins','5 consecutive regular-season wins']);expect(careerMilestones(prior,[130],100,false,['W','W','W','W','W','T'])).toEqual([]);});
