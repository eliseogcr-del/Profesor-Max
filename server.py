"""
Servidor de la Clase de Álgebra con el Profesor Max.

Qué hace:
1. Sirve los archivos de esta carpeta (la pizarra HTML y el avatar) igual que "python -m http.server".
2. Expone endpoints /api/max-feedback, /api/chat y /api/student que hablan con
   la API de Claude usando TU clave de API, la cual se queda aquí en el servidor
   y nunca se envía al navegador del niño.

CÓMO CONFIGURAR TU CLAVE:
- En local: define la variable de entorno antes de correr el script
    En CMD de Windows:  set ANTHROPIC_API_KEY=tu_clave_aqui
- En la nube (Render, etc.): agrega ANTHROPIC_API_KEY como variable de entorno
  desde el panel de configuración del servicio. NUNCA la pegues directo en este
  archivo si lo vas a subir a un repositorio (aunque sea privado).

CÓMO USARLO EN LOCAL:
    python server.py
Luego abre en Chrome:
    http://localhost:8000/pizarra_max_algebra.html
"""

import http.server
import socketserver
import json
import os
import urllib.request
import urllib.error
import urllib.parse

PORT = int(os.environ.get("PORT", 8000))  # la nube asigna su propio puerto
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "PON_AQUI_TU_CLAVE")
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_MODEL = "claude-sonnet-4-6"

STUDENTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "students.json")


def load_students():
    if not os.path.exists(STUDENTS_FILE):
        return {}
    try:
        with open(STUDENTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_students(data):
    with open(STUDENTS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


class MaxHandler(http.server.SimpleHTTPRequestHandler):

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/student":
            self._handle_get_student(parsed)
        else:
            super().do_GET()

    def _handle_get_student(self, parsed):
        qs = urllib.parse.parse_qs(parsed.query)
        name = (qs.get("name", [""])[0] or "").strip().lower()
        students = load_students()
        record = students.get(name, {"equations": 1, "problems": 1})
        self._send_json(record)

    def do_POST(self):
        if self.path == "/api/max-feedback":
            self._handle_max_feedback()
        elif self.path == "/api/chat":
            self._handle_chat()
        elif self.path == "/api/student":
            self._handle_save_student()
        else:
            self.send_response(404)
            self.end_headers()

    def _handle_save_student(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            data = json.loads(body.decode("utf-8"))
            name = (data.get("name", "") or "").strip().lower()
            mode = data.get("mode", "")
            level = data.get("level", 1)

            if not name or mode not in ("equations", "problems"):
                self._send_json({"error": "Datos incompletos"}, status=400)
                return

            students = load_students()
            record = students.get(name, {"equations": 1, "problems": 1})
            record[mode] = level
            students[name] = record
            save_students(students)

            self._send_json({"ok": True, "record": record})
        except Exception as e:
            print("Error guardando progreso del alumno:", e)
            self._send_json({"error": str(e)}, status=500)

    def _handle_max_feedback(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            data = json.loads(body.decode("utf-8"))
            prompt = data.get("prompt", "")

            if not prompt:
                self._send_json({"error": "Falta el campo 'prompt'"}, status=400)
                return

            if ANTHROPIC_API_KEY == "PON_AQUI_TU_CLAVE":
                self._send_json(
                    {"error": "No se configuró la clave de API en server.py"},
                    status=500,
                )
                return

            payload = json.dumps(
                {
                    "model": ANTHROPIC_MODEL,
                    "max_tokens": 300,
                    "messages": [{"role": "user", "content": prompt}],
                }
            ).encode("utf-8")

            req = urllib.request.Request(
                ANTHROPIC_URL,
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                },
                method="POST",
            )

            with urllib.request.urlopen(req, timeout=20) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                text_parts = [
                    block.get("text", "")
                    for block in result.get("content", [])
                    if block.get("type") == "text"
                ]
                text = "\n".join(text_parts).strip()

            self._send_json({"text": text})

        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8", errors="ignore")
            print("Error de la API de Anthropic:", error_body)
            self._send_json({"error": "Error llamando a la API de Claude"}, status=502)
        except Exception as e:
            print("Error interno:", e)
            self._send_json({"error": str(e)}, status=500)

    def _handle_chat(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            data = json.loads(body.decode("utf-8"))
            messages = data.get("messages", [])
            system = data.get("system", "")

            if not messages:
                self._send_json({"error": "Falta el campo 'messages'"}, status=400)
                return

            if ANTHROPIC_API_KEY == "PON_AQUI_TU_CLAVE":
                self._send_json(
                    {"error": "No se configuró la clave de API en server.py"},
                    status=500,
                )
                return

            payload_dict = {
                "model": ANTHROPIC_MODEL,
                "max_tokens": 400,
                "messages": messages,
            }
            if system:
                payload_dict["system"] = system

            payload = json.dumps(payload_dict).encode("utf-8")

            req = urllib.request.Request(
                ANTHROPIC_URL,
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                },
                method="POST",
            )

            with urllib.request.urlopen(req, timeout=20) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                text_parts = [
                    block.get("text", "")
                    for block in result.get("content", [])
                    if block.get("type") == "text"
                ]
                text = "\n".join(text_parts).strip()

            self._send_json({"text": text})

        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8", errors="ignore")
            print("Error de la API de Anthropic (chat):", error_body)
            self._send_json({"error": "Error llamando a la API de Claude"}, status=502)
        except Exception as e:
            print("Error interno (chat):", e)
            self._send_json({"error": str(e)}, status=500)

    def _send_json(self, obj, status=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # Silencia el log detallado por defecto, solo mostramos lo esencial
    def log_message(self, format, *args):
        print("%s - %s" % (self.address_string(), format % args))


if __name__ == "__main__":
    # ThreadingTCPServer: permite que varios alumnos usen la pizarra a la vez
    # sin que uno tenga que esperar a que termine la petición de otro.
    class ThreadingHTTPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
        daemon_threads = True
        allow_reuse_address = True

    with ThreadingHTTPServer(("", PORT), MaxHandler) as httpd:
        print(f"Servidor de Max corriendo en el puerto {PORT}")
        print(f"En local, abre: http://localhost:{PORT}/pizarra_max_algebra.html")
        if ANTHROPIC_API_KEY == "PON_AQUI_TU_CLAVE":
            print("\n⚠️  AVISO: todavía no configuraste tu ANTHROPIC_API_KEY.")
            print("   Ve al inicio de este archivo o define la variable de entorno.\n")
        httpd.serve_forever()
