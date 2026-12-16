import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from .src.json_io import decode_request, render_result
from .src.run import run_request


DIRECTORY = Path(__file__).resolve().parent
ASSETS = {
    '/': ('web_ui/index.html', 'text/html'),
    '/style.css': ('web_ui/style.css', 'text/css'),
    '/planner.js': ('web_ui/planner.js', 'text/javascript'),
    '/assets/route.svg': ('web_ui/assets/route.svg', 'image/svg+xml'),
    '/assets/mountains.jpg': ('web_ui/assets/mountains.jpg', 'image/jpeg'),
    '/assets/forest.jpg': ('web_ui/assets/forest.jpg', 'image/jpeg'),
    '/examples/two-day': ('data/two_day_example.json', 'application/json'),
    '/examples/week': ('data/week_example.json', 'application/json'),
    '/examples/three-subjects': ('data/three_subject_example.json', 'application/json'),
}


class PlannerHandler(BaseHTTPRequestHandler):
    def send_content(self, status, content, media_type):
        self.send_response(status)
        if media_type.startswith('text/') or media_type == 'application/json':
            media_type += '; charset=utf-8'
        self.send_header('Content-Type', media_type)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, status, data):
        self.send_content(status, render_result(data).encode(), 'application/json')

    def do_GET(self):
        if self.path not in ASSETS:
            self.send_error(404)
            return
        path, media_type = ASSETS[self.path]
        self.send_content(200, (DIRECTORY / path).read_bytes(), media_type)

    def do_POST(self):
        if self.path != '/solve':
            self.send_error(404)
            return
        host = self.headers.get('Host')
        origin = self.headers.get('Origin')
        port = self.server.server_port
        if host not in (f'127.0.0.1:{port}', f'localhost:{port}') or origin not in (None, f'http://{host}'):
            self.send_json(403, {'error': 'Откройте приложение по локальному адресу.'})
            return
        try:
            if self.headers.get_content_type() != 'application/json':
                raise ValueError('Ожидается запрос в формате JSON.')
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 65536:
                raise ValueError('Размер запроса должен быть от 1 байта до 64 КБ.')
            request = decode_request(self.rfile.read(length).decode('utf-8'))
            if len(request.problem.daily_hours) > 31 or len(request.problem.scenarios) > 10:
                raise ValueError('Веб-версия принимает до 31 дня и до 10 сценариев.')
            result = run_request(request, max_evaluations=5000)
        except (ValueError, ArithmeticError, RecursionError) as error:
            self.send_json(400, {'error': str(error)})
        else:
            self.send_json(200, result)


def main():
    parser = argparse.ArgumentParser(description='Локальный веб-интерфейс МетОпт.')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    with HTTPServer(('127.0.0.1', args.port), PlannerHandler) as server:
        print(f'Откройте http://127.0.0.1:{server.server_port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
