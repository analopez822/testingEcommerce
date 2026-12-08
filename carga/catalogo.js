// Navegar por el catalogo como un cliente: categorias, lista, busqueda y ficha de producto.
import http from 'k6/http';
import { check, group, sleep } from 'k6';
import { API, opciones } from './lib/perfiles.js';

// Umbrales por endpoint (ademas de los generales): la ficha de producto debe ser rapida.
export const options = opciones({
  'http_req_duration{name:producto-ficha}': ['p(95)<600'],
});

const BUSQUEDAS = ['bolso', 'mochila', 'camiseta', 'zapatillas', 'reloj'];
const aleatorio = (lista) => lista[Math.floor(Math.random() * lista.length)];

export default function () {
  group('categorias', () => {
    const r = http.get(`${API}/categories`, { tags: { name: 'categorias' } });
    check(r, { 'categorias responde 200': (res) => res.status === 200 });
  });

  let slugs = [];
  group('lista de productos', () => {
    const pagina = 1 + Math.floor(Math.random() * 3);
    const r = http.get(`${API}/products?page=${pagina}&pageSize=24`, { tags: { name: 'productos-lista' } });
    check(r, {
      'lista responde 200': (res) => res.status === 200,
      'lista trae productos': (res) => (res.json('items') || []).length > 0,
    });
    slugs = (r.status === 200 ? r.json('items') : []).map((p) => p.slug).filter(Boolean);
  });
  sleep(1 + Math.random() * 2);       // el cliente mira la pagina antes de seguir

  group('busqueda', () => {
    const r = http.get(`${API}/products?search=${aleatorio(BUSQUEDAS)}`, { tags: { name: 'productos-busqueda' } });
    check(r, { 'busqueda responde 200': (res) => res.status === 200 });
  });
  sleep(1);

  if (slugs.length) {
    group('ficha de producto', () => {
      const r = http.get(`${API}/products/${aleatorio(slugs)}`, { tags: { name: 'producto-ficha' } });
      check(r, {
        'ficha responde 200': (res) => res.status === 200,
        'ficha trae el producto': (res) => Boolean(res.json('product')),
      });
    });
  }
  sleep(1 + Math.random() * 2);
}
