// Comprobar que la API esta viva y lista (base de datos y Redis conectados). La linea base mas barata.
import http from 'k6/http';
import { check, sleep } from 'k6';
import { RAIZ_API, opciones } from './lib/perfiles.js';

export const options = opciones();

export default function () {
  const vivo = http.get(`${RAIZ_API}/health`, { tags: { name: 'salud' } });
  check(vivo, { 'API viva (200)': (r) => r.status === 200 });

  const lista = http.get(`${RAIZ_API}/health/ready`, { tags: { name: 'salud-lista' } });
  check(lista, { 'API lista: BD y Redis (200)': (r) => r.status === 200 });
  sleep(1);
}
