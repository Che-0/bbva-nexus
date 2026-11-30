from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from users import views as user_views
from banking import views as banking_views

urlpatterns = [
    path("admin/", admin.site.urls),
    # Autenticación y 2FA OTP
    path("login/", user_views.login_view, name="login"),
    # Registro de cliente
    path("registro/", user_views.registro_cliente_view, name="registro"),
    path("verify-otp/", user_views.verify_otp_view, name="verify_otp"),
    path("logout/", user_views.logout_view, name="logout"),
    path("perfil/", user_views.perfil_view, name="perfil"),
    # Gestión Soft Delete
    path("users/<int:user_id>/soft-delete/", user_views.soft_delete_user_view, name="soft_delete_user"),
    path("users/<int:user_id>/restore/", user_views.restore_user_view, name="restore_user"),
    # Core Bancario y Reportes
    path("", banking_views.dashboard_view, name="dashboard"),
    path("transferir/", banking_views.realizar_transferencia_view, name="transferir"),
    path("movimientos/", banking_views.movimientos_view, name="movimientos"),
    path("usuarios/", banking_views.usuarios_lista_view, name="usuarios_lista"),
    path("usuarios/nuevo/", banking_views.crear_usuario_corporativo_view, name="crear_usuario"),
    path("reportes/estado-cuenta-pdf/", banking_views.descargar_pdf_view, name="descargar_pdf"),
    path("reportes/auditoria-excel/", banking_views.descargar_excel_auditoria_view, name="descargar_excel"),
    # API REST para Postman y K6 (la conectaremos en la Fase 4)
    path("api/v1/", include("api.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)