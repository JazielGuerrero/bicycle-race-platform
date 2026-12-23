"""Seed the fictional demonstration once, using migration credentials."""
import os

import psycopg
from psycopg.types.json import Jsonb
from pwdlib import PasswordHash

from bicycle_backend.shared.documents import PrivateFiles


def pdf(lines):
    stream = b"BT /F1 12 Tf 20 160 Td " + b" Tj 0 -20 Td ".join(
        f"({line})".encode("ascii") for line in lines
    ) + b" Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]
    content = b"%PDF-1.4\n"
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(content))
        content += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(content)
    content += b"xref\n0 6\n0000000000 65535 f \n"
    for offset in offsets:
        content += f"{offset:010d} 00000 n \n".encode()
    return content + f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()


def seed():
    with psycopg.connect(os.environ["MIGRATION_DATABASE_URL"]) as db:
        db.execute("SET ROLE bicycle_owner")
        if not db.execute("SELECT bicycle.demo_seed_needed()").fetchone()[0]:
            return
        files = PrivateFiles(os.environ.get("ATTACHMENT_DIRECTORY", "private-attachments"))
        documents = {}
        for state in ("draft", "planned", "confirmed", "completed", "public_cancelled", "private_cancelled", "results"):
            lines = (["Sky Circuit Results", "1. Blue Heron Cycling - 7200 seconds", "Cedar Wheel Club - Did not finish"]
                     if state == "results" else ["Sky Circuit", "Sky Square to Cedar Park"])
            content = pdf(lines)
            documents[state] = {"identifier": str(files.save(content)), "size": len(content)}
        password_hash = PasswordHash.recommended().hash("BicycleDemo2027!")
        db.execute("SELECT bicycle.initialize_demo(%s, %s)", (password_hash, Jsonb(documents)))


if __name__ == "__main__":
    seed()
