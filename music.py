import os
import sys
import time
import curses
import subprocess
import shutil
from mutagen.mp3 import MP3

# Folder Musik Utama
MUSIC_DIR = "/sdcard/Music"
TEMP_DIR = os.path.expanduser("~")

def get_mp3_files(directory):
    """Mengambil daftar file .mp3 beserta durasinya"""
    files = []
    if os.path.exists(directory):
        sorted_files = sorted(os.listdir(directory))
        for f in sorted_files:
            if f.lower().endswith('.mp3'):
                path = os.path.join(directory, f)
                try:
                    audio = MP3(path)
                    mins, secs = divmod(int(audio.info.length), 60)
                    duration_str = f"{mins:02d}.{secs:02d}"
                    total_seconds = int(audio.info.length)
                except:
                    duration_str = "00.00"
                    total_seconds = 0
                files.append({'name': f, 'duration': duration_str, 'total_seconds': total_seconds})
    return files

def stop_music(mpv_process):
    if mpv_process:
        try:
            mpv_process.terminate()
            mpv_process.wait(timeout=0.1)
        except:
            try:
                mpv_process.kill()
            except:
                pass
    return None

def play_music(song_path):
    return subprocess.Popen(
        ['mpv', '--volume=100', '--no-video', song_path],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )

def set_android_volume(volume_level):
    android_vol = int((volume_level / 10.0) * 15)
    subprocess.run(["termux-volume", "music", str(android_vol)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def clean_filename(name):
    invalid_chars = ['<', '>', ':', '"', '/', '\\', '|', '?', '*']
    for char in invalid_chars:
        name = name.replace(char, '')
    return name.strip()

def get_input_curses(stdscr, y, x, prompt_text, width):
    """Fungsi membaca input ketikan tanpa bug"""
    stdscr.nodelay(False)
    stdscr.move(y, x)
    stdscr.clrtoeol()
    stdscr.addstr(y, x, prompt_text)
    stdscr.refresh()
    
    curses.echo()
    curses.curs_set(1)
    
    input_bytes = stdscr.getstr(y, x + len(prompt_text), width - len(prompt_text) - 3)
    
    curses.noecho()
    curses.curs_set(0)
    stdscr.nodelay(True)
    return input_bytes.decode('utf-8').strip()

def run_ytdl(stdscr, url, custom_name, start_y, width):
    """Menjalankan fungsi download yt-dlp secara utuh"""
    if not url:
        return False, ""
    
    if custom_name:
        final_name = clean_filename(custom_name) + ".mp3"
        output_template = os.path.join(TEMP_DIR, clean_filename(custom_name) + ".%(ext)s")
    else:
        final_name = None
        output_template = os.path.join(TEMP_DIR, "%(title)s.%(ext)s")

    ydl_opts = [
        'yt-dlp', '-x', '--audio-format', 'mp3', '--audio-quality', '0',
        '-o', output_template, '--no-playlist', url
    ]

    curses.def_shell_mode()
    stdscr.clear()
    stdscr.refresh()
    
    print(f"\n" * (start_y - 2))
    print("[~] Memulai proses download...")
    
    try:
        subprocess.run(ydl_opts, check=True)
    except subprocess.CalledProcessError:
        print("\n[X] Gagal mendownload. Periksa kembali koneksi atau link YT kamu.")
        time.sleep(2)
        curses.reset_prog_mode()
        return False, ""

    curses.reset_prog_mode()

    downloaded_file = None
    if custom_name:
        if os.path.exists(os.path.join(TEMP_DIR, final_name)):
            downloaded_file = final_name
    else:
        for file in os.listdir(TEMP_DIR):
            if file.endswith('.mp3'):
                downloaded_file = file
                final_name = file
                break

    if downloaded_file:
        src_file_path = os.path.join(TEMP_DIR, downloaded_file)
        dest_file_path = os.path.join(MUSIC_DIR, final_name)
        if not os.path.exists(MUSIC_DIR):
            os.makedirs(MUSIC_DIR)
        
        try:
            shutil.move(src_file_path, dest_file_path)
            return True, final_name
        except:
            pass
            
    return False, ""

def main(stdscr):
    curses.start_color()
    curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)
    curses.curs_set(0)
    stdscr.keypad(True)
    stdscr.nodelay(True)
    
    songs = get_mp3_files(MUSIC_DIR)
    current_row = 0
    volume = 6  
    set_android_volume(volume)
    
    playing_idx = -1
    mpv_process = None
    start_time = None
    max_song_duration = 0
    
    dl_status = []
    MAX_VISIBLE_SONGS = 50

    while True:
        stdscr.clear()
        height, width = stdscr.getmaxyx()

        if not songs:
            songs = get_mp3_files(MUSIC_DIR)

        # LOGIKA AUTO-NEXT
        if mpv_process is not None:
            if mpv_process.poll() is not None:
                if songs:
                    playing_idx = (playing_idx + 1) % len(songs)
                    song_path = os.path.join(MUSIC_DIR, songs[playing_idx]['name'])
                    mpv_process = play_music(song_path)
                    start_time = time.time()
                    max_song_duration = songs[playing_idx]['total_seconds']

        # Perhitungan Timer Musik
        if playing_idx != -1 and start_time is not None and songs:
            elapsed = int(time.time() - start_time)
            if elapsed > max_song_duration:
                elapsed = max_song_duration
            e_mins, e_secs = divmod(elapsed, 60)
            current_duration_str = f"{e_mins:02d}.{e_secs:02d}"
        else:
            current_duration_str = "00.00"

        # RENDER HEADER & BANNER (Tanda : Sudah dibuat sejajar rapi)
        stdscr.addstr(0, 0, "--- Termux MP3 Player & Downloader ---", curses.A_BOLD)
        playing_text = songs[playing_idx]['name'] if (playing_idx != -1 and songs) else "Tidak ada yang diputar"
        
        stdscr.addstr(2, 0, f"🎵 Now              : {playing_text}")
        stdscr.addstr(3, 0, f"⏱️ Duration          : [{current_duration_str}]")
        
        bar = "█" * volume + "░" * (10 - volume)
        stdscr.addstr(4, 0, f"🔊 HP Volume        : [{bar}] ({volume}/10)")
        
        # PERUBAHAN POSISI REVISI: Catatan tombol pindah ke bawah teks Daftar Lagu
        stdscr.addstr(6, 0, "Daftar Lagu")
        stdscr.addstr(7, 0, " (Notes : ⬆⬇ Pilih Lagu, ENTER Putar, END Stop, PGDN Download YT, ESC Keluar)")
        
        # Garis atas kaku bergeser ke baris ke-8
        stdscr.addstr(8, 0, "-" * (width - 1))
        
        # HITUNG WINDOW SCROLL LAGU
        start_idx = 0
        if current_row >= MAX_VISIBLE_SONGS:
            start_idx = current_row - MAX_VISIBLE_SONGS + 1
            
        visible_count = min(MAX_VISIBLE_SONGS, len(songs) - start_idx) if songs else 0

        # MENGGAMBAR DAFTAR LAGU
        for i in range(visible_count):
            idx = start_idx + i
            song = songs[idx]
            base_line = f" {idx + 1}. {song['name']} [{song['duration']}]"
            if idx == playing_idx:
                base_line += " 📌"
            
            base_line = base_line[:width-2]
            y_pos = 9 + i  
            
            if idx == current_row:
                stdscr.attron(curses.A_REVERSE)
                if idx == playing_idx:
                    stdscr.attron(curses.color_pair(1))
                    stdscr.addstr(y_pos, 0, base_line)
                    stdscr.attroff(curses.color_pair(1))
                else:
                    stdscr.addstr(y_pos, 0, base_line)
                stdscr.attroff(curses.A_REVERSE)
            else:
                if idx == playing_idx:
                    stdscr.attron(curses.color_pair(1))
                    stdscr.addstr(y_pos, 0, base_line)
                    stdscr.attroff(curses.color_pair(1))
                else:
                    stdscr.addstr(y_pos, 0, base_line)

        # Garis bawah penutup daftar musik
        bottom_line_y = 9 + visible_count
        stdscr.addstr(bottom_line_y, 0, "-" * (width - 1))

        # MENU INPUT DOWNLOAD DI BAWAH GARIS UTAMA
        y_input_start = bottom_line_y + 2
        stdscr.addstr(y_input_start, 0, "=== YouTube Audio Downloader ===", curses.A_DIM)
        stdscr.addstr(y_input_start + 1, 0, "Masukan link yt : ")
        stdscr.addstr(y_input_start + 2, 0, "Rename          : ")

        if dl_status:
            for idx, msg in enumerate(dl_status):
                stdscr.addstr(y_input_start + 4 + idx, 0, msg)

        stdscr.refresh()
        curses.napms(50) 
        
        key = stdscr.getch()
        if key == -1:
            continue

        # NAVIGASI MUSIC
        if key == curses.KEY_UP and songs:
            current_row = (current_row - 1) % len(songs)
        elif key == curses.KEY_DOWN and songs:
            current_row = (current_row + 1) % len(songs)
        elif key == curses.KEY_RIGHT and volume < 10:
            volume += 1
            set_android_volume(volume)
        elif key == curses.KEY_LEFT and volume > 0:
            volume -= 1
            set_android_volume(volume)
        elif key in [10, 13] and songs: # ENTER untuk Putar
            mpv_process = stop_music(mpv_process)
            playing_idx = current_row
            song_path = os.path.join(MUSIC_DIR, songs[playing_idx]['name'])
            mpv_process = play_music(song_path)
            start_time = time.time()
            max_song_duration = songs[playing_idx]['total_seconds']
        elif key == curses.KEY_END: # END untuk Stop Musik
            mpv_process = stop_music(mpv_process)
            playing_idx = -1
            start_time = None
            
        # REVISI TOMBOL BARU: Menggunakan PGDN (Page Down) untuk Download
        elif key == curses.KEY_NPAGE:
            dl_status = [] 
            url = get_input_curses(stdscr, y_input_start + 1, 0, "Masukan link yt : ", width)
            
            if url:
                custom_name = get_input_curses(stdscr, y_input_start + 2, 0, "Rename          : ", width)
                success, file_named = run_ytdl(stdscr, url, custom_name, y_input_start + 4, width)
                
                if success:
                    songs = get_mp3_files(MUSIC_DIR)
                    dl_status = [
                        "[✓] music telah sukses terdownload",
                        f"[✓] music telah sukses di ganti nama \"{file_named}\"",
                        "[✓] music telah sukses di pindahkan ke folder Music"
                    ]
                else:
                    dl_status = ["[X] Proses download dibatalkan atau terjadi kesalahan."]
            else:
                stdscr.move(y_input_start + 2, 0)
                stdscr.clrtoeol()
                stdscr.addstr(y_input_start + 2, 0, "Rename          : ")

        # REVISI TOMBOL BARU: Menggunakan ESC (kode ASCII 27) untuk Keluar
        elif key == 27:
            stop_music(mpv_process)
            break

curses.wrapper(main)
