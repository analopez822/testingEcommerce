# Guía del framework (explicada paso a paso)

Esta guía explica **cómo está organizado el framework de pruebas y cómo añadir cosas nuevas sin repetirte**.
Los trozos de código de esta guía son **ejemplos para entender**; no están en el proyecto salvo que se diga lo contrario.

---

## 1. La idea en una frase

> **Cada cosa se escribe una sola vez y vive en un solo sitio. Los tests solo dicen _qué_ quieren hacer, nunca _cómo_.**

Piensa en un restaurante:

| En el restaurante | En el framework | Qué hace |
|---|---|---|
| El **cliente** pide "una pizza" | El **test** | Dice qué quiere: `app.login.iniciar_sesion(...)` |
| El **camarero** | La **page** (`LoginPage`...) | Sabe hablar con una pantalla concreta |
| Los **utensilios** (cuchillo, tenedor) | Los **componentes** (`ChatDialogo`, `AgGrid`...) | Piezas que se usan en muchas pantallas |
| La **receta** de varios pasos | Los **flujos** (`login_como`...) | Una secuencia que se repite en muchos tests |
| El **libro de la despensa** | `core/vocabulario.py` y `datos/` | Los nombres y datos que se repiten |
| La **llave de la caja fuerte** | `.env` + `core/config.py` | Usuarios y contraseñas, fuera del código |

Si el cliente (el test) tuviera que saber dónde está cada cuchillo, cualquier cambio en la cocina rompería todos los pedidos.
Por eso **el test nunca busca botones: se lo pide a la page**.

---

## 2. El mapa de carpetas

```
testingEcommerce/
├── .env                  <- tus usuarios y contraseñas (NO se sube a git)
├── .env.example          <- plantilla para quien clone el repo
├── conftest.py           <- da a cada test la fixture `app`
├── run.py                <- el menú para ejecutar tests
│
├── core/                 <- los cimientos
│   ├── config.py         <- URL de la tienda + usuarios por rol
│   ├── base_page.py      <- cosas de Playwright que todas las pages usan
│   └── vocabulario.py    <- textos/selectores que aparecen en MÁS de una pantalla
│
├── pages/
│   ├── aplicacion.py     <- `app`: reparte todas las pages
│   └── shared/           <- una page por pantalla
│       ├── login_page.py, navegacion_page.py, catalogo_page.py ...
│       └── cuenta/       <- Mi cuenta, dividida en secciones
│           ├── datos.py, pedidos.py, direcciones.py, devoluciones.py
│
├── components/           <- piezas reutilizables (se usan en varias pantallas)
│   ├── ag_grid.py        <- la tabla AG Grid
│   ├── chat.py           <- el chat con la tienda
│   └── lista_tarjetas.py <- las listas de pedidos/direcciones/mensajes
│
├── flows/                <- recetas de varios pasos
│   ├── auth.py           <- login_como, abrir_mi_cuenta, abrir_administracion
│   ├── compra.py         <- de la home a "Finalizar compra"
│   └── cuenta.py         <- abrir pedidos / direcciones
│
├── datos/prueba.py       <- direcciones, tarjetas y producto de prueba
│
└── tests/
    ├── admin/ customer/ superadmin/   <- tests de la tienda, por rol
    └── framework/                     <- tests del propio framework (no necesitan la tienda)
```

**Regla para saber dónde mirar:** ¿se trata de _una_ pantalla? → `pages/`. ¿De algo que sale en _varias_? → `components/`
o `core/vocabulario.py`. ¿De varios pasos seguidos? → `flows/`. ¿Un dato de prueba? → `datos/`.

---

## 3. Antes y después: un test de verdad

**Antes** (8 líneas solo para entrar, copiadas 12 veces en 7 archivos):

```python
app_login.navegar()
app_navegacion.buscar_por_rol("link", name=app_navegacion._login_boton).click()
expect(app_login.buscar_por_texto(app_login._texto)).to_be_visible()
app_login.fill_box(app_login._email, app_login._correo_usuario)
app_login.fill_box(app_login._password, app_login._contrasenia_usuario)
app_login.buscar_por_rol("button", name=app_login._boton_entrar).nth(1).click()
toast = app_login.buscar_por_texto(app_login._login_exito)
expect(toast).to_be_visible()
```

