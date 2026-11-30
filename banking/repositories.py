from users.models import CustomUser


class ClienteRepository:
    """Capa de Acceso a Datos: Única responsable de consultar la BD."""

    @staticmethod
    def obtener_todos_los_clientes():
        return CustomUser.objects.prefetch_related("accounts").order_by(
            "is_deleted", "-date_joined"
        )