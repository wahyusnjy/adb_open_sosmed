import subprocess
import re
import time
from concurrent.futures import ThreadPoolExecutor # Modul untuk multithreading yang mudah

# --- Konfigurasi ---
TIKTOK_PACKAGE = "com.ss.android.ugc.trill"
LAUNCH_ACTIVITY_COMMAND = f"am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER {TIKTOK_PACKAGE}"
TARGET_PACKAGES = [TIKTOK_PACKAGE, "com.twitter.android"] # Tambahkan aplikasi lain yang sering diuji
# --------------------

# --- FUNGSI UTAMA (tanpa perubahan) ---
def run_adb_command(device_id, command_list):
    """Menjalankan perintah ADB dengan menangani error."""
    full_command = ['adb', '-s', device_id, 'shell'] + command_list
    
    try:
        result = subprocess.run(
            full_command,
            capture_output=True,
            text=True,
            check=True,
            timeout=10
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        error_message = e.stderr.strip()
        if "No such file or directory" in error_message:
            print(f"[{device_id}] ❌ ADB Error: Perintah tidak ditemukan di perangkat.")
        else:
            print(f"[{device_id}] ❌ ADB Error: {error_message}")
        return None
    except subprocess.TimeoutExpired:
        print(f"[{device_id}] ❌ Timeout: Perintah terlalu lama merespons.")
        return None
    except FileNotFoundError:
        print("❌ Error: ADB tidak ditemukan. Pastikan ADB terinstal dan ada di PATH sistem Anda.")
        exit()

def get_devices():
    """Mendapatkan daftar semua Serial Number perangkat yang terhubung."""
    try:
        output = subprocess.check_output(['adb', 'devices'], text=True).strip()
        devices = re.findall(r'^(\S+)\s+device$', output, re.MULTILINE)
        return devices
    except subprocess.CalledProcessError:
        print("❌ Gagal menjalankan 'adb devices'.")
        return []
    except FileNotFoundError:
        print("❌ Error: ADB tidak ditemukan. Pastikan ADB terinstal dan ada di PATH sistem Anda.")
        return []

def force_stop_all_targets(device_id, packages):
    """Secara paksa menghentikan aplikasi yang ditentukan dalam daftar."""
    for pkg in packages:
        print(f"[{device_id}] 🛑 Force Stop {pkg}...")
        # am force-stop tidak perlu check=True
        subprocess.run(['adb', '-s', device_id, 'shell', 'am', 'force-stop', pkg], capture_output=True, text=True, timeout=5)

# --- FUNGSI PER PERANGKAT (AKAN DIJALANKAN DALAM THREAD) ---
def configure_and_launch(device_id, package_to_launch):
    """Menghentikan aplikasi target, mengunci orientasi, dan meluncurkan aplikasi baru."""
    
    print(f"\n{'='*10} Memproses Perangkat {device_id} {'='*10}")

    # 1. SIMULASI CLEAR RECENT APPS (FORCE STOP TARGETS)
    force_stop_all_targets(device_id, TARGET_PACKAGES + [package_to_launch])
    time.sleep(1) 

    # 2. NONAKTIFKAN ROTASI OTOMATIS & SETEL ORIENTASI KE PORTRAIT
    print(f"[{device_id}] 🔒 Mengunci rotasi ke Portrait (0)...")
    run_adb_command(device_id, ['settings', 'put', 'system', 'accelerometer_rotation', '0'])
    run_adb_command(device_id, ['settings', 'put', 'system', 'user_rotation', '0'])
    time.sleep(0.5)

    # 3. VERIFIKASI PENGATURAN (Opsional)
    result_get = run_adb_command(device_id, ['settings', 'get', 'system', 'user_rotation'])
    print(f"[{device_id}] Status Rotasi: {result_get if result_get != 'null' else '0 (Default)'}")

    # 4. LUNCURKAN APLIKASI
    LAUNCH_ACTIVITY_COMMAND = f"am start -n {TIKTOK_PACKAGE}/com.ss.android.ugc.aweme.splash.SplashActivity"
    print(f"[{device_id}] 🚀 Meluncurkan {package_to_launch}...")
    launch_output = run_adb_command(device_id, LAUNCH_ACTIVITY_COMMAND.split())
    
    if launch_output and "Starting: Intent" in launch_output:
         print(f"[{device_id}] ✅ {package_to_launch} berhasil diluncurkan.")
    elif launch_output:
        print(f"[{device_id}] ⚠️ Peluncuran mungkin gagal. Output: {launch_output}")
    else:
        print(f"[{device_id}] ❌ Gagal meluncurkan {package_to_launch}.")
    
    print(f"\n{'='*10} Selesai {device_id} {'='*10}")


# --- FUNGSI MAIN (MENGGUNAKAN THREAD) ---
def main():
    """Fungsi utama untuk mengelola semua perangkat menggunakan thread."""
    print("Mencari perangkat yang terhubung...")
    devices = get_devices()
    APP_TO_LAUNCH = TIKTOK_PACKAGE # Atau ganti dengan paket lain

    if not devices:
        print("‼️ Tidak ada perangkat (ponsel atau emulator) yang terdeteksi. Pastikan USB debugging aktif.")
        return

    print(f"✅ Ditemukan {len(devices)} perangkat: {', '.join(devices)}")
    print("\n--- Memulai Proses Multithread ---")
    
    # Menggunakan ThreadPoolExecutor untuk menjalankan fungsi pada setiap perangkat
    # max_workers diatur ke jumlah perangkat yang ditemukan
    with ThreadPoolExecutor(max_workers=len(devices)) as executor:
        # Panggil configure_and_launch untuk setiap device_id
        # Setiap panggilan akan berjalan di thread terpisah secara simultan
        results = executor.map(lambda dev_id: configure_and_launch(dev_id, APP_TO_LAUNCH), devices)

    print("\n--- Semua Proses Selesai ---")

if __name__ == "__main__":
    main()