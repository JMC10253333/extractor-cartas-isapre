import re
import pandas as pd
import pdfplumber
import streamlit as st
import io

# --- Configuración de la página web ---
st.set_page_config(page_title="Extractor Isapre", page_icon="📄", layout="wide")
st.title("📄 Extractor de Datos: Cartas Isapre (Ley Corta)")
st.markdown("Sube tus archivos PDF y extrae los datos automáticamente a una tabla de Excel.")

# --- Lógica de extracción ---
def procesar_pdfs(archivos_subidos):
    datos_extraidos = []
    barra_progreso = st.progress(0)
    texto_estado = st.empty()

    # Expresiones Regulares (Las mismas que ya validamos)
    regex_nombre = r"Estimado\(a\)\s+([^:]+):"
    regex_uf = r"suma total de UF\s+([\d,\.]+)\s+dividido"
    regex_cuotas = r"dividido en\s+(\d+)\s+cuotas"
    regex_nominal = r"Deuda por devengar nominal[^\$]*\$([\d\.]+)"
    regex_comp_cotizaciones = r"Compensación deuda Cotizaciones[^\$]*\$([\d\.]+)"
    regex_comp_urgencia = r"Compensación deuda Ley de urgencia[^\$]*\$([\d\.]+)"
    regex_tasa = r"Tasa de [Dd]escuento.*?([\d,]+%)"
    regex_descuento = r"Monto del descuento[^\$]*\$([\d\.]+)"
    regex_total = r"Total a pagar[^\$]*\$([\d\.]+)"
    regex_valor_uf = r"\(UF=\$(.*?)\)"
    regex_fecha_pago = r"Fecha de pago:\s*El día\s*(.*?)\."

    total_archivos = len(archivos_subidos)

    for indice, archivo in enumerate(archivos_subidos, start=1):
        # Actualizar la interfaz web
        texto_estado.text(f"Procesando: {archivo.name} ({indice}/{total_archivos})")
        barra_progreso.progress(indice / total_archivos)

        # pdfplumber puede leer directamente el archivo subido en la web
        with pdfplumber.open(archivo) as pdf:
            texto_completo = ""
            for pagina in pdf.pages:
                texto_extraido = pagina.extract_text()
                if texto_extraido:
                    texto_completo += texto_extraido + "\n"

            # Aplicar búsquedas
            nombre = re.search(regex_nombre, texto_completo)
            uf = re.search(regex_uf, texto_completo)
            cuotas = re.search(regex_cuotas, texto_completo)
            nominal = re.search(regex_nominal, texto_completo, re.IGNORECASE)
            comp_cotiz = re.search(regex_comp_cotizaciones, texto_completo, re.IGNORECASE)
            comp_urgencia = re.search(regex_comp_urgencia, texto_completo, re.IGNORECASE)
            tasa = re.search(regex_tasa, texto_completo)
            descuento = re.search(regex_descuento, texto_completo, re.IGNORECASE)
            total = re.search(regex_total, texto_completo, re.IGNORECASE)
            valor_uf = re.search(regex_valor_uf, texto_completo)
            fecha_pago = re.search(regex_fecha_pago, texto_completo)

            # Buscar fila de "Totales" en el anexo
            lineas = texto_completo.split('\n')
            total_uf = total_deuda_pesos = total_comp = total_devolver = total_desc = total_pagar = "0"
            tasa_anexo = "No encontrada"

            for i, linea in enumerate(lineas):
                if linea.strip().startswith("Totales"):
                    if i > 0:
                        fila_anterior = lineas[i-1].split()
                        if len(fila_anterior) >= 3:
                            tasa_anexo = fila_anterior[-3]

                    valores_totales = linea.replace("Totales", "").split()
                    
                    if len(valores_totales) == 6: 
                        total_uf, total_deuda_pesos, total_comp, total_devolver, total_desc, total_pagar = valores_totales
                    elif len(valores_totales) == 4: 
                        total_uf = valores_totales[0]
                        total_deuda_pesos = valores_totales[1]
                        total_comp = "0"
                        total_devolver = valores_totales[1]
                        total_desc = valores_totales[2]
                        total_pagar = valores_totales[3]
                    break

            # Guardar datos
            datos_extraidos.append({
                "Archivo": archivo.name,
                "Nombre": nombre.group(1).strip() if nombre else "No encontrado",
                "Deuda PPA (UF)": uf.group(1) if uf else "No encontrado",
                "Cuotas Mensuales": cuotas.group(1) if cuotas else "No encontrado",
                "Valor UF ($)": valor_uf.group(1) if valor_uf else "No encontrado",
                "Deuda Nominal Carta ($)": nominal.group(1) if nominal else "No encontrado",
                "Comp. Cotizaciones Carta ($)": comp_cotiz.group(1) if comp_cotiz else "0",
                "Comp. Ley Urgencia Carta ($)": comp_urgencia.group(1) if comp_urgencia else "0",
                "Tasa Descuento Carta": tasa.group(1) if tasa else "No encontrado",
                "Monto Descuento Carta ($)": descuento.group(1) if descuento else "No encontrado",
                "Total a Pagar Carta ($)": total.group(1) if total else "No encontrado",
                "Fecha de Pago": fecha_pago.group(1).strip() if fecha_pago else "No encontrado",
                "Anexo - Total Deuda (UF)": total_uf,
                "Anexo - Total Deuda ($)": total_deuda_pesos,
                "Anexo - Total Compensación ($)": total_comp,
                "Anexo - Total a Devolver ($)": total_devolver,
                "Anexo - Tasa Aplicada (%)": tasa_anexo,
                "Anexo - Total Descuento ($)": total_desc,
                "Anexo - Total a Pagar ($)": total_pagar
            })

    texto_estado.text("¡Procesamiento completado!")
    return pd.DataFrame(datos_extraidos)

# --- Interfaz Web ---
# 1. Cargador de archivos (Permite arrastrar y soltar múltiples PDFs)
archivos_cargados = st.file_uploader("Arrastra tus PDFs aquí", type="pdf", accept_multiple_files=True)

if archivos_cargados:
    st.info(f"Has cargado {len(archivos_cargados)} documento(s). Haz clic en procesar.")
    
    # 2. Botón para iniciar
    if st.button("🚀 Procesar Documentos"):
        with st.spinner("Extrayendo datos..."):
            df_resultado = procesar_pdfs(archivos_cargados)
        
        st.success("¡Datos extraídos con éxito!")
        
        # 3. Mostrar una vista previa de la tabla en la web
        st.dataframe(df_resultado)
        
        # 4. Preparar el Excel en memoria para poder descargarlo
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            df_resultado.to_excel(writer, index=False, sheet_name='Datos_Isapre')
        
        # 5. Botón de descarga
        st.download_button(
            label="📥 Descargar Excel",
            data=buffer.getvalue(),
            file_name="Reporte_Cartas_Isapre.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )