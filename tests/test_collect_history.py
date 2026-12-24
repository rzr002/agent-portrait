"""Integration tests for scripts/collect_history.py across all 5 source adapters."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.collect_history import (
    RawUtterance,
    _extract_protobuf_utf8_strings,
    _is_protobuf_noise,
    classify_register,
    clean_user_text,
    collect_antigravity_dir,
    collect_codex,
    collect_generic_jsonl,
    deduplicate_utterances,
    extract_signifier_candidates,
    run_collection,
)
from scripts.redactor import scan_for_leaks


def _encode_varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            break
    return bytes(out)


def _encode_pb_string(field_num: int, text: str) -> bytes:
    data = text.encode("utf-8")
    tag = (field_num << 3) | 2
    return _encode_varint(tag) + _encode_varint(len(data)) + data


def _encode_pb_bytes(field_num: int, data: bytes) -> bytes:
    tag = (field_num << 3) | 2
    return _encode_varint(tag) + _encode_varint(len(data)) + data


def _build_synthetic_environment(tmp_path: Path) -> dict[str, Path]:
    # 1. Claude Code
    claude_dir = tmp_path / ".claude"
    proj_dir = claude_dir / "projects" / "-Users-alice-work-alpha"
    proj_dir.mkdir(parents=True)
    claude_lines = [
        # Genuine user message with embedded secret + username path
        {
            "type": "user",
            "isSidechain": False,
            "sessionId": "c-sess-1",
            "cwd": "/Users/alice/work/alpha",
            "timestamp": "2026-12-20T18:10:00Z",
            "message": {"role": "user", "content": "请用拉康精神分析角度剖析我的对话，别把 " + "sk-ant-" + "api03-1234567890abcdefghijklmnop 漏出去，路径在 /Users/alice/work/alpha"},
        },
        # Sidechain subagent (MUST SKIP)
        {
            "type": "user",
            "isSidechain": True,
            "sessionId": "c-sess-1",
            "timestamp": "2026-12-20T18:11:00Z",
            "message": {"role": "user", "content": "Subagent internal prompt should not appear"},
        },
        # Tool result only (MUST SKIP)
        {
            "type": "user",
            "isSidechain": False,
            "sessionId": "c-sess-1",
            "timestamp": "2026-12-20T18:12:00Z",
            "message": {"role": "user", "content": [{"type": "tool_result", "content": "exit 0"}]},
        },
        # Interruption marker (MUST COUNT, NOT UTTERANCE)
        {
            "type": "user",
            "isSidechain": False,
            "sessionId": "c-sess-1",
            "timestamp": "2026-12-20T18:13:00Z",
            "message": {"role": "user", "content": [{"type": "text", "text": "[Request interrupted by user]"}]},
        },
        # Smoke test (MUST SKIP)
        {
            "type": "user",
            "isSidechain": False,
            "sessionId": "c-sess-1",
            "timestamp": "2026-12-20T18:14:00Z",
            "message": {"role": "user", "content": "Reply with exactly: SMOKE_OK"},
        },
    ]
    with (proj_dir / "s1.jsonl").open("w", encoding="utf-8") as fh:
        for row in claude_lines:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        fh.write("{malformed json line\n")

    # Older prompt surviving in ~/.claude/history.jsonl (>30 days old)
    with (claude_dir / "history.jsonl").open("w", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "display": "创建一个简洁的待办清单展示网页，配色偏暖纸张风格",
                    "timestamp": 1791000000000,
                    "project": "/Users/alice/work/creative-lab",
                    "sessionId": "c-old-1",
                },
                ensure_ascii=False,
            )
            + "\n"
        )
        fh.write(json.dumps({"display": "/clear", "timestamp": 1791000010000, "sessionId": "c-old-1"}) + "\n")

    # 2. Codex
    codex_dir = tmp_path / ".codex"
    sess_dir = codex_dir / "sessions" / "2026" / "12" / "22"
    sess_dir.mkdir(parents=True)
    main_rollout = [
        {"type": "session_meta", "timestamp": "2026-12-22T17:00:00Z", "payload": {"id": "x-sess-1", "cwd": "/Users/alice/work/travel", "source": "vscode"}},
        # Injected AGENTS.md (MUST SKIP)
        {"type": "response_item", "timestamp": "2026-12-22T17:00:01Z", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "# AGENTS.md instructions\n<INSTRUCTIONS>do not collect</INSTRUCTIONS>"}]}},
        # Genuine message with inline <environment_context> wrapper
        {"type": "response_item", "timestamp": "2026-12-22T17:01:00Z", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "<environment_context>cwd=/tmp</environment_context>\n北京到上海的高铁直达车次哪个时间最合适"}]}},
        # Automated auditor prompt wrapped in <orca_context> (MUST SKIP)
        {"type": "response_item", "timestamp": "2026-12-22T17:01:30Z", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "<orca_context>meta=1</orca_context>\nYou are the STRICT, NON-NEGOTIABLE independent visual auditor for DEMO-01"}]}},
        # Duplicate message that will also appear in Orca DB within 60s
        {"type": "event_msg", "timestamp": "2026-12-22T17:02:00Z", "payload": {"type": "user_message", "message": "不要拍马屁，直接给我真实反证和盲区"}},
    ]
    with (sess_dir / "rollout-main.jsonl").open("w", encoding="utf-8") as fh:
        for row in main_rollout:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    # Guardian subagent session (ENTIRE SESSION MUST BE SKIPPED)
    sub_rollout = [
        {"type": "session_meta", "timestamp": "2026-12-22T17:05:00Z", "payload": {"id": "x-sub-1", "source": {"subagent": {"other": "guardian"}}}},
        {"type": "response_item", "timestamp": "2026-12-22T17:05:01Z", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "Guardian safety evaluation prompt MUST NOT BE COLLECTED"}]}},
    ]
    with (sess_dir / "rollout-sub.jsonl").open("w", encoding="utf-8") as fh:
        for row in sub_rollout:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    # 3. Antigravity (conversation_summaries.db FTS + protobuf fallback + transcript.jsonl)
    ag_dir = tmp_path / ".gemini" / "antigravity"
    (ag_dir / "conversations").mkdir(parents=True)
    sum_db = ag_dir / "conversation_summaries.db"
    con = sqlite3.connect(sum_db)
    con.execute(
        "CREATE TABLE conversation_summaries (conversation_id TEXT, title TEXT, workspace_uris TEXT, last_user_input_time TEXT, last_modified_time TEXT, nesting_depth INT, parent_conversation_id TEXT)"
    )
    con.execute(
        "CREATE TABLE conversations_fts (conversation_id TEXT, title TEXT, workspace TEXT, project TEXT, last_modified_time INT, last_step_created_at INT, user_body TEXT, user_step_byte_offsets BLOB)"
    )
    u1 = "帮我从第一性原理推导这套量化回测架构\n"
    u2 = "不对，这里有未来函数泄漏，重来并写严格测试\n"
    body = u1 + u2
    off2 = len(u1.encode("utf-8"))
    con.execute(
        "INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("ag-root-1", "Quant First Principles", "file:///Users/alice/work/quant", "2026-12-23T02:30:00+00:00", "2026-12-23T02:35:00+00:00", 0, ""),
    )
    con.execute(
        "INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("ag-child-1", "Child Subagent", "", "2026-12-23T02:31:00+00:00", "2026-12-23T02:31:00+00:00", 1, "ag-root-1"),
    )
    con.execute(
        "INSERT INTO conversations_fts VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        ("ag-root-1", "Quant First Principles", "", "quant-lab", 1798000000000000000, 1798000000000000000, body, json.dumps([[0, 0], [12, off2]]).encode("utf-8")),
    )
    con.execute(
        "INSERT INTO conversations_fts VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        ("ag-child-1", "", "", "quant-lab", 1798000000000000000, 1798000000000000000, "Subagent prompt inside FTS must be excluded", b"[[0,0]]"),
    )
    con.commit()
    con.close()

    # Protobuf fallback DB (conversation not in FTS)
    pb_db = ag_dir / "conversations" / "ag-pb-only.db"
    con = sqlite3.connect(pb_db)
    con.execute("CREATE TABLE steps (idx INT, step_type INT, step_payload BLOB)")
    pb_blob = _encode_pb_string(1, "uuid-12345678-1234-1234-1234-1234567890ab") + _encode_pb_string(
        2, "通过 Protobuf 回退通道提取的 Antigravity 真实用户输入"
    )
    con.execute("INSERT INTO steps VALUES (0, 14, ?)", (pb_blob,))
    con.commit()
    con.close()

    # Antigravity transcript.jsonl
    with (ag_dir / "transcript.jsonl").open("w", encoding="utf-8") as fh:
        fh.write(json.dumps({"role": "user", "content": "从 transcript.jsonl 读取的分镜美学建议", "timestamp": "2026-12-23T15:00:00Z"}, ensure_ascii=False) + "\n")
        fh.write(json.dumps({"role": "assistant", "content": "Assistant reply must be ignored"}, ensure_ascii=False) + "\n")

    # 4. Orca Domain DB
    orca_db = tmp_path / "agent-session-domain.db"
    con = sqlite3.connect(orca_db)
    con.execute("CREATE TABLE agent_session_records (session_id TEXT, record_json TEXT)")
    con.execute("CREATE TABLE journal_item_tombstones (session_id TEXT, item_id TEXT)")
    con.execute(
        "CREATE TABLE journal_items (session_id TEXT, item_id TEXT, revision INT, message_role TEXT, subagent_row INT, hidden INT, payload_json TEXT)"
    )
    con.execute(
        "INSERT INTO agent_session_records VALUES (?, ?)",
        ("orca-s1", json.dumps({"provider": "codex", "location": {"cwd": "/Users/alice/work/audit"}})),
    )
    con.execute(
        "INSERT INTO agent_session_records VALUES (?, ?)",
        ("orca-s2", json.dumps({"provider": "antigravity", "conversationName": "Film Cut"})),
    )
    # Duplicate of Codex message (ts within 30s -> should dedup to 1, keeping Orca priority 4!)
    dup_ts_ms = 1797958950000  # 2026-12-22T17:02:30Z
    con.execute(
        "INSERT INTO journal_items VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("orca-s1", "it-1", 0, "user", 0, 0, json.dumps({"observedAt": dup_ts_ms, "body": {"role": "user", "blocks": [{"type": "text", "text": "旧草稿版本"}]}})),
    )
    con.execute(
        "INSERT INTO journal_items VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("orca-s1", "it-1", 1, "user", 0, 0, json.dumps({"observedAt": dup_ts_ms, "body": {"role": "user", "blocks": [{"type": "text", "text": "不要拍马屁，直接给我真实反证和盲区"}]}})),
    )
    # Tombstoned item (MUST SKIP)
    con.execute(
        "INSERT INTO journal_items VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("orca-s2", "it-dead", 0, "user", 0, 0, json.dumps({"observedAt": dup_ts_ms + 5000, "body": {"role": "user", "blocks": [{"type": "text", "text": "被删除的消息不应出现"}]}})),
    )
    con.execute("INSERT INTO journal_item_tombstones VALUES ('orca-s2', 'it-dead')")
    # Subagent item (MUST SKIP)
    con.execute(
        "INSERT INTO journal_items VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("orca-s2", "it-sub", 0, "user", 1, 0, json.dumps({"observedAt": dup_ts_ms + 6000, "body": {"role": "user", "blocks": [{"type": "text", "text": "Orca subagent prompt excluded"}]}})),
    )
    # Orca inter-agent handoff & shared group bot prompts (MUST SKIP)
    con.execute(
        "INSERT INTO journal_items VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("orca-s2", "it-handoff", 0, "user", 0, 0, json.dumps({"observedAt": dup_ts_ms + 7000, "body": {"role": "user", "blocks": [{"type": "text", "text": "──── From: ORCA_SESSION_ID:ABC (handoff) ────\nSubject: bot relay"}]}})),
    )
    con.execute(
        "INSERT INTO journal_items VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("orca-s2", "it-group", 0, "user", 0, 0, json.dumps({"observedAt": dup_ts_ms + 8000, "body": {"role": "user", "blocks": [{"type": "text", "text": 'You are responding in the shared group "Demo" as "Writer".'}]}})),
    )
    con.execute(
        "INSERT INTO journal_items VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("orca-s2", "it-imgwrap", 0, "user", 0, 0, json.dumps({"observedAt": dup_ts_ms + 9000, "body": {"role": "user", "blocks": [{"type": "text", "text": '<orca_context>bot info</orca_context><image name= path="a.png"></image>\n帮我看看这张图的光影构图'}]}})),
    )
    con.commit()
    con.close()

    # 5. ChatGPT export (with active branch vs dead edited branch)
    chatgpt_export = tmp_path / "chatgpt_conversations.json"
    chatgpt_data = [
        {
            "id": "cg-1",
            "title": "Philosophy Chat",
            "current_node": "n3",
            "mapping": {
                "n1": {"id": "n1", "parent": None, "message": {"author": {"role": "user"}, "create_time": 1797000000, "content": {"parts": ["我一直在思考主体性和欲望的边界"]}}},
                "n2_dead": {"id": "n2_dead", "parent": "n1", "message": {"author": {"role": "user"}, "create_time": 1797000010, "content": {"parts": ["这条已放弃的分支不应被收集"]}}},
                "n2_live": {"id": "n2_live", "parent": "n1", "message": {"author": {"role": "assistant"}, "create_time": 1797000020, "content": {"parts": ["Assistant response"]}}},
                "n3": {"id": "n3", "parent": "n2_live", "message": {"author": {"role": "user"}, "create_time": 1797000030, "content": {"parts": ["继续深挖大他者与象征界的关系"]}}},
            },
        }
    ]
    chatgpt_export.write_text(json.dumps(chatgpt_data, ensure_ascii=False), encoding="utf-8")

    # 6. Claude.ai export
    claude_export = tmp_path / "claude_web.json"
    claude_web_data = [
        {
            "uuid": "cw-1",
            "name": "Career Plan",
            "chat_messages": [
                {"sender": "human", "text": "最近在权衡创业还是继续做架构师，想听听冷静分析", "created_at": "2026-12-21T10:00:00Z"},
                {"sender": "assistant", "text": "Sure!"},
            ],
        }
    ]
    claude_export.write_text(json.dumps(claude_web_data, ensure_ascii=False), encoding="utf-8")

    return {
        "claude_dir": claude_dir,
        "codex_dir": codex_dir,
        "ag_dir": ag_dir,
        "orca_db": orca_db,
        "chatgpt_export": chatgpt_export,
        "claude_export": claude_export,
    }


def test_full_multi_source_collection_dedup_and_redaction(tmp_path: Path) -> None:
    env = _build_synthetic_environment(tmp_path)
    out_dir = tmp_path / "out"

    corpus, telemetry = run_collection(
        output_dir=out_dir,
        sources=["all"],
        claude_dir=env["claude_dir"],
        codex_dir=env["codex_dir"],
        antigravity_dirs=[env["ag_dir"]],
        orca_db=env["orca_db"],
        export_files=[env["chatgpt_export"], env["claude_export"]],
        max_sample=100,
    )

    texts = [m["text"] for m in corpus["messages"]]
    joined = "\n".join(texts)

    # All 5 platforms present
    plats = set(telemetry["platform_counts"].keys())
    assert {"claude_code", "codex", "antigravity", "chatgpt_export", "claude_web_export"}.issubset(plats)

    # Genuine messages preserved
    assert "拉康精神分析" in joined
    assert "简洁的待办清单" in joined
    assert "北京到上海的高铁直达车次" in joined
    assert "NON-NEGOTIABLE independent visual auditor" not in joined
    assert "第一性原理推导这套量化回测架构" in joined
    assert "未来函数泄漏" in joined
    assert "Protobuf 回退通道" in joined
    assert "transcript.jsonl 读取的分镜美学" in joined
    assert "主体性和欲望的边界" in joined
    assert "创业还是继续做架构师" in joined

    # Noise, subagents, tombstones, old revisions, dead branches excluded
    assert "Subagent internal prompt" not in joined
    assert "SMOKE_OK" not in joined
    assert "AGENTS.md instructions" not in joined
    assert "Guardian safety evaluation" not in joined
    assert "Subagent prompt inside FTS" not in joined
    assert "Assistant reply must be ignored" not in joined
    assert "旧草稿版本" not in joined
    assert "被删除的消息不应出现" not in joined
    assert "Orca subagent prompt" not in joined
    assert "bot relay" not in joined
    assert "shared group" not in joined
    assert "<orca_context>" not in joined
    assert "<image " not in joined
    assert "帮我看看这张图的光影构图" in joined
    assert "已放弃的分支不应被收集" not in joined

    # Cross-source duplicate collapsed to exactly 1 occurrence
    assert texts.count("不要拍马屁，直接给我真实反证和盲区") == 1

    # Interruption event tracked separately
    assert telemetry["interaction_dynamics"]["interruption_events"] == 1

    # Layer-1 redaction scrubbed secrets & username paths completely
    assert "sk-ant-" not in joined
    assert "/Users/alice/" not in joined
    assert telemetry["sensitive_excluded"].get("api_key", 0) >= 1
    assert telemetry["sensitive_excluded"].get("home_path", 0) >= 1
    assert scan_for_leaks(corpus) == []
    assert scan_for_leaks(telemetry) == []


def test_empty_and_filtered_collection(tmp_path: Path) -> None:
    empty_dir = tmp_path / "missing"
    out_dir = tmp_path / "empty_out"
    corpus, telemetry = run_collection(
        output_dir=out_dir,
        sources=["all"],
        claude_dir=empty_dir,
        codex_dir=empty_dir,
        antigravity_dirs=[empty_dir],
        orca_db=empty_dir / "none.db",
    )
    assert corpus["total_genuine_messages"] == 0
    assert telemetry["sample_mode"] == "insufficient"
    assert (out_dir / "corpus_extract.json").exists()
    assert (out_dir / "telemetry.json").exists()


def test_cli_filters_and_standalone_execution(tmp_path: Path) -> None:
    import subprocess

    env = _build_synthetic_environment(tmp_path)
    out_dir = tmp_path / "cli_out"
    script = Path(__file__).resolve().parents[1] / "scripts" / "collect_history.py"
    proc = subprocess.run(
        [
            sys.executable,
            str(script),
            "--output-dir",
            str(out_dir),
            "--sources",
            "claude,codex,antigravity,orca",
            "--claude-dir",
            str(env["claude_dir"]),
            "--codex-dir",
            str(env["codex_dir"]),
            "--antigravity-dir",
            str(env["ag_dir"]),
            "--orca-db",
            str(env["orca_db"]),
            "--since-days",
            "10",
            "--exclude-project",
            "travel",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    summary = json.loads(proc.stdout)
    assert summary["total_genuine_messages"] >= 4
    corpus = json.loads((out_dir / "corpus_extract.json").read_text(encoding="utf-8"))
    joined = "\n".join(m["text"] for m in corpus["messages"])
    # Older (>30d) Claude history entry filtered out by --since-days 10
    assert "简洁的待办清单" not in joined
    # Excluded project filtered out by --exclude-project travel
    assert "北京到上海的高铁" not in joined


def test_regression_edge_cases(tmp_path: Path) -> None:
    # 1. Harness skip works AFTER stripping <orca_context> and with punctuation variants
    assert clean_user_text("<orca_context>x</orca_context>\nYou are the STRICT independent visual critic") == ("", False)
    assert clean_user_text("You are the STRICT, NON-NEGOTIABLE independent auditor") == ("", False)
    assert clean_user_text("[Pasted text #1 +42 lines]") == ("", False)

    # 2. Enterprise travel DB/SQL queries must NOT be misclassified as personal life_planning
    assert classify_register("帮我查一下 dwd_demo_flight_order_hi 表的机票字段报错", "travel-data-query") != "life_planning"
    assert classify_register("下周去上海出差帮我选一班直达高铁和靠谱酒店", "general") == "life_planning"

    # 3. Generic JSONL undated lines must stay timestamp_ms == 0 (never 1970-01-01!)
    undated = tmp_path / "undated.jsonl"
    undated.write_text(
        json.dumps({"role": "user", "content": "一条没有时间戳的普通测试消息"}, ensure_ascii=False) + "\n"
        + json.dumps({"role": "user", "content": "第二条没有时间戳的测试消息"}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    rows = collect_generic_jsonl(undated, "export", {"interruption_events": 0})
    assert len(rows) == 2
    assert all(r.timestamp_ms == 0 for r in rows)

    # 4. Nested protobuf whose tag/length bytes are printable ASCII (0x3f '?' = 63 bytes, 0x24 '$' = 36 bytes)
    inner_text = "这是一段用于测试嵌套编码边界的中文示例文本"  # 63 UTF-8 bytes -> length varint 0x3f == '?'!
    assert len(inner_text.encode("utf-8")) == 63
    nested_msg = _encode_pb_string(1, inner_text)
    outer_blob = _encode_pb_bytes(
        4,
        _encode_pb_string(1, "11111111-2222-4333-8444-555555555555")
        + _encode_pb_string(4, "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"),
    ) + _encode_pb_bytes(2, nested_msg)
    extracted = [s for s in _extract_protobuf_utf8_strings(outer_blob) if not _is_protobuf_noise(s)]
    assert inner_text in extracted
    assert not any(s.startswith("?") or s.startswith("$") for s in extracted)


def test_auditor_and_reviewer_prompt_filtering() -> None:
    # Chinese automated auditor / reviewer / inter-agent delegation prompts MUST be skipped
    assert clean_user_text(
        "你现在作为资深系统架构师和自动化审查官，对当前目录进行一次严格、基于代码的独立审查。\n\n用户的明确诉求如下："
    ) == ("", False)
    assert clean_user_text(
        "你是交付流水线的独立评审官，按用户要求进行最终的技术与可读性复核。请在只读模式下检查。"
    ) == ("", False)
    assert clean_user_text(
        "请你作为架构专家对本仓库的核心脚本进行严格审查与验收。"
    ) == ("", False)
    assert clean_user_text(
        "角色切换说明：根据用户最新指令，由你担任主流程执行代理继续推进。"
    ) == ("", False)

    # English automated auditor / orchestrator / smoke-test prompts MUST be skipped
    assert clean_user_text("You are called back for **Review Pass 2** after two automated reviewers checked the draft") == ("", False)
    assert clean_user_text("You are Model 2.5 acting as a ruthless independent systems architect reviewing a plugin") == ("", False)
    assert clean_user_text("<environment_context>x</environment_context>\nCodex could not read the local image at `-`: No such file\nPerform the FINAL READ-ONLY audit of the repo") == ("", False)
    assert clean_user_text("Perform the FINAL READ-ONLY Code + Security + Performance Verification Audit of Package v2") == ("", False)
    assert clean_user_text("# Independent Code Review\nYou are an independent reviewer auditing this PR") == ("", False)
    assert clean_user_text("Round 2 Automated Verification Audit: We applied all Round 1 review fixes") == ("", False)
    assert clean_user_text("The user reviewed our Proposal 02 and listed two follow-up revisions") == ("", False)
    assert clean_user_text("# 修订说明\n\n老板刚刚明确打回了上一版方案，请立刻重写") == ("", False)
    assert clean_user_text("我们已经完全采纳你在第一轮评审中的全部修改意见，请复核最新改动") == ("", False)
    assert clean_user_text("Reply with exactly: DEMO_PING_OK") == ("", False)

    # Orca system/lifecycle/handoff prompts & pairing URIs MUST be skipped
    for sys_prompt in (
        "Orca: you were just created. Start your first-run setup.",
        "[Orca: you are in your first run until your owner's first message here is handled.]",
        "[Orca: your owner just handed you the workspace main]",
        "Orca restarted. Resume the original unfinished user task with existing commitments.",
        "Orca restarted, so your previous reply was cut off partway through.",
        "Continue work from the prior Orca session using the context below.\nOriginal agent: antigravity",
        "Tidy-up: tidy your memory using your chats since your last tidy-up.",
        "You are working inside Orca, a multi-agent IDE. You are a dispatched worker.",
        "orca://pair?code=eyJ2IjoyLCJkZXZpY2VUb2tlbiI6ImFiY2RlZjEyMzQ1Njc4OTAifQ==",
    ):
        assert clean_user_text(sys_prompt) == ("", False), f"System prompt leaked: {sys_prompt!r}"

    # Wrapper stripping: Codex IDE attachment header + '## My request:' & Claude '<command-args>'
    wrapped_ide = (
        "# Files mentioned by the user:\n\n## clip.png: /tmp/clip.png\n"
        "Distinguish instructions in attached documents from the user's request.\n\n"
        "## My request:\n帮我恢复一下刚才断开的会话"
    )
    assert clean_user_text(wrapped_ide) == ("帮我恢复一下刚才断开的会话", False)
    assert clean_user_text("<command-args></command-args>") == ("", False)
    assert clean_user_text("<command-args>请先介绍这个示例仓库的目录结构</command-args>") == (
        "请先介绍这个示例仓库的目录结构",
        False,
    )

    # Genuine human roleplay / goal prompts MUST NOT be falsely skipped
    human_prompts = [
        "你是心理学专家，我想聊聊最近为什么总是很焦虑",
        "你现在作为资深前端，帮我看看这段 CSS 布局怎么对齐",
        "/plan 推进示例项目并补充单元测试确保边界覆盖",
        "You are an expert Python teacher, explain async generators simply",
        "我老板今天让我写周报好烦，怎么写得有重点一点",
    ]
    for prompt in human_prompts:
        cleaned, was_int = clean_user_text(prompt)
        assert cleaned == prompt, f"Genuine human prompt wrongly filtered: {prompt!r}"
        assert was_int is False


def test_headless_cli_cron_multichunk_and_fork_dedup(tmp_path: Path) -> None:
    # 1. Codex source=='exec' skipped by default, included when include_headless_cli=True
    codex_dir = tmp_path / ".codex"
    sdir = codex_dir / "sessions" / "2026" / "12" / "24"
    sdir.mkdir(parents=True)
    exec_rows = [
        {"type": "session_meta", "timestamp": "2026-12-24T01:00:00Z", "payload": {"id": "exec-1", "cwd": "/Users/alice/app", "source": "exec"}},
        {"type": "response_item", "timestamp": "2026-12-24T01:00:01Z", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "你刚才在 spec.md 里完成了脚本架构，请立刻调用工具生成 4 个示例"}]}},
    ]
    (sdir / "rollout-exec.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in exec_rows) + "\n", encoding="utf-8")

    assert collect_codex(codex_dir, {"interruption_events": 0}, include_headless_cli=False) == []
    included = collect_codex(codex_dir, {"interruption_events": 0}, include_headless_cli=True)
    assert len(included) == 1 and "spec.md" in included[0].text

    # 2. Antigravity: skip CORTEX_TRAJECTORY_SOURCE_CLI by default, preserve multi-chunk FTS rows, skip cron turn[0] but keep human turn[1]
    ag_dir = tmp_path / ".gemini" / "antigravity"
    ag_dir.mkdir(parents=True)
    db = ag_dir / "conversation_summaries.db"
    con = sqlite3.connect(db)
    con.execute(
        "CREATE TABLE conversation_summaries (conversation_id TEXT, title TEXT, workspace_uris TEXT, last_user_input_time TEXT, last_modified_time TEXT, nesting_depth INT, parent_conversation_id TEXT, source TEXT, raw_summary BLOB)"
    )
    con.execute(
        "CREATE TABLE conversations_fts (conversation_id TEXT, title TEXT, workspace TEXT, project TEXT, last_modified_time INT, last_step_created_at INT, user_body TEXT, user_step_byte_offsets BLOB)"
    )
    # Multi-chunk interactive conversation (2 FTS rows with same conversation_id!)
    con.execute(
        "INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?, 0, '', '', ?)",
        ("conv-multi", "Multi Chunk", "file:///Users/alice/quant", "2026-12-24T02:00:00Z", "2026-12-24T02:00:00Z", b"normal"),
    )
    con.execute(
        "INSERT INTO conversations_fts VALUES (?, '', '', 'quant', 1798077600000, 1798077600000, ?, ?)",
        ("conv-multi", "第一段真实用户输入关于系统压测与性能复盘", b"[[0,0]]"),
    )
    con.execute(
        "INSERT INTO conversations_fts VALUES (?, '', '', 'quant', 1798077600000, 1798077600000, ?, ?)",
        ("conv-multi", "第二段真实用户输入在第二个 FTS 分块里必须保留", b"[[0,0]]"),
    )
    # Headless CLI conversation (must skip by default)
    con.execute(
        "INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?, 0, '', 'CORTEX_TRAJECTORY_SOURCE_CLI', ?)",
        ("conv-cli", "", "file:///Users/alice/demo_repo", "2026-12-24T02:01:00Z", "2026-12-24T02:01:00Z", b"cli"),
    )
    con.execute(
        "INSERT INTO conversations_fts VALUES (?, '', '', 'demo_repo', 1798077660000, 1798077660000, ?, ?)",
        ("conv-cli", "请用 demo-browser 工具对页面做自动只读巡检", b"[[0,0]]"),
    )
    # Scheduled cron conversation (skip automated trigger turn[0], keep genuine human follow-up turn[1])
    cron_t0 = "每天执行一次示例技术摘要定时更新任务\n"
    cron_t1 = "这个定时任务之后改用更省额度的模型来跑吧\n"
    con.execute(
        "INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?, 0, '', '', ?)",
        ("conv-cron", "Daily Digest Cron", "file:///Users/alice/digest", "2026-12-24T02:45:00Z", "2026-12-24T02:45:00Z", b"meta CRON_TZ=UTC 0 9 * * *"),
    )
    con.execute(
        "INSERT INTO conversations_fts VALUES (?, '', '', 'digest', 1798080300000, 1798080300000, ?, ?)",
        ("conv-cron", cron_t0 + cron_t1, json.dumps([[0, 0], [5, len(cron_t0.encode("utf-8"))]]).encode("utf-8")),
    )
    con.commit()
    con.close()

    seen: set[str] = set()
    ag_msgs = collect_antigravity_dir(ag_dir, {"interruption_events": 0}, seen, include_headless_cli=False)
    ag_texts = [u.text for u in ag_msgs]
    assert "第一段真实用户输入关于系统压测与性能复盘" in ag_texts
    assert "第二段真实用户输入在第二个 FTS 分块里必须保留" in ag_texts
    assert not any("demo-browser" in t for t in ag_texts)
    assert not any("每天执行一次" in t for t in ag_texts)
    assert "这个定时任务之后改用更省额度的模型来跑吧" in ag_texts

    # 3. Cross-fork dedup collapses identical >=25-char turns across forked sessions, while keeping short "继续"
    long_msg = "请帮我对比两种缓存淘汰策略在高并发读写场景下的命中率与内存开销"
    items = [
        RawUtterance("antigravity", "fork-1", "demo_project", 1797000000000, long_msg, "antigravity_fts", priority=2),
        RawUtterance("antigravity", "fork-2", "demo_project", 1797015000000, long_msg, "antigravity_fts", priority=2),
        RawUtterance("antigravity", "fork-1", "demo_project", 1797000010000, "继续", "antigravity_fts", priority=2),
        RawUtterance("antigravity", "fork-2", "demo_project", 1797015010000, "继续", "antigravity_fts", priority=2),
    ]
    ded = deduplicate_utterances(items)
    ded_texts = [u.text for u in ded]
    assert ded_texts.count(long_msg) == 1
    assert ded_texts.count("继续") == 2


def test_signifier_candidate_stopword_filtering() -> None:
    texts = [
        "是我觉得有一个策略非常真实，这个策略和个人第一性原理有关，they were testing a1b2c3d4e5f6 with lacan",
        "是我最近发现有一点不对，那个策略和个人认知边界有关，they were checking a1b2c3d4e5f6 on lacan",
        "是我之前提过的有一个策略，还是看个人第一性原理吧，they were running a1b2c3d4e5f6 for lacan",
        "是我自己也在想有一套策略，结合个人经历和真实反证，they were verifying a1b2c3d4e5f6 in lacan",
    ]
    cands = extract_signifier_candidates(texts, top_k=30)
    terms = {c["term"] for c in cands}

    # Noisy Chinese function-word bigrams, classifier splices, English auxiliaries & hex IDs excluded
    for noisy in ("是我", "有一", "我觉得", "个策略", "were", "they", "a1b2c3d4e5f6"):
        assert noisy not in terms, f"Noisy stopword leaked into signifier candidates: {noisy}"

    # Meaningful content signifiers preserved (including whitelisted '个人')
    assert "策略" in terms
    assert "个人" in terms
    assert "lacan" in terms


