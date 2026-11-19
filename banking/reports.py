import io
from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill


def generar_estado_cuenta_pdf(user, cuenta, transacciones):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=36, bottomMargin=36)
    elements = []
    styles = getSampleStyleSheet()

    # Encabezado Corporativo BBVA Nexus
    titulo_style = styles["Title"]
    titulo_style.textColor = colors.HexColor("#072146")
    elements.append(Paragraph("BBVA NEXUS ENTERPRISE - ESTADO DE CUENTA", titulo_style))
    elements.append(Spacer(1, 8))

    info_titular = f"""
    <b>Titular:</b> {user.get_full_name() or user.username} ({user.get_rol_display()})<br/>
    <b>Departamento:</b> {user.departamento}<br/>
    <b>Cuenta BBVA:</b> {cuenta.numero_cuenta} &nbsp;&nbsp;|&nbsp;&nbsp; <b>CLABE:</b> {cuenta.clabe}<br/>
    <b>Tipo de Cuenta:</b> {cuenta.get_tipo_cuenta_display()}<br/>
    <b>Saldo Disponible:</b> ${cuenta.saldo:,.2f} MXN &nbsp;&nbsp;|&nbsp;&nbsp; <b>Fecha de Emisión:</b> {timezone.now().strftime('%d/%m/%Y %H:%M')}
    """
    elements.append(Paragraph(info_titular, styles["Normal"]))
    elements.append(Spacer(1, 18))

    # Tabla de Movimientos
    data = [["Folio SPEI", "Fecha", "Tipo", "Origen -> Destino", "Concepto", "Monto (MXN)"]]
    for tx in transacciones:
        origen_str = tx.cuenta_origen.numero_cuenta if tx.cuenta_origen else "TESORERIA"
        destino_str = tx.cuenta_destino.numero_cuenta
        es_cargo = tx.cuenta_origen == cuenta
        signo = "-" if es_cargo else "+"
        data.append([
            tx.folio_spei,
            tx.fecha.strftime("%d/%m/%Y %H:%M"),
            tx.tipo,
            f"{origen_str} -> {destino_str}",
            tx.concepto[:30],
            f"{signo}${tx.monto:,.2f}",
        ])

    table = Table(data, colWidths=[85, 75, 75, 110, 125, 75])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#072146")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D3D3D3")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F6F9")]),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
    ]))
    elements.append(table)

    doc.build(elements)
    buffer.seek(0)
    response = HttpResponse(buffer, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="Estado_Cuenta_BBVA_{cuenta.numero_cuenta}.pdf"'
    return response


def generar_auditoria_excel(cuentas, transacciones):
    wb = openpyxl.Workbook()

    # Hoja 1: Cuentas y Estado Soft Delete
    ws_cuentas = wb.active
    ws_cuentas.title = "Padron_Cuentas_Auditoria"

    header_fill = PatternFill(start_color="072146", end_color="072146", fill_type="solid")
    deleted_fill = PatternFill(start_color="FFD6D6", end_color="FFD6D6", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    headers_c = ["ID", "Usuario", "Titular", "Rol", "Cuenta", "CLABE", "Saldo (MXN)", "Estatus Auditoría", "Fecha Baja (Soft Delete)"]
    ws_cuentas.append(headers_c)
    for col in range(1, len(headers_c) + 1):
        cell = ws_cuentas.cell(row=1, column=col)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for c in cuentas:
        estatus = "BAJA LÓGICA (HISTORIAL)" if c.user.is_deleted else "ACTIVA"
        fecha_baja = c.user.deleted_at.strftime("%d/%m/%Y %H:%M") if c.user.deleted_at else "N/A"
        row_data = [
            c.id,
            c.user.username,
            c.user.get_full_name(),
            c.user.rol,
            c.numero_cuenta,
            c.clabe,
            float(c.saldo),
            estatus,
            fecha_baja,
        ]
        ws_cuentas.append(row_data)
        if c.user.is_deleted:
            for col in range(1, len(headers_c) + 1):
                ws_cuentas.cell(row=ws_cuentas.max_row, column=col).fill = deleted_fill

    # Hoja 2: Movimientos SPEI
    ws_tx = wb.create_sheet(title="Movimientos_SPEI")
    headers_t = ["Folio SPEI", "Fecha", "Tipo", "Cuenta Origen", "Cuenta Destino", "Monto (MXN)", "Concepto", "Comprobante Cloud"]
    ws_tx.append(headers_t)
    for col in range(1, len(headers_t) + 1):
        cell = ws_tx.cell(row=1, column=col)
        cell.fill = header_fill
        cell.font = header_font

    for tx in transacciones:
        ws_tx.append([
            tx.folio_spei,
            tx.fecha.strftime("%d/%m/%Y %H:%M:%S"),
            tx.tipo,
            tx.cuenta_origen.numero_cuenta if tx.cuenta_origen else "TESORERIA",
            tx.cuenta_destino.numero_cuenta,
            float(tx.monto),
            tx.concepto,
            tx.comprobante_archivo.url if tx.comprobante_archivo else "Sin adjunto",
        ])

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    response = HttpResponse(
        buffer,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="Auditoria_BBVA_Nexus.xlsx"'
    return response