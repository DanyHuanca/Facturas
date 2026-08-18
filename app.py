import streamlit as st
import pandas as pd
import os
from datetime import datetime
from fpdf import FPDF

# Configuración de la página
st.set_page_config(page_title="Generador de Facturas", page_icon="📄", layout="centered")

st.title("📄 Generador Automático de Facturas")
st.write("Selecciona los productos y cantidades para generar la factura.")

# Rutas de la "base de datos" en CSV
DB_FACTURAS = "facturas_db.csv"       # Un registro por factura (encabezado + totales)
DB_DETALLE = "detalle_facturas_db.csv"  # Una fila por producto dentro de cada factura


# NUEVO: Obtener automáticamente el siguiente número de factura
def obtener_siguiente_factura():
    if not os.path.isfile(DB_FACTURAS):
        return "FAC-0001"

    df = pd.read_csv(DB_FACTURAS)

    if df.empty:
        return "FAC-0001"

    numeros = (
        df["nro_factura"]
        .astype(str)
        .str.extract(r"FAC-(\d+)")[0]
    )

    numeros = pd.to_numeric(numeros, errors="coerce").dropna()

    if numeros.empty:
        return "FAC-0001"

    siguiente = int(numeros.max()) + 1

    return f"FAC-{siguiente:04d}"


# NUEVO: Evitar registrar dos veces la misma factura
def factura_existe(nro_factura):
    if not os.path.isfile(DB_FACTURAS):
        return False

    df = pd.read_csv(DB_FACTURAS)

    if df.empty:
        return False

    return nro_factura in df["nro_factura"].astype(str).values


# 1. Cargar la base de datos de productos desde el CSV generado
@st.cache_data
def cargar_datos():
    return pd.read_csv('productos_facturacion.csv')


try:
    df_productos = cargar_datos()
except FileNotFoundError:
    st.error("No se encontró el archivo 'productos_facturacion.csv'. Por favor, asegúrate de colocarlo en el mismo directorio.")
    st.stop()


# NUEVO: Limpiar los campos después de registrar una factura
if st.session_state.get("limpiar_factura", False):

    st.session_state["nombre_cliente"] = ""
    st.session_state["ruc_dni"] = ""
    st.session_state["fecha_factura"] = datetime.now().date()
    st.session_state["productos_seleccionados"] = []

    # Limpiar cantidades
    for key in list(st.session_state.keys()):
        if key.startswith("cant_"):
            del st.session_state[key]

    st.session_state["limpiar_factura"] = False


# --- Utilidades de persistencia (base de datos en CSV) ---

def guardar_factura_en_db(nro_factura, fecha_factura, nombre_cliente, ruc_dni,
                           df_detalle, subtotal, iva, total_general):
    """Agrega la factura al CSV de encabezados y sus líneas al CSV de detalle."""
    encabezado = pd.DataFrame([{
        "nro_factura": nro_factura,
        "fecha": fecha_factura.strftime("%Y-%m-%d"),
        "cliente": nombre_cliente,
        "ruc_dni": ruc_dni,
        "subtotal": subtotal,
        "iva": iva,
        "total": total_general,
        "fecha_registro": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }])

    existe_encabezado = os.path.isfile(DB_FACTURAS)
    encabezado.to_csv(DB_FACTURAS, mode="a", header=not existe_encabezado, index=False)

    detalle = df_detalle.copy()
    detalle.insert(0, "nro_factura", nro_factura)
    existe_detalle = os.path.isfile(DB_DETALLE)
    detalle.to_csv(DB_DETALLE, mode="a", header=not existe_detalle, index=False)