**Ahora** (una línea):

```python
from flows.auth import login_como

def test_algo(self, app: Aplicacion):
    login_como(app, "customer")
```

Si mañana el botón "Entrar" cambia, se arregla **en** `LoginPage.enviar_credenciales` y todos los tests que entran quedan arreglados.

---

## 4. Cada pieza, explicada con un ejemplo

### 4.1 `config.py` — "¿quién soy y dónde estoy?"

Los usuarios ya no están escritos en el código. Se piden **por rol**:

```python
from core import config

usuario = config.usuario("customer")     # roles: "customer", "admin", "superadmin"
usuario.email                            # sale del .env: CUSTOMER_EMAIL
usuario.contrasenia                      # sale del .env: CUSTOMER_PASSWORD
config.BASE_URL                          # sale del .env: BASE_URL (por defecto http://localhost:5173/)
```

> Si falta una variable, el framework te lo dice claro: *"Falta la variable 'ADMIN_PASSWORD'. Copia .env.example a .env"*.

### 4.2 `vocabulario.py` — "un nombre, un sitio"

Aquí viven **solo** los textos y selectores que salen en **más de una pantalla**. Antes había
`finalizar_compra._cancelar` y `mi_cuenta._boton_cancelar`, los dos valían `"Cancelar"`. Ahora:

```python
# core/vocabulario.py
class Boton:
    CANCELAR = "Cancelar"

# en cualquier page:
from core.vocabulario import Boton
self.click_boton(Boton.CANCELAR)
```

Si la tienda cambia "Cancelar" por "Cerrar", **tocas una línea**.

### 4.3 `BasePage` — "las herramientas que todos tienen"

Todas las pages heredan de ella. Tiene lo básico: `navegar()`, `click_boton()`, `fill_box()`, `buscar_por_texto()`...
y un método muy usado que antes se escribía a mano en decenas de sitios:

```python
# antes
expect(app_login.buscar_por_texto("Dirección guardada")).to_be_visible()
# ahora
app.finalizar_compra.debe_ver("Dirección guardada")
# si el texto sale varias veces en pantalla:
app.finalizar_compra.debe_ver("Dirección guardada", primero=True)
```

### 4.4 Una page — "el camarero de una pantalla"

Tiene **dos cosas**: los locators (los "nombres" de lo que hay en pantalla) y **métodos** (lo que se puede hacer).
Los tests usan los métodos; los locators son privados (empiezan por `_`).

```python
class LoginPage(BasePage):
    def __init__(self, page):
        super().__init__(page)
        self._email = Campo.EMAIL                  # <- viene del vocabulario
        self._boton_entrar = "Entrar"

    def enviar_credenciales(self, email, contrasenia):
        self.fill_box(self._email, email)
        self.fill_box(self._password, contrasenia)
        self.buscar_por_rol("button", name=self._boton_entrar).nth(1).click()

    def iniciar_sesion(self, usuario):             # login correcto: además comprueba el toast
        self.enviar_credenciales(usuario.email, usuario.contrasenia)
        self.debe_ver(self._login_exito)
```

Fíjate en que **hay dos métodos parecidos a propósito**: `enviar_credenciales` no comprueba nada (sirve también para el login
que debe _fallar_) e `iniciar_sesion` lo usa y añade la comprobación. **Se reutiliza, no se copia.**

### 4.5 Un componente — "un utensilio que sirve en varias cocinas"

Un componente es una page **de una pieza**, no de una pantalla entera. El chat sale en "Mis pedidos" **y** en la zona de
admin, así que no pertenece a ninguna de las dos:

```python
chat = app.mi_cuenta.chat
chat.abrir()
chat.enviar("Hola")
chat.debe_mostrar("Hola")
```

Y como cada ventana tiene su propia `Aplicacion`, el **mismo** componente sirve para el cliente y para el admin:

