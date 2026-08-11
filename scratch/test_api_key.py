import requests

login_resp = requests.post("http://localhost:8030/api/v1/auth/login", json={
    "email": "testuser@civitas.org",
    "password": "password123"
})
print("LOGIN RESP:", login_resp.json())

token = login_resp.json()["access_token"]
key_resp = requests.post(
    "http://localhost:8030/api/v1/auth/api-keys",
    json={"name": "CLI Test Key", "scopes": ["read", "contribute", "review"]},
    headers={"Authorization": f"Bearer {token}"}
)
api_key = key_resp.json()["api_key"]
print("GENERATED_API_KEY:", api_key)

with open("scratch/generated_key.txt", "w") as f:
    f.write(api_key)