def generar_pdf_factura(nro_factura, fecha_factura, nombre_cliente, ruc_dni,
                         df_detalle, subtotal, iva, total_general):
    """Genera el PDF de la factura y devuelve los bytes listos para descargar."""
    pdf = FPDF()
    pdf.add_page()

    # Encabezado
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 12, "FACTURA", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(2)

    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 7, f"N° de Factura: {nro_factura}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, f"Fecha de Emisión: {fecha_factura.strftime('%d/%m/%Y')}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, f"Cliente: {nombre_cliente}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, f"RUC / DNI: {ruc_dni}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Tabla de productos
    col_widths = [80, 35, 25, 35]
    headers = ["Producto", "Precio Unit.", "Cantidad", "Total"]

    pdf.set_font("Helvetica", "B", 10)
    pdf.set_fill_color(230, 230, 230)

    for w, h in zip(col_widths, headers):
        pdf.cell(w, 8, h, border=1, align="C", fill=True)

    pdf.ln()

    pdf.set_font("Helvetica", "", 10)

    for _, fila in df_detalle.iterrows():
        pdf.cell(col_widths[0], 8, str(fila["Producto"]), border=1)
        pdf.cell(col_widths[1], 8, f"${fila['Precio Unitario']:,.2f}", border=1, align="R")
        pdf.cell(col_widths[2], 8, str(int(fila["Cantidad"])), border=1, align="C")
        pdf.cell(col_widths[3], 8, f"${fila['Total']:,.2f}", border=1, align="R")
        pdf.ln()

    pdf.ln(4)

    # Totales alineados a la derecha
    ancho_total = sum(col_widths[:3])

    pdf.set_font("Helvetica", "", 11)

    pdf.cell(ancho_total, 7, "Subtotal:", align="R")
    pdf.cell(
        col_widths[3],
        7,
        f"${subtotal:,.2f}",
        align="R",
        new_x="LMARGIN",
        new_y="NEXT"
    )

    pdf.cell(ancho_total, 7, "IVA (18%):", align="R")
    pdf.cell(
        col_widths[3],
        7,
        f"${iva:,.2f}",
        align="R",
        new_x="LMARGIN",
        new_y="NEXT"
    )

    pdf.set_font("Helvetica", "B", 12)

    pdf.cell(ancho_total, 9, "TOTAL:", align="R")
    pdf.cell(
        col_widths[3],
        9,
        f"${total_general:,.2f}",
        align="R",
        new_x="LMARGIN",
        new_y="NEXT"
    )

    return bytes(pdf.output())


# 2. Datos del Cliente e Información de la Factura
st.subheader("👤 Datos de Facturación")

col_cliente, col_factura = st.columns(2)

with col_cliente:
    nombre_cliente = st.text_input(
        "Nombre del Cliente / Empresa",
        key="nombre_cliente"
    )

    ruc_dni = st.text_input(
        "RUC / DNI / Identificación",
        key="ruc_dni"
    )

with col_factura:
    fecha_factura = st.date_input(
        "Fecha de Emisión",
        datetime.now(),
        key="fecha_factura"
    )

    # NUEVO: Número correlativo automático
    nro_factura = st.text_input(
        "Número de Factura",
        obtener_siguiente_factura(),
        disabled=True
    )

st.markdown("---")


# 3. Selección de Productos
st.subheader("🛒 Selección de Productos")

productos_seleccionados = st.multiselect(
    "Elige los productos a incluir en la factura:",
    options=df_productos['producto'].sort_values().tolist(),
    key="productos_seleccionados"
)

lineas_factura = []

if productos_seleccionados:

    st.write("Define las cantidades:")

    for producto in productos_seleccionados:

        row = df_productos[
            df_productos['producto'] == producto
        ].iloc[0]

        precio_unitario = float(row['precio'])

        col_p, col_c, col_t = st.columns([2, 1, 1])

        with col_p:
            st.text(f"{producto} (${precio_unitario:,.2f} c/u)")

        with col_c:
            cantidad = st.number_input(
                f"Cantidad para {producto}",
                min_value=1,
                value=1,
                step=1,
                key=f"cant_{producto}"
            )

        with col_t:
            total_linea = precio_unitario * cantidad
            st.text(f"Total: ${total_linea:,.2f}")

        lineas_factura.append({
            "Producto": producto,
            "Precio Unitario": precio_unitario,
            "Cantidad": cantidad,
            "Total": total_linea
        })

    st.markdown("---")

    # 4. Cálculos Financieros
    df_detalle = pd.DataFrame(lineas_factura)

    subtotal = df_detalle['Total'].sum()
    iva = subtotal * 0.18
    total_general = subtotal + iva

    # 5. Vista Previa de la Factura Impresa
    st.subheader("📝 Vista Previa de la Factura")

    factura_box = st.container(border=True)

    with factura_box:

        st.markdown(f"### **FACTURA: {nro_factura}**")

        st.write(
            f"**Fecha:** {fecha_factura.strftime('%d/%m/%Y')}"
        )

        st.write(
            f"**Cliente:** {nombre_cliente} | **ID/RUC:** {ruc_dni}"
        )

        st.markdown("---")

        st.dataframe(
            df_detalle.set_index("Producto"),
            use_container_width=True
        )

        st.markdown("---")

        c1, c2 = st.columns([3, 1])

        with c2:
            st.write(f"**Subtotal:** ${subtotal:,.2f}")
            st.write(f"**IVA (18%):** ${iva:,.2f}")
            st.markdown(
                "### **Total: ${:,.2f}**".format(total_general)
            )

    # 6. Procesar factura: guardar en CSV "base de datos" y generar PDF
    if st.button("💾 Procesar y Registrar Factura", type="primary"):

        # NUEVO: verificar que no se registre el mismo número
        if factura_existe(nro_factura):

            st.error(
                f"La factura {nro_factura} ya se encuentra registrada."
            )

        else:

            guardar_factura_en_db(
                nro_factura,
                fecha_factura,
                nombre_cliente,
                ruc_dni,
                df_detalle,
                subtotal,
                iva,
                total_general
            )

            pdf_bytes = generar_pdf_factura(
                nro_factura,
                fecha_factura,
                nombre_cliente,
                ruc_dni,
                df_detalle,
                subtotal,
                iva,
                total_general
            )

            st.session_state["ultima_factura_pdf"] = pdf_bytes
            st.session_state["ultima_factura_nombre"] = f"{nro_factura}.pdf"

            # NUEVO: guardar mensaje antes de limpiar
            st.session_state["mensaje_factura"] = (
                f"Factura {nro_factura} para {nombre_cliente} "
                f"registrada exitosamente en la base de datos."
            )

            # NUEVO: indicar que los campos deben limpiarse
            st.session_state["limpiar_factura"] = True

            st.rerun()

