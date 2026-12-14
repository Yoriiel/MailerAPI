# Clinic Messaging API

API para enviar correos desde la web de la clínica. `POST /messages` recibe un JSON con
un arreglo `emails`; cada elemento es un correo independiente. Se procesan hasta tres envíos
simultáneamente por proceso de la API. Si el arreglo contiene más de tres, los demás esperan.

## Ejecutar localmente

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Configura `API_KEY` y las variables SMTP en `.env`, luego inicia la API:

```bash
uvicorn main:app --reload
```

La documentación interactiva está en `http://127.0.0.1:8000/docs`.

## Zoho Mail

La aplicación usa Zoho SMTP por TLS. Para una cuenta organizacional de Zoho con dominio
propio, configura el host y el puerto que aparecen en **Server Configurations Details** de
tu cuenta. Como referencia, el host suele ser `smtppro.zoho.com` para cuentas organizacionales
de pago; usa `smtp.zoho.com` cuando corresponda a tu tipo de cuenta o centro de datos. El
puerto `587` usa STARTTLS. `SMTP_USER` debe ser la dirección completa del buzón; si tienes
autenticación de dos factores, usa una contraseña específica de aplicación.

Variables esperadas (no guardes credenciales reales en el repositorio):

```dotenv
API_KEY=una-clave-larga-y-aleatoria
SMTP_HOST=smtppro.zoho.com
SMTP_PORT=587
SMTP_USER=correo@tu-dominio.com
SMTP_PASSWORD=contraseña-o-contraseña-de-aplicación
SMTP_FROM=correo@tu-dominio.com
```

`SMTP_FROM` debe ser la dirección autenticada o un alias autorizado en Zoho.

## Enviar desde Postman

- Método: `POST`
- URL local: `http://127.0.0.1:8000/messages` (en Render, usa la URL del servicio y `/messages`)
- Header: `X-API-Key: <tu API_KEY>`
- Body: **raw → JSON**

Ejemplo sin adjuntos:

```json
{
  "emails": [
    {
      "to": "paciente1@example.com",
      "subject": "Resultados disponibles",
      "body": "<p>Hola, adjuntamos sus resultados.</p>",
      "body_type": "html",
      "cc": ["medico@example.com"],
      "bcc": [],
      "reply_to": "clinica@example.com",
      "tags": ["resultados"],
      "attachments": []
    },
    {
      "to": "paciente2@example.com",
      "subject": "Cita confirmada",
      "body": "Su cita está confirmada.",
      "body_type": "text"
    }
  ]
}
```

`to` acepta una dirección, una lista JSON de direcciones o varias separadas por comas.
`cc`, `bcc` y `reply_to` aceptan una dirección, una lista de direcciones o `null`.
`body_type` acepta `text` o `html`.
`tags` y `attachments` son opcionales.

## Adjuntar archivos

Como el request usa JSON, el contenido del archivo debe convertirse a Base64. Los adjuntos
pueden sumar hasta 20 MB por petición, antes de la codificación Base64. En Postman, añade
cualquier adjunto dentro del mensaje correspondiente así:

```json
"attachments": [
  {
    "filename": "resultado.pdf",
    "content_type": "application/pdf",
    "content_base64": "<contenido del archivo codificado en Base64>"
  }
]
```

Reemplaza el marcador por el Base64 real, sin prefijos como `data:application/pdf;base64,`.
La codificación Base64 aumenta el tamaño enviado aproximadamente un tercio.

## Respuesta

Cada resultado conserva el índice del mensaje en el arreglo. Un envío fallido no detiene los
demás; se devuelven `sent`, `failed`, `message_id` o un error genérico por mensaje.

```json
{
  "status": "partial_failure",
  "total": 2,
  "sent": 1,
  "failed": 1,
  "results": [
    {"index": 1, "status": "sent", "message_id": "..."},
    {"index": 2, "status": "failed", "error": "Email provider could not send the message"}
  ]
}
```

Se aceptan hasta 100 mensajes en una petición. Los datos Base64 inválidos o adjuntos que
superen el límite total rechazan toda la petición antes de comenzar envíos.

## Seguridad y arquitectura

Mantén la clave API y las credenciales SMTP en el servidor, nunca en el navegador. Usa HTTPS
en producción. La aplicación no guarda correos ni adjuntos.

- `application/ports/email_sender.py`: contrato para proveedores y errores de envío.
- `application/usecases/send_email.py`: valida, compone y envía cada correo.
- `infrastructure/mailers/zohomailer.py`: adaptador SMTP de Zoho Mail.
- `main.py`: rutas HTTP, JSON/Base64 y hasta tres envíos simultáneos.
