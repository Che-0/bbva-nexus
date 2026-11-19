import { check, sleep } from 'k6';
import http from 'k6/http';

// Configuración de escenarios de estrés y umbrales de calidad (SLA bancario)
export const options = {
  stages: [
    { duration: '10s', target: 10 }, // Rampa de subida a 10 usuarios concurrentes
    { duration: '20s', target: 15 }, // Carga sostenida con 15 usuarios concurrentes
    { duration: '10s', target: 0 },  // Rampa de enfriamiento
  ],
  thresholds: {
    http_req_duration: ['p(95)<800'], // El 95% de las respuestas deben tardar menos de 800ms
    http_req_failed: ['rate<0.01'],   // Menos del 1% de fallos permitidos
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:8000';
const BEARER_TOKEN = __ENV.API_TOKEN || 'bbva-nexus-secret-token-2026';

export default function () {
  const params = {
    headers: {
      'Authorization': `Bearer ${BEARER_TOKEN}`,
      'Content-Type': 'application/json',
    },
  };

  // 1. Petición al Padrón de Cuentas Corporativas
  const resUsers = http.get(`${BASE_URL}/api/v1/users/`, params);
  check(resUsers, {
    '[Users API] status es 200': (r) => r.status === 200,
    '[Users API] JSON contiene resultados': (r) => r.json('status') === 'success',
  });

  sleep(0.5);

  // 2. Petición al Historial de Transacciones SPEI
  const resTx = http.get(`${BASE_URL}/api/v1/transactions/`, params);
  check(resTx, {
    '[SPEI API] status es 200': (r) => r.status === 200,
    '[SPEI API] tiempo de respuesta < 500ms': (r) => r.timings.duration < 500,
  });

  sleep(1);
}