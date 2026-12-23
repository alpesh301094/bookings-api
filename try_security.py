from app.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

h1 = hash_password("correct-horse-battery")
h2 = hash_password("correct-horse-battery")
print(h1)
print(h1 == h2)  # False: a different salt each time
print(verify_password("correct-horse-battery", h1))  # True
print(verify_password("wrong", h1))  # False

token = create_access_token(42)
print(token)
print(decode_access_token(token))  # 42
print(decode_access_token(token[:-3] + "abc"))  # None: the signature is wrong
