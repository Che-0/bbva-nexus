<div align="center">

# 🏦 Nexus Treasury Enterprise

**Plataforma Fintech B2B de Tesorería Corporativa, Viáticos y Auditoría Financiera**

[![Live Demo](https://img.shields.io/badge/Demo_en_Producción-nexus.che--0.dev-00C7B7?style=for-the-badge&logo=cloudflare&logoColor=white)](https://nexus.che-0.dev)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-4.2-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Render-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![K6](https://img.shields.io/badge/Load_Testing-K6-7D64FF?style=for-the-badge&logo=k6&logoColor=white)](https://k6.io/)
[![Postman](https://img.shields.io/badge/API_Testing-Postman-FF6C37?style=for-the-badge&logo=postman&logoColor=white)](https://www.postman.com/)

</div>

---

## 🎥 Demostración Rápida

<!-- ARRASTRA TU ARCHIVO .MP4 AQUÍ DESDE EL EDITOR WEB DE GITHUB -->
https://github.com/user-attachments/assets/0ecf5979-c615-48e8-8c96-2b4b8ac47b77

> 🌐 **Pruébalo en vivo:** [https://nexus.che-0.dev](https://nexus.che-0.dev) *(Puedes crear tu propia cuenta desde **"Enrólate aquí"** para recibir tu código OTP real y una CLABE con saldo de prueba).*

---

## 💡 Sobre el Proyecto

**Nexus Treasury** resuelve la falta de trazabilidad financiera y control de viáticos en entornos corporativos mediante una arquitectura web modular y una API REST segura.

### Decisiones de Ingeniería Destacadas
* **Arquitectura en 3 Capas:** Separación de responsabilidades en `banking/` (`repositories.py` $\rightarrow$ `services.py` $\rightarrow$ `views.py`) para desacoplar el acceso a PostgreSQL de la lógica de negocio y la presentación.
* **Transacciones SPEI Atómicas:** Uso de `transaction.atomic()` con bloqueo a nivel de fila (`select_for_update()`) para prevenir condiciones de carrera (*race conditions*) y doble gasto.
* **Integridad Contable (*Soft Delete*):** Ningún usuario o cuenta se elimina físicamente (`is_deleted`, `deleted_at`), preservando la auditoría histórica con opción de restauración.
* **Autenticación 2FA Asíncrona:** Envío de códigos OTP y comprobantes SPEI en hilos independientes (`threading`) mediante **Resend API** con dominio verificado (`seguridad@che-0.dev`) y respaldo en cascada.
* **Almacenamiento Cloud y Reportes:** Carga de comprobantes fiscales (PDF/IMG) a **Cloudinary**, Estados de Cuenta dinámicos en **PDF** (`ReportLab`) y Sábanas de Auditoría en **Excel** (`openpyxl`).

---

## 📸 Galería y Evidencia de QA

| Dashboard Modular | Transferencias SPEI & Cloud |
| :---: | :---: |
| ![Dashboard](docs/img/dashboard.png) | ![Transferencias](docs/img/transferencia.png) |
| **Postman — 12/12 Aserciones CRUD** | **K6 — Pruebas de Carga (Dashboard Visual)** |
| ![Postman QA](docs/img/postman.png) | ![K6 Load Test](docs/img/k6_dashboard.png) |

---

## 📐 Arquitectura Cloud

```mermaid
flowchart LR
    WEB[Cliente Web / UI] -->|HTTPS| CF[Cloudflare DNS / SSL]
    QA[Postman / K6] -->|Bearer Token| CF
    CF --> RENDER[Render: Gunicorn + Django 4.2]
    RENDER <--> PG[(PostgreSQL)]
    RENDER -->|Comprobantes PDF/IMG| CLOUD[Cloudinary]
    RENDER -->|Hilo Asíncrono OTP| RESEND[Resend API - che-0.dev]
```

---

## 🚀 Instalación Local (3 pasos)

### 1. Clonar e instalar dependencias
```bash
git clone [https://github.com/Che-0/bbva-nexus.git](https://github.com/Che-0/bbva-nexus.git)
cd bbva-nexus

python3 -m venv .venv
source .venv/bin/activate  # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configurar variables de entorno
```bash
cp .env.example .env
# Edita .env con tus credenciales de Cloudinary y Resend/SMTP
```

### 3. Migrar, cargar datos de prueba y ejecutar
```bash
python manage.py migrate
python seed_users.py
python manage.py runserver
```

**Credenciales de prueba (Password: `Password123!`):**
* **Director (`ADMIN`):** `director_bbva`
* **Auditor (`EMPLEADO`):** `ejecutivo_auditor`
* **Titular (`CLIENTE`):** `cliente_corp`

---

## 🧪 Ejecución de Pruebas (QA)

### Postman (Pruebas Funcionales)
Importa `tests_qa/bbva_nexus_postman_collection.json`, ajusta `base_url` y ejecuta el **Collection Runner** para validar el ciclo CRUD completo (`GET`, `POST`, `PUT`, `PATCH`, `DELETE` lógico y Restauración).

### K6 (Pruebas de Carga con Dashboard Interactivo)
```bash
K6_WEB_DASHBOARD=true K6_WEB_DASHBOARD_EXPORT=tests_qa/reporte_k6.html \
k6 run -e BASE_URL=[https://nexus.che-0.dev](https://nexus.che-0.dev) tests_qa/k6_load_test.js
```
