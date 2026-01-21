import asyncio
import subprocess
import requests
import json
import os 
import sys 
from datetime import datetime 
from pathlib import Path 
from telegram import update 
from telegram.ext import Application, CommandHandler, ContextTypes

# ==================== LOAD CONFIG ====================
def load_config():
    """Load configuration from config.json or environment variables"""
    config_file = Path("config.json")
    
    # Jika config.json ada, load dari sana
    if config_file.exists():
        try:
            with open(config_file, "r") as f:
                config = json.load(f)
            print("✅ Config loaded from config.json")
            return config
        except json.JSONDecodeError:
            print("❌ config.json corrupt, using defaults")
    
    # Fallback ke environment variables
    config = {
        "telegram_token": os.getenv("TELEGRAM_TOKEN", ""),
        "admin_id": os.getenv("TELEGRAM_ADMIN_ID", ""),
        "django_path": os.getenv("DJANGO_PATH", r"C:\Users\putri\ujian_platform\manage.py"),
        "ngrok_path": os.getenv("NGROK_PATH", r"C:\Users\putri\Downloads\ngrok-v3-stable-windows-amd64\ngrok.exe"),
        "allowed_users": []
    }
    
    # Jika token kosong, minta input
    if not config["telegram_token"]:
        print("\n" + "="*50)
        print("🤖 SERVER CONTROL BOT SETUP")
        print("="*50)
        config["telegram_token"] = input("Masukkan Telegram Bot Token: ").strip()
        config["admin_id"] = input("Masukkan Admin ID (5250495855): ").strip() or "5250495855"
        
        # Simpan ke config.json untuk下次
        with open(config_file, "w") as f:
            json.dump(config, f, indent=2)
        print("✅ Config saved to config.json")
    
    return config

# Load configuration
CONFIG = load_config()

# Assign to variables
TELEGRAM_TOKEN = CONFIG["telegram_token"]
TELEGRAM_ADMIN_ID = CONFIG["admin_id"]
DJANGO_MANAGE_PATH = CONFIG["django_path"]
NGROK_PATH = CONFIG["ngrok_path"]
ALLOWED_USERS = CONFIG.get("allowed_users", [])

# Add admin to allowed users if not already
if TELEGRAM_ADMIN_ID not in ALLOWED_USERS:
    ALLOWED_USERS.append(TELEGRAM_ADMIN_ID)

# ==================== GLOBAL STATE ====================
class ServerState:
    """Manage server state globally"""
    def __init__(self):
        self.ngrok_url = None
        self.django_process = None
        self.ngrok_process = None
        self.active_users = set()
        self.start_time = datetime.now()
        self.log_file = "server_control.log"
    
    def add_user(self, user_id):
        """Add user to active list"""
        self.active_users.add(user_id)
    
    def log(self, action, user_name=""):
        """Log activity"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_msg = f"[{timestamp}] {user_name}: {action}\n"
        print(f"📝 {log_msg.strip()}")
        
        # Save to file
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(log_msg)

state = ServerState()

# ==================== SECURITY CHECKS ====================
def is_authorized(update: Update):
    """Check if user is authorized"""
    user_id = str(update.effective_user.id)
    return user_id in ALLOWED_USERS

def admin_only(func):
    """Decorator for admin-only commands"""
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if str(update.effective_user.id) != TELEGRAM_ADMIN_ID:
            await update.message.reply_text("⛔ Perintah ini hanya untuk Admin!")
            return
        return await func(update, context)
    return wrapper

# ==================== SYSTEM UTILITIES ====================
def check_django_running():
    """Check if Django server is running"""
    try:
        response = requests.get("http://localhost:8000", timeout=2)
        return response.status_code == 200
    except:
        return False

def check_ngrok_running():
    """Check if Ngrok is running and get URL"""
    try:
        response = requests.get("http://localhost:4040/api/tunnels", timeout=2)
        data = response.json()
        if data['tunnels']:
            return data['tunnels'][0]['public_url']
        return None
    except:
        return None

def kill_processes():
    """Kill Django and Ngrok processes"""
    try:
        # Kill Django
        if state.django_process:
            state.django_process.terminate()
            state.django_process = None
        
        # Kill Ngrok
        if state.ngrok_process:
            state.ngrok_process.terminate()
            state.ngrok_process = None
        
        # Force kill on Windows
        subprocess.run(["taskkill", "/f", "/im", "python.exe"], 
                      shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["taskkill", "/f", "/im", "ngrok.exe"], 
                      shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except:
        return False

# ==================== BOT COMMANDS ====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command - Welcome message"""
    user = update.effective_user
    state.add_user(user.id)
    
    if not is_authorized(update):
        await update.message.reply_text(
            "🔒 Maaf, kamu belum terdaftar sebagai pengguna.\n"
            "Hubungi admin untuk mendapatkan akses."
        )
        return
    
    welcome_msg = f"""
    👋 Halo {user.first_name}!
    
    🤖 *SERVER CONTROL BOT v3.0*
    
    {'👑 **PERINTAH ADMIN:**' if str(user.id) == TELEGRAM_ADMIN_ID else '👤 **PERINTAH USER:**'}
    
    🔧 /start - Tampilkan menu ini
    🔧 /help - Bantuan penggunaan
    
    {'🚀 /live - Hidupkan server & tunnel' if str(user.id) == TELEGRAM_ADMIN_ID else '🔗 /link - Dapatkan link akses'}
    📊 /status - Cek status sistem
    ℹ️ /info - Info sistem
    
    ⏰ *Waktu:* {datetime.now().strftime("%H:%M")}
    👥 *User aktif:* {len(state.active_users)}
    """
    
    await update.message.reply_text(welcome_msg, parse_mode="Markdown")
    state.log(f"User {user.first_name} started bot", user.first_name)

