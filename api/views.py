from django.shortcuts import render

# Create your views here.
import json
from decimal import Decimal, InvalidOperation
from functools import wraps
from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from users.models import CustomUser
from banking.models import Account, Transaction


def require_bearer_token(view_func):
    """Decorador que valida el Header Authorization: Bearer <TOKEN> para Postman y K6."""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        expected = f"Bearer {settings.API_BEARER_TOKEN}"
        if auth_header != expected:
            return JsonResponse(
                {"status": "error", "message": "No autorizado. Token Bearer inválido o ausente."},
                status=401,
            )
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def _serialize_user(user):
    cuentas = [
        {
            "numero_cuenta": c.numero_cuenta,
            "clabe": c.clabe,
            "tipo_cuenta": c.tipo_cuenta,
            "saldo": str(c.saldo),
            "is_active": c.is_active,
        }
        for c in user.accounts.all()
    ]
    return {
        "id": user.id,
        "username": user.username,
        "full_name": user.get_full_name(),
        "email": user.email,
        "rol": user.rol,
        "departamento": user.departamento,
        "telefono": user.telefono,
        "is_active": user.is_active,
        "is_deleted": user.is_deleted,
        "deleted_at": user.deleted_at.isoformat() if user.deleted_at else None,
        "cuentas": cuentas,
    }


@csrf_exempt
@require_bearer_token
def users_collection_api(request):
    """
    GET: Lista todos los usuarios y sus cuentas (incluye filtro ?include_deleted=true).
    POST: Crea un nuevo usuario corporativo y su cuenta BBVA.
    """
    if request.method == "GET":
        include_deleted = request.GET.get("include_deleted", "true").lower() == "true"
        qs = CustomUser.objects.prefetch_related("accounts").all()
        if not include_deleted:
            qs = qs.filter(is_deleted=False)
        data = [_serialize_user(u) for u in qs]
        return JsonResponse({"status": "success", "count": len(data), "results": data}, status=200)

    elif request.method == "POST":
        try:
            body = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"status": "error", "message": "JSON mal formado."}, status=400)

        username = body.get("username", "").strip()
        email = body.get("email", "").strip()
        if not username or not email:
            return JsonResponse(
                {"status": "error", "message": "Los campos 'username' y 'email' son obligatorios."},
                status=400,
            )

        if CustomUser.objects.filter(username=username).exists():
            return JsonResponse(
                {"status": "error", "message": f"El username '{username}' ya existe."},
                status=400,
            )

        user = CustomUser.objects.create_user(
            username=username,
            email=email,
            password=body.get("password", "Password123!"),
            first_name=body.get("first_name", "Titular"),
            last_name=body.get("last_name", "BBVA"),
            rol=body.get("rol", CustomUser.Role.CLIENTE),
            departamento=body.get("departamento", "Corporativo"),
            telefono=body.get("telefono", "5500000000"),
        )
        saldo_inicial = Decimal(str(body.get("saldo_inicial", "1000.00")))
        Account.objects.create(user=user, saldo=max(Decimal("0.00"), saldo_inicial))

        return JsonResponse({"status": "created", "user": _serialize_user(user)}, status=201)

    return JsonResponse({"status": "error", "message": "Método no permitido."}, status=405)


