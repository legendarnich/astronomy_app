import secrets
import hashlib
import hmac

ITERS = 600_000
ALGORITHM = "sha256"


def hash_password(password):
    salt = secrets.token_bytes(16)
    hash_ = hashlib.pbkdf2_hmac(ALGORITHM, password.encode("utf-8"), salt, ITERS)
    salt_hex = salt.hex()
    hash_hex = hash_.hex()

    return f"{ALGORITHM}${ITERS}${salt_hex}${hash_hex}"




def verify_password(password, stored):
    alg, iters, salt_hex, hash_hex = stored.split("$")
    iters = int(iters)
    salt = bytes.fromhex(salt_hex)
    hash_ = bytes.fromhex(hash_hex)
    new_hash = hashlib.pbkdf2_hmac(alg, password.encode("utf-8"), salt, iters)

    return hmac.compare_digest(new_hash, hash_)

if __name__ == "__main__":
    print(hash_password("qwerty123"))
    store = hash_password("qwerty123")
    print(verify_password("qwerty123", store))
    print(verify_password("124", store))
    print(verify_password(store, store))

