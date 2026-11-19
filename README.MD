# 🏦 Nexus Treasury Enterprise

Plataforma web y API REST de **Tesorería Corporativa y Control de Viáticos**, diseñada para gestionar cuentas empresariales, dispersión de fondos, transferencias SPEI atómicas, auditoría contable con borrado lógico (*Soft Delete*), almacenamiento de comprobantes en la nube y seguridad 2FA (OTP por correo electrónico).

---

## 🚀 ¿Qué hace el sistema?

El sistema resuelve la falta de trazabilidad financiera en empresas mediante un modelo de **Control de Acceso Basado en Roles (RBAC)**:

* **Director de Finanzas (`ADMIN`):** Control total de la tesorería, apertura de cuentas con CLABE autogenerada, aplicación de *Soft Delete* y restauración de usuarios, descarga de sábanas de auditoría en Excel y estados de cuenta en PDF.
* **Ejecutivo / Auditor (`EMPLEADO`):** Alta de titulares corporativos, consulta del padrón completo (incluyendo bajas lógicas), gestión de movimientos y exportación de reportes contables.
* **Titular Corporativo (`CLIENTE`):** Consulta de saldo y CLABE, ejecución de transferencias SPEI protegidas contra concurrencia, carga de facturas/comprobantes (PDF o imagen) en la nube y descarga de su Estado de Cuenta en PDF.

