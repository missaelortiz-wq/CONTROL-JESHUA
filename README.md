# Control Jeshua

Aplicación de escritorio para Windows (Flask + SQLite) para el control de inventario, despique, ventas por peso, fiado y corte diario del **Despicadero Jeshua**.

## Requisitos

- Python 3.11+
- Dependencias en `requirements.txt` (`Flask`, `pytest`)

## Cómo ejecutar

### Modo aplicación de escritorio (recomendado)

```powershell
py launcher.py
```

`launcher.py` busca un puerto libre en `127.0.0.1`, inicia Flask sin modo debug y abre la interfaz como ventana de aplicación en Microsoft Edge (o Chrome). Al cerrar la ventana, el proceso finaliza automáticamente.

La base de datos SQLite se crea automáticamente en:

```text
%LOCALAPPDATA%\ControlJeshua\control_jeshua.db
```

### Modo ejecutable (.exe)

En la carpeta `dist\` se genera `Control Jeshua.exe`. Solo ejecútalo con doble clic.

Para volver a empaquetarlo con PyInstaller:

```powershell
py -m PyInstaller --onefile --noconsole --name "Control Jeshua" --add-data "app/templates;app/templates" --add-data "app/static;app/static" launcher.py
```

## Usuarios de prueba

| Usuario | Contraseña | Rol | Permisos |
| --- | --- | --- | --- |
| `admin` | `admin123` | Administrador | Catálogo, precios, ajustes de inventario, respaldo y toda la operación |
| `operador1` | `operador123` | Operador | Panel, entradas, despique, ventas, fiado/abonos, corte y respaldo |
| `operador2` | `operador123` | Operador | Panel, entradas, despique, ventas, fiado/abonos, corte y respaldo |

## Pruebas automatizadas

```powershell
py -m pytest -v
```
