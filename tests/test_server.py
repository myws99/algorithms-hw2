import http.client
import threading
import unittest
from urllib.parse import urlencode

from src.server import create_server


class ServerRouteTests(unittest.TestCase):
    def setUp(self):
        self.server = create_server(port=0)
        self.server_thread = threading.Thread(target=self.server.serve_forever)
        self.server_thread.start()
        self.addCleanup(self._stop_server)
        host, port = self.server.server_address
        self.connection = http.client.HTTPConnection(host, port)
        self.addCleanup(self.connection.close)

    def _stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join()

    def _request(self, method, path, body=None, headers=None):
        self.connection.request(method, path, body=body, headers=headers or {})
        response = self.connection.getresponse()
        return response.status, response.getheaders(), response.read().decode("utf-8")

    def test_root_displays_url_input_form(self):
        status, _, body = self._request("GET", "/")

        self.assertEqual(status, 200)
        self.assertIn('<form', body)
        self.assertIn('name="url"', body)

    def test_post_displays_clickable_link_using_request_host(self):
        url = "https://example.com/path"
        status, headers, body = self._request(
            "POST",
            "/",
            urlencode({"url": url}),
            {
                "Content-Type": "application/x-www-form-urlencoded",
                "Host": "short.example:8000",
            },
        )

        self.assertEqual(status, 200)
        self.assertIn(("Content-Type", "text/html; charset=utf-8"), headers)
        self.assertIn(url, body)
        self.assertIn('href="http://short.example:8000/0"', body)

    def test_post_uses_forwarded_host_and_proto_when_present(self):
        status, _, body = self._request(
            "POST",
            "/",
            urlencode({"url": "https://example.com/path"}),
            {
                "Content-Type": "application/x-www-form-urlencoded",
                "Host": "localhost:8000",
                "X-Forwarded-Host": "myspace-8000.app.github.dev",
                "X-Forwarded-Proto": "https",
            },
        )

        self.assertEqual(status, 200)
        self.assertIn(
            'href="https://myspace-8000.app.github.dev/0"',
            body,
        )

        table_status, _, table_body = self._request(
            "GET",
            "/table",
            headers={
                "Host": "localhost:8000",
                "X-Forwarded-Host": "myspace-8000.app.github.dev",
                "X-Forwarded-Proto": "https",
            },
        )

        self.assertEqual(table_status, 200)
        self.assertIn(
            'href="https://myspace-8000.app.github.dev/0"',
            table_body,
        )

    def test_invalid_post_renders_an_escaped_error_form(self):
        status, _, body = self._request(
            "POST",
            "/",
            urlencode({"url": "<script>"}),
            {"Content-Type": "application/x-www-form-urlencoded"},
        )

        self.assertEqual(status, 200)
        self.assertIn("&lt;script&gt;", body)
        self.assertNotIn("<script>", body)
        self.assertIn('name="url"', body)

    def test_redirects_known_code_and_returns_404_for_unknown_codes(self):
        self._request(
            "POST",
            "/",
            urlencode({"url": "https://example.com/redirect"}),
            {"Content-Type": "application/x-www-form-urlencoded"},
        )

        status, headers, _ = self._request("GET", "/0")

        self.assertEqual(status, 302)
        self.assertIn(("Location", "https://example.com/redirect"), headers)
        self.assertEqual(self._request("GET", "/missing")[0], 404)
        self.assertEqual(self._request("GET", "/!")[0], 404)

    def test_table_shows_only_nonempty_buckets_and_empty_count(self):
        status, _, body = self._request("GET", "/table")

        self.assertEqual(status, 200)
        self.assertIn("Empty buckets: 4093", body)
        self.assertNotIn('<section class="bucket"', body)

    def test_table_shows_chained_nodes_and_horner_calculations(self):
        bucket_urls = {}
        colliding_urls = None
        for number in range(4094):
            url = f"https://example.com/{number}"
            bucket = 0
            for character in url:
                bucket = (bucket * 31 + ord(character)) % 4093
            if bucket in bucket_urls:
                colliding_urls = (bucket_urls[bucket], url)
                break
            bucket_urls[bucket] = url
        self.assertIsNotNone(colliding_urls)

        for url in colliding_urls:
            self._request(
                "POST",
                "/",
                urlencode({"url": url}),
                {
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Host": "short.example",
                },
            )

        status, _, body = self._request(
            "GET", "/table", headers={"Host": "short.example"}
        )

        self.assertEqual(status, 200)
        self.assertIn('<section class="bucket"', body)
        self.assertEqual(body.count('<section class="bucket"'), 1)
        self.assertIn("→", body)
        for code, url in zip(("0", "1"), colliding_urls):
            self.assertIn(url, body)
            self.assertIn(f'href="http://short.example/{code}"', body)
        self.assertIn("<details>", body)
        self.assertIn("h = (h*31 + ord(c)) % 4093", body)
        self.assertIn("ord('h')", body)
        self.assertIn("Empty buckets: 4092", body)

    def test_table_shows_linear_slots_and_probe_calculations(self):
        bucket_urls = {}
        colliding_urls = None
        for number in range(4094):
            url = f"https://example.com/linear/{number}"
            bucket = 0
            for character in url:
                bucket = (bucket * 31 + ord(character)) % 4093
            if bucket in bucket_urls:
                colliding_urls = (bucket_urls[bucket], url)
                break
            bucket_urls[bucket] = url
        self.assertIsNotNone(colliding_urls)

        for url in colliding_urls:
            self._request(
                "POST",
                "/",
                urlencode({"url": url}),
                {"Content-Type": "application/x-www-form-urlencoded"},
            )

        status, _, body = self._request("GET", "/table")

        self.assertEqual(status, 200)
        self.assertIn('<section class="linear-probing-table">', body)
        self.assertIn('<ol class="linear-slots">', body)
        self.assertIn('class="linear-slot empty"', body)
        self.assertIn("Horner hash value", body)
        self.assertIn("Slots inspected in order:", body)
        self.assertIn("Next slot = (", body)

    def test_unknown_route_is_404_and_unsupported_method_is_405(self):
        self.assertEqual(self._request("GET", "/not/a/route")[0], 404)
        self.assertEqual(self._request("PUT", "/")[0], 405)

    def test_table_escapes_stored_url_when_rendering_html(self):
        url = "https://example.com/?q=<script>alert(1)</script>"
        self._request(
            "POST",
            "/",
            urlencode({"url": url}),
            {"Content-Type": "application/x-www-form-urlencoded"},
        )

        status, _, body = self._request("GET", "/table")

        self.assertEqual(status, 200)
        self.assertIn("&lt;script&gt;", body)
        self.assertNotIn("<script>", body)


if __name__ == "__main__":
    unittest.main()
