import random
from decimal import Decimal
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from banking.models import Account
from .emails import enviar_otp_login
from .models import CustomUser


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        # Verificar primero si el usuario fue dado de baja con Soft Delete
        user_check = CustomUser.objects.filter(username=username).first()
        if user_check and user_check.is_deleted:
            messages.error(
                request,
                "Cuenta suspendida por Auditoría (Baja Lógica). Contacte al Director de Finanzas.",
            )
            return render(request, "users/login.html")

        user = authenticate(request, username=username, password=password)
        if user is not None:
            # Generar OTP de 6 dígitos
            otp = f"{random.randint(100000, 999999)}"
            user.otp_code = otp
            user.otp_created_at = timezone.now()
            user.save(update_fields=["otp_code", "otp_created_at"])

            # Guardar ID en sesión temporal antes de completar el 2FA
            request.session["pre_2fa_user_id"] = user.id

            USUARIOS_DEMO = {"director_bbva", "ejecutivo_auditor", "cliente_corp"}

            if user.username in USUARIOS_DEMO or not getattr(settings, "RESEND_API_KEY", ""):
                messages.info(
                    request,
                    f"🧪 Modo Demo: Tu código de verificación OTP es {otp}",
                )
            else:
                enviar_otp_login(user, otp)
                messages.info(
                    request,
                    f"Se ha enviado un código de verificación de 6 dígitos a tu correo ({user.email}).",
                )

            return redirect("verify_otp")
        else:
            messages.error(request, "Credenciales corporativas inválidas.")

    return render(request, "users/login.html")


def verify_otp_view(request):
    user_id = request.session.get("pre_2fa_user_id")
    if not user_id:
        return redirect("login")

    user = get_object_or_404(CustomUser, id=user_id)

    if request.method == "POST":
        codigo_ingresado = request.POST.get("otp_code", "").strip()

        if user.otp_code and codigo_ingresado == user.otp_code:
            # Limpiar OTP y autenticar sesión
            user.otp_code = None
            user.save(update_fields=["otp_code"])
            del request.session["pre_2fa_user_id"]

            login(request, user)
            messages.success(request, f"Bienvenido a Nexus Treasury, {user.first_name}.")
            return redirect("dashboard")
        else:
            messages.error(request, "Código Token inválido. Verifica tu bandeja de correo.")

    return render(request, "users/verify_otp.html", {"temp_user": user})


def logout_view(request):
    logout(request)
    return redirect("login")


@login_required
def perfil_view(request):
    """Permite subir foto de perfil a Cloudinary y actualizar datos."""
    if request.method == "POST":
        user = request.user
        user.first_name = request.POST.get("first_name", user.first_name)
        user.last_name = request.POST.get("last_name", user.last_name)
        user.email = request.POST.get("email", user.email)
        user.telefono = request.POST.get("telefono", user.telefono)

        if "foto_perfil" in request.FILES:
            user.foto_perfil = request.FILES["foto_perfil"]

        user.save()
        messages.success(request, "Perfil y fotografía actualizados correctamente.")
        return redirect("perfil")

    return render(request, "users/perfil.html")


@login_required
def soft_delete_user_view(request, user_id):
    """Ejecuta Borrado Suave (Soft Delete) para conservar historial contable."""
    if request.user.rol not in [CustomUser.Role.ADMIN, CustomUser.Role.EMPLEADO]:
        messages.error(request, "No tienes privilegios para dar de baja cuentas.")
        return redirect("dashboard")

    target_user = get_object_or_404(CustomUser, id=user_id)
    if target_user == request.user:
        messages.warning(request, "No puedes aplicar baja lógica a tu propio usuario activo.")
        return redirect("usuarios_lista")

    target_user.soft_delete(executed_by=request.user.username)
    messages.warning(
        request,
        f"Usuario '{target_user.username}' desactivado mediante Borrado Suave. Su historial financiero permanece intacto para auditoría.",
    )
    return redirect("usuarios_lista")


@login_required
def restore_user_view(request, user_id):
    """Restaura un usuario dado de baja con Soft Delete."""
    if request.user.rol not in [CustomUser.Role.ADMIN, CustomUser.Role.EMPLEADO]:
        messages.error(request, "Sin permisos.")
        return redirect("dashboard")

    target_user = get_object_or_404(CustomUser, id=user_id)
    target_user.restore()
    messages.success(request, f"Usuario '{target_user.username}' y sus cuentas fueron reactivados.")
    return redirect("usuarios_lista")


def registro_cliente_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        password = request.POST.get("password", "")
        password_confirm = request.POST.get("password_confirm", "")

        if password != password_confirm:
            messages.error(request, "Las contraseñas no coinciden.")
            return redirect("registro")

        if len(password) < 8:
            messages.error(request, "La contraseña debe tener al menos 8 caracteres.")
            return redirect("registro")

        if CustomUser.objects.filter(username=username).exists():
            messages.error(request, "Ese nombre de usuario ya está en uso.")
            return redirect("registro")

        if CustomUser.objects.filter(email=email).exists():
            messages.error(request, "Ya existe una cuenta registrada con ese correo.")
            return redirect("registro")

        # Rol forzado a CLIENTE en backend (previene escalación de privilegios)
        nuevo_usuario = CustomUser.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            rol=CustomUser.Role.CLIENTE,
            departamento="Cliente Externo",
        )

        # Apertura automática de cuenta con saldo inicial de demostración
        nueva_cuenta = Account.objects.create(
            user=nuevo_usuario,
            tipo_cuenta=Account.AccountType.VIATICOS,
            saldo=Decimal("1000.00"),
        )

        messages.success(
            request,
            f"Enrolamiento exitoso. Cuenta {nueva_cuenta.numero_cuenta} creada con $1,000.00 MXN de bienvenida. Inicia sesión para recibir tu código OTP.",
        )
        return redirect("login")

    return render(request, "users/registro.html")
