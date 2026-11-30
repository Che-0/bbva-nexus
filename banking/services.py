from .repositories import ClienteRepository


class ClienteService:
    """Capa de Negocio: Orquesta reglas, mapeo y transformación de datos."""

    @staticmethod
    def listar_padron_clientes():
        # 1. Pide los datos crudos a la capa de datos
        usuarios_db = ClienteRepository.obtener_todos_los_clientes()

        # 2. Mapeo / lógica de negocio (puedes devolver los objetos o un DTO/diccionario)
        # Aquí los devolvemos listos para que la vista no tenga que procesar nada
        return list(usuarios_db)