import unittest
from unittest.mock import patch

from updater.client import fetch_bytes, require_https, version_tuple
from updater.verifier import UpdateVerificationError


class FakeResponse:
    status = 200
    headers = {"Content-Length": "4"}

    def __init__(self, data=b"TEST", url="https://example.test/file"):
        self.data = data
        self.url = url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def geturl(self):
        return self.url

    def read(self, size=-1):
        return self.data[:size]


class ClientTests(unittest.TestCase):

    def test_accepts_https(self):
        require_https("https://example.test/file")

    def test_rejects_http(self):
        with self.assertRaises(UpdateVerificationError):
            require_https("http://example.test/file")

    def test_version_comparison(self):
        self.assertGreater(version_tuple("3.1.0"), version_tuple("3.0.9"))

    def test_rejects_invalid_version(self):
        with self.assertRaises(UpdateVerificationError):
            version_tuple("../3.1.0")

    @patch("updater.client.urllib.request.urlopen")
    def test_fetch_bytes_success(self, urlopen):
        urlopen.return_value = FakeResponse()
        result = fetch_bytes("https://example.test/file", 10)
        self.assertEqual(result, b"TEST")

    @patch("updater.client.urllib.request.urlopen")
    def test_fetch_bytes_rejects_oversized_content(self, urlopen):
        response = FakeResponse()
        response.headers = {"Content-Length": "100"}
        urlopen.return_value = response

        with self.assertRaises(UpdateVerificationError):
            fetch_bytes("https://example.test/file", 10)

    @patch("updater.client.urllib.request.urlopen")
    def test_fetch_bytes_rejects_http_redirect(self, urlopen):
        urlopen.return_value = FakeResponse(url="http://example.test/file")

        with self.assertRaises(UpdateVerificationError):
            fetch_bytes("https://example.test/file", 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