```python
admin = app.nueva_sesion()                 # otra ventana en incógnito
admin.mi_cuenta.chat.abrir_conversacion_con("Ana")
```

Otro ejemplo: la tabla del admin. Pulsar "Acciones > Aprobar" de una fila se repetía 3 veces; ahora es un método:

```python
AgGrid(page).accion_en_fila("P-2026-4274 Ana Redondo", "Aprobar")
```

### 4.6 Las secciones de "Mi cuenta" — "una clase enorme, partida en trozos"

`MiCuentaPage` tenía 104 líneas con 6 pantallas mezcladas. Ahora es un contenedor sin locators propios:

```python
app.mi_cuenta.datos          # Mis datos
app.mi_cuenta.pedidos        # Mis pedidos
app.mi_cuenta.direcciones    # Direcciones
app.mi_cuenta.devoluciones   # Devoluciones
app.mi_cuenta.chat           # Chat
```

Cada sección tiene **solo** lo suyo. Cuando buscas "el botón de cancelar pedido", sabes que está en `cuenta/pedidos.py`.

### 4.7 `Aplicacion` y la fixture `app` — "un solo mando para todo"

Antes había 7 fixtures (`app_login`, `app_navegacion`...) y cada test tenía que importarlas y pedirlas una a una.
Ahora **todo cuelga de** `app`:

```python
def test_algo(self, app: Aplicacion):
    app.login          # LoginPage
    app.navegacion     # NavegacionPage
    app.catalogo       # CatalogoPage
    app.mi_cuenta      # MiCuentaPage (y sus secciones)
```

Cada page se crea **solo la primera vez que la usas**, así que no gasta nada en las que no necesitas.

### 4.8 Los flujos — "recetas"

Un flujo es una función que encadena pasos que se repiten en muchos tests:

```python
# flows/auth.py (ya existe)
def login_como(app, rol):
    app.login.navegar()
    app.navegacion.ir_a_login()
    app.login.debe_mostrar_formulario()
    app.login.iniciar_sesion(config.usuario(rol))
```

Los flujos se **componen** entre ellos: `abrir_mi_cuenta` usa `login_como`, y `abrir_primer_pedido` usa `abrir_mi_cuenta`.
Un test de devoluciones empieza con **una línea** (`abrir_primer_pedido(app)`) en vez de 25.

### 4.9 `datos/prueba.py` — "los datos, aparte"

Antes "Ana Maria", "Calle Falsa 123", `4242424242424242`... estaban escritos dentro de cada test. Ahora:

```python
from datos.prueba import DIRECCION, TARJETA_VALIDA

app.finalizar_compra.rellenar_direccion(DIRECCION)
app.pago_tarjeta.pagar_con_tarjeta(TARJETA_VALIDA)
```

---

## 5. Recetas: "quiero hacer X, ¿qué toco?"

### 5.1 Un botón nuevo en una pantalla que ya existe

Ejemplo inventado: en Mis pedidos aparece un botón "Repetir pedido".

1. **¿Ese texto ya existe en otra pantalla?** Búscalo en `core/vocabulario.py`. Si está → úsalo. Si no, sigue.
2. Añade el locator **en la page de esa pantalla** (`cuenta/pedidos.py`):
   ```python
     self._boton_repetir_pedido: str = "Repetir pedido"
   ```
3. Añade un **método** que diga qué se hace con él:
   ```python
     def repetir_pedido(self) -> None:
         self.click_boton(self._boton_repetir_pedido)
         self.debe_ver("Pedido añadido al carrito")
   ```
4. En el test: `app.mi_cuenta.pedidos.repetir_pedido()`. Fin. El test **no** conoce el texto del botón.

### 5.2 Un texto que **ya existe** y quieres usar en otra pantalla

Es justo el caso que querías evitar ("el botón se llama igual en otro sitio"). **No** crees `_boton_cancelar_2`:

1. Muévelo a `core/vocabulario.py` (si no estaba ya) y dale un nombre claro: `Boton.CANCELAR`.
2. En las dos pages: `self._cancelar = Boton.CANCELAR`.

Regla: **si lo escribes por segunda vez, es hora de moverlo al vocabulario.**

