"""Offline tests: no AWS account and no API key needed.

boto3 and anthropic are replaced with empty stand-ins, so only the pure Python
logic (redaction and the demo app's error mix) is tested.
"""
import importlib.util
import os
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

os.environ.setdefault("LOG_GROUP_NAME", "/aws/lambda/test")
os.environ.setdefault("API_KEY_PARAM", "/test/key")
os.environ.setdefault("TOPIC_ARN", "arn:aws:sns:ap-south-1:000000000000:test")

fake_boto3 = types.ModuleType("boto3")
fake_boto3.client = lambda *args, **kwargs: None
sys.modules["boto3"] = fake_boto3
sys.modules["anthropic"] = types.ModuleType("anthropic")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


analyzer = load("analyzer_app", ROOT / "analyzer" / "app.py")
demo = load("demo_app", ROOT / "demo_app" / "app.py")


def test_ip_is_redacted():
    out = analyzer.redact("Database connection refused: host=10.0.3.17 port=5432")
    assert "10.0.3.17" not in out and "[REDACTED_IP]" in out


def test_password_is_redacted():
    out = analyzer.redact("user=app password=hunter2")
    assert "hunter2" not in out and "password=[REDACTED]" in out


def test_email_and_key_are_redacted():
    out = analyzer.redact("Retrying request for user rahul@example.com with token sk-test-abc123def456")
    assert "rahul@example.com" not in out
    assert "sk-test-abc123def456" not in out


def test_aws_access_key_is_redacted():
    out = analyzer.redact("found AKIAABCDEFGHIJKLMNOP in config")
    assert "AKIAABCDEFGHIJKLMNOP" not in out


def test_normal_text_is_unchanged():
    line = "Payment gateway timed out after 5000 ms"
    assert analyzer.redact(line) == line


def test_demo_app_fails_four_of_six_orders():
    assert demo.handler({}, None) == {"processed": 2, "failed": 4}
