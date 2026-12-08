# Control Jeshua

**Aplicación de escritorio para Windows (Flask + SQLite) que lleva el inventario, el despique, las ventas por peso, el fiado y el corte del día del Despicadero Jeshua**, un negocio familiar de camarón.

Proyecto final en equipo · Algoritmos y Programación · Grupo F34

## ¿Qué problema resuelve?

El despicadero maneja 6 tipos de camarón, en cajas y costales, y todo se llevaba en una libreta y de memoria: se equivocaban en las cuentas, cada venta tardaba de más y a veces no se sabía cuánta mercancía había. **Control Jeshua** calcula el peso neto, lleva las existencias, mide la merma del despique y arma el corte del día.

## Qué incluye

| Módulo | Qué hace |
| --- | --- |
| **Login y roles** | Administrador y operador, con contraseñas guardadas con hash. |
| **Catálogo y precios** | Tipos de camarón, tallas, presentaciones (caja, costal) con su tara y peso normal, y precio por kg para cada producto. |
| **Entradas** | Mercancía cruda por cantidad de envases: 20 cajas de 20 kg suman 400 kg, o costales pesados uno por uno. |
| **Despique** | De crudo sale limpio y/o cocido. Calcula la **merma** y el **rendimiento**. |
| **Nueva venta** | Venta por peso con tara, carrito, precio por kg y descuento de existencias en una sola operación. |
| **Notas y facturas** | Nota de venta y comprobante interno (sin validez fiscal) con folio, listos para imprimir. |
| **Fiado y abonos** | Ventas a crédito por cliente, con saldo y abonos. |
| **Corte del día** | Ventas, kilos, merma del día y desglose por producto, con exportación a CSV. |
| **Ajustes y respaldo** | Ajuste de inventario por conteo físico y respaldo de la base de datos con un clic. |

Existencias en tiempo real, avisos de existencia baja, modo claro y oscuro.

## Reglas de negocio

- **Peso neto** = peso bruto − tara. La tara debe ser menor que el bruto.
- **Importe** = peso neto × precio por kg, redondeado al centavo.
- **Despique:** merma = entrada − salida; rendimiento = salida ÷ entrada. La salida no puede ser mayor que la entrada ni se puede despicar más de lo que hay.
- **Venta:** si no alcanza la existencia, se rechaza todo y no cambia nada (transacción única).
- **Fiado:** exige cliente, y un abono no puede ser mayor que el saldo de esa venta.
- Los pesos se guardan en **gramos** y el dinero en **centavos** (enteros), y los cálculos usan `Decimal`, para evitar errores de redondeo.

## Cómo ejecutarlo

Requisitos: Windows y Python 3.11 o superior.

```powershell
py -m pip install -r requirements.txt
py launcher.py
```

`launcher.py` abre el sistema en su propia ventana, como una aplicación. La base de datos se crea sola en `%LOCALAPPDATA%\ControlJeshua\control_jeshua.db`.

También funciona con `py run.py` y entrando a `http://127.0.0.1:5000` en el navegador.

### Ejecutable (.exe)

```powershell
py -m PyInstaller --noconfirm --onefile --noconsole --name "Control Jeshua" --add-data "app/templates;app/templates" --add-data "app/static;app/static" launcher.py
```

El archivo queda en `dist\Control Jeshua.exe`.

## Usuarios de prueba

| Usuario | Contraseña | Rol |
| --- | --- | --- |
| `admin` | `admin123` | Administrador: catálogo, precios, ajustes y toda la operación |
| `operador1` | `operador123` | Operador: entradas, despique, ventas, fiado y corte |
| `operador2` | `operador123` | Operador |

Son datos de prueba (no hay credenciales ni datos personales reales en el repositorio); deben cambiarse antes de usarse en el negocio. La clave de sesión de desarrollo puede sustituirse con la variable de entorno `SECRET_KEY`.

## Pruebas

```powershell
py -m pytest -v
```

Incluyen casos calculados a mano, por ejemplo:

- Despique de 10 kg a 6.5 kg: rendimiento 65.00 % y merma 3.5 kg.
- Venta con bruto 25.0 kg y tara 1.2 kg a $120/kg: neto 23.8 kg y total **$2,856.00**.
- Vender más de lo que hay en existencia se rechaza.
- Fiado de $2,856.00 con abono de $1,000.00 deja saldo de $1,856.00; un abono mayor se rechaza.
- 20 cajas de 20 kg suman 400 kg.

## Cómo está organizado

```text
app/
  blueprints/    rutas: auth, panel, catalogo, inventario, despique, ventas, fiado, corte, ajustes
  services.py    reglas de negocio (cálculos y validaciones)
  repositories.py  todo el SQL
  db.py          esquema SQLite, datos de ejemplo y migración
  templates/     pantallas (Jinja2)
  static/        estilos y JavaScript, sin librerías externas
tests/           pruebas con pytest
launcher.py      abre el sistema como aplicación de escritorio
```

Capas: **rutas → servicios → repositorios → SQLite**. Así cada integrante puede trabajar su parte sin pisarse con los demás.

## Tecnologías

Python 3 · Flask · SQLite (`sqlite3`) · Jinja2 · HTML, CSS y JavaScript propios · pytest · PyInstaller · Git y GitHub.

## Uso de inteligencia artificial

Declaramos las herramientas de IA que usamos y para qué:

| Herramienta | Uso |
| --- | --- |
| **Claude** (Anthropic) | Análisis de la necesidad y de los comentarios del profesor, redacción de la propuesta, del README y del documento final, redacción de los prompts, reglas de negocio de referencia y rediseño visual (CSS, plantillas e ilustración SVG del login). |
| **Antigravity** (Google, modelo Gemini) | Generación de la mayor parte del código (rutas, servicios, repositorios, plantillas y pruebas) a partir de prompts por fases. |
| **Claude Code** con un modelo local (gpt-oss:20b) | Primer intento de la base del proyecto; fue descartado por lentitud. |

La IA no sustituyó la revisión del equipo: cada fase se probó con `pytest` y ejecutando la aplicación, las reglas del negocio las definimos nosotros (tara, merma, fiado, pesos de cajas y costales) y cada integrante debe poder explicar la parte que le tocó.

## Equipo

| Integrante | Matrícula | Parte principal |
| --- | --- | --- |
| Jonathan Missael Ortiz Rodríguez | 26070583 | Base del proyecto, login y roles, catálogo, entradas y existencias; integración |
| Gerardo Hernández Cruz | 26070628 | Despique (merma y rendimiento), ajustes de inventario |
| Jonathan Ricardo Cardoso Compean | 26070688 | Venta por peso, precios, fiado y corte del día |

**Beneficiario:** Jerónimo Rodríguez Delgado, dueño del Despicadero Jeshua.
