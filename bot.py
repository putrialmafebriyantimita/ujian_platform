import json  
import subprocess  
import time  
import telegram
import psutil  
from pyngrok import ngrok  
  
with open('config.json') as f:  
    config = json.load(f)  
  
TOKEN = config['telegram_token']  
ADMIN_ID = config['admin_id']  
PORT = config['server_port']  
  
bot = telegram.TeleBot(TOKEN)  
ngrok_tunnel = None  
  
def is_admin(user_id):  
    return user_id == ADMIN_ID  
  
def find_django():  
    for proc in psutil.process_iter(['pid', 'cmdline']):  
        try:  
            if proc.info['cmdline'] and 'manage.py' in ' '.join(proc.info['cmdline']):  
                return proc.info['pid']  
        except:  
            pass  
    return None  
  
@bot.message_handler(commands=['start'])  
def start(message):  
    if not is_admin(message.from_user.id):  
        bot.reply_to(message, "? Lu siapa?")  
        return  
    text = "?? **UJIAN SERVER CONTROLLER**\\n\\n**Perintah:**\\n/start_server - Hidupin Django + Dapet Link\\n/stop_server - Matiin\\n/status - Cek keadaan"  
    bot.reply_to(message, text, parse_mode='Markdown')  
  
@bot.message_handler(commands=['start_server'])  
def start_server(message):  
    if not is_admin(message.from_user.id):  
        return  
    if find_django():  
        bot.reply_to(message, "?? Server udah nyala!")  
        return  
    bot.reply_to(message, "?? Nyalain server...")  
    try:  
        subprocess.Popen(['python', 'manage.py', 'runserver', f'0.0.0.0:{PORT}'])  
        time.sleep(3)  
        global ngrok_tunnel  
        ngrok_tunnel = ngrok.connect(PORT)  
        public_url = ngrok_tunnel.public_url  
        bot.reply_to(message, f"? **SERVER READY!**\\n\\n?? **LINK:** {public_url}\\n?? **Share link ini ke teman!**", parse_mode='Markdown')  
    except Exception as e:  
        bot.reply_to(message, f"? Error: {str(e)}")  
  
@bot.message_handler(commands=['stop_server'])  
def stop_server(message):  
    if not is_admin(message.from_user.id):  
        return  
    pid = find_django()  
    if pid:  
        try:  
            proc = psutil.Process(pid)  
            proc.terminate()  
        except: pass  
    global ngrok_tunnel  
    if ngrok_tunnel:  
        ngrok.disconnect(ngrok_tunnel.public_url)  
        ngrok.kill()  
    bot.reply_to(message, "?? Server dimatikan!")  
  
@bot.message_handler(commands=['status'])  
def status(message):  
    if not is_admin(message.from_user.id):  
        return  
    pid = find_django()  
    if pid:  
        bot.reply_to(message, f"?? Server jalan (PID: {pid})")  
    else:  
        bot.reply_to(message, "?? Server mati")  
  
print("?? Bot siap! Kirim /start di Telegram")  
bot.polling()  
