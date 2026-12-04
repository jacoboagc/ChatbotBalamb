import os
import requests
import streamlit as st
from agente import ejecutar_agente

st.set_page_config(page_title="Asistente Virtual - Preparatoria Balamb", page_icon="🎓")

st.title("🎓 Asistente Virtual Multimodal - Preparatoria Balamb")
st.write("Consulta información escolar por texto, sube un documento (correo, currículum o reporte) o envía ambos a la vez.")

API_URL = "http://127.0.0.1:5000"

# revisar si la API Flask local esta activa; si no, activar modo nube directo
api_disponible = False
try:
    res_health = requests.get(f"{API_URL}/health", timeout=1)
    if res_health.status_code == 200:
        api_disponible = True
except Exception:
    api_disponible = False

# barra lateral para revisar estado del sistema
with st.sidebar:
    st.header("Estado del Sistema")
    if api_disponible:
        st.success("API Flask: En línea ✅")
    else:
        st.info("Modo Nube: Agente Híbrido activo ☁️")

    if st.button("Limpiar historial"):
        st.session_state.mensajes = []
        st.rerun()

if "mensajes" not in st.session_state:
    st.session_state.mensajes = []

# mostrar mensajes anteriores del chat
for msg in st.session_state.mensajes:
    with st.chat_message(msg["rol"]):
        st.markdown(msg["contenido"])
        if "detalles" in msg and msg["detalles"]:
            with st.expander("Ver razonamiento del Agente Híbrido"):
                for paso in msg["detalles"]:
                    st.write(f"- {paso}")

# entradas de imagen y texto
archivo_subido = st.file_uploader("Adjuntar documento (opcional - PNG/JPG)", type=["png", "jpg", "jpeg"])
texto_usuario = st.chat_input("Escribe tu consulta aquí (ej. costos de inscripción, problemas en Canvas)...")

enviar_solo_imagen = False
if archivo_subido is not None and not texto_usuario:
    enviar_solo_imagen = st.button("Analizar solo el documento adjunto")

if texto_usuario or enviar_solo_imagen:
    consulta = texto_usuario if texto_usuario else ""
    texto_mostrar = consulta if consulta else f"📎 *[Documento adjunto: {archivo_subido.name}]*"

    st.session_state.mensajes.append({"rol": "user", "contenido": texto_mostrar})
    with st.chat_message("user"):
        st.markdown(texto_mostrar)

    with st.chat_message("assistant"):
        with st.spinner("Consultando modelos NLP + Visión..."):
            try:
                if api_disponible:
                    # flujo via API REST Flask (local/Colab)
                    datos = {"texto": consulta}
                    archivos = None
                    if archivo_subido is not None:
                        archivos = {"imagen": (archivo_subido.name, archivo_subido.getvalue(), archivo_subido.type)}

                    resp = requests.post(f"{API_URL}/agent/interact", data=datos, files=archivos, timeout=30)
                    if resp.status_code == 200:
                        info = resp.json()
                    else:
                        err_msg = resp.json().get("error", "Error desconocido en la API.")
                        st.error(f"Error de validación ({resp.status_code}): {err_msg}")
                        info = None
                else:
                    # flujo directo en Streamlit Cloud
                    ruta_temp = None
                    if archivo_subido is not None:
                        ruta_temp = f"temp_{archivo_subido.name}"
                        with open(ruta_temp, "wb") as f:
                            f.write(archivo_subido.getbuffer())

                    info = ejecutar_agente(texto=consulta, ruta_imagen=ruta_temp)

                    if ruta_temp and os.path.exists(ruta_temp):
                        os.remove(ruta_temp)

                if info:
                    st.markdown(info["respuesta"])
                    with st.expander("Ver razonamiento del Agente Híbrido"):
                        for paso in info["razonamiento_agente"]:
                            st.write(f"- {paso}")

                    st.session_state.mensajes.append({
                        "rol": "assistant",
                        "contenido": info["respuesta"],
                        "detalles": info["razonamiento_agente"]
                    })

            except Exception as e:
                st.error(f"Ocurrió un error inesperado: {str(e)}")
