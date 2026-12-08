// Perfiles de carga compartidos por todos los scripts de k6.
// El banco de pruebas elige el perfil con la variable PERFIL; la URL de la API llega en API_URL (.env).

// Cuantos usuarios virtuales (VUs) hay en cada momento de la prueba.
export const PERFILES = {
  // Humo: 1 usuario medio minuto. Comprueba que el script y la API funcionan; no carga nada.
  humo: [
    { duration: '5s', target: 1 },
    { duration: '25s', target: 1 },
  ],
  // Carga: el trafico "normal" esperado. Sube a 20 usuarios, lo mantiene y baja.
  carga: [
    { duration: '30s', target: 20 },
    { duration: '1m', target: 20 },
    { duration: '30s', target: 0 },
  ],
  // Estres: sube por escalones hasta 100 usuarios para ver donde empieza a degradarse.
  estres: [
    { duration: '1m', target: 50 },
    { duration: '2m', target: 100 },
    { duration: '1m', target: 100 },
    { duration: '30s', target: 0 },
  ],
  // Pico: trafico normal y de golpe 200 usuarios (una oferta, un enlace viral...).
  pico: [
    { duration: '10s', target: 5 },
    { duration: '10s', target: 200 },
    { duration: '30s', target: 200 },
    { duration: '10s', target: 0 },
  ],
};

// Umbrales: si alguno no se cumple, el paso sale como "Falló" en el banco (k6 termina con codigo 99).
export const UMBRALES = {
  http_req_failed: ['rate<0.01'],          // menos de un 1 % de peticiones con error
  http_req_duration: ['p(95)<800'],        // el 95 % responde en menos de 800 ms
  checks: ['rate>0.99'],                   // los check() del script se cumplen en mas del 99 %
};

export const API = `${(__ENV.API_URL || 'http://localhost:4000').replace(/\/$/, '')}/api/v1`;
export const RAIZ_API = (__ENV.API_URL || 'http://localhost:4000').replace(/\/$/, '');

export function opciones(umbralesExtra = {}) {
  const perfil = __ENV.PERFIL || 'humo';
  if (!PERFILES[perfil]) throw new Error(`Perfil '${perfil}' desconocido. Usa: ${Object.keys(PERFILES).join(', ')}`);
  return {
    scenarios: {
      [perfil]: { executor: 'ramping-vus', startVUs: 0, stages: PERFILES[perfil], gracefulRampDown: '10s' },
    },
    thresholds: { ...UMBRALES, ...umbralesExtra },
  };
}
