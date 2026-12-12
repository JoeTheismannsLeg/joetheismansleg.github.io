import {expect,it} from 'vitest';
import {formatBuildAge} from './buildTime';

it('describes elapsed build time in the largest applicable unit',()=>{
 const stamp='2026-12-11T00:00:00Z';
 const built=Date.parse(stamp);
 const day=86_400_000;
 for(const [elapsed,label] of [
  [59_000,'less than a minute ago'],[2*60_000,'2 minutes ago'],[3*3_600_000,'3 hours ago'],
  [4*day,'4 days ago'],[2*7*day,'2 weeks ago'],[2*30*day,'2 months ago'],[2*365*day,'2 years ago'],
 ] as const) expect(formatBuildAge(stamp,built+elapsed)).toBe(label);
 expect(formatBuildAge(stamp,built-2*60_000)).toBe('in 2 minutes');
 expect(formatBuildAge('not a timestamp',built)).toBeNull();
});
