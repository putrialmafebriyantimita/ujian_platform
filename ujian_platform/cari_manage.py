import os

# Cari dari folder ini ke atas
current = os.getcwd()
while True:
    manage_path = os.path.join(current, "manage.py")
    if os.path.exists(manage_path):
        print(f"✅ DITEMUKAN: {manage_path}")
        break
    
    parent = os.path.dirname(current)
    if parent == current:  # Udah di root
        print("❌ manage.py tidak ditemukan!")
        break
    current = parent