else:

    st.info(
        "Por favor, selecciona al menos un producto arriba "
        "para empezar a estructurar la factura."
    )


# Mostrar mensaje después de limpiar
if "mensaje_factura" in st.session_state:

    st.success(
        st.session_state["mensaje_factura"]
    )

    del st.session_state["mensaje_factura"]


# Botón de descarga
if "ultima_factura_pdf" in st.session_state:

    st.download_button(
        label="⬇️ Descargar Factura en PDF",
        data=st.session_state["ultima_factura_pdf"],
        file_name=st.session_state["ultima_factura_nombre"],
        mime="application/pdf",
    )


# 7. Historial de facturas registradas
st.markdown("---")
st.subheader("📚 Historial de Facturas Registradas")

if os.path.isfile(DB_FACTURAS):

    df_historial = pd.read_csv(
        DB_FACTURAS,
        dtype={
            "nro_factura": str,
            "ruc_dni": str
        }
    )

    # Eliminar registros vacíos
    df_historial = df_historial[
        df_historial["nro_factura"].notna()
    ]

    # Ordenar facturas de menor a mayor
    df_historial = df_historial.sort_values(
        by="nro_factura",
        ascending=True
    )

    # Reiniciar índice
    df_historial = df_historial.reset_index(drop=True)

    # Permitir seleccionar una factura
    seleccion = st.dataframe(
        df_historial,
        use_container_width=True,
        on_select="rerun",
        selection_mode="single-row"
    )

    # Si el usuario selecciona una fila
    if seleccion.selection.rows:

        fila = df_historial.iloc[
            seleccion.selection.rows[0]
        ]

        nro_factura_seleccionada = fila["nro_factura"]

        # Buscar el detalle de esa factura
        if os.path.isfile(DB_DETALLE):

            df_detalle_historial = pd.read_csv(DB_DETALLE)

            df_detalle_historial = df_detalle_historial[
                df_detalle_historial["nro_factura"].astype(str)
                == nro_factura_seleccionada
            ]

            if not df_detalle_historial.empty:

                # Quitar nro_factura porque generar_pdf_factura
                # espera solamente las columnas del detalle
                df_detalle_pdf = df_detalle_historial.drop(
                    columns=["nro_factura"]
                )

                fecha_pdf = pd.to_datetime(
                    fila["fecha"]
                ).date()

                # Generar nuevamente el PDF usando
                # la misma función que ya tienes
                pdf_historial = generar_pdf_factura(
                    nro_factura_seleccionada,
                    fecha_pdf,
                    fila["cliente"],
                    fila["ruc_dni"],
                    df_detalle_pdf,
                    fila["subtotal"],
                    fila["iva"],
                    fila["total"]
                )

                st.download_button(
                    label=f"⬇️ Descargar {nro_factura_seleccionada}",
                    data=pdf_historial,
                    file_name=f"{nro_factura_seleccionada}.pdf",
                    mime="application/pdf"
                )

            else:
                st.warning(
                    f"No se encontró el detalle de "
                    f"{nro_factura_seleccionada}."
                )

else:
    st.caption("Aún no se ha registrado ninguna factura.")