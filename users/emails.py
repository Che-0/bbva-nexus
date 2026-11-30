import threading
import resend
from django.conf import settings
from django.core.mail import send_mail

import requests


def _send_async_email(subject, html_content, recipient_email):
            
    # Prioridad 1: Resend API por HTTPS (Puerto 443 - Funciona en Render Free)
    if settings.RESEND_API_KEY:
        try:
            resend.api_key = settings.RESEND_API_KEY
            resend.Emails.send({
                "from": "Nexus Treasury <seguridad@che-0.dev>",
                "to": [recipient_email],
                "subject": subject,
                "html": html_content,
            })
            print(f"📧 [Resend API] Correo enviado con éxito a {recipient_email}")
            return
        except Exception as resend_err:
            print(f"⚠️ Error en Resend API: {resend_err}")

    # Prioridad 2: Brevo API (Cuando te reactiven la cuenta)
    if settings.BREVO_API_KEY and settings.BREVO_SENDER_EMAIL:
        try:
            url = "https://api.brevo.com/v3/smtp/email"
            headers = {
                "accept": "application/json",
                "api-key": settings.BREVO_API_KEY,
                "content-type": "application/json",
            }
            payload = {
                "sender": {"name": "Nexus Treasury Security", "email": settings.BREVO_SENDER_EMAIL},
                "to": [{"email": recipient_email}],
                "subject": subject,
                "htmlContent": html_content,
            }
            response = requests.post(url, json=payload, headers=headers, timeout=10)
            if response.status_code in (200, 201, 202):
                print(f"📧 [Brevo API] Correo enviado con éxito a {recipient_email}")
                return
        except Exception as brevo_err:
            print(f"⚠️ Error conectando con Brevo API: {brevo_err}")

    # Prioridad 3: Gmail SMTP (Solo para pruebas en tu PC local)
    if settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD:
        try:
            send_mail(
                subject=subject,
                message="",
                from_email=f"Nexus Treasury Security <{settings.EMAIL_HOST_USER}>",
                recipient_list=[recipient_email],
                html_message=html_content,
                fail_silently=False,
            )
            print(f"📧 [SMTP] Correo enviado con éxito a {recipient_email}")
        except Exception as smtp_err:
            print(f"⚠️ Error en SMTP: {smtp_err}")


def enviar_otp_login(user, otp_code):
    subject = f"🔐 Código de Seguridad Proyecto: {otp_code}"
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 520px; margin: auto; border: 1px solid #dcdcdc; border-top: 6px solid #072146; background: #ffffff; padding: 28px;">
        <h2 style="color: #072146; margin-top: 0;">BBVA OWO <span style="color: #2DCCCD; font-weight: 300;">owo proyecto</span></h2>
        <p style="color: #333; font-size: 15px;">Hola <strong>{user.first_name} {user.last_name}</strong> ({user.get_rol_display()}),</p>
        <p style="color: #555; font-size: 14px;">Se ha detectado un inicio de sesión en tu cuenta corporativa. Ingresa el siguiente Token de Seguridad (OTP) para continuar:</p>
        <div style="background: #F4F4F4; border-left: 4px solid #004481; padding: 16px; text-align: center; margin: 24px 0;">
            <span style="font-size: 32px; font-weight: bold; letter-spacing: 8px; color: #072146;">{otp_code}</span>
        </div>
        <p style="color: #777; font-size: 12px;">Este código expira en 10 minutos. Si no solicitaste este acceso, contacta al Departamento de Auditoría.</p>
    </div>
    """
    destinatario = user.email or settings.EMAIL_HOST_USER
    if destinatario:
        threading.Thread(target=_send_async_email, args=(subject, html, destinatario), daemon=True).start()


def enviar_alerta_transferencia(transaccion):
    cta_origen = transaccion.cuenta_origen
    cta_destino = transaccion.cuenta_destino
    subject = f"💸 Comprobante SPEI {transaccion.folio_spei} - ${transaccion.monto}"
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 520px; margin: auto; border: 1px solid #dcdcdc; border-top: 6px solid #004481; background: #ffffff; padding: 28px;">
        <h2 style="color: #072146; margin-top: 0;">Notificación de Operación SPEI</h2>
        <p style="color: #333;">Folio de Rastreo: <strong>{transaccion.folio_spei}</strong></p>
        <table style="width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 14px;">
            <tr style="border-bottom: 1px solid #eee;"><td style="padding: 8px 0; color: #666;">Tipo:</td><td style="padding: 8px 0;"><strong>{transaccion.get_tipo_display()}</strong></td></tr>
            <tr style="border-bottom: 1px solid #eee;"><td style="padding: 8px 0; color: #666;">Cuenta Origen:</td><td style="padding: 8px 0;">{cta_origen.numero_cuenta if cta_origen else 'Tesorería Central'}</td></tr>
            <tr style="border-bottom: 1px solid #eee;"><td style="padding: 8px 0; color: #666;">Beneficiario:</td><td style="padding: 8px 0;">{cta_destino.user.get_full_name()} ({cta_destino.numero_cuenta})</td></tr>
            <tr style="border-bottom: 1px solid #eee;"><td style="padding: 8px 0; color: #666;">Monto:</td><td style="padding: 8px 0; color: #004481; font-size: 18px;"><strong>${transaccion.monto:,.2f} MXN</strong></td></tr>
            <tr><td style="padding: 8px 0; color: #666;">Concepto:</td><td style="padding: 8px 0;">{transaccion.concepto}</td></tr>
        </table>
    </div>
    """
    destinatario = cta_destino.user.email or settings.EMAIL_HOST_USER
    if destinatario:
        threading.Thread(target=_send_async_email, args=(subject, html, destinatario), daemon=True).start()