### 5.3 Una pantalla nueva (ejemplo inventado: "Suscripción")

1. Crea `pages/shared/suscripcion_page.py`:
   ```python
     class SuscripcionPage(BasePage):
         def __init__(self, page):
             super().__init__(page)
             self._titulo = "Tu suscripción"
             self._boton_darse_de_baja = "Darme de baja"

         def darse_de_baja(self):
             self.click_boton(self._boton_darse_de_baja)
             self.debe_ver("Suscripción cancelada")
   ```
2. Regístrala en `pages/aplicacion.py` (3 líneas):
   ```python
     @cached_property
     def suscripcion(self) -> SuscripcionPage:
         return SuscripcionPage(self.page)
   ```
3. Úsala: `app.suscripcion.darse_de_baja()`. **No** hay que tocar `conftest.py` ni importar nada en el test.

Si la pantalla es una **sección de Mi cuenta**, créala en `pages/shared/cuenta/` y cuélgala de `MiCuentaPage` (un `self.suscripcion = SuscripcionSeccion(page)` en su `__init__`).

### 5.4 Un componente nuevo (ejemplo inventado: un "Selector de fechas")

¿Aparece en **dos o más** pantallas? Entonces es un componente:

```python
# components/selector_fecha.py
class SelectorFecha(BasePage):
    def elegir(self, dia: int, mes: str):
        self.click_boton("Abrir calendario")
        self.click_boton(mes)
        self.click_boton(str(dia))
```

Y se **cuelga** de las pages que lo usan: `self.fecha = SelectorFecha(page)` → `app.pedidos.fecha.elegir(14, "Marzo")`.

### 5.5 Un flujo nuevo

¿Vas a escribir los mismos 4+ pasos en un segundo test? Hazlo flujo en `flows/`:

```python
def reembolsar_primera_devolucion(admin, fila):
    abrir_administracion(admin)
    admin.mi_cuenta.devoluciones.abrir()
    admin.mi_cuenta.devoluciones.reembolsar(fila)
```

### 5.6 Un test nuevo

```python
# tests/customer/test_suscripcion.py
from flows.auth import abrir_mi_cuenta
from pages.aplicacion import Aplicacion

class TestSuscripcion:
    def test_darse_de_baja(self, app: Aplicacion):
        abrir_mi_cuenta(app)
        app.suscripcion.darse_de_baja()
```

Crea el archivo y `run.py` **lo detecta solo**, sin reiniciar el menú. Fíjate: **no hay** `import` **de fixtures ni de pages**; solo `app`.

### 5.7 "La tienda cambió un texto"

Busca el texto antiguo con la búsqueda del editor (`"Guardar dirección"`). Debería salir **una vez** en `pages/` o `vocabulario.py`.
Cámbialo ahí. Si sale en más de un sitio, ya sabes qué mover al vocabulario (receta 5.2).

---

## 6. ¿Dónde va esto? (chuleta)

| Tengo... | Va en... |
|---|---|
| Un texto/selector de **una** pantalla | atributo `_algo` de su page |
| Un texto/selector que sale en **2+** pantallas | `core/vocabulario.py` |
| Algo que se **hace** (clic + comprobar) | método de la page |
| Una pieza que sale en 2+ pantallas (chat, tabla, lista) | `components/` |
| 4+ pasos que se repiten en varios tests | `flows/` |
| Un nombre, dirección, tarjeta de prueba | `datos/prueba.py` |
| Un correo o contraseña | `.env` (nunca en el código) |
| Un `expect(...)` | casi siempre `debe_ver(...)` o un método de la page |

---

## 7. Lo que NO hay que hacer

- Escribir un texto de la tienda **dentro de un test** (salvo comprobaciones de una sola vez, muy específicas).
- Crear `_boton_x` y `_boton_x2` con el mismo valor.
- Que un test llame a `app.login._email` y rellene campos a mano si ya existe un método (`enviar_credenciales`).
- Pedir los datos de un usuario a una page (`app.login._correo_usuario` ya no existe): usa `config.usuario("customer")`.
- Copiar los pasos de login: usa `login_como(app, rol)`.
- Importar fixtures desde `conftest` en los tests (pytest las encuentra solo).

