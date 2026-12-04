import os
import logging
from flask import Flask, request, jsonify
from agente import ejecutar_agente

app = Flask(__name__)

# configurar logs para monitoreo
logging.basicConfig(
    filename="balamb_api.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# verificar estado del servidor
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"estado": "activo", "servicio": "API Preparatoria Balamb"}), 200

# recibir mensaje/imagen y consultar al agente
@app.route("/agent/interact", methods=["POST"])
def interact():
    try:
        texto = request.form.get("texto", "")
        archivo = request.files.get("imagen")

        # validar que no venga vacio
        if not texto.strip() and not archivo:
            logging.warning("Peticion vacia recibida.")
            return jsonify({"error": "Debes enviar un mensaje de texto o una imagen."}), 400

        ruta_temp = None
        if archivo:
            # validar extension de imagen
            nombre = archivo.filename.lower()
            if not nombre.endswith((".png", ".jpg", ".jpeg")):
                logging.warning(f"Formato invalido: {nombre}")
                return jsonify({"error": "Formato no soportado. Usa PNG o JPG."}), 400
            ruta_temp = f"temp_{archivo.filename}"
            archivo.save(ruta_temp)

        # ejecutar agente y guardar registro
        resultado = ejecutar_agente(texto=texto, ruta_imagen=ruta_temp)
        logging.info(f"Interaccion exitosa -> intencion={resultado['intencion']}, doc={resultado['tipo_documento']}")

        # borrar imagen temporal
        if ruta_temp and os.path.exists(ruta_temp):
            os.remove(ruta_temp)

        return jsonify(resultado), 200

    except Exception as e:
        logging.error(f"Error interno en API: {str(e)}")
        return jsonify({"error": f"Ocurrio un error al procesar la solicitud: {str(e)}"}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
