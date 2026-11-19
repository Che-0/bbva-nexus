import random
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone


def generar_numero_cuenta():
    return "".join([str(random.randint(0, 9)) for _ in range(10)])


def generar_clabe_bbva():
    # 012 es el código interbancario real de BBVA México + 15 dígitos
    return "012180" + "".join([str(random.randint(0, 9)) for _ in range(12)])


class Account(models.Model):
    class AccountType(models.TextChoices):
        CORPORATIVA = "CORPORATIVA", "Cuenta Maestra Corporativa"
        VIATICOS = "VIATICOS", "Tarjeta de Viáticos y Gastos"
        NOMINA = "NOMINA", "Cuenta Nómina Ejecutiva"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="accounts"
    )
    numero_cuenta = models.CharField(max_length=10, unique=True, default=generar_numero_cuenta)
    clabe = models.CharField(max_length=18, unique=True, default=generar_clabe_bbva)
    tipo_cuenta = models.CharField(
        max_length=20, choices=AccountType.choices, default=AccountType.VIATICOS
    )
    saldo = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(auto_now_add=True)

    # Soft Delete en Cuenta Bancaria
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(blank=True, null=True)

    def soft_delete(self):
        self.is_deleted = True
        self.is_active = False
        self.deleted_at = timezone.now()
        self.save()

    def restore(self):
        self.is_deleted = False
        self.is_active = True
        self.deleted_at = None
        self.save()

    def __str__(self):
        return f"BBVA {self.numero_cuenta} - {self.user.username} (${self.saldo})"


class Transaction(models.Model):
    class TxType(models.TextChoices):
        TRANSFERENCIA = "TRANSFERENCIA", "Transferencia SPEI / Interna"
        DISPERSION = "DISPERSION", "Dispersión de Fondos (Abono)"
        CARGO = "CARGO", "Cargo / Comprobación de Gasto"

    folio_spei = models.CharField(max_length=20, unique=True, editable=False)
    cuenta_origen = models.ForeignKey(
        Account, on_delete=models.PROTECT, related_name="tx_enviadas", null=True, blank=True
    )
    cuenta_destino = models.ForeignKey(
        Account, on_delete=models.PROTECT, related_name="tx_recibidas"
    )
    tipo = models.CharField(max_length=20, choices=TxType.choices, default=TxType.TRANSFERENCIA)
    monto = models.DecimalField(max_digits=14, decimal_places=2)
    concepto = models.CharField(max_length=255)
    
    # Almacena comprobante PDF o Foto de factura en Cloudinary
    comprobante_archivo = models.FileField(
        upload_to="bbva_nexus/comprobantes/", blank=True, null=True
    )
    fecha = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.folio_spei:
            self.folio_spei = f"BBVA-{uuid.uuid4().hex[:10].upper()}"
        super().save(*args, **kwargs)

    class Meta:
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.folio_spei} | ${self.monto} | {self.concepto}"