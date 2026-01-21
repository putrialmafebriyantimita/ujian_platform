import requests

url = "http://localhost:8000/api/login/"
data = {
    "nama": "Test",
    "pin_ujian": "123456"
    "nama" "pebri"
    "pin_ujian" "pe878779"

    
}

response = requests.post(url, json=data)
print("Status Code:", response.status_code)
print("Response:", response.json())