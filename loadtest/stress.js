// Closed model: ramping VUs (no think time) until the thresholds break; the last passing step is the ceiling.
// k6 aborts the run as soon as a threshold is crossed. Env: STRESS_MAX_VUS (default 400).
import { oneRequest } from './common.js';

const MAX = Number(__ENV.STRESS_MAX_VUS || 400);
const step = Math.round(MAX / 8);
const stages = [];
for (let i = 1; i <= 8; i++) stages.push({ duration: '15s', target: step * i });

export const options = {
  scenarios: { ramp: { executor: 'ramping-vus', startVUs: 1, stages, gracefulRampDown: '5s' } },
  thresholds: {
    http_req_failed: [{ threshold: 'rate<0.01', abortOnFail: true, delayAbortEval: '10s' }],
    http_req_duration: [{ threshold: 'p(95)<300', abortOnFail: true, delayAbortEval: '10s' }],
  },
};

export default oneRequest;
