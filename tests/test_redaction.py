from genius_brain.infra.redaction import REDACTED, redact, redact_data


def test_redacts_key_value_text() -> None:
    out = redact("api_key=abc123 and password: hunter2")
    assert "abc123" not in out and "hunter2" not in out


def test_passthrough() -> None:
    assert redact("hello") == "hello"
    assert redact("max_tokens=10 ok") == "max_tokens=10 ok"


def test_dict_keys_masked_nested_and_case_insensitive() -> None:
    out = redact_data({"API_KEY": "a", "db": {"Password": "b", "l": [{"secret": "c"}]}, "ok": 1})
    assert out["API_KEY"] == REDACTED and out["db"]["Password"] == REDACTED
    assert out["db"]["l"][0]["secret"] == REDACTED and out["ok"] == 1


def test_token_counts_kept_but_credentials_masked() -> None:
    out = redact_data({"max_tokens": 5, "token_spend": 3, "auth_token": "x", "access_tokens": "y"})
    assert out["max_tokens"] == 5 and out["token_spend"] == 3
    assert out["auth_token"] == REDACTED and out["access_tokens"] == REDACTED


def test_input_not_mutated() -> None:
    src = {"token": "t"}
    redact_data(src)
    assert src == {"token": "t"}
