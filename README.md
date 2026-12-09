# ControlPack

Aplicación web de gestión de envíos desarrollada como proyecto académico. Permite registrar paquetes, consultar su estado y gestionar usuarios mediante una interfaz web y una API REST.

## Funcionalidades

- Registro, inicio y cierre de sesión; contraseñas almacenadas mediante hash.
- Creación, consulta, edición y eliminación de envíos.
- Filtros por código y estado: preparado, en tránsito, en reparto y entregado.
- Subida de imágenes de hasta 5 MB y generación de miniaturas.
- Usuarios con acceso a sus propios envíos y administradores con acceso a todos ellos.
- Gestión de usuarios reservada al administrador.
- API con autenticación HTTP Basic, validación de datos y documentación Swagger.
- Consulta meteorológica de la ciudad del envío mediante Open-Meteo, con caché de diez minutos. Las ciudades configuradas son Madrid, Barcelona, Valencia, Sevilla y Bilbao.

## Tecnologías

Python, Flask, Jinja2, HTML y CSS. SQLAlchemy y Flask-Migrate para la persistencia; MySQL mediante PyMySQL y SQLite como alternativa local. Pydantic para validar datos, Pillow para procesar imágenes, HTTPX y aiocache para el servicio externo, Flask-WTF para proteger formularios y pytest para las pruebas.

## Estructura

```text
app/
  blueprints/     # Autenticación, envíos, usuarios y API
  dto/            # Validación y serialización de envíos
  models/         # Modelos User y Envio
  services/       # Consulta meteorológica
  templates/      # Interfaz web
  public/         # CSS, imágenes y fuentes de la interfaz
  assets/         # Imágenes y miniaturas subidas en ejecución
  security.py     # Autenticación y permisos
  validation.py   # Validaciones compartidas
client/           # Cliente de ejemplo para la API
migrations/       # Historial del esquema de base de datos
tests/            # Pruebas de flujos y controles de acceso
app.py            # Punto de entrada
seed.py           # Creación del administrador inicial
```

Cada envío pertenece a un usuario mediante una relación uno a muchos. La base de datos guarda su código único, destinatario, ciudad, estado, fecha y referencia a la imagen.

## Ejecución local

Probado con Python 3.13. Desde la carpeta del proyecto, en PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Copia la clave generada en `SECRET_KEY=` dentro de `.env`. Este archivo contiene la configuración local y está excluido de Git.

Por defecto se utiliza SQLite y la base de datos se guarda en `instance/controlpack.db`. Para utilizar MySQL, crea una base de datos vacía y configura `DATABASE_URL` en `.env`; el archivo de ejemplo incluye el formato de la conexión. Los caracteres especiales de las credenciales deben codificarse para una URL.

```powershell
.\.venv\Scripts\python.exe -m flask --app app:create_app db upgrade
.\.venv\Scripts\python.exe seed.py --email admin@example.com
.\.venv\Scripts\python.exe -m flask --app app:create_app run
```

`seed.py` pide una contraseña de entre 8 y 128 caracteres y crea un administrador. No incluye una contraseña predeterminada ni modifica una cuenta existente. Para automatizarlo se puede proporcionar `CONTROLPACK_ADMIN_PASSWORD` mediante una variable de entorno.

La web queda disponible en `http://127.0.0.1:5000` y Swagger en `http://127.0.0.1:5000/apidocs/`. El registro público crea exclusivamente cuentas de usuario.

## API

La API exige **HTTP Basic con el email y la contraseña de una cuenta existente**, también para las consultas. La sesión de la web no sustituye esta autenticación. En Swagger se introducen las credenciales mediante **Authorize**.

| Método | Ruta | Función |
| --- | --- | --- |
| GET | `/api/v1/envios` | Listar los envíos accesibles |
| GET | `/api/v1/envios/{id}` | Consultar un envío y la información meteorológica |
| POST | `/api/v1/envios` | Crear un envío para el usuario autenticado |
| PUT | `/api/v1/envios/{id}` | Actualizar los campos enviados; los omitidos se conservan |
| DELETE | `/api/v1/envios/{id}` | Eliminar un envío y sus imágenes |

Ejemplo de cuerpo JSON para crear un envío:

```json
{
  "codigo": "CP001",
  "destinatario": "Cliente de ejemplo",
  "ciudad": "Madrid",
  "estado": "Preparado",
  "fecha": "2026-03-01"
}
```

`user_id` y `filename` son campos de salida: no pueden modificarse mediante JSON. Las imágenes se suben desde la interfaz web. La API devuelve `400` ante datos no válidos, `401` si falta autenticación, `403` por falta de permisos, `404` para recursos inexistentes, `409` para códigos duplicados y `415` si el cuerpo no es JSON.

El cliente de ejemplo solicita las credenciales, lista los envíos, crea uno de prueba con un código único y lo elimina:

```powershell
.\.venv\Scripts\python.exe client/client.py
```

Opcionalmente utiliza `CONTROLPACK_API_URL`, `CONTROLPACK_EMAIL` y `CONTROLPACK_PASSWORD` como variables de entorno.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Las pruebas emplean bases de datos SQLite temporales y una respuesta meteorológica controlada. Comprueban migraciones, autenticación, permisos por usuario y rol, protección CSRF, operaciones web y API, validación, duplicados y tratamiento de imágenes. No requieren MySQL ni conexión a Internet.

## Alcance

Es un proyecto académico con interfaz sencilla. Las pruebas automáticas se han ejecutado con SQLite; una instalación con MySQL necesita su propia comprobación. El tiempo meteorológico es información complementaria y no un sistema de seguimiento de transportistas. Si falla el servicio externo, el envío sigue disponible.

El código puede publicarse como repositorio sin poner el servidor en Internet. Un despliegue público requiere HTTPS, `SESSION_COOKIE_SECURE=true` y un servidor WSGI; HTTP Basic no cifra las credenciales y el servidor de desarrollo de Flask está pensado para uso local. No incluye limitación de intentos de acceso, recuperación de contraseñas ni paginación.

## Referencias

- [Configuración de Flask](https://flask.palletsprojects.com/en/stable/config/).
- [Protección CSRF con Flask-WTF](https://flask-wtf.readthedocs.io/en/1.2.x/csrf/).

Autor: Iván Otero Rodríguez.
