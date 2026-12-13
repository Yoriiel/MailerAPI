# Clinic Messaging API

API pequeña para enviar correos parametrizables desde la web de la clínica.
Recibe destinatarios, asunto, cuerpo de texto o HTML, copias y archivos adjuntos.

## Ejecutar localmente

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Configura las variables SMTP y `API_KEY` en el entorno donde ejecutes la API, y luego:

```bash
uvicorn main:app --reload
```

La documentación interactiva queda en `http://127.0.0.1:8000/docs` y el estado en `/health`.

### Zoho Mail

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

## Arquitectura

- `application/ports/email_sender.py`: puerto abstracto para enviar correo y errores del puerto.
- `application/usecases/send_email.py`: valida, compone y ejecuta el envío de mensajes.
- `infrastructure/mailers/zohomailer.py`: adaptador SMTP de Zoho Mail.
- `main.py`: adaptador HTTP de FastAPI; convierte formularios, archivos y errores HTTP.

## Enviar un correo

`POST /messages` usa `multipart/form-data`. `to`, `subject` y `body` son obligatorios.
`cc`, `bcc`, `reply_to`, `tags` y `attachments` son opcionales. `body_type` admite `text` o `html`.
Las direcciones múltiples se separan por comas. El límite total de adjuntos es 20 MB.

```bash
curl -X POST http://localhost:8000/messages \
  -H 'X-API-Key: replace-with-a-long-random-secret' \
  -F 'to=paciente@example.com' \
  -F 'cc=medico@example.com' \
  -F 'subject=Resultados disponibles' \
  -F 'body=Adjuntamos sus resultados.' \
  -F 'body_type=text' \
  -F 'tags=resultados' \
  -F 'attachments=@resultado.pdf'
```

Para una plantilla HTML, envía `body_type=html` y el contenido de `body` como HTML. La API
solo envía el contenido que recibe: la web puede rellenar sus plantillas antes de llamar.
`cc` agrega a alguien como destinatario visible; `bcc` lo agrega como copia oculta.
No reenvía un correo existente.

## Uso previsto

Mantén la clave API y credenciales SMTP en el servidor, nunca en el navegador. Sirve la API
solo por HTTPS en producción. No se registran cuerpos ni destinatarios en la aplicación.
Los tags se incluyen como cabecera `X-Clinic-Tags`; su uso/retención depende del proveedor
de correo. Este prototipo no almacena mensajes ni adjuntos.