@admin_only
async def live(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Activate everything: Django + Ngrok"""
    user = update.effective_user
    await update.message.reply_text("🚀 **Menyalakan sistem...**\nMohon tunggu 10-15 detik...")
    
    # Kill existing processes first
    kill_processes()
    await asyncio.sleep(2)
    
    # 1. Start Django Server
    try:
        state.django_process = subprocess.Popen(
            ["python", DJANGO_MANAGE_PATH, "runserver", "0.0.0.0:8000"],
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        state.log(f"Started Django server", user.first_name)
    except Exception as e:
        await update.message.reply_text(f"❌ Gagal menjalankan Django: {e}")
        return
    
    await asyncio.sleep(3)
    
    # 2. Start Ngrok Tunnel
    try:
        state.ngrok_process = subprocess.Popen(
            [NGROK_PATH, "http", "8000", "--region", "ap"],
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        state.log(f"Started Ngrok tunnel", user.first_name)
    except Exception as e:
        await update.message.reply_text(f"⚠️ Django hidup, tapi Ngrok gagal: {e}")
    
    await asyncio.sleep(5)
    
    # 3. Get Ngrok URL
    state.ngrok_url = check_ngrok_running()
    
    if state.ngrok_url:
        success_msg = f"""
        ✅ **SISTEM SIAP DIGUNAKAN!** 🎉
        
        🌐 *Link Publik:*
        `{state.ngrok_url}`
        
        🖥️ *Link Lokal:*
        • `http://localhost:8000`
        • `http://putrialmafebriyanti:8000`
        
        📱 *Untuk HP:*
        Buka browser, ketik:
        `{state.ngrok_url}`
        
        ⏰ *Aktif sejak:* {datetime.now().strftime("%H:%M:%S")}
        
        🔗 *Bagikan link ke peserta ujian!*
        """
        await update.message.reply_text(success_msg, parse_mode="Markdown")
        state.log(f"System LIVE - URL: {state.ngrok_url}", user.first_name)
    else:
        await update.message.reply_text(
            "⚠️ Django server hidup, tapi Ngrok masih loading...\n"
            "Coba /link dalam 30 detik lagi.\n"
            "Atau /status untuk cek progres."
        )

async def get_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get access link"""
    if not is_authorized(update):
        await update.message.reply_text("⛔ Akses ditolak!")
        return
    
    user = update.effective_user
    state.add_user(user.id)
    
    if state.ngrok_url:
        # Update URL in case it changed
        state.ngrok_url = check_ngrok_running() or state.ngrok_url
        
        message = f"""
        🔗 **LINK AKSES UJIAN**
        
        🌐 *URL Publik:*
        {state.ngrok_url}
        
        📍 *Alternatif Lokal:*
        • PC: http://localhost:8000
        • HP/PC Lain: http://putrialmafebriyanti:8000
        
        ⚠️ *Catatan:*
        1. Buka di browser (Chrome/Firefox)
        2. Login dengan akun yang diberikan
        3. Link hanya aktif saat server menyala
        4. Jika error, minta link baru ke admin
        
        🕐 *Generated:* {datetime.now().strftime("%H:%M:%S")}
        """
        await update.message.reply_text(message, parse_mode="Markdown")
        state.log(f"Sent link to {user.first_name}", user.first_name)
    else:
        await update.message.reply_text(
            "❌ Server belum aktif!\n"
            "Admin harus menyalakan sistem terlebih dahulu.\n"
            "Ketik /status untuk cek keadaan."
        )

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Check system status"""
    if not is_authorized(update):
        await update.message.reply_text("⛔ Akses ditolak!")
        return
    
    django_status = "✅ Menyala" if check_django_running() else "❌ Mati"
    ngrok_status = "✅ Menyala" if check_ngrok_running() else "❌ Mati"
    current_url = state.ngrok_url or "Tidak ada"
    
    uptime = datetime.now() - state.start_time
    hours, remainder = divmod(int(uptime.total_seconds()), 3600)
    minutes, seconds = divmod(remainder, 60)
    
    status_msg = f"""
    📊 **STATUS SISTEM**
    
    ⏰ *Waktu Server:* {datetime.now().strftime("%H:%M:%S")}
    ⏱️ *Uptime:* {hours} jam {minutes} menit
    
    🖥️ *Django Server:* {django_status}
    🌐 *Ngrok Tunnel:* {ngrok_status}
    
    🔗 *URL Publik:* `{current_url}`
    
    👥 *Pengguna Aktif:* {len(state.active_users)}
    🚀 *Permintaan:* {len(state.active_users) * 2}
    
    💡 *Status:* {'Siap digunakan!' if django_status.startswith('✅') and ngrok_status.startswith('✅') else 'Perlu penyalaan'}
    """
    
    await update.message.reply_text(status_msg, parse_mode="Markdown")
    state.log(f"Checked status", update.effective_user.first_name)

@admin_only
async def shutdown(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Shutdown everything"""
    user = update.effective_user
    kill_processes()
    state.ngrok_url = None
    
    await update.message.reply_text(
        "🛑 **SEMUA SISTEM DIMATIKAN!**\n\n"
        "• Django server: ❌\n"
        "• Ngrok tunnel: ❌\n"
        "• Link publik: Dinonaktifkan\n\n"
        "Ketik /live untuk menyalakan kembali."
    )
    state.log(f"Shutdown all systems", user.first_name)

async def info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """System information"""
    info_msg = f"""
    ℹ️ **INFORMASI SISTEM**
    
    🤖 *Nama:* Server Control Bot
    📦 *Versi:* 3.0 (Secure Edition)
    
    🖥️ *Platform:* Windows
    🐍 *Python:* {sys.version.split()[0]}
    
    📁 *Django Path:* {DJANGO_MANAGE_PATH}
    🔌 *Ngrok Path:* {NGROK_PATH}
    
    👑 *Admin:* {TELEGRAM_ADMIN_ID}
    👥 *User Terdaftar:* {len(ALLOWED_USERS)}
    
    📅 *Dibuat:* December 2025
    🎯 *Tujuan:* Remote control server ujian
    
    ⚠️ *Perhatian:* 
    - Hanya untuk keperluan testing
    - Jangan bagikan token bot
    - Backup data penting
    """
    await update.message.reply_text(info_msg, parse_mode="Markdown")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Help command"""
    help_text = """
    🆘 **BANTUAN PENGGUNAAN**
    
    👑 *UNTUK ADMIN:*
    1. /live - Hidupkan server & tunnel
    2. /link - Dapatkan link (setelah live)
    3. /status - Cek status sistem
    4. /shutdown - Matikan semua
    
    👤 *UNTUK PESERTA:*
    1. /start - Mulai bot
    2. /link - Dapatkan link akses
    3. /status - Cek server hidup/mati
    
    🔧 *TROUBLESHOOTING:*
    • Link tidak bekerja? → Coba /link baru
    • Server mati? → Hubungi admin
    • Error 404? → Admin harus /live
    
    📞 *SUPPORT:*
    Hubungi admin jika ada masalah teknis.
    
    ⚠️ *KEAMANAN:*
    • Jangan bagikan link ke publik
    • Hanya untuk peserta terdaftar
    • Laporkan aktivitas mencurigakan
    """
    await update.message.reply_text(help_text, parse_mode="Markdown")

@admin_only
async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Broadcast link to all active users"""
    if not state.ngrok_url:
        await update.message.reply_text("❌ Belum ada link untuk dibroadcast!")
        return
    
    user = update.effective_user
    count = 0
    
    await update.message.reply_text("📢 Mengirim broadcast ke semua user...")
    
    for user_id in state.active_users:
        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=f"📢 **UPDATE LINK UJIAN**\n\n"
                     f"Link akses terbaru:\n{state.ngrok_url}\n\n"
                     f"Silakan gunakan link ini untuk mengakses platform ujian.\n"
                     f"⏰ {datetime.now().strftime('%H:%M')}"
            )
            count += 1
            await asyncio.sleep(0.3)  # Avoid rate limiting
        except Exception as e:
            continue
    
    await update.message.reply_text(f"✅ Broadcast berhasil! Terkirim ke {count} user.")
    state.log(f"Broadcast sent to {count} users", user.first_name)

