// Shared request mix and thresholds for the smoke / load / stress scripts.
// 80% product search (randomized q / category / sort / page), 20% bestsellers.
import http from 'k6/http';
import { check } from 'k6';

export const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

// Real fragments of seeded product names; '' = browse without a text query.
const QUERIES = ['gesic', 'cillin', 'vit', 'zol', 'statin', 'tuss', 'derm', 'glu', ''];
const CATEGORIES = [
  null, 'analgesics', 'antibiotics', 'antihypertensives', 'antihistamines', 'vitamins', 'antacids',
  'cough-and-cold', 'dermatologicals', 'ophthalmologicals', 'antidiabetics', 'antifungals', 'cardiovascular',
];
const SORTS = ['price_asc', 'price_desc'];

const pick = (list) => list[Math.floor(Math.random() * list.length)];

export const thresholds = {
  http_req_failed: ['rate<0.01'],
  http_req_duration: ['p(95)<300'],
};

export function oneRequest() {
  let res;
  if (Math.random() < 0.8) {
    const params = [`page=${1 + Math.floor(Math.random() * 5)}`, `sort=${pick(SORTS)}`];
    const q = pick(QUERIES);
    if (q) params.push(`q=${q}`);
    const category = pick(CATEGORIES);
    if (category) params.push(`category=${category}`);
    res = http.get(`${BASE_URL}/api/products/search?${params.join('&')}`, { tags: { name: 'search' } });
  } else {
    res = http.get(`${BASE_URL}/api/analytics/bestsellers`, { tags: { name: 'bestsellers' } });
  }
  check(res, { 'status 200': (r) => r.status === 200 });
}