---

## 8. Puesta en marcha

```bash
pip install -r requirements.txt
playwright install
copy .env.example .env     # y rellena los usuarios reales
python run.py --ui         # banco de pruebas en el navegador (ver sección 11)
python run.py              # menú interactivo de terminal
python run.py tests/framework --headless    # tests del framework (no necesitan la tienda)
```

---

## 9. Lo que se queda para más adelante

- **Locators con tipo** (`Boton("Entrar")`, `Campo("email")`): no se hizo; los locators siguen siendo texto. Es el siguiente paso si quieres
que un test no tenga que saber si algo es CSS o texto.
- **Login una sola vez por rol** con `storage_state` de Playwright (hoy cada test entra de cero; es lo que más acelera la suite).
- `data-testid` **en la tienda**: con ellos los tests no dependerían de los textos y no se romperían al cambiar un copy.
- Dos cosas del código original que **se respetaron tal cual** pero conviene revisar (hay un comentario `OJO`/`TODO` en el código):
el chat del admin escribe en la ventana del cliente (`tests/customer/test_chat.py`), y al cancelar un pedido nunca se comprueba el mensaje de "cancelado".

## 10. Titulo de prueba para mostrar a ana

**esto estará en negrita** lo demas estará en normal *y esto será una prueba*

```
    print("hola mundo")
```

1. enumeracion
2. test

- test
- test2

---

## 11. El banco de pruebas (la interfaz visual)

```bash
python run.py --ui
```

La terminal solo sirve para arrancarlo: se abre `http://127.0.0.1:8765` en tu navegador. Para cerrarlo, `Ctrl+C` en la terminal.

### Cómo se usa, paso a paso

1. **Elige tests.** En la columna de la izquierda, pulsa `+` junto a un test, un archivo o una carpeta. Cada `+` añade un **paso** al plan.

   El árbol se lee solo: si creas un test nuevo, aparece sin reiniciar nada.
2. **Elige cómo se ejecutan.**
   - **En cadena**: uno detrás de otro, de arriba abajo (es la vía de tren con estaciones numeradas).
   - **En paralelo**: todos a la vez, cada uno en su propio navegador. «A la vez» limita cuántos corren al mismo tiempo (máx. 8).
3. **Decide el plan B de cada paso** («Si falla»):
   | Opción | Qué pasa si el paso falla |
    |---|---|
    | Parar la cadena | Los pasos siguientes no se ejecutan. |
    | Seguir con el siguiente | Se apunta el fallo y la cadena sigue. |
    | Reintentar una vez | Repite el mismo test. Útil para tests inestables. |
    | Ejecutar otro test | Corre un test alternativo (el «desvío» discontinuo). Si ese pasa, la cadena sigue como si nada. |

    Si el reintento o la alternativa también fallan, la cadena se para. En paralelo, «Parar» y «Seguir» dan igual: nadie espera a nadie.
4. **Pulsa «Ejecutar plan».** Las estaciones se iluminan como señales: ámbar mientras corre, verde si pasa,

   verde con anillo ámbar si pasó gracias al plan B y rojo si falla. A la derecha ves cada intento, los tests que fallaron con su mensaje,
    el enlace al reporte HTML y la salida de pytest en vivo (puedes filtrarla por paso).
5. **Guarda el plan** con un nombre para repetirlo otro día. Se guarda en `cadenas/<nombre>.json`, así que se puede subir a git y compartir.

### Cosas que conviene saber

