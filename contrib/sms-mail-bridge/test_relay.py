import http.client
import json
import threading
import unittest
from unittest.mock import patch

from make_har import make_har
from relay import HTTPServer, RelayHandler, MAX_REQUEST, PATH, load_rules, smtp_sender

TOKEN = "fictional-token-for-local-tests-only"
HEADERS = {"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"}
RULES = '[{"contains_all":["From: ExampleCourier","out for delivery"],"summary":"Parcel out for delivery. Check Telegram."}]'


class RelayTest(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.server = HTTPServer(("127.0.0.1", 0), RelayHandler)
        self.server.authorization = HEADERS["Authorization"].encode()
        self.server.sms_title = "Receive SMS"
        self.server.rules = load_rules(RULES)
        self.server.deliver = self.sent.append
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.shutdown)

    def post(self, event, headers=HEADERS, path=PATH):
        data = event if isinstance(event, bytes) else json.dumps(event).encode()
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            c.request("POST", path, body=data, headers=headers)
            response = c.getresponse()
            self.assertEqual(response.read(), b"")
            return response.status
        finally:
            c.close()

    def test_matches_without_copying_message_data(self):
        self.assertEqual(self.post({"title": "Receive SMS", "message":
            "From: ExampleCourier\nYour parcel is out for delivery. Example reference 123456.\nDetails: https://example.invalid/private"}), 204)
        self.assertEqual(self.sent, ["Parcel out for delivery. Check Telegram."])

    def test_wrong_event_and_verification_title_never_email(self):
        for title in ("Missed call", "Receive SMS (Verification Code)", "Telegram SMS"):
            with self.subTest(title=title):
                self.assertEqual(self.post({"title": title, "message":
                    "From: ExampleCourier\nout for delivery"}), 204)
        self.assertEqual(self.sent, [])

    def test_unmatched_ordinary_sms_and_unflagged_code_never_email(self):
        for body in ("From: Someone else\nout for delivery", "From: ExampleCourier\nCode 123456"):
            self.assertEqual(self.post({"title": "Receive SMS", "message": body}), 204)
        self.assertEqual(self.sent, [])

    def test_auth_content_type_size_schema_and_path(self):
        self.assertEqual(self.post({}, {"Content-Type": "application/json"}), 401)
        self.assertEqual(self.post({}, {**HEADERS, "Authorization": "Bearer wrong"}), 401)
        self.assertEqual(self.post({}, {**HEADERS, "Content-Type": "text/plain"}), 415)
        self.assertEqual(self.post(b"x" * (MAX_REQUEST + 1)), 413)
        self.assertEqual(self.post(b"not json"), 400)
        self.assertEqual(self.post({"title": "Receive SMS", "message": "body", "to": "x"}), 400)
        self.assertEqual(self.post({}, path=PATH + "?extra=1"), 404)
        self.assertEqual(self.sent, [])

    def test_delivery_failure_is_not_success(self):
        def fail(_):
            raise OSError("synthetic failure")
        self.server.deliver = fail
        with patch("sys.stderr"):
            self.assertEqual(self.post({"title": "Receive SMS", "message":
                "From: ExampleCourier\nout for delivery"}), 503)
        self.assertEqual(self.sent, [])

    def test_har_shape_and_no_code_placeholder(self):
        request = make_har("https://bridge.example.test" + PATH, TOKEN)["log"]["entries"][0]["request"]
        self.assertEqual(json.loads(request["postData"]["text"]),
                         {"title": "{{Title}}", "message": "{{Message}}"})
        self.assertEqual(request["headers"], [{"name": "Authorization", "value": "Bearer " + TOKEN}])
        self.assertNotIn(TOKEN, request["url"])
        for url in ("http://bridge.example.test" + PATH,
                    "https://bridge.example.test" + PATH + "?token=x"):
            with self.assertRaises(ValueError):
                make_har(url, TOKEN)

    def test_smtp_envelope_is_fixed_and_uses_tls(self):
        env = dict(SMTP_HOST="smtp.example.test", SMTP_FROM="bridge@example.test",
                   SMTP_TO="inbox@example.test", SMTP_USER="bridge", SMTP_PASSWORD="synthetic")
        with patch("relay.smtplib.SMTP_SSL") as client:
            smtp_sender(env)("Fixed summary")
            client.assert_called_once()
            self.assertTrue(client.call_args.kwargs["context"].check_hostname)
            smtp = client.return_value.__enter__.return_value
            msg = smtp.send_message.call_args.args[0]
            self.assertEqual(smtp.send_message.call_args.kwargs["to_addrs"], ["inbox@example.test"])
            self.assertEqual(msg["Subject"], "[SMS alert]")
            self.assertEqual(msg.get_content().strip(), "Fixed summary")

    def test_empty_and_single_literal_rules_rejected(self):
        for rules in ('[]', '[{"contains_all":["courier"],"summary":"x"}]'):
            with self.assertRaises(ValueError):
                load_rules(rules)


if __name__ == "__main__":
    unittest.main()
