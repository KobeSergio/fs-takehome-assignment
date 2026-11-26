// Open model: 16,384 concurrent users x ~5 s think time = ~3,300 req/s.
// ramping-arrival-rate keeps issuing requests at the target rate even if the server slows down,
// so queueing shows up as latency / dropped_iterations instead of being hidden by throttled VUs.
//
// Env: TARGET_RPS (default 3300), RAMP (default 60s, time to reach target), DURATION (default 60s, hold),
//      MAX_VUS (default 3000).
import { oneRequest, thresholds } from './common.js';

const TARGET_RPS = Number(__ENV.TARGET_RPS || 3300);
const MAX_VUS = Number(__ENV.MAX_VUS || 3000);

export const options = {
  scenarios: {
    users: {
      executor: 'ramping-arrival-rate',
      startRate: Math.max(10, Math.round(TARGET_RPS / 20)),
      timeUnit: '1s',
      preAllocatedVUs: Math.min(500, MAX_VUS),
      maxVUs: MAX_VUS,
      stages: [
        { target: TARGET_RPS, duration: __ENV.RAMP || '60s' },
        { target: TARGET_RPS, duration: __ENV.DURATION || '60s' },
      ],
    },
  },
  thresholds,
};

export default oneRequest;
