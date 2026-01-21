import requests

# Test API validasi kode akses
url = "http://localhost:8000/api/validate-kode/"
data = {
    "kode_akses": "TEST123",
    "peserta_id": 2  # Ganti dengan peserta_id dari response sebelumnya
}

response = requests.post(url, json=data)
print("Status Code:", response.status_code)
print("Response:", response.json())