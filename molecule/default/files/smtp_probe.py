"""Single-message loopback SMTP receiver and client for Molecule only."""
import json
import smtplib
import socketserver
import sys
from email.message import EmailMessage
from pathlib import Path


class Receiver(socketserver.StreamRequestHandler):
    """Accept one SMTP transaction and record its envelope and payload."""

    def handle(self):
        sender = recipient = ""
        self.wfile.write(b"220 molecule ESMTP\r\n")
        while True:
            line = self.rfile.readline(65536)
            if not line:
                return
            command = line.decode().strip()
            upper = command.upper()
            if upper.startswith(("EHLO ", "HELO ")):
                response = b"250 molecule\r\n"
            elif upper.startswith("MAIL FROM:"):
                sender = command.split(":", 1)[1].strip().split()[0]
                response = b"250 OK\r\n"
            elif upper.startswith("RCPT TO:"):
                recipient = command.split(":", 1)[1].strip().split()[0]
                response = b"250 OK\r\n"
            elif upper == "DATA":
                self.wfile.write(b"354 End with dot\r\n")
                lines = []
                while True:
                    data = self.rfile.readline(65536)
                    if not data:
                        return
                    if data == b".\r\n":
                        break
                    lines.append(data.decode(errors="replace"))
                Path(sys.argv[2]).write_text(json.dumps({
                    "sender": sender, "recipient": recipient,
                    "message": "".join(lines),
                }))
                response = b"250 queued\r\n"
            elif upper == "QUIT":
                self.wfile.write(b"221 bye\r\n")
                return
            else:
                response = b"250 OK\r\n"
            self.wfile.write(response)


if sys.argv[1] == "receive":
    with socketserver.TCPServer(("127.0.0.1", 2525), Receiver) as server:
        server.timeout = 60
        # Readiness probes may connect and disconnect without sending mail.
        while not Path(sys.argv[2]).exists():
            server.handle_request()
else:
    message = EmailMessage()
    message["From"] = "sender@example.test"
    message["To"] = "recipient@remote.example.test"
    message["Subject"] = "anro-postfix-delivery"
    message.set_content("anro-postfix-delivery-marker")
    with smtplib.SMTP("127.0.0.1", 25, timeout=15) as client:
        client.send_message(message)