# ==================== MAIN ====================
def main():
    """Main function to run the bot"""
    print("\n" + "="*60)
    print("🔥 SERVER CONTROL BOT v3.0 - SECURE EDITION")
    print("="*60)
    
    # Security warning
    print("\n⚠️  **PERINGATAN KEAMANAN:**")
    print("• Token bot adalah RAHASIA!")
    print("• Jangan bagikan config.json ke siapa pun")
    print("• Hanya admin yang bisa kontrol server\n")
    
    # Check if token exists
    if not TELEGRAM_TOKEN:
        print("❌ Token bot tidak ditemukan!")
        print("Isi config.json atau set TELEGRAM_TOKEN environment variable")
        return
    
    # Check if paths exist
    if not Path(DJANGO_MANAGE_PATH).exists():
        print(f"❌ File Django tidak ditemukan: {DJANGO_MANAGE_PATH}")
        print("Periksa path di config.json")
        return
    
    if not Path(NGROK_PATH).exists():
        print(f"⚠️  File Ngrok tidak ditemukan: {NGROK_PATH}")
        print("Ngrok features mungkin tidak bekerja\n")
    
    print("✅ Konfigurasi valid")
    print(f"👑 Admin ID: {TELEGRAM_ADMIN_ID}")
    print(f"👥 Allowed users: {len(ALLOWED_USERS)}")
    print(f"📁 Django path: {DJANGO_MANAGE_PATH}")
    print("\n" + "="*60)
    print("🤖 Memulai bot...")
    print("📱 Buka Telegram dan cari bot Anda")
    print("⚡ Ketik /start untuk memulai")
    print("🛑 Tekan Ctrl+C untuk berhenti")
    print("="*60 + "\n")
    
    # Create bot application
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    
    # Add command handlers
    commands = [
        ("start", start),
        ("help", help_cmd),
        ("live", live),
        ("link", get_link),
        ("status", status),
        ("shutdown", shutdown),
        ("info", info),
        ("broadcast", broadcast),
    ]
    
    for cmd, handler in commands:
        app.add_handler(CommandHandler(cmd, handler))
    
    # Run bot
    try:
        app.run_polling()
    except Exception as e:
        print(f"❌ Error: {e}")
        print("Cek token bot dan koneksi internet")

if __name__ == "__main__":
    # Run main function
    main()