import re
import unicodedata
import random
import joblib
import numpy as np
import pandas as pd
import nltk
from nltk.tokenize import word_tokenize
from nltk.corpus import stopwords
from nltk.stem import SnowballStemmer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import SVC
import tensorflow as tf
from tensorflow.keras.utils import load_img, img_to_array

# descargar diccionarios de nltk
nltk.download('punkt', quiet=True)
nltk.download('punkt_tab', quiet=True)
nltk.download('stopwords', quiet=True)

stemmer = SnowballStemmer('spanish')
stops = set(stopwords.words('spanish')) - {'cuando', 'cuanto', 'donde', 'como', 'cual', 'que', 'no'}

def limpiar_texto(texto):
    texto = texto.lower()
    texto = ''.join(c for c in unicodedata.normalize('NFD', texto) if unicodedata.category(c) != 'Mn')
    texto = re.sub(r'[^a-z0-9\s]', '', texto)
    tokens = word_tokenize(texto, language='spanish')
    tokens = [stemmer.stem(t) for t in tokens if t not in stops and len(t) > 1]
    return " ".join(tokens)

# cargar modelos guardados o reentrenar SVM local si cambia la version de scikit-learn
try:
    clf_texto = joblib.load("modelo_intenciones_svm.pkl")
    vec_texto = joblib.load("vectorizador_tfidf.pkl")
    _ = clf_texto.predict_proba(vec_texto.transform(["prueba"]))
except Exception:
    df_int = pd.read_csv("dataset_intenciones.csv")
    df_int['limpio'] = df_int['texto'].apply(limpiar_texto)
    vec_texto = TfidfVectorizer(ngram_range=(1, 2))
    X_vec = vec_texto.fit_transform(df_int['limpio'])
    clf_texto = SVC(kernel='linear', probability=True, random_state=42)
    clf_texto.fit(X_vec, df_int['intencion'])

cnn_visual = tf.keras.models.load_model("modelo_visual_resnet50.keras")

clases_docs = ["email", "resume", "scientific_publication"]

respuestas = {
    "saludo": "¡Hola! Soy el asistente virtual de la preparatoria Balamb. ¿En qué puedo ayudarte hoy?",
    "inscripcion_costos": "Requisitos de inscripción: certificado de secundaria, acta de nacimiento y comprobante de domicilio. Costos vigentes: Inscripción semestral de $3,500 MXN y colegiatura mensual de $2,800 MXN (pagos del 1 al 10 de cada mes). Trámites en: admisiones.balamb.edu",
    "calendario_escolar": "El inicio del semestre es el 10 de agosto. Los exámenes parciales son del 6 al 11 de octubre, y los finales del 1 al 6 de diciembre (fin de semestre). El calendario completo está en la página oficial.",
    "materiales_libros": "Los materiales y libros de cada semestre se encuentran en libreria.balamb.edu. Se pueden comprar en la librería de la escuela o en línea.",
    "recuperar_contrasena": "Por seguridad y protección de datos personales, para recuperar tu contraseña entra a alumnos.balamb.edu, da clic en 'Recuperar contraseña' y valida tu identidad con tu matrícula y el código enviado a tu correo alterno o teléfono registrado.",
    "envio_tareas": "Si no puedes subir tu tarea a la plataforma, asegúrate de que esté en formato PDF o DOCX y pese menos de 20MB.",
    "soporte_plataforma": "Para problemas en clases en línea, verifica haber entrado con tu correo @balamb.edu, dale permisos de cámara y micrófono al programa o intenta desde otro dispositivo. Las clases grabadas están en el calendario de Canvas.",
    "contacto_soporte": "Para contactar al personal de la escuela, llama o manda WhatsApp a Dirección: 871-721-8787. Horario de atención: 8:00am a 4:00pm de lunes a viernes.",
    "despedida": "¡Fue un placer! Si necesitas más ayuda, no dudes en contactarme.",
    "fallback": "Disculpa, no entendí bien tu consulta. Puedo ayudarte con: inscripciones y costos, calendario escolar, materiales, recuperación de contraseña, entrega de tareas, soporte de Canvas o contacto de oficinas."
}

respuestas_documentos = {
    "email": "Documento visual detectado: Correo / Solicitud Administrativa. Canalizado a Atención y Dirección.",
    "resume": "Documento visual detectado: Currículum / Historial Académico. Corresponde a trámites en admisiones.balamb.edu.",
    "scientific_publication": "Documento visual detectado: Artículo / Reporte Académico. Para entrega en Canvas debe ir en PDF o DOCX (< 20 MB).",
    "ambiguo": "Documento visual con baja confianza (< 75%). Por seguridad no puedo confirmar el tipo de archivo; escribe qué trámite deseas realizar."
}

