"""HTTP routes and HTML views for the URL shortener."""

import html
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qsl, urlsplit

from src.base62 import decode
from src.linear_probing import LinearProbingHashTable
from src.shortener import URLShortener


class _URLShortenerHandler(BaseHTTPRequestHandler):
    server: "_URLShortenerHTTPServer"

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/":
            self._send_html(self._form_page())
            return
        if path == "/table":
            self._send_html(self._table_page())
            return
        if path.startswith("/") and "/" not in path[1:]:
            code = path[1:]
            try:
                decode(code)
                url = self.server.shortener.expand(code)
            except (KeyError, ValueError):
                self.send_error(404, "Not Found")
                return
            self.send_response(302)
            self.send_header("Location", url)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_error(404, "Not Found")

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/":
            self.send_error(404, "Not Found")
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(400, "Invalid Content-Length")
            return
        if content_length < 0:
            self.send_error(400, "Invalid Content-Length")
            return

        form_data = self.rfile.read(content_length).decode("utf-8", errors="replace")
        url = ""
        for field_name, field_value in parse_qsl(form_data, keep_blank_values=True):
            if field_name == "url":
                url = field_value
                break

        try:
            code = self.server.shortener.shorten(url)
        except (TypeError, ValueError) as error:
            self._send_html(self._form_page(url, str(error)))
            return

        escaped_url = html.escape(url.strip(), quote=True)
        short_url = self._short_url(code)
        page = (
            "<!doctype html><html><head><meta charset=\"utf-8\">"
            "<title>Short URL</title></head><body>"
            "<h1>Short URL</h1>"
            f"<p>Original URL: {escaped_url}</p>"
            f'<p>Short link: <a href="{short_url}">{short_url}</a></p>'
            '<p><a href="/">Shorten another URL</a></p>'
            "</body></html>"
        )
        self._send_html(page)

    def __getattr__(self, name: str) -> Callable[[], None]:
        if name.startswith("do_"):
            return self._method_not_allowed
        raise AttributeError(f"{type(self).__name__!s} has no attribute {name!r}")

    def _method_not_allowed(self) -> None:
        self.send_error(405, "Method Not Allowed")

    def _short_url(self, code: str) -> str:
        host = self.headers.get("X-Forwarded-Host") or self.headers.get("Host", "")
        protocol = self.headers.get("X-Forwarded-Proto") or "http"
        escaped_host = html.escape(host, quote=True)
        escaped_protocol = html.escape(protocol, quote=True)
        escaped_code = html.escape(code, quote=True)
        return f"{escaped_protocol}://{escaped_host}/{escaped_code}"

    def _form_page(self, url: str = "", error: str = "") -> str:
        escaped_url = html.escape(url, quote=True)
        error_message = ""
        if error:
            error_message = f'<p class="error">{html.escape(error)}</p>'
        return (
            "<!doctype html><html><head><meta charset=\"utf-8\">"
            "<title>URL Shortener</title></head><body>"
            "<h1>URL Shortener</h1>"
            f"{error_message}"
            '<form method="post" action="/">'
            '<label for="url">URL</label>'
            f'<input id="url" name="url" type="url" value="{escaped_url}" required>'
            '<button type="submit">Shorten</button>'
            "</form></body></html>"
        )

    def _table_page(self) -> str:
        bucket_count = self.server.shortener.bucket_count
        nonempty_buckets = list(self.server.shortener.iter_url_codes())
        sections: list[str] = []
        nonempty_count = 0
        stored_entries: list[tuple[str, str]] = []
        for bucket_index, entries in nonempty_buckets:
            nonempty_count += 1
            stored_entries.extend(entries)
            rendered_nodes: list[str] = []
            for url, code in entries:
                rendered_nodes.append(self._table_node(url, code, bucket_count))
            chain = ' <span class="arrow">→</span> '.join(rendered_nodes)
            sections.append(
                f'<section class="bucket"><h2>Bucket {bucket_index}</h2>'
                f'<div class="chain">{chain}</div></section>'
            )

        empty_count = bucket_count - nonempty_count
        linear_table: LinearProbingHashTable[str] = LinearProbingHashTable(
            bucket_count
        )
        for url, code in stored_entries:
            linear_table.put(url, code)

        return (
            "<!doctype html><html><head><meta charset=\"utf-8\">"
            "<title>Hash table</title></head><body>"
            "<h1>Hash table</h1>"
            f"<p>Empty buckets: {empty_count}</p>"
            '<p>Horner formula: h = (h*31 + ord(c)) % '
            f"{bucket_count}</p>"
            f"{''.join(sections)}"
            f"{self._linear_table_html(linear_table, bucket_count)}"
            "</body></html>"
        )

    def _linear_table_html(
        self, table: LinearProbingHashTable[str], bucket_count: int
    ) -> str:
        slots: list[tuple[str, str] | None] = [None] * bucket_count
        for slot_index, entries in table.iter_nonempty_buckets():
            slots[slot_index] = entries[0]

        rendered_slots: list[str] = []
        for slot_index, entry in enumerate(slots):
            if entry is None:
                rendered_slots.append(
                    f'<li class="linear-slot empty">Slot {slot_index}: empty</li>'
                )
                continue

            url, code = entry
            rendered_slots.append(
                f'<li class="linear-slot occupied"><strong>Slot {slot_index}</strong>: '
                f'<span class="url-key">{html.escape(url, quote=True)}</span> '
                f'<span class="short-code">{html.escape(code, quote=True)}</span>'
                f"{self._linear_probe_details(table, url, bucket_count)}</li>"
            )

        return (
            '<section class="linear-probing-table">'
            "<h2>Linear probing table</h2>"
            f"<p>All {bucket_count} slots are listed. "
            "The starting slot is the Horner hash value.</p>"
            f"<ol class=\"linear-slots\">{''.join(rendered_slots)}</ol>"
            "</section>"
        )

    def _linear_probe_details(
        self, table: LinearProbingHashTable[str], key: str, bucket_count: int
    ) -> str:
        hash_value = table.hash_key(key)
        probe_indices = table.probe_indices(key)
        slot_path = " → ".join(str(index) for index in probe_indices)
        steps = [
            f"<li>Horner hash value {hash_value} → start slot {hash_value}.</li>"
        ]
        for previous_index, current_index in zip(
            probe_indices, probe_indices[1:]
        ):
            steps.append(
                f"<li>Next slot = ({previous_index} + 1) % {bucket_count} "
                f"= {current_index}.</li>"
            )

        return (
            "<details><summary>Search path and calculation</summary>"
            f"<p>Slots inspected in order: {slot_path}</p>"
            f"<ol>{''.join(steps)}</ol></details>"
        )

    def _table_node(self, url: str, code: str, bucket_count: int) -> str:
        escaped_url = html.escape(url, quote=True)
        escaped_code = html.escape(code, quote=True)
        short_url = self._short_url(code)
        steps: list[str] = []
        current_hash = 0
        for character in url:
            previous_hash = current_hash
            current_hash = (
                current_hash * 31 + ord(character)
            ) % bucket_count
            escaped_character = html.escape(repr(character), quote=False)
            steps.append(
                "<li>"
                f"c={escaped_character}: h = ({previous_hash}*31 + "
                f"ord({escaped_character})) % {bucket_count} = {current_hash}"
                "</li>"
            )
        return (
            '<div class="node">'
            f'<span class="url-key">{escaped_url}</span> '
            f'<span class="short-code">{escaped_code}</span> '
            f'<a class="short-link" href="{short_url}">{short_url}</a>'
            "<details><summary>Horner hash calculation</summary>"
            f"<ol>{''.join(steps)}</ol></details>"
            "</div>"
        )

    def _send_html(self, page: str) -> None:
        body = page.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


class _URLShortenerHTTPServer(HTTPServer):
    def __init__(self, server_address: tuple[str, int]) -> None:
        super().__init__(server_address, _URLShortenerHandler)
        self.shortener = URLShortener()


def create_server(host: str = "0.0.0.0", port: int = 8000) -> _URLShortenerHTTPServer:
    """Create an HTTP server instance for the requested host and port."""
    return _URLShortenerHTTPServer((host, port))


if __name__ == "__main__":
    import argparse

    argument_parser = argparse.ArgumentParser(description="Run the URL shortener")
    argument_parser.add_argument("--host", default="0.0.0.0")
    argument_parser.add_argument("--port", type=int, default=8000)
    arguments = argument_parser.parse_args()
    server = create_server(arguments.host, arguments.port)
    try:
        print(f"Serving on http://{arguments.host}:{arguments.port}")
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
