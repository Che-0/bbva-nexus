from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class CustomUser(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Director de Finanzas (Admin)"
        EMPLEADO = "EMPLEADO", "Ejecutivo / Auditor (Empleado)"
        CLIENTE = "CLIENTE", "Titular Corporativo (Cliente)"

    rol = models.CharField(max_length=15, choices=Role.choices, default=Role.CLIENTE)
    telefono = models.CharField(max_length=20, blank=True, null=True)
    departamento = models.CharField(max_length=100, default="Operaciones Generales")
    
    # Se sube automáticamente a Cloudinary sin saturar PostgreSQL
    foto_perfil = models.ImageField(upload_to="bbva_nexus/perfiles/", blank=True, null=True)

    # Campos para 2FA / Código OTP por Correo
    otp_code = models.CharField(max_length=6, blank=True, null=True)
    otp_created_at = models.DateTimeField(blank=True, null=True)

    # Campos de Borrado Suave (Soft Delete) para historial de auditoría
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(blank=True, null=True)
    deleted_by = models.CharField(max_length=150, blank=True, null=True)

    def soft_delete(self, executed_by="Sistema"):
        """Desactiva al usuario sin destruir su historial de transacciones."""
        self.is_deleted = True
        self.is_active = False
        self.deleted_at = timezone.now()
        self.deleted_by = executed_by
        self.save()
        # También congelamos sus cuentas bancarias asociadas
        for cuenta in self.accounts.all():
            cuenta.soft_delete()

    def restore(self):
        """Restaura un usuario eliminado lógicamente."""
        self.is_deleted = False
        self.is_active = True
        self.deleted_at = None
        self.save()
        for cuenta in self.accounts.all():
            cuenta.restore()

    def __str__(self):
        estado = " [BAJA AUDITORÍA]" if self.is_deleted else ""
        return f"{self.username} ({self.get_rol_display()}){estado}"