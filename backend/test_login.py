import requests

res = requests.post("http://127.0.0.1:8000/login", data={
    "username": "arvin",
    "password": "1335"
})

print(res.status_code)
print(res.json())
