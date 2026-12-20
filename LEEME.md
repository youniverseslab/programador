# YOUNIVERSES · Programador de YouTube (vídeos normales y Shorts)

Programas un vídeo, el programa lo sube a YouTube **en ese momento** y YouTube lo publica
**solo** a la hora que elegiste. Cuando el vídeo aparece como **«Programado»**, puedes cerrar
el programa y apagar el PC.

## Versión portable (recomendada)
Un solo archivo, **`YOUNIVERSES-Programador.exe`**: sin instalar nada y sin Python.
- Haz doble clic y se abre el panel en el navegador. Para cerrarlo, pulsa **Salir** en el panel.
- Tus datos (cuenta conectada, lista de vídeos) se guardan en la carpeta **`Programador-datos`**, junto al .exe.
  No escribe nada en el registro ni en otras carpetas: para quitarlo todo, borra el .exe y esa carpeta.
- Windows puede avisar de que el programa es de un editor desconocido (aún no está firmado):
  pulsa **Más información → Ejecutar de todas formas**.

El .exe se genera en GitHub (pestaña *Actions → Compilar el programador*) y, al publicar una versión,
se adjunta a ella como en Portals.

## Ejecutarlo con Python (para desarrollar)

### Puesta en marcha (una sola vez)

### 1. Python
Instala Python 3.10 o superior desde <https://www.python.org/downloads/> y marca
**«Add python.exe to PATH»** durante la instalación.

### 2. Archivo de Google (una sola vez)
El programa usa la app de Google «YOUNIVERSES Programador». Copia en esta carpeta el archivo de cliente
que se descarga de Google Cloud (proyecto *YOUNIVERSES Programador* → *Clientes*) y llámalo
**`cliente_google.json`**. Ese archivo **no se sube nunca a GitHub** (está en `.gitignore`).

> Mientras la app de Google esté **en pruebas**, solo pueden conectarse las cuentas añadidas como
> usuarios de prueba, y Google pide volver a conectar el canal cada 7 días.

### 3. Abrir y conectar
1. Haz doble clic en **`iniciar.bat`**. La primera vez instala lo necesario y luego abre el panel
   en el navegador.
2. En **Cuenta**, pulsa **Conectar con Google** y elige tu canal.
   Mientras la app no esté verificada verás el aviso «Google no ha verificado esta aplicación»:
   pulsa **Configuración avanzada → Ir a YOUNIVERSES Programador**.

## Uso
1. Pulsa **+ Programar un vídeo**.
2. Elige **Vídeo normal** o **Short**.
3. Elige el archivo y rellena el título, la descripción, la fecha y la hora, y la visibilidad.
4. Pulsa **Subir y programar** y espera a que ponga **Programado**.

**Shorts:** tienen que ser verticales o cuadrados y durar como máximo 3 minutos.
El programa comprueba la duración y la orientación antes de subir, y añade `#Shorts`
a la descripción. YouTube decide si un vídeo es Short según su formato; no hay ningún
interruptor para marcarlo como tal.

## Datos de la marca para Google y la auditoría
Rellena la **pantalla de consentimiento de OAuth** (Google Auth Platform → Marca) y el formulario de auditoría con estos datos:

| Campo | Valor |
|---|---|
| Nombre de la aplicación | YOUNIVERSES |
| Logotipo (120×120) | `logo-google-120.png` (está en el paquete de la marca) |
| Página principal | https://youniverseslab.github.io |
| Política de privacidad | https://youniverseslab.github.io/privacidad.html |
| Términos del servicio | https://youniverseslab.github.io/terminos.html |
| Dominio autorizado | youniverseslab.github.io |
| Permisos | `youtube.upload` (subir vídeos) y `youtube.readonly` (leer el nombre del canal) |

**Verificar el dominio:** Google pide que demuestres que la web es tuya. Hazlo en
<https://search.google.com/search-console>: añade la propiedad de prefijo de URL
`https://youniverseslab.github.io`, elige el método **etiqueta HTML**, pega la etiqueta en `index.html`
(hay un comentario marcando el sitio), vuelve a subir la web y pulsa **Verificar**.

Cumplimiento ya incluido en la app: aviso de los Términos de YouTube antes de conectar, enlaces
a la política de privacidad, revocación del acceso al desconectar, y la opción «Borrar todos mis datos».

## Límites de YouTube que conviene saber
- **Proyecto sin auditar:** los proyectos nuevos de Google Cloud suben los vídeos bloqueados
  como privados. Mientras no pases la auditoría gratuita de YouTube (formulario
  *YouTube API Services – Audit and Quota Extension*), los vídeos se suben pero no se
  publicarán solos. Tendrás que hacerlos públicos o programarlos tú en YouTube Studio
  (el botón «Studio» de cada vídeo te lleva directamente).
- **Cuota:** la cuota gratuita permite unas 6 subidas al día.
- **Miniaturas:** para usar miniaturas personalizadas, el canal debe estar verificado por
  teléfono (youtube.com/verify). En los Shorts no se usan.

## Archivos
- `config.json` y `token.json`: tus credenciales y el acceso a tu canal. **No los compartas.**
- `cola.json`: tu lista de vídeos.
- `media/`: copias temporales de los vídeos. Se borran solas al terminar cada subida.

## Licencia

Copyright © 2026 YOUNIVERSES. **Todos los derechos reservados.** El código está publicado para que se pueda ver, pero no se puede copiar, modificar ni distribuir sin permiso. El nombre, el logotipo y la marca YOUNIVERSES tampoco se pueden usar sin permiso.

Lo de terceros conserva su propia licencia:

- Las librerías de `requirements.txt` se instalan aparte, cada una con su licencia.