- **Cada paso es un pytest nuevo con su navegador nuevo.** Los pasos de una cadena **no comparten sesión**: si el paso 2 necesita estar
logueado, el propio test debe hacer `login_como(...)`. Lo que sí comparten es la tienda: lo que crea el paso 1 (un pedido, una devolución)
lo ve el paso 2.
- **Los tests que piden un dato a mano** (`input()`, como el código de baja en `test_mis_datos`) funcionan igual en el banco:
el test se pone en pausa, se abre un diálogo con el mensaje del `input()`, escribes el código y el test sigue.
Si pulsas «Cancelar el test», ese `input()` falla y el test sale como fallido. Si cierras el diálogo con Esc, el test sigue
esperando y puedes volver a abrirlo con «Escribir el dato» en la columna de ejecución. Lo que escribes **no** aparece en la salida.
(Cómo funciona por dentro: `core/entrada.py`. No hay que cambiar los tests: siguen usando `input()`.)
- La llave de acceso (`test_entrar_con_llave_acceso`) es distinta: la pide Windows, no el test, así que hay que atenderla en el navegador.
- **Los cambios en los tests se ven al momento.** Los cambios en el propio banco (`ui/*.py`) necesitan cerrarlo y volver a abrirlo.
- Cada ejecución guarda sus reportes y capturas en `reports/ui/<fecha-hora>/paso-N-<tipo>/` (git los ignora). Bórralos cuando quieras.
- El banco **solo escucha en tu máquina** y rechaza peticiones que vengan de otras webs.

### Dónde está cada cosa

| Archivo | Qué hace |
|---|---|
| `ui/motor.py` | La lógica: cadena, paralelo, reintentos, alternativas, parar. No sabe nada de la web. |
| `ui/servidor.py` | El servidor local (solo librería estándar de Python) que conecta la página con el motor. |
| `ui/index.html` | La página. |
| `core/entrada.py` | Lleva los `input()` de los tests al diálogo del banco (solo actúa dentro del banco). |
| `tests/framework/test_motor.py` | Pruebas del motor y del servidor (no necesitan la tienda). |

---

## 12. Rendimiento de la API con k6

k6 lanza **usuarios virtuales** que hacen peticiones a la API a la vez y mide cuánto tarda en responder. No abre navegadores:
prueba el backend directamente (`http://localhost:4000/api/v1/...`).

### Cómo se usa

1. En el banco, columna izquierda, sección **Rendimiento de la API**: pulsa `+` junto a un script.
2. En el paso, elige el **perfil**:
   | Perfil | Qué hace | Para qué sirve |
    |---|---|---|
    | Humo | 1 usuario, 30 s | Comprobar que el script y la API funcionan. **Es el de por defecto.** |
    | Carga | 20 usuarios, 2 min | El tráfico normal que esperas. |
    | Estrés | Sube hasta 100 usuarios, 4 min 30 s | Ver dónde empieza a degradarse. |
    | Pico | De 5 a 200 usuarios de golpe, 1 min | Una oferta o un enlace viral. |
3. Pulsa **Ejecutar plan**. Mientras corre, el paso muestra **Ver dashboard en vivo**: gráficas en directo de peticiones por segundo,

   tiempos de respuesta, errores y usuarios. Al terminar verás las cifras clave (peticiones, por segundo, p95, media, errores, checks,
    usuarios máximos) y **Abrir dashboard**: el mismo dashboard guardado como HTML para consultarlo después.

Se puede mezclar con los tests de pytest en el mismo plan, con cadena, paralelo y plan B:

```
1. (pytest) El cliente compra un producto                  <- prepara datos
2. (k6)     catalogo.js con perfil Carga                    <- mide rendimiento
3. (pytest) El cliente sigue pudiendo comprar               <- comprueba que nada se rompió bajo carga
```

### Cómo decide si pasa o falla: los umbrales

Cada script tiene **umbrales** (en `carga/lib/perfiles.js` los generales). Si alguno no se cumple, el paso sale **Falló** y salta su plan B:

- Menos de un 1 % de peticiones con error.
- El 95 % de las peticiones (p95) responde en menos de 800 ms.
- Más del 99 % de los `check()` del script se cumplen.
- En `catalogo.js`, además, la ficha de producto con p95 por debajo de 600 ms.

> **p95** = el tiempo por debajo del cual responden 95 de cada 100 peticiones. Es mejor medida que la media porque no esconde a los
> clientes que esperan mucho.

### Un seguro contra sustos