### Características Técnicas Obligatorias
* **Despliegue en la Nube:** Render (Gunicorn + WhiteNoise + PostgreSQL).
* **Seguridad 2FA (OTP) y Alertas:** Envío asíncrono de códigos de 6 dígitos y comprobantes SPEI mediante hilos (`threading`) usando Brevo API / SMTP.
* **Almacenamiento Cloud:** Integración con **Cloudinary** para fotos de perfil y comprobantes fiscales (PDF/JPG/PNG) sin saturar la base de datos relacional.
* **Integridad Contable (Soft Delete):** Ningún usuario o cuenta se elimina físicamente (`is_deleted = True`, `deleted_at`), preservando el historial financiero.
* **Reportes Ejecutivos:** Generación dinámica de Estados de Cuenta en **PDF** (`ReportLab`) y Sábanas de Auditoría en **Excel `.xlsx`** (`openpyxl`).
* **QA & Pruebas de Estrés:** API REST (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`) protegida por `Bearer Token` con suites automatizadas en **Postman** y **K6**.

---

## 📐 Diagramas de Arquitectura y Diseño

### 1. Diagrama de Arquitectura y Despliegue en la Nube
```mermaid
flowchart LR
    subgraph Clientes
        WEB[Navegador Web / UI Corporativa]
        QA[Postman / K6 Load Testing]
    end

    subgraph Render Cloud
        GUNICORN[Gunicorn WSGI + WhiteNoise]
        DJANGO[Django 4.2 Core + API REST]
        PG[(PostgreSQL Managed DB)]
    end

    subgraph Servicios Externos
        CLOUD[Cloudinary API - Fotos y PDFs]
        MAIL[Brevo API / SMTP - OTP y Alertas]
    end

    WEB -->|HTTPS| GUNICORN
    QA -->|HTTPS + Bearer Token| GUNICORN
    GUNICORN --> DJANGO
    DJANGO <-->|ORM / Atomic Tx| PG
    DJANGO -->|Upload Media| CLOUD
    DJANGO -->|Async Thread| MAIL
```

### 2. Diagrama Entidad-Relación (ERD con Soft Delete)
```mermaid
erDiagram
    CUSTOM_USER ||--o{ ACCOUNT : "posee"
    ACCOUNT ||--o{ TRANSACTION : "envia (cuenta_origen)"
    ACCOUNT ||--o{ TRANSACTION : "recibe (cuenta_destino)"

    CUSTOM_USER {
        int id PK
        string username UK
        string email
        string rol "ADMIN | EMPLEADO | CLIENTE"
        string departamento
        string foto_perfil "URL Cloudinary"
        string otp_code
        boolean is_deleted "Soft Delete"
        datetime deleted_at
    }

    ACCOUNT {
        int id PK
        int user_id FK
        string numero_cuenta UK
        string clabe UK
        string tipo_cuenta
        decimal saldo
        boolean is_active
        boolean is_deleted "Soft Delete"
        datetime deleted_at
    }

    TRANSACTION {
        int id PK
        string folio_spei UK
        int cuenta_origen_id FK
        int cuenta_destino_id FK
        string tipo
        decimal monto
        string concepto
        string comprobante_archivo "URL Cloudinary"
        datetime fecha
    }
```

### 3. Diagrama de Secuencia (Transferencia SPEI Atómica)
```mermaid
sequenceDiagram
    actor U as Titular (Cliente)
    participant V as Django View (banking)
    participant DB as PostgreSQL
    participant C as Cloudinary
    participant E as Servicio de Correo (Hilo)

    U->>V: POST /transferir/ (destino, monto, concepto, comprobante)
    V->>V: Valida monto > 0 y cuenta destino activa (no Soft Delete)
    V->>DB: BEGIN TRANSACTION (select_for_update)
    DB-->>V: Bloquea filas origen y destino
    alt Saldo Insuficiente
        V-->>U: Error: Saldo insuficiente (Rollback)
    else Saldo Suficiente
        V->>DB: Descuenta origen y abona destino
        V->>C: Sube comprobante PDF/Imagen (si existe)
        C-->>V: Retorna URL segura
        V->>DB: INSERT Transaction (Folio SPEI) + COMMIT
        V--)E: Dispara hilo asíncrono de notificación SPEI
        V-->>U: 302 Redirect Dashboard + Mensaje de Éxito
    end
```

---

## 🛠️ Cómo echar a andar el proyecto

### 1. Instalación Local
```bash
# Clonar repositorio
git clone [https://github.com/Che-0/bbva-nexus.git](https://github.com/Che-0/bbva-nexus.git)
cd bbva-nexus

# Crear y activar entorno virtual
python3 -m venv .venv
source .venv/bin/activate  # En Windows: .venv\Scripts\activate

# Instalar dependencias
pip install -r requirements.txt
```

### 2. Variables de Entorno (`.env`)
Crea un archivo `.env` en la raíz del proyecto:
```ini
DEBUG=True
SECRET_KEY=tu-clave-secreta-local
ALLOWED_HOSTS=localhost,127.0.0.1,.onrender.com
CLOUDINARY_URL=cloudinary://<API_KEY>:<API_SECRET>@<CLOUD_NAME>
BREVO_API_KEY=xkeysib-tu-api-key
BREVO_SENDER_EMAIL=tu_correo_verificado@gmail.com
API_BEARER_TOKEN=bbva-nexus-secret-token-2026
```

### 3. Migraciones, Seeding y Ejecución
```bash
python manage.py migrate
python seed_users.py
python manage.py runserver
```
Accede a `http://127.0.0.1:8000/`.

**Credenciales de Prueba (Password: `Password123!`):**
* **Admin:** `director_bbva`
* **Empleado:** `ejecutivo_auditor`
* **Cliente:** `cliente_corp`

---

## 🧪 Ejecución de Pruebas (Postman y K6)

### Postman (Pruebas Funcionales CRUD + Soft Delete)
1. Importa el archivo `tests_qa/bbva_nexus_postman_collection.json` en Postman.
2. Ajusta la variable `base_url` (`http://127.0.0.1:8000` o tu URL de Render).
3. Ejecuta **Run Collection** para validar automáticamente los 7 escenarios (`GET`, `POST`, `PUT`, `PATCH`, `DELETE` lógico, Restauración e Historial SPEI).

### K6 (Pruebas de Carga y Estrés)
```bash
# En entorno local:
k6 run tests_qa/k6_load_test.js

# Contra producción en Render:
k6 run -e BASE_URL=[https://tu-app.onrender.com](https://tu-app.onrender.com) tests_qa/k6_load_test.js
```