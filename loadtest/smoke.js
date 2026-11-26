// Sanity check: 2 VUs for 30 s.
import { sleep } from 'k6';
import { oneRequest, thresholds } from './common.js';

export const options = { vus: 2, duration: '30s', thresholds };

export default function () {
  oneRequest();
  sleep(0.2);
}
