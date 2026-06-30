import hashlib
import hmac
import secrets


# პაროლის ჰეშირების ალგორითმის პარამეტრები
SCHEME = "pbkdf2_sha256"
ITERATIONS = 600_000
SALT_BYTES = 16
MIN_PASSWORD_LENGTH = 8


# ამოწმებს, აკმაყოფილებს თუ არა ახალი პაროლი მინიმალურ მოთხოვნას
def password_policy_error(password):
    if not isinstance(password, str) or not password:
        return "Password must be a non-empty string."
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
    return ""


# არასწორი პაროლის შემთხვევაში აბრუნებს ერთიან შეცდომას ყველა შექმნის გზისთვის
def validate_password(password):
    error = password_policy_error(password)
    if error:
        raise ValueError(error)


# ქმნის პაროლის შემთხვევითი მარილით დაცულ ჰეშს
def hash_password(password):
    validate_password(password)

    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS,
    )
    return f"{SCHEME}${ITERATIONS}${salt.hex()}${digest.hex()}"


# ამოწმებს და ნაწილებად შლის შენახულ ჰეშს
def _parse_password_hash(encoded_password):
    if not isinstance(encoded_password, str):
        raise ValueError("Invalid password hash.")

    scheme, iterations_text, salt_hex, digest_hex = encoded_password.split("$")
    if scheme != SCHEME:
        raise ValueError("Unsupported password hash scheme.")

    iterations = int(iterations_text)
    if iterations != ITERATIONS:
        raise ValueError("Invalid password hash work factor.")

    salt = bytes.fromhex(salt_hex)
    expected_digest = bytes.fromhex(digest_hex)
    if len(salt) < SALT_BYTES or len(expected_digest) != hashlib.sha256().digest_size:
        raise ValueError("Invalid password hash data.")

    return iterations, salt, expected_digest


# ადგენს, არის თუ არა მნიშვნელობა მხარდაჭერილი ფორმატის ჰეში
def is_password_hash(value):
    try:
        _parse_password_hash(value)
        return True
    except (TypeError, ValueError):
        return False


# უსაფრთხოდ ადარებს შეყვანილ პაროლს შენახულ ჰეშთან
def verify_password(password, encoded_password):
    try:
        iterations, salt, expected_digest = _parse_password_hash(encoded_password)
    except (TypeError, ValueError):
        return False

    candidate_digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(candidate_digest, expected_digest)
