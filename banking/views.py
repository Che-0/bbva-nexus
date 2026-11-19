from django.shortcuts import render

# Create your views here.
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from users.emails import enviar_alerta_transferencia
from users.models import CustomUser
from .models import Account, Transaction
from .reports import generar_auditoria_excel, generar_estado_cuenta_pdf


@login_required
def dashboard_view(request):
    user = request.user
    cuenta_principal = Account.objects.filter(user=user).first()

    if not cuenta_principal:
        cuenta_principal = Account.objects.create(
            user=user, tipo_cuenta=Account.AccountType.VIATICOS, saldo=Decimal("0.00")
        )

    mis_transacciones = Transaction.objects.filter(
        Q(cuenta_origen=cuenta_principal) | Q(cuenta_destino=cuenta_principal)
    ).select_related("cuenta_origen__user", "cuenta_destino__user")[:25]

    # Cuentas activas para el selector de transferencias
    cuentas_destino = Account.objects.filter(is_active=True, is_deleted=False).exclude(
        id=cuenta_principal.id
    ).select_related("user")

    context = {
        "cuenta": cuenta_principal,
        "transacciones": mis_transacciones,
        "cuentas_destino": cuentas_destino,
    }

    # Si es ADMIN o EMPLEADO, cargamos el padrón completo (incluyendo Soft Deleted para historial)
    if user.rol in [CustomUser.Role.ADMIN, CustomUser.Role.EMPLEADO]:
        context["todos_usuarios"] = CustomUser.objects.prefetch_related("accounts").order_by("is_deleted", "-date_joined")
        context["todas_transacciones"] = Transaction.objects.select_related(
            "cuenta_origen__user", "cuenta_destino__user"
        )[:40]

    return render(request, "banking/dashboard.html", context)


@login_required
def realizar_transferencia_view(request):
    if request.method != "POST":
        return redirect("dashboard")

    cuenta_origen = get_object_or_404(Account, user=request.user, is_active=True)
    destino_identificador = request.POST.get("destino", "").strip()
    concepto = request.POST.get("concepto", "").strip()
    monto_str = request.POST.get("monto", "0").strip()

    try:
        monto = Decimal(monto_str)
    except (InvalidOperation, ValueError):
        messages.error(request, "El monto ingresado no es un número válido.")
        return redirect("dashboard")

    if monto <= Decimal("0.00"):
        messages.error(request, "El monto a transferir debe ser mayor a $0.00 MXN.")
        return redirect("dashboard")

    if not concepto:
        messages.error(request, "El concepto de la transferencia es obligatorio para auditoría.")
        return redirect("dashboard")

    cuenta_destino = Account.objects.filter(
        Q(numero_cuenta=destino_identificador) | Q(clabe=destino_identificador),
        is_active=True,
        is_deleted=False,
    ).first()

    if not cuenta_destino:
        messages.error(request, "La cuenta/CLABE destino no existe o se encuentra dada de baja (Soft Delete).")
        return redirect("dashboard")

    if cuenta_destino.id == cuenta_origen.id:
        messages.error(request, "Operación rechazada: No puedes transferir a la misma cuenta de origen.")
        return redirect("dashboard")

    try:
        with transaction.atomic():
            # Bloqueo de fila en BD para evitar doble gasto concurrente
            origen_lock = Account.objects.select_for_update().get(id=cuenta_origen.id)
            destino_lock = Account.objects.select_for_update().get(id=cuenta_destino.id)

            if origen_lock.saldo < monto:
                messages.error(request, f"Saldo insuficiente. Tu saldo actual es ${origen_lock.saldo:,.2f} MXN.")
                return redirect("dashboard")

            origen_lock.saldo -= monto
            destino_lock.saldo += monto
            origen_lock.save(update_fields=["saldo"])
            destino_lock.save(update_fields=["saldo"])

            nueva_tx = Transaction(
                cuenta_origen=origen_lock,
                cuenta_destino=destino_lock,
                tipo=Transaction.TxType.TRANSFERENCIA,
                monto=monto,
                concepto=concepto,
            )
            if "comprobante_archivo" in request.FILES:
                nueva_tx.comprobante_archivo = request.FILES["comprobante_archivo"]
            nueva_tx.save()

        enviar_alerta_transferencia(nueva_tx)
        messages.success(
            request,
            f"Transferencia SPEI exitosa por ${monto:,.2f} MXN. Folio: {nueva_tx.folio_spei}",
        )
    except Exception as e:
        messages.error(request, f"Error procesando la transacción: {e}")

    return redirect("dashboard")


@login_required
def crear_usuario_corporativo_view(request):
    """Permite al Admin o Empleado dar de alta un nuevo cliente/empleado con su cuenta BBVA."""
    if request.user.rol not in [CustomUser.Role.ADMIN, CustomUser.Role.EMPLEADO]:
        messages.error(request, "Sin privilegios administrativos.")
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        rol = request.POST.get("rol", CustomUser.Role.CLIENTE)
        departamento = request.POST.get("departamento", "Operaciones")
        saldo_inicial = Decimal(request.POST.get("saldo_inicial", "0.00") or "0.00")

        # Un Empleado no puede crear un Admin (Solo el Admin puede crear otro Admin)
        if request.user.rol == CustomUser.Role.EMPLEADO and rol == CustomUser.Role.ADMIN:
            rol = CustomUser.Role.CLIENTE

        if CustomUser.objects.filter(username=username).exists():
            messages.error(request, f"El usuario '{username}' ya está registrado.")
            return redirect("dashboard")

        nuevo_user = CustomUser.objects.create_user(
            username=username,
            email=email,
            password=request.POST.get("password", "Password123!"),
            first_name=first_name,
            last_name=last_name,
            rol=rol,
            departamento=departamento,
        )
        nueva_cta = Account.objects.create(
            user=nuevo_user,
            tipo_cuenta=Account.AccountType.VIATICOS,
            saldo=max(Decimal("0.00"), saldo_inicial),
        )
        messages.success(
            request,
            f"Titular '{username}' dado de alta con Cuenta BBVA {nueva_cta.numero_cuenta} y CLABE {nueva_cta.clabe}.",
        )

    return redirect("dashboard")


@login_required
def descargar_pdf_view(request):
    cuenta = get_object_or_404(Account, user=request.user)
    transacciones = Transaction.objects.filter(
        Q(cuenta_origen=cuenta) | Q(cuenta_destino=cuenta)
    ).select_related("cuenta_origen", "cuenta_destino")
    return generar_estado_cuenta_pdf(request.user, cuenta, transacciones)


@login_required
def descargar_excel_auditoria_view(request):
    if request.user.rol not in [CustomUser.Role.ADMIN, CustomUser.Role.EMPLEADO]:
        messages.error(request, "Solo personal de Auditoría o Finanzas puede exportar la sábana Excel.")
        return redirect("dashboard")

    cuentas = Account.objects.select_related("user").all()
    transacciones = Transaction.objects.select_related("cuenta_origen", "cuenta_destino").all()
    return generar_auditoria_excel(cuentas, transacciones)