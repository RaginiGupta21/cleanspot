from services import privacy


def test_hash_is_stable_and_not_plaintext(tmp_db):
    t = privacy.new_token()
    assert privacy.hash_token(t) == privacy.hash_token(t)
    assert t not in privacy.hash_token(t)
    assert privacy.hash_token(t) != privacy.hash_token(privacy.new_token())


def test_salt_persisted(tmp_db):
    a = privacy.hash_token("x")
    assert privacy.hash_token("x") == a  # same salt file reused


def test_round_coord(tmp_db):
    assert privacy.round_coord(28.613912345) == 28.6139


def test_redact_pii():
    s = privacy.redact_pii("call me 98765 43210 or mail a.b@example.com please")
    assert "98765" not in s and "example.com" not in s
    assert privacy.redact_pii(None) == ""