- Los perfiles **Carga, Estrés y Pico solo se permiten contra una API local** (`API_URL` en el `.env`). Si apuntas a otro servidor,
el banco lo rechaza salvo que pongas `PERMITIR_CARGA_REMOTA=1` en el `.env` a propósito.
- Antes de lanzarlos, el banco pide confirmación.
- **Ojo:** aunque la API sea local, **tu base de datos está en Neon y tu Redis en Redis Cloud**. Una prueba de estrés también les llega a
ellos (y puede gastar la cuota de un plan gratuito). Además, los tiempos que veas incluirán el viaje de red hasta esos servicios.
Para medir de verdad tu código, lo ideal es levantar Postgres y Redis en local (el `docker-compose.yml` del backend ya trae Redis).
- El login **no** se estresa: tiene un límite de 5 intentos por minuto (por diseño) y las peticiones autenticadas exigen firma DPoP.

### Crear un script nuevo (receta)

1. Crea `carga/mi_flujo.js`. La **primera línea** es un comentario `// ...` con lo que hace (es la descripción que muestra el banco).
2. Copia la estructura de `carga/catalogo.js`:
   ```js
    // Lo que hace este flujo, en una frase.
    import http from 'k6/http';
    import { check, sleep } from 'k6';
    import { API, opciones } from './lib/perfiles.js';

    export const options = opciones();          // perfiles y umbrales comunes

    export default function () {
      const r = http.get(`${API}/products`, { tags: { name: 'productos-lista' } });   // el `name` agrupa en el dashboard
      check(r, { 'responde 200': (res) => res.status === 200 });
      sleep(1);                                   // el usuario "piensa" entre clics
    }
   ```
3. Aparece solo en el banco (no hay que reiniciar).

Los archivos de `carga/lib/` son ayudas compartidas y no aparecen como pruebas.

### Lo que queda para más adelante

- **Flujos autenticados** (carrito, pedidos): hay que firmar cada petición con DPoP desde k6 y tener varios usuarios de prueba,
porque el límite es de 300 peticiones por minuto por usuario.
- **Histórico de rendimiento**: hoy cada ejecución guarda su dashboard; para ver la evolución en el tiempo (¿esta semana va más lento?)
el paso natural es enviar las métricas a Grafana con `k6 run --out` (InfluxDB o Prometheus).

---

## 13. Informes de fallos (capturas y todo el detalle)

Cada vez que un test **falla**, se guarda una carpeta en `reports/fallos/`, como si fuera un log:

```
reports/fallos/test_login_exito-chromium_2026-12-05_12-51-51_paso-2/
    informe.html     <- ábrelo: el error, las capturas, la URL, la consola y la red, y la traza
    captura-1.png    <- captura de página completa de la ventana del test
    captura-2.png    <- y de cada ventana más que hubiera abierta (p. ej. el admin en test_chat)
    pagina-1.html    <- el HTML de esa ventana en el momento del fallo (para revisar selectores)
    error.txt        <- la traza completa de Python
    informe.json     <- lo mismo en datos
```

- **Nombre:** `<test>_<fecha>_<hora>_<paso>`. `<paso>` es el número de paso del banco de pruebas, o `terminal` si lo lanzaste
desde `python run.py`. Funciona igual en los dos sitios.
- **Las capturas se hacen justo al fallar**, antes de cerrar el navegador: muestran la pantalla tal y como estaba.
- **Consola y red:** mientras corre cada test se apuntan los errores de la consola del navegador y las peticiones que fallan o
responden con 4xx/5xx. Muchas veces explican el fallo (por ejemplo, un 500 de la API).
- **En el banco**, bajo cada test fallido verás la miniatura de la captura y el enlace **Informe del fallo**. En la salida aparece una
línea `[FALLO] Informe guardado en ...` con la ruta.
- La primera captura también se mete dentro del reporte HTML de pytest (`--html`).
- Los tests que pasan no dejan carpeta. `reports/fallos/` está ignorado en git: bórralo cuando quieras limpiar.
- Si algo falla al guardar el informe, se avisa con `[AVISO]` en la salida, pero el test nunca se rompe por ello.

Dónde está: `core/informe_fallo.py` (genera la carpeta) y `conftest.py` (lo llama cuando un test falla).

