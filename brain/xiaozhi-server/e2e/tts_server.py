# 测试用的「语音合成」：不管念什么都回 0.3 秒静音（这里只测链路，不听声音）
import io, wave
from http.server import BaseHTTPRequestHandler, HTTPServer
buf = io.BytesIO()
with wave.open(buf, 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b'\0\0' * 4800)
WAV = buf.getvalue()
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length', 0)))
        self.send_response(200); self.send_header('Content-Type', 'audio/wav'); self.send_header('Content-Length', str(len(WAV))); self.end_headers()
        self.wfile.write(WAV)
    def log_message(self, *a): pass
HTTPServer(('127.0.0.1', 8880), H).serve_forever()
