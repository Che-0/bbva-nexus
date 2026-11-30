from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from users.emails import enviar_alerta_transferencia
from users.models import CustomUser
from .models import Account, Transaction
from .reports import generar_auditoria_excel, generar_estado_cuenta_pdf
from .services import ClienteService


def _get_or_create_primary_account(user):
    cuenta = Account.objects.filter(user=user).first()
    if not cuenta:
        cuenta = Account.objects.create(
            user=user, tipo_cuenta=Account.AccountType.VIATICOS, saldo=Decimal("0.00")
        )
    return cuenta


@login_required
def dashboard_view(request):
    """Vista 1: Resumen Ejecutivo (Saldo, KPIs y últimos 5 movimientos)."""
    cuenta = _get_or_create_primary_account(request.user)

    total_enviado = (
        Transaction.objects.filter(cuenta_origen=cuenta).aggregate(total=Sum("monto"))["total"]
        or Decimal("0.00")
    )
    total_recibido = (
        Transaction.objects.filter(cuenta_destino=cuenta).aggregate(total=Sum("monto"))["total"]
        or Decimal("0.00")
    )
    ultimos_movimientos = Transaction.objects.filter(
        Q(cuenta_origen=cuenta) | Q(cuenta_destino=cuenta)
    ).select_related("cuenta_origen__user", "cuenta_destino__user")[:5]

    return render(
        request,
        "banking/dashboard.html",
        {
            "cuenta": cuenta,
            "total_enviado": total_enviado,
            "total_recibido": total_recibido,
            "ultimos_movimientos": ultimos_movimientos,
        },
    )


@login_required
def realizar_transferencia_view(request):
    """Vista 2: Módulo dedicado a Transferencias SPEI y carga de comprobantes."""
    cuenta_origen = _get_or_create_primary_account(request.user)
    cuentas_destino = (
        Account.objects.filter(is_active=True, is_deleted=False)
        .exclude(id=cuenta_origen.id)
        .select_related("user")
    )

    if request.method == "POST":
        destino_identificador = request.POST.get("destino", "").strip()
        concepto = request.POST.get("concepto", "").strip()
        monto_str = request.POST.get("monto", "0").strip()

        try:
            monto = Decimal(monto_str)
        except (InvalidOperation, ValueError):
            messages.error(request, "El monto ingresado no es un número válido.")
            return redirect("transferir")

        if monto <= Decimal("0.00"):
            messages.error(request, "El monto a transferir debe ser mayor a $0.00 MXN.")
            return redirect("transferir")

        if not concepto:
            messages.error(request, "El concepto de la transferencia es obligatorio para auditoría.")
            return redirect("transferir")

        cuenta_destino = Account.objects.filter(
            Q(numero_cuenta=destino_identificador) | Q(clabe=destino_identificador),
            is_active=True,
            is_deleted=False,
        ).first()

        if not cuenta_destino:
            messages.error(request, "La cuenta/CLABE destino no existe o está en Baja Lógica (Soft Delete).")
            return redirect("transferir")

        if cuenta_destino.id == cuenta_origen.id:
            messages.error(request, "Operación rechazada: No puedes transferir a la misma cuenta.")
            return redirect("transferir")

        try:
            with transaction.atomic():
                origen_lock = Account.objects.select_for_update().get(id=cuenta_origen.id)
                destino_lock = Account.objects.select_for_update().get(id=cuenta_destino.id)

                if origen_lock.saldo < monto:
                    messages.error(request, f"Saldo insuficiente. Disponible: ${origen_lock.saldo:,.2f} MXN.")
                    return redirect("transferir")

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
            return redirect("movimientos")
        except Exception as e:
            messages.error(request, f"Error procesando la transacción: {e}")
            return redirect("transferir")

    return render(
        request,
        "banking/transferir.html",
        {"cuenta": cuenta_origen, "cuentas_destino": cuentas_destino},
    )


@login_required
def movimientos_view(request):
    """Vista 3: Historial completo con filtros y descarga de Reportes PDF/Excel."""
    cuenta = _get_or_create_primary_account(request.user)
    filtro = request.GET.get("filtro", "TODOS").upper()

    if filtro == "ENVIADOS":
        qs = Transaction.objects.filter(cuenta_origen=cuenta)
    elif filtro == "RECIBIDOS":
        qs = Transaction.objects.filter(cuenta_destino=cuenta)
    else:
        qs = Transaction.objects.filter(Q(cuenta_origen=cuenta) | Q(cuenta_destino=cuenta))

    transacciones = qs.select_related("cuenta_origen__user", "cuenta_destino__user")

    return render(
        request,
        "banking/movimientos.html",
        {
            "cuenta": cuenta,
            "transacciones": transacciones,
            "filtro_actual": filtro,
        },
    )


@login_required
def usuarios_lista_view(request):
    """Capa de Presentación: Solo recibe la petición, llama al servicio y renderiza."""
    if request.user.rol not in [CustomUser.Role.ADMIN, CustomUser.Role.EMPLEADO]:
        messages.error(request, "Acceso restringido a personal de Finanzas y Auditoría.")
        return redirect("dashboard")
    
    #llama al servicio para obtener la lista de clientes

    todos_usuarios = ClienteService.listar_padron_clientes()
    return render(request, "banking/usuarios.html", {"todos_usuarios": todos_usuarios})


@login_required
def crear_usuario_corporativo_view(request):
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

        if request.user.rol == CustomUser.Role.EMPLEADO and rol == CustomUser.Role.ADMIN:
            rol = CustomUser.Role.CLIENTE

        if CustomUser.objects.filter(username=username).exists():
            messages.error(request, f"El usuario '{username}' ya está registrado.")
            return redirect("usuarios_lista")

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
            f"Titular '{username}' dado de alta con Cuenta {nueva_cta.numero_cuenta} y CLABE {nueva_cta.clabe}.",
        )

    return redirect("usuarios_lista")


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
        return redirect("movimientos")

    cuentas = Account.objects.select_related("user").all()
    transacciones = Transaction.objects.select_related("cuenta_origen", "cuenta_destino").all()
    return generar_auditoria_excel(cuentas, transacciones)