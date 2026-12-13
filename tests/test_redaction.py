from genius_brain.infra.redact import REDACTED, redact, redact_text


def test_sensitive_keys_masked_case_insensitively_and_nested() -> None:
    out = redact({"API_KEY": "a", "x-api-key": "b", "db": {"Password": "c", "items": [{"secret": "d"}]}, "ok": 1})
    assert out["API_KEY"] == out["x-api-key"] == REDACTED
    assert out["db"]["Password"] == REDACTED
    assert out["db"]["items"][0]["secret"] == REDACTED
    assert out["ok"] == 1


def test_variants_of_key_pattern() -> None:
    for key in ("apikey", "api_key", "api-key", "auth_token", "client_secret", "access_tokens"):
        assert redact({key: "v"})[key] == REDACTED


def test_token_counts_are_not_redacted() -> None:
    out = redact({"max_tokens": 1024, "tokens_spent": 5})
    assert out == {"max_tokens": 1024, "tokens_spent": 5}


def test_inline_values_masked() -> None:
    assert "abc123" not in redact_text("call with token=abc123 now")
    assert "hunter2" not in redact_text('password: "hunter2"')
    assert redact_text("max_tokens=10 is fine") == "max_tokens=10 is fine"


def test_redact_does_not_mutate_input() -> None:
    src = {"token": "t"}
    redact(src)
    assert src == {"token": "t"}