memoria_agente = {
    "ultimo_doc": None,
    "ultima_intencion": None
}

def predecir_texto(msg, umbral=0.25):
    limpio = limpiar_texto(msg)
    x = vec_texto.transform([limpio])
    probs = clf_texto.predict_proba(x)[0]

    detectadas = []
    for i, p in enumerate(probs):
        if p >= umbral:
            detectadas.append((str(clf_texto.classes_[i]), float(p)))

    detectadas.sort(key=lambda item: item[1], reverse=True)

    if not detectadas:
        return [("fallback", float(np.max(probs)))]
    return detectadas[:2]

def predecir_imagen(ruta_img, umbral=0.75):
    img = load_img(ruta_img, target_size=(224, 224))
    arr = img_to_array(img)
    arr = np.expand_dims(arr, axis=0)
    probs = cnn_visual.predict(arr, verbose=0)[0]
    idx = int(np.argmax(probs))
    conf = float(probs[idx])

    if conf < umbral:
        return "ambiguo", conf
    return clases_docs[idx], conf

def ejecutar_agente(texto="", ruta_imagen=None):
    intenciones_txt = []
    intencion = None
    conf_txt = 0.0
    tipo_doc = None
    conf_vis = 0.0
    pasos_agente = []
    respuesta_final = []

    if texto and texto.strip():
        intenciones_txt = predecir_texto(texto)
        intencion, conf_txt = intenciones_txt[0]
        for intent, c in intenciones_txt:
            pasos_agente.append(f"NLP detectó '{intent}' (confianza: {c:.2f})")

    if ruta_imagen:
        tipo_doc, conf_vis = predecir_imagen(ruta_imagen)
        pasos_agente.append(f"Visión detectó '{tipo_doc}' (confianza: {conf_vis:.2f})")

    if intenciones_txt and tipo_doc:
        folio = f"BAL-{random.randint(1000, 9999)}"
        for intent, _ in intenciones_txt:
            respuesta_final.append(respuestas[intent])
        if tipo_doc == "ambiguo":
            pasos_agente.append("Imagen ambigua (<0.75); el agente prioriza la intención textual para resolver.")
            respuesta_final.append(f"Nota: Tu archivo adjunto tiene baja certeza visual ({conf_vis:.2f}), pero lo asocié a tu consulta con el folio {folio}.")
        else:
            pasos_agente.append(f"Fusión multimodal exitosa ({intencion} + {tipo_doc}). Generando folio {folio}.")
            respuesta_final.append(respuestas_documentos[tipo_doc])
            respuesta_final.append(f"Trámite multimodal registrado con folio: {folio}.")
        memoria_agente["ultimo_doc"] = None

    elif intenciones_txt and not tipo_doc:
        for intent, _ in intenciones_txt:
            respuesta_final.append(respuestas[intent])
        if memoria_agente["ultimo_doc"] is not None:
            doc_previo = memoria_agente["ultimo_doc"]
            folio = f"BAL-{random.randint(1000, 9999)}"
            pasos_agente.append(f"Memoria activa: vinculando consulta '{intencion}' con el documento previo '{doc_previo}'.")
            respuesta_final.append(f"He vinculado esta consulta con el documento ({doc_previo}) que subiste en el mensaje anterior. Folio: {folio}.")
            memoria_agente["ultimo_doc"] = None
        else:
            pasos_agente.append("Consulta textual atendida directamente.")

    elif tipo_doc and not intenciones_txt:
        memoria_agente["ultimo_doc"] = tipo_doc
        if tipo_doc == "ambiguo":
            pasos_agente.append("Documento ambiguo guardado en memoria; esperando aclaración textual del usuario.")
        else:
            pasos_agente.append(f"Documento '{tipo_doc}' guardado en memoria de sesión por si el usuario agrega texto.")
        respuesta_final.append(respuestas_documentos[tipo_doc])

    if intencion:
        memoria_agente["ultima_intencion"] = intencion

    return {
        "respuesta": "\n\n".join(respuesta_final),
        "intencion": intencion,
        "confianza_texto": round(conf_txt, 4),
        "tipo_documento": tipo_doc,
        "confianza_imagen": round(conf_vis, 4),
        "razonamiento_agente": pasos_agente
    }
