import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '20s', target: 5 },
    { duration: '40s', target: 10 },
    { duration: '20s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.05'],
    http_req_duration: ['p(95)<1000'],
  },
};

const BASE_URL = 'http://mock-api:8000';

export default function () {
  const unique = `${__VU}-${__ITER}-${Date.now()}`;
  const username = `user_${unique}`;
  const password = '123456';

  const registerPayload = JSON.stringify({
    username: username,
    password: password,
    first_name: 'Ivan',
    last_name: 'Petrov',
  });

  const params = {
    headers: { 'Content-Type': 'application/json' },
  };

  const registerRes = http.post(`${BASE_URL}/register`, registerPayload, params);
  check(registerRes, {
    'register status is 200': (r) => r.status === 200,
  });

  const loginPayload = JSON.stringify({
    username: username,
    password: password,
  });

  const loginRes = http.post(`${BASE_URL}/login`, loginPayload, params);
  check(loginRes, {
    'login status is 200': (r) => r.status === 200,
    'token exists': (r) => Boolean(r.json('access_token')),
  });

  const token = loginRes.json('access_token');

  const userRes = http.get(`${BASE_URL}/user`, {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  check(userRes, {
    'user status is 200': (r) => r.status === 200,
    'first name exists': (r) => r.json('first_name') === 'Ivan',
    'last name exists': (r) => r.json('last_name') === 'Petrov',
  });

  sleep(1);
}
