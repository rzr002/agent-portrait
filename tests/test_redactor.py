"""Unit tests for scripts/redactor.py (Layer 0, Layer 1, Layer 2 & idempotency)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.redactor import (
    anonymize_project_name,
    is_sensitive_filename,
    redact_text,
    scan_for_leaks,
)


def test_layer0_sensitive_filenames() -> None:
    assert is_sensitive_filename("/repo/.env")
    assert is_sensitive_filename("/repo/.env.production")
    assert is_sensitive_filename("/home/u/.codex/auth.json")
    assert is_sensitive_filename("/home/u/.gemini/mcp_oauth_tokens.json")
    assert is_sensitive_filename("/tmp/server.pem")
    assert is_sensitive_filename("/tmp/agent-session-authority.key")
    assert is_sensitive_filename("/tmp/credentials.json")
    assert is_sensitive_filename("/tmp/Cookies")

    assert not is_sensitive_filename("/home/u/.claude/history.jsonl")
    assert not is_sensitive_filename("/home/u/.codex/sessions/2026/rollout-1.jsonl")
    assert not is_sensitive_filename("/home/u/.gemini/antigravity/conversation_summaries.db")


def test_provider_keys_and_secrets_redacted() -> None:
    samples = [
        ("openai", "use " + "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456 please"),
        ("anthropic", "key is " + "sk-ant-" + "api03-1234567890abcdefghijklmnop"),
        ("stripe_underscore", "charge with " + "sk_" + "live_51AbCdEfGhIjKlMnOpQrStUvWxYz now"),
        ("aws_secret_kv", "aws_secret_access_key=" + "wJalrXUtnFEMI/" + "K7MDENG/bPxRfiCYEXAMPLEKEY"),
        ("google", "AIza" + "SyD-1234567890abcdefGHIJKLMNopqr"),
        ("aws", "AKIA" + "IOSFODNN7EXAMPLE"),
        ("github", "ghp_" + "1234567890abcdefghijklmnopqrstuvwxyz"),
        ("jwt", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9." + "eyJzdWIiOiIxMjM0NTY3ODkwIn0." + "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"),
        ("bearer", "Authorization: Bearer super_secret_token_value_99887766"),
        ("basic_auth", "Authorization: Basic dXNlcjpwYXNzd29yZDEyMzQ="),
        ("uri", "postgres://admin:S3cr3tP@ssw0rd@db.internal:5432/prod"),
        ("kv_en", 'api_key = "my_real_secret_value_9876"'),
        ("kv_prefixed_token", "export MY_SECRET_TOKEN=abcd1234efgh5678ijkl9012"),
        ("kv_bot_token", "BOT_TOKEN=1234567890abcdef"),
        ("kv_zh", "服务器密码：Abc#998877，帮我登一下"),
        ("pem", "-----BEGIN " + "RSA PRIVATE KEY-----\nMIIEpAIBAAKCAQEA1234567890\n-----END " + "RSA PRIVATE KEY-----"),
        ("entropy", "set custom secret token X9kL2mP8qR4tV7wY1zA3bC5dE6fG0hJ2"),
        ("email", "send it to alice.smith@example.org right now"),
        ("qq", "用 987654321qq 的那个测试账号登录"),
        ("intranet", "check http://portal.intra.examplecorp.com/items/42"),
        ("phone", "打我手机 13812345678 联系"),
        ("ip", "ssh root@203.0.113.42"),
        ("mac_path", "open /Users/alice/Documents/secret-proj/main.py"),
        ("mac_path_cjk", "打开/Users/alice的文件夹，再看看/Users/alice，里面有文档"),
        ("win_path", r"open C:\Users\BobSmith\Desktop\notes.txt"),
        ("claude_slug", "dir -Users-alice-Documents-work-app and bare -Users-alice"),
        ("mac_tmp", "/var/folders/ab/demo_hash_1234567890abcdef/T/paste-1.png"),
        ("orca_pair_uri", "orca://pair?code=eyJ2IjoyLCJlbmRwb2ludCI6IndzOi8vMTI3LjAuMC4xOjY3NjgiLCJkZXZpY2VUb2tlbiI6IjkxMjM0NTY3ODlhYmNkZWYifQ=="),
        ("url_access_token", "fetch https://api.example.com/v1?access_token=tok_live_998877665544&ok=1"),
        ("url_code_b64", "redirect https://app.example.com/cb?code=eyJ2IjoyLCJ0b2tlbiI6InNlY3JldCJ9"),
    ]
    for label, text in samples:
        cleaned, counts = redact_text(text)
        assert counts, f"{label} was not redacted: {cleaned}"
        # Ensure original sensitive payload is gone
        assert "alice.smith@example.org" not in cleaned
        assert "13812345678" not in cleaned
        assert "203.0.113.42" not in cleaned
        assert "/Users/alice" not in cleaned
        assert "-Users-alice" not in cleaned
        assert "BobSmith" not in cleaned
        assert "S3cr3tP" not in cleaned
        assert "Abc#998877" not in cleaned
        assert ("AKIA" + "IOSFODNN7EXAMPLE") not in cleaned
        assert ("sk_" + "live_") not in cleaned
        assert "wJalrXUtnFEMI" not in cleaned
        assert "987654321qq" not in cleaned
        assert "intra.examplecorp.com" not in cleaned
        assert "demo_hash_1234567890abcdef" not in cleaned
        assert "tok_live_998877665544" not in cleaned
        assert "eyJ2Ijoy" not in cleaned
        assert "abcd1234efgh5678ijkl9012" not in cleaned
        assert "1234567890abcdef" not in cleaned

        # Strict idempotency: running redact_text a second time must report ZERO leaks
        cleaned2, counts2 = redact_text(cleaned)
        assert counts2 == {}, f"Not idempotent for {label}: second pass hit {counts2} on {cleaned!r}"
        assert cleaned2 == cleaned


def test_no_false_positives_on_normal_tech_discussion() -> None:
    prose = (
        "请用第一性原理讲解 JWT token rotation 和 password hashing 的区别，"
        "This is a basic understanding and Basic implementation of basic architecture，"
        "安全原则是密钥：不要硬编码在源码里，"
        "本地服务监听在 127.0.0.1:8080，版本是 v1.2.3.4，配置里写 api_key=os.environ['KEY']，查询参数 ?code=200&token=placeholder。"
    )
    cleaned, counts = redact_text(prose)
    assert counts == {}, f"Unexpected redaction false positive: {counts} -> {cleaned}"
    assert cleaned == prose


def test_anonymize_project_name() -> None:
    assert anonymize_project_name("/Users/alice/orca/projects/demo_be") == "demo_be"
    assert anonymize_project_name("-Users-alice") == "Home"
    assert anonymize_project_name("-Users-alice-Documents-demo-notes-app") == "demo-notes-app"
    assert anonymize_project_name("file:///Users/alice/code/demo-philosophy-app") == "demo-philosophy-app"
    assert anonymize_project_name('["file:///Users/alice/code/my-quant-app"]') == "my-quant-app"
    assert anonymize_project_name("这个接口返回字段都是按照团队文档定义的吗，我看到的样本和文档不一样，帮我看看…") == "unnamed-chat"
    assert anonymize_project_name("继续处理刚才因附件体积过大导致构建卡顿的《示例作品 · 第二章》草稿…") == "unnamed-chat"
    assert anonymize_project_name("Binance / OKX Strategy") == "Binance / OKX Strategy"
    assert anonymize_project_name("") == "general"


def test_scan_for_leaks_recursive() -> None:
    clean_obj = {"a": [{"q": "正常讨论 ~/projects/demo 里的架构"}], "b": "[REDACTED_API_KEY]"}
    assert scan_for_leaks(clean_obj) == []

    dirty_obj = {
        "items": [
            {"quote": "ok"},
            {"quote": "leaked /Users/charlie/work and " + "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUv1234"},
        ]
    }
    leaks = scan_for_leaks(dirty_obj)
    cats = {x["category"] for x in leaks}
    assert "api_key" in cats
    assert "home_path" in cats