@csrf_exempt
@require_bearer_token
def user_detail_api(request, user_id):
    """
    GET: Obtiene detalle de un usuario.
    PUT: Reemplaza datos completos del usuario.
    PATCH: Actualiza parcialmente campos del usuario (o restaura si envía {"restore": true}).
    DELETE: Ejecuta Borrado Suave (Soft Delete) manteniendo trazabilidad.
    """
    try:
        user = CustomUser.objects.prefetch_related("accounts").get(id=user_id)
    except CustomUser.DoesNotExist:
        return JsonResponse({"status": "error", "message": "Usuario no encontrado."}, status=404)

    if request.method == "GET":
        return JsonResponse({"status": "success", "user": _serialize_user(user)}, status=200)

    elif request.method == "PUT":
        try:
            body = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"status": "error", "message": "JSON inválido."}, status=400)

        required = ["first_name", "last_name", "email", "departamento", "telefono"]
        if not all(k in body for k in required):
            return JsonResponse(
                {"status": "error", "message": f"PUT requiere todos los campos: {required}"},
                status=400,
            )

        user.first_name = body["first_name"]
        user.last_name = body["last_name"]
        user.email = body["email"]
        user.departamento = body["departamento"]
        user.telefono = body["telefono"]
        user.save()
        return JsonResponse({"status": "updated_put", "user": _serialize_user(user)}, status=200)

    elif request.method == "PATCH":
        try:
            body = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"status": "error", "message": "JSON inválido."}, status=400)

        if body.get("restore") is True:
            user.restore()
            return JsonResponse({"status": "restored", "user": _serialize_user(user)}, status=200)

        for field in ["first_name", "last_name", "email", "departamento", "telefono", "rol"]:
            if field in body:
                setattr(user, field, body[field])
        user.save()
        return JsonResponse({"status": "updated_patch", "user": _serialize_user(user)}, status=200)

    elif request.method == "DELETE":
        user.soft_delete(executed_by="API_REST_Token")
        return JsonResponse(
            {
                "status": "soft_deleted",
                "message": f"Usuario {user.username} dado de baja lógicamente. Historial preservado.",
                "deleted_at": user.deleted_at.isoformat(),
            },
            status=200,
        )

    return JsonResponse({"status": "error", "message": "Método no permitido."}, status=405)


@csrf_exempt
@require_bearer_token
def transactions_api(request):
    """
    GET: Lista transacciones SPEI para auditoría y pruebas de carga K6.
    POST: Ejecuta una transferencia atómica vía API.
    """
    if request.method == "GET":
        txs = Transaction.objects.select_related("cuenta_origen", "cuenta_destino")[:50]
        data = [
            {
                "folio_spei": t.folio_spei,
                "tipo": t.tipo,
                "cuenta_origen": t.cuenta_origen.numero_cuenta if t.cuenta_origen else "TESORERIA",
                "cuenta_destino": t.cuenta_destino.numero_cuenta,
                "monto": str(t.monto),
                "concepto": t.concepto,
                "fecha": t.fecha.isoformat(),
            }
            for t in txs
        ]
        return JsonResponse({"status": "success", "count": len(data), "transactions": data}, status=200)

    elif request.method == "POST":
        try:
            body = json.loads(request.body)
            monto = Decimal(str(body.get("monto", "0")))
        except (json.JSONDecodeError, InvalidOperation):
            return JsonResponse({"status": "error", "message": "JSON o monto inválido."}, status=400)

        origen_num = body.get("cuenta_origen")
        destino_num = body.get("cuenta_destino")
        concepto = body.get("concepto", "Transferencia API SPEI")

        if monto <= 0:
            return JsonResponse({"status": "error", "message": "El monto debe ser positivo."}, status=400)

        try:
            with transaction.atomic():
                cta_origen = Account.objects.select_for_update().get(
                    numero_cuenta=origen_num, is_active=True, is_deleted=False
                )
                cta_destino = Account.objects.select_for_update().get(
                    numero_cuenta=destino_num, is_active=True, is_deleted=False
                )

                if cta_origen.id == cta_destino.id:
                    return JsonResponse({"status": "error", "message": "Cuentas idénticas."}, status=400)

                if cta_origen.saldo < monto:
                    return JsonResponse({"status": "error", "message": "Saldo insuficiente."}, status=400)

                cta_origen.saldo -= monto
                cta_destino.saldo += monto
                cta_origen.save(update_fields=["saldo"])
                cta_destino.save(update_fields=["saldo"])

                tx = Transaction.objects.create(
                    cuenta_origen=cta_origen,
                    cuenta_destino=cta_destino,
                    tipo=Transaction.TxType.TRANSFERENCIA,
                    monto=monto,
                    concepto=concepto,
                )
                return JsonResponse(
                    {
                        "status": "created",
                        "folio_spei": tx.folio_spei,
                        "monto": str(tx.monto),
                        "nuevo_saldo_origen": str(cta_origen.saldo),
                    },
                    status=201,
                )
        except Account.DoesNotExist:
            return JsonResponse(
                {"status": "error", "message": "Cuenta origen o destino inexistente o en Soft Delete."},
                status=404,
            )

    return JsonResponse({"status": "error", "message": "Método no permitido."}, status=405)