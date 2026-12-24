#!/usr/bin/env python3
"""
Three-layer deterministic secret, PII, and username-path redaction engine.
Zero external dependencies (Python 3.9+ stdlib only).

Layer 0: Sensitive filename exclusion (`is_sensitive_filename`)
Layer 1: Text scrubbing with zero-leak category counters (`redact_text`)
Layer 2: Recursive JSON audit scan (`scan_for_leaks`) used by validate_profile.py
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Dict, Iterable, List, Optional, Tuple

# Layer 0: Filenames and path segments that must NEVER be opened or parsed.
SENSITIVE_FILENAME_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"(?:^|/)\.env(?:\.[^/]+)?$", re.IGNORECASE),
    re.compile(r"\.(?:pem|key|p12|pfx|jks|keystore|sealed)$", re.IGNORECASE),
    re.compile(
        r"(?:^|/)(?:credentials|secrets?|auth|oauth|cookies|local state|"
        r"mcp_oauth_tokens|orca-e2ee-keypair|agent-session-authority|"
        r"mcp-server-set-key|id_rsa|id_ed25519)(?:\.[^/]+)?$",
        re.IGNORECASE,
    ),
)

_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
_REDACTED_TAG_RE = re.compile(r"^\[REDACTED_[A-Z_]+\]$")

# Ordered redaction rules: (category, compiled_regex, replacement_or_callable)
_PEM_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]{10,8000}?-----END [A-Z0-9 ]*PRIVATE KEY-----"
)

_PROVIDER_KEY_RE = re.compile(
    r"(?<![A-Za-z0-9_])("
    r"sk-ant-[A-Za-z0-9_\-]{16,}"
    r"|sk-proj-[A-Za-z0-9_\-]{16,}"
    r"|sk[_-](?:live|test)_[A-Za-z0-9]{16,}"
    r"|rk[_-](?:live|test)_[A-Za-z0-9]{16,}"
    r"|sk-[A-Za-z0-9]{20,}"
    r"|AIza[0-9A-Za-z_\-]{20,}"
    r"|(?:AKIA|ASIA)[0-9A-Z]{16}"
    r"|gh[pousr]_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|glpat-[A-Za-z0-9_\-]{16,}"
    r"|xox[baprs]-[A-Za-z0-9\-]{10,}"
    r"|hf_[A-Za-z0-9]{20,}"
    r"|bot\d{8,12}:[A-Za-z0-9_\-]{25,}"
    r"|npm_[A-Za-z0-9]{20,}"
    r"|pypi-[A-Za-z0-9_\-]{20,}"
    r")(?![A-Za-z0-9_])"
)

_JWT_RE = re.compile(
    r"(?<![A-Za-z0-9_\-])eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{8,}(?![A-Za-z0-9_\-])"
)

_AUTH_HEADER_RE = re.compile(
    r"\b(Bearer|Basic)\s+([A-Za-z0-9_\-\.=+/]{12,})",
    re.IGNORECASE,
)

_URI_CRED_RE = re.compile(
    r"\b((?:postgres|postgresql|mysql|mongodb|mongodb\+srv|redis|rediss|amqp|amqps|https?|socks5h?)://)"
    r"([^:\s/@\"'<>]{1,64}):([^@\s/\"'<>]{4,128})@"
)

# URL query-string tokens/secrets and base64 pairing URIs (e.g., orca://pair?code=eyJ..., ?access_token=...)
_QUERY_SECRET_RE = re.compile(
    r"(?i)"
    r"([?&](?:access_token|auth_token|refresh_token|id_token|device_token|session_token|"
    r"api_key|apikey|client_secret|token|secret)=)([^&\s\"'<>，。,；;）\)]+)"
    r"|(pair\?code=)([A-Za-z0-9_\-+/=]{16,})"
    r"|([?&]code=)(eyJ[A-Za-z0-9_\-+/=]{16,})"
)

_KV_CRED_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9_])("
    r"[A-Za-z0-9_\-]{0,32}(?:api[_\-]?key|apikey|api[_\-]?token|secret[_\-]?access[_\-]?key|secret[_\-]?key|"
    r"secret[_\-]?token|private[_\-]?key|access[_\-]?token|refresh[_\-]?token|auth[_\-]?token|"
    r"session[_\-]?token|device[_\-]?token|id[_\-]?token|bot[_\-]?token|client[_\-]?secret|"
    r"webhook[_\-]?secret|webhook[_\-]?token|signing[_\-]?secret|app[_\-]?secret)"
    r"|(?:openai|anthropic|gemini|google|aws|binance|okx|bybit|github|gitlab|stripe|slack|telegram|discord|hf|db|database|redis|postgres|mysql|session|auth|client|api|secret|access|refresh|private)"
    r"[_\-]?(?:key|secret|token|password|passwd|pwd)"
    r"|password|passwd"
    r")(?![A-Za-z0-9_])(\s*[:=]\s*['\"]?)([^\s'\",;}{\)\]]{6,})(['\"]?)"
)

_ZH_CRED_RE = re.compile(
    r"(密码|口令|密钥|私钥|秘钥)(\s*[:：]\s*)([^\s，。,；;\"'<>]{4,})"
)

# Home directory paths containing OS usernames (supports trailing /, EOL, ASCII or CJK boundary)
_UNIX_HOME_PATH_RE = re.compile(
    r"(/(?:Users|home)/)([A-Za-z0-9._\-]{1,64})(?=/|$|[^A-Za-z0-9._\-])",
)
_WIN_HOME_PATH_RE = re.compile(
    r"([A-Za-z]:\\Users\\)([^\\/\s\"'`,;:\)\]]{1,64})(?=\\|$|[^A-Za-z0-9._\-])",
    re.IGNORECASE,
)
# Claude Code encoded project directory slugs like -Users-alice-Documents-foo OR bare -Users-alice
_ENCODED_HOME_SLUG_RE = re.compile(
    r"(?<![A-Za-z0-9])-(?:Users|home)-([A-Za-z0-9._]+)(?=-|$|[^A-Za-z0-9._])"
)
# macOS per-user temporary folder paths (/var/folders/xx/<hash>/T/...)
_MAC_TMP_PATH_RE = re.compile(r"/var/folders/[A-Za-z0-9]{2}/[A-Za-z0-9_\-]{16,}/T/")

_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+\-])([A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{1,253}\.[A-Za-z]{2,16})(?![A-Za-z0-9._%+\-])"
)

# Domestic social account handles (e.g., 123456789qq or qq:123456789)
_QQ_ACCOUNT_RE = re.compile(
    r"(?i)(?:(?<!\d)\d{6,11}\s*qq(?![A-Za-z0-9])|(?<![A-Za-z0-9])qq\s*(?:号|账号)?\s*[:：]?\s*\d{6,11}(?!\d))"
)

# Corporate internal/intranet hostnames (e.g., service.intra.company.com)
_INTERNAL_HOST_RE = re.compile(
    r"(?i)\b(?:https?://)?[a-z0-9](?:[a-z0-9_\-]{0,62}\.)+(?:intra|corp|internal)\.[a-z0-9.\-]{2,64}(?::\d{2,5})?(?:/[^\s\"'<>，。；）]*)?"
)

# Chinese 11-digit mobile numbers & explicit international +CC phone numbers
_CN_PHONE_RE = re.compile(r"(?<!\d)(?:\+?86[\-\s]?)?1[3-9]\d{9}(?!\d)")
_INTL_PHONE_RE = re.compile(r"(?<!\d)\+\d{1,3}[\-\s]\d{2,4}[\-\s]\d{3,4}[\-\s]\d{3,4}(?!\d)")

# Non-loopback IPv4 (carefully avoiding version numbers like v1.2.3.4 or 0.0.0.0/127.0.0.1)
_IPV4_RE = re.compile(
    r"(?<![A-Za-z0-9._\-])((?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![A-Za-z0-9._\-])"
)
_SAFE_IPS = {"127.0.0.1", "0.0.0.0", "255.255.255.255", "8.8.8.8", "1.1.1.1"}

# Context-scoped high-entropy token detector (matches snake_case subwords like aws_secret_access_key too)
_SECRET_CONTEXT_RE = re.compile(
    r"(?i)(?:^|[^A-Za-z0-9])(?:key|apikey|api_key|token|secret|auth|cookie|credential|password|passwd|bearer|private)(?:$|[^A-Za-z0-9])|(?:密钥|私钥|令牌)"
)
_CANDIDATE_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_/\-])([A-Za-z0-9_\-+/]{24,160}={0,2})(?![A-Za-z0-9_/\-=])")

# Values that look like harmless placeholder/documentation strings in KV assignments
_SAFE_KV_VALUES = {
    "none",
    "null",
    "true",
    "false",
    "undefined",
    "empty",
    "example",
    "your_api_key",
    "your-api-key",
    "your_token",
    "changeme",
    "placeholder",
    "redacted",
    "string",
    "secret",
    "password",
    "token",
}


def is_sensitive_filename(path: str) -> bool:
    """Return True if path points to a credential/secret file that must never be opened."""
    normalized = path.replace("\\", "/")
    return any(pat.search(normalized) for pat in SENSITIVE_FILENAME_PATTERNS)


def shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    counts = Counter(s)
    length = len(s)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def _char_class_count(s: str) -> int:
    classes = 0
    if any(c.islower() for c in s):
        classes += 1
    if any(c.isupper() for c in s):
        classes += 1
    if any(c.isdigit() for c in s):
        classes += 1
    if any(not c.isalnum() for c in s):
        classes += 1
    return classes


def _is_safe_kv_value(val: str) -> bool:
    low = val.strip().lower()
    if low in _SAFE_KV_VALUES:
        return True
    if _REDACTED_TAG_RE.match(val) or val.startswith("[REDACTED"):
        return True
    if val.startswith("$") or val.startswith("${") or (val.startswith("<") and val.endswith(">")):
        return True
    if val.startswith("os.environ") or val.startswith("process.env"):
        return True
    return False


def redact_text(
    text: str,
    extra_usernames: Optional[Iterable[str]] = None,
) -> Tuple[str, Dict[str, int]]:
    """
    Deterministically scrub secrets, credentials, PII, and OS username paths.
    Returns (redacted_text, counts_by_category). Raw secret values are NEVER returned.
    """
    if not text:
        return text, {}

    counts: Dict[str, int] = {}

    def bump(cat: str, n: int = 1) -> None:
        if n > 0:
            counts[cat] = counts.get(cat, 0) + n

    # 1. PEM private keys
    text, n = _PEM_RE.subn("[REDACTED_PRIVATE_KEY]", text)
    bump("private_key", n)

    # 2. Known provider API keys & tokens
    text, n = _PROVIDER_KEY_RE.subn("[REDACTED_API_KEY]", text)
    bump("api_key", n)

    # 3. JWTs
    text, n = _JWT_RE.subn("[REDACTED_JWT]", text)
    bump("jwt", n)

    # 4. Authorization headers (avoid false positives on English prose like "basic understanding")
    def _auth_repl(m: re.Match[str]) -> str:
        scheme = m.group(1)
        val = m.group(2)
        if _REDACTED_TAG_RE.match(val):
            return m.group(0)
        # Skip plain English words like "basic implementation" / "basic understanding"
        prefix = text[max(0, m.start() - 24) : m.start()].lower()
        has_auth_ctx = any(k in prefix for k in ("authorization", "auth:", "header", "-h "))
        if val.isalpha() and (val.islower() or val.istitle()):
            if scheme.lower() == "basic" or not has_auth_ctx:
                return m.group(0)
        if scheme.lower() == "basic" and not has_auth_ctx and _char_class_count(val) < 2 and "=" not in val:
            return m.group(0)
        bump("auth_header", 1)
        return f"{scheme} [REDACTED_TOKEN]"

    text = _AUTH_HEADER_RE.sub(_auth_repl, text)

    # 5. URI embedded credentials
    def _uri_repl(m: re.Match[str]) -> str:
        user, pwd = m.group(2), m.group(3)
        if user.startswith("[REDACTED") and pwd.startswith("[REDACTED"):
            return m.group(0)
        bump("uri_credential", 1)
        return f"{m.group(1)}[REDACTED_USER]:[REDACTED_PASS]@"

    text = _URI_CRED_RE.sub(_uri_repl, text)

    # 5b. URL query-string secrets and base64 pairing URIs
    def _query_secret_repl(m: re.Match[str]) -> str:
        prefix = m.group(1) or m.group(3) or m.group(5) or ""
        val = m.group(2) or m.group(4) or m.group(6) or ""
        if _is_safe_kv_value(val) or len(val) < 8:
            return m.group(0)
        bump("url_token", 1)
        return f"{prefix}[REDACTED_TOKEN]"

    text = _QUERY_SECRET_RE.sub(_query_secret_repl, text)

    # 6. Key-value credential assignments
    def _kv_repl(m: re.Match[str]) -> str:
        val = m.group(3)
        if _is_safe_kv_value(val):
            return m.group(0)
        bump("credential_kv", 1)
        return f"{m.group(1)}{m.group(2)}[REDACTED_SECRET]{m.group(4)}"

    text = _KV_CRED_RE.sub(_kv_repl, text)

    # 7. Chinese credential assignments (require at least one ASCII letter/digit to avoid redacting Chinese prose)
    def _zh_cred_repl(m: re.Match[str]) -> str:
        val = m.group(3)
        if _is_safe_kv_value(val) or val.startswith("[REDACTED"):
            return m.group(0)
        if not any(c.isascii() and c.isalnum() for c in val):
            return m.group(0)
        bump("credential_kv", 1)
        return f"{m.group(1)}{m.group(2)}[REDACTED_SECRET]"

    text = _ZH_CRED_RE.sub(_zh_cred_repl, text)

    # 8. Context-scoped high-entropy tokens
    def _entropy_repl(m: re.Match[str]) -> str:
        tok = m.group(1)
        if _UUID_RE.match(tok) or tok.startswith("REDACTED_") or "REDACTED" in tok:
            return tok
        # Avoid redacting pure snake_case/camelCase identifiers without digits
        if not any(c.isdigit() for c in tok):
            return tok
        if _char_class_count(tok) < 3 or shannon_entropy(tok) < 3.85:
            return tok
        start = max(0, m.start() - 60)
        end = min(len(text), m.end() + 60)
        window = text[start:end]
        if _SECRET_CONTEXT_RE.search(window):
            bump("high_entropy_token", 1)
            return "[REDACTED_HIGH_ENTROPY_TOKEN]"
        return tok

    text = _CANDIDATE_TOKEN_RE.sub(_entropy_repl, text)

    # 9. Home directory paths containing OS usernames & per-user macOS tmp folders
    text, n = _UNIX_HOME_PATH_RE.subn("~", text)
    bump("home_path", n)

    text, n = _WIN_HOME_PATH_RE.subn("~", text)
    bump("home_path", n)

    text, n = _ENCODED_HOME_SLUG_RE.subn("~", text)
    bump("home_path", n)

    text, n = _MAC_TMP_PATH_RE.subn("[TMP_PATH]/", text)
    bump("home_path", n)

    # Optional explicit extra usernames (only when inside path-like contexts)
    if extra_usernames:
        for uname in extra_usernames:
            uname = (uname or "").strip()
            if len(uname) >= 3:
                pat = re.compile(rf"([/\\]){re.escape(uname)}([/\\])")
                text, n = pat.subn(r"\1[USER]\2", text)
                bump("home_path", n)

    # 10. Emails, domestic QQ handles, corporate intranet hostnames
    def _email_repl(m: re.Match[str]) -> str:
        addr = m.group(1).lower()
        if addr.endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".md")):
            return m.group(0)
        bump("email", 1)
        return "[REDACTED_EMAIL]"

    text = _EMAIL_RE.sub(_email_repl, text)

    text, n = _QQ_ACCOUNT_RE.subn("[REDACTED_ACCOUNT]", text)
    bump("social_account", n)

    text, n = _INTERNAL_HOST_RE.subn("[REDACTED_INTERNAL_HOST]", text)
    bump("internal_host", n)

    # 11. Phone numbers
    text, n = _CN_PHONE_RE.subn("[REDACTED_PHONE]", text)
    bump("phone", n)
    text, n = _INTL_PHONE_RE.subn("[REDACTED_PHONE]", text)
    bump("phone", n)

    # 12. Non-loopback IPv4 addresses
    def _ip_repl(m: re.Match[str]) -> str:
        ip = m.group(0)
        if ip in _SAFE_IPS:
            return ip
        # Skip likely software version numbers preceded by 'v' or 'version '
        prefix = text[max(0, m.start() - 10) : m.start()].lower()
        if prefix.endswith("v") or "version" in prefix:
            return ip
        bump("ip_address", 1)
        return "[REDACTED_IP]"

    text = _IPV4_RE.sub(_ip_repl, text)

    return text, counts


def anonymize_project_name(raw_path: Optional[str]) -> str:
    """Convert raw filesystem path or Claude encoded project slug to a clean, username-free project name."""
    if not raw_path:
        return "general"
    s = str(raw_path).strip()
    if not s:
        return "general"

    # Handle JSON array strings such as '["file:///Users/alice/code/proj"]'
    if s.startswith("[") and s.endswith("]"):
        try:
            import json as _json
            parsed = _json.loads(s)
            if isinstance(parsed, list) and parsed:
                s = str(parsed[0]).strip()
        except Exception:
            s = s.strip("[]\"' ")
    s = s.strip("[]\"' ")
    if not s:
        return "general"

    # Strip file:// URI prefix if present
    if s.startswith("file://"):
        s = s[len("file://") :]

    # Handle bare Claude encoded home slug like -Users-alice
    if re.match(r"^-(?:Users|home)-[^-]+$", s):
        return "Home"

    # Handle Claude encoded slug like -Users-alice-Documents-demo-app
    m = re.match(r"^-(?:Users|home)-[^-]+-(.+)$", s)
    if m:
        tail = m.group(1)
        # Drop common container prefixes
        tail = re.sub(r"^(?:Documents|Desktop|Projects|orca|work|code|src|dev)-", "", tail, flags=re.IGNORECASE)
        return tail[:64] or "general"

    # Detect whether string is a filesystem path vs a human conversation title (which may contain " / ")
    looks_like_path = bool(
        re.match(r"^(?:[A-Za-z]:[\\/]|[~.]?/|/)", s)
        or ("\\" in s)
        or ("/" in s and " / " not in s and not any("\u4e00" <= ch <= "\u9fff" for ch in s.split("/", 1)[0]) and " " not in s.split("/", 1)[0])
    )

    if not looks_like_path:
        # Reject raw multi-clause chat messages mistakenly used as conversation titles
        # (prevents leaking colleague names or raw prompt fragments in top_projects)
        if (len(s) > 28 and any(ch in s for ch in "，。？！；：…")) or (len(s) > 48 and " " not in s):
            return "unnamed-chat"
        s, _ = redact_text(s)
        return s.strip()[:64] or "general"

    # Normalize slashes and redact home prefix
    s = s.replace("\\", "/").rstrip("/")
    s, _ = redact_text(s)
    parts = [p for p in s.split("/") if p and p not in ("~", ".", "..", "Users", "home", "Library", "Application Support")]
    if not parts:
        return "Home" if "~" in s else "general"
    # Keep last 1-2 meaningful segments
    if len(parts) >= 2 and parts[-1].lower() in ("src", "app", "web", "backend", "frontend", "skills"):
        return f"{parts[-2]}/{parts[-1]}"[:64]
    return parts[-1][:64]


def scan_for_leaks(obj: Any, path: str = "$") -> List[Dict[str, str]]:
    """
    Layer 2 audit gate: recursively scan a JSON-serializable object for ANY surviving
    secrets, credentials, emails, phones, non-loopback IPs, or username paths.
    Returns a list of findings (without exposing raw secret values).
    """
    findings: List[Dict[str, str]] = []

    if isinstance(obj, dict):
        for k, v in obj.items():
            findings.extend(scan_for_leaks(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            findings.extend(scan_for_leaks(item, f"{path}[{idx}]"))
    elif isinstance(obj, str):
        _, counts = redact_text(obj)
        for cat, cnt in counts.items():
            findings.append(
                {
                    "path": path,
                    "category": cat,
                    "count": str(cnt),
                }
            )
    return findings


if __name__ == "__main__":
    import json
    import sys

    sample = sys.stdin.read()
    cleaned, audit = redact_text(sample)
    print(cleaned)
    if audit:
        sys.stderr.write(json.dumps({"redacted": audit}, ensure_ascii=False) + "\n")
