import os
import django
from decimal import Decimal

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from users.models import CustomUser
from banking.models import Account, Transaction


def run_seed():
    print("🚀 Iniciando configuración inicial de BBVA Nexus...")

    usuarios_base = [
        {
            "username": "director_bbva",
            "email": os.getenv("EMAIL_HOST_USER", "admin@bbvanexus.com"),
            "password": "Password123!",
            "first_name": "Carlos",
            "last_name": "Torres Vila",
            "rol": CustomUser.Role.ADMIN,
            "departamento": "Dirección General de Finanzas",
            "telefono": "5510002000",
            "is_staff": True,
            "is_superuser": True,
            "tipo_cuenta": Account.AccountType.CORPORATIVA,
            "saldo_inicial": Decimal("1500000.00"),
        },
        {
            "username": "ejecutivo_auditor",
            "email": os.getenv("EMAIL_HOST_USER", "auditor@bbvanexus.com"),
            "password": "Password123!",
            "first_name": "Elena",
            "last_name": "Gómez",
            "rol": CustomUser.Role.EMPLEADO,
            "departamento": "Auditoría y Contraloría",
            "telefono": "5530004000",
            "is_staff": True,
            "is_superuser": False,
            "tipo_cuenta": Account.AccountType.NOMINA,
            "saldo_inicial": Decimal("45000.00"),
        },
        {
            "username": "cliente_corp",
            "email": os.getenv("EMAIL_HOST_USER", "cliente@bbvanexus.com"),
            "password": "Password123!",
            "first_name": "José Manuel",
            "last_name": "Mateo",
            "rol": CustomUser.Role.CLIENTE,
            "departamento": "Ingeniería e Infraestructura TI",
            "telefono": "5550006000",
            "is_staff": False,
            "is_superuser": False,
            "tipo_cuenta": Account.AccountType.VIATICOS,
            "saldo_inicial": Decimal("28500.00"),
        },
    ]

    cuentas_creadas = []

    for data in usuarios_base:
        user, created = CustomUser.objects.get_or_create(
            username=data["username"],
            defaults={
                "email": data["email"],
                "first_name": data["first_name"],
                "last_name": data["last_name"],
                "rol": data["rol"],
                "departamento": data["departamento"],
                "telefono": data["telefono"],
                "is_staff": data["is_staff"],
                "is_superuser": data["is_superuser"],
            },
        )
        if created:
            user.set_password(data["password"])
            user.save()
            print(f"✅ Usuario creado: {user.username} ({user.rol})")
        else:
            print(f"ℹ️ Usuario ya existente: {user.username}")

        cuenta, acc_created = Account.objects.get_or_create(
            user=user,
            defaults={
                "tipo_cuenta": data["tipo_cuenta"],
                "saldo": data["saldo_inicial"],
            },
        )
        if acc_created:
            print(f"   💳 Cuenta BBVA asignada: {cuenta.numero_cuenta} | CLABE: {cuenta.clabe} | Saldo: ${cuenta.saldo}")
        cuentas_creadas.append(cuenta)

    # Crear movimientos iniciales si la tabla está vacía
    if Transaction.objects.count() == 0 and len(cuentas_creadas) >= 3:
        cta_admin, cta_emp, cta_cli = cuentas_creadas[0], cuentas_creadas[1], cuentas_creadas[2]

        Transaction.objects.create(
            cuenta_origen=cta_admin,
            cuenta_destino=cta_cli,
            tipo=Transaction.TxType.DISPERSION,
            monto=Decimal("15000.00"),
            concepto="Dispersión de viáticos Q4 - Infraestructura TI",
        )
        Transaction.objects.create(
            cuenta_origen=cta_cli,
            cuenta_destino=cta_emp,
            tipo=Transaction.TxType.TRANSFERENCIA,
            monto=Decimal("2450.50"),
            concepto="Reembolso de licencias y servidores Cloud",
        )
        print("📊 Transacciones de auditoría iniciales generadas.")

    print("🎯 Seed finalizado con éxito.")


if __name__ == "__main__":
    run_seed()