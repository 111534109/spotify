# Backend server - app.py
from flask import Flask, render_template, request, jsonify, send_file
import yt_dlp
from PIL import Image, ImageDraw
import os
import io
import re
import json
import subprocess
import threading
import spotipy
import os
# 隱藏 HuggingFace 在 Windows 上的 Symlink 警告，保持日誌乾淨
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
from spotipy.oauth2 import SpotifyClientCredentials
from config import SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET
from faster_whisper import WhisperModel
from opencc import OpenCC
from pathlib import Path

# --- 初始化繁體中文轉換器 ---
cc = OpenCC('s2twp')  # 簡體到台灣繁體（含常用詞修正）

# --- FFmpeg 環境自動配置 ---
FFMPEG_DIR = Path(__file__).parent / "ffmpeg-master-latest-win64-gpl" / "bin"
if FFMPEG_DIR.exists():
    ffmpeg_path = str(FFMPEG_DIR.absolute())
    if ffmpeg_path not in os.environ["PATH"]:
        os.environ["PATH"] = f"{ffmpeg_path}{os.pathsep}{os.environ['PATH']}"
        print(f"已自動注入 FFmpeg 路徑: {ffmpeg_path}")

# --- 初始化 Flask ---
app = Flask(__name__)

# --- Spotify API Service ---
try:
    client_credentials_manager = SpotifyClientCredentials(client_id=SPOTIFY_CLIENT_ID, client_secret=SPOTIFY_CLIENT_SECRET)
    sp = spotipy.Spotify(client_credentials_manager=client_credentials_manager)
except Exception as e:
    print(f"無法初始化 Spotify API，請檢查您的 API 金鑰: {e}")
    sp = None

# --- Whisper Model Setup ---
WHISPER_MODEL = None  # 延遲載入，首次使用時才載入
DOWNLOAD_FOLDER = Path("downloads")
DOWNLOAD_FOLDER.mkdir(exist_ok=True)
CHORUS_CACHE_FILE = DOWNLOAD_FOLDER / "chorus_cache.json"

def _load_chorus_cache():
    if CHORUS_CACHE_FILE.exists():
        try:
            with open(CHORUS_CACHE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except: pass
    return {}

def _save_chorus_cache(cache):
    try:
        with open(CHORUS_CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    except: pass

def get_whisper_model():
    """延遲載入 Faster-Whisper 模型"""
    global WHISPER_MODEL
    if WHISPER_MODEL is None:
        model_name = "small" # 恢復至 small 以確保速度，並透過範例式 Prompt 解決複讀問題
        print(f"正在載入 Faster-Whisper {model_name} 模型 (平衡品質與速度)...")
        try:
            # 使用 faster-whisper 提供的 WhisperModel
            WHISPER_MODEL = WhisperModel(model_name, device="cpu", compute_type="int8")
            print(f"Faster-Whisper {model_name} 模型載入完成！")
        except Exception as e:
            print(f"Faster-Whisper 模型載入失敗: {e}")
            raise e
    return WHISPER_MODEL

# --- 輔助函式 ---
def clean_song_title(title):
    cleaned_title = re.sub(r'[\(\)\[\]【].*?[\)\]】]', '', title)
    keywords_to_remove = ['official', 'music', 'video', 'lyric', 'audio', 'hd', '4k', 'mv']
    for keyword in keywords_to_remove:
        cleaned_title = re.sub(fr'\b{keyword}\b', '', cleaned_title, flags=re.IGNORECASE)
    return ' '.join(cleaned_title.split()).strip()

def get_lang_hint(text):
    """根據文字內容、關鍵字及歌手名稱偵測語言提示"""
    text_lower = text.lower()
    
    japanese_artists = [
        'yoasobi', 'daoko', 'kenshi yonezu', '米津玄師', 'ado', 'lisa', 'aimer',
        'yorushika', 'eve', 'radwimps', 'back number', 'mrs. green apple',
        'official髭男dism', 'king gnu', 'himari', 'aimyon', 'creepy nuts',
        'fujii kaze', '藤井風', 'reol', 'zutomayo', 'vaundy', 'imase',
        'amazarashi', 'bump of chicken', 'spitz', 'asian kung-fu generation'
    ]
    korean_artists = [
        'bts', 'blackpink', 'twice', 'ive', 'newjeans', 'aespa', 'stray kids',
        'seventeen', 'enhypen', 'itzy', 'le sserafim', 'nct', 'exo', 'txt',
        'red velvet', 'gidle', '(g)i-dle', 'bigbang', 'psy', 'rosé', 'apt','i-dle'
    ]
    chinese_artists = [
        'osn', '高爾宣', 'e.so', '瘦子', 'mj116', '頑童', 'øzi', 'ozi', 'kumachan', '熊仔',
        'mc hotdog', '熱狗', 'jay chou', '周杰倫', 'jolin', '蔡依林', 'g.e.m', '鄧紫棋',
        'eric chou', '周興哲', 'crowd lu', '盧廣仲', '9m88', 'julia wu', '吳卓源',
        'mayday', '五月天', 'sodagreen', '蘇打綠', 'a-lin', 'hebe', '田馥甄',
        'amei', '張惠妹', 'jj lin', '林俊傑', 'marz23', 'trash' ,'美秀集團','陳奕迅','伍佰'
    ]
    taiwanese_artists = [
        'eggplantegg', '茄子蛋', 'fire ex', '滅火器', 'jody chiang', '江蕙',
        'jeannie hsieh', '謝金燕', 'cosmos people', '宇宙人', '911', '玖壹壹',
        'biung', '王識賢', 'hsiao huang-chi', '蕭煌奇'
    ]
    english_artists = [
        'taylor swift', 'bruno mars', 'lady gaga', 'maroon 5', 'coldplay',
        'chainsmokers', 'ed sheeran', 'justin bieber', 'adele', 'katy perry',
        'ariana grande', 'the weeknd', 'post malone', 'imagine dragons',
        'one direction', 'charlie puth', 'dua lipa', 'billie eilish',
        'alan walker', 'avicii', 'marshmello', 'linkin park', 'queen',
        'michael jackson', 'beatles', 'elton john', 'wham', 'george michael'
    ]
    
    if any(artist in text_lower for artist in taiwanese_artists):
        return 'tw' # 特殊標記，由後續邏輯轉為 zh + 台語提示詞
    if any(artist in text_lower for artist in japanese_artists):
        return 'ja'
    if any(artist in text_lower for artist in korean_artists):
        return 'ko'
    if any(artist in text_lower for artist in chinese_artists):
        return 'zh'
    if any(artist in text_lower for artist in english_artists):
        return 'en'
    
    # --- 1. 語義關鍵字 ---
    japanese_keywords = ['japanese', 'ja-jp', 'jp ver', '日本語', 'jp-ver', 'anime']
    chinese_keywords = ['chinese', 'mandarin', 'zh-tw', 'zh-cn', '國語', '中文', '繁體', '簡體']
    korean_keywords = ['korean', 'ko-kr', 'kr ver', '韓語', '韓國', 'kr-ver']
    
    if any(k in text_lower for k in japanese_keywords):
        return 'ja'
    if any(k in text_lower for k in chinese_keywords):
        return 'zh'
    if any(k in text_lower for k in korean_keywords):
        return 'ko'

    # --- 2. 字元字群判定 ---
    # 優先檢查日文特有字元（平假名、片假名），因為日文常包含漢字
    if any('\u3040' <= char <= '\u30ff' for char in text) or any('\u31f0' <= char <= '\u31ff' for char in text):
        return 'ja'
    
    # 檢查韓文字元
    if any('\uac00' <= char <= '\ud7af' for char in text) or any('\u1100' <= char <= '\u11ff' for char in text):
        return 'ko'
        
    # 最後才檢查中文字元
    if any('\u4e00' <= char <= '\u9fff' for char in text):
        return 'zh'
        
    return None

def create_disc_image(path="static/images/disc.png", size=250):
    if os.path.exists(path): return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((5, 5, size - 5, size - 5), fill='#181818')
    label_size = size // 2
    label_pos = (size - label_size) // 2
    draw.ellipse((label_pos, label_pos, label_pos + label_size, label_pos + label_size), fill='#444444')
    hole_size = size // 8
    hole_pos = (size - hole_size) // 2
    draw.ellipse((hole_pos, hole_pos, hole_pos + hole_size, hole_pos + hole_size), fill=(0, 0, 0, 0))
    img.save(path)

# --- 線程鎖定機制，防止併發下載同一首歌 ---
_download_locks = {}
_locks_manager_lock = threading.Lock()

def get_file_lock(filename):
    with _locks_manager_lock:
        if filename not in _download_locks:
            _download_locks[filename] = threading.Lock()
        return _download_locks[filename]

# --- 統一音訊下載助手 ---
def _download_song_audio(artist_name, song_title, quality='192', prefix='audio'):
    """統一下載音訊的邏輯，避免重複下載相同歌曲，具備執行緒安全性"""
    search_query = f"{artist_name} {song_title}"
    safe_filename = re.sub(r'[^\w\s-]', '', f"{artist_name} - {song_title}").strip()
    safe_filename = re.sub(r'[-\s]+', '-', safe_filename)
    output_filename = f"{prefix}_{safe_filename}.mp3"
    output_path = DOWNLOAD_FOLDER / output_filename
    
    # 取得這首歌專用的鎖
    lock = get_file_lock(safe_filename)
    
    with lock:
        # 再次檢查檔案是否存在（雙重檢查鎖定模式）
        if output_path.exists() and output_path.stat().st_size > 1024:
            print(f"快取選取 (Lock Protected): {output_path.name}")
            return output_path

        print(f"正在執行安全下載 (Locked): {search_query}")
        try:
            ydl_opts = {
                'format': 'bestaudio/best',
                'quiet': True,
                'default_search': 'ytsearch1',
                'nocheckcertificate': True,
                'cachedir': False,
                'nopart': True,
                'continuedl': False,
                'overwrites': True,
                'ffmpeg_location': str(FFMPEG_DIR.absolute()) if FFMPEG_DIR.exists() else None,
                'outtmpl': str(output_path.with_suffix('')),
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': quality,
                }],
                'prefer_ffmpeg': True,
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.extract_info(search_query, download=True)
            
            # Windows 特有檢查：確保 ffmpeg 已釋放檔案
            if not output_path.exists():
                raise FileNotFoundError(f"下載完成但找不到檔案: {output_path}")
                
        except Exception as e:
            print(f"下載過程中發生錯誤: {e}")
            if output_path.exists():
                try: output_path.unlink() # 失敗則清理殘骸
                except: pass
            raise e
            
        return output_path

# --- API Endpoints ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/favicon.ico')
def favicon():
    return '', 204  # 返回空響應，消除 404 錯誤

@app.route('/api/search')
def api_search():
    if not sp:
        return jsonify({'error': 'Spotify API 未成功初始化，請檢查伺服器紀錄。'}), 503
    query = request.args.get('q', '')
    if not query:
        return jsonify({'error': 'Query is required'}), 400
    try:
        results = sp.search(q=query, type='track', limit=20)
        tracks = []
        for item in results['tracks']['items']:
            tracks.append({
                'title': item['name'],
                'artist': ', '.join(artist['name'] for artist in item['artists']),
                'album': item['album']['name'],
                'albumArtUrl': item['album']['images'][0]['url'] if item['album']['images'] else None,
                'previewUrl': item['preview_url']
            })
        return jsonify(tracks)
    except Exception as e:
        return jsonify({'error': f'Spotify API Error: {str(e)}'}), 500

@app.route('/api/play-info')
def api_play_info():
    song_title = request.args.get('title')
    artist_name = request.args.get('artist')
    if not song_title or not artist_name:
        return jsonify({'error': 'title and artist are required'}), 400

    search_query = f"{artist_name} {song_title}"
    
    try:
        ydl_opts = {
            'format': 'bestaudio/best',
            'quiet': True,
            'default_search': 'ytsearch1',
            'skip_download': True,
            'ffmpeg_location': str(FFMPEG_DIR.absolute()) if FFMPEG_DIR.exists() else None,
            'nocheckcertificate': True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            result = ydl.extract_info(search_query, download=False)
            if not result or not result.get('entries'):
                raise ValueError("YouTube search returned no results.")
            
            info = result['entries'][0]
            audio_url = info['url']
            duration = info.get('duration', 0)
            
    except Exception as e:
        print(f"Error getting audio from YouTube: {e}")
        return jsonify({'error': f"無法從 YouTube 獲取音訊: {e}"}), 500

    # 這裡不再提供外來歌詞，前端會自動偵測並觸發 AI 辨識
    return jsonify({
        'audioUrl': audio_url, 
        'lyrics': [{'time': 0, 'text': "(正在準備 AI 歌詞辨識...)"}], 
        'duration': duration
    })

# api_fetch_lyrics 已移除，改由 api_transcribe_song 統一處理 AI 辨識

@app.route('/api/transcribe-song', methods=['POST'])
def api_transcribe_song():
    """使用 Whisper 語音辨識歌詞"""
    data = request.get_json()
    song_title = data.get('title')
    artist_name = data.get('artist')
    
    if not song_title or not artist_name:
        return jsonify({'error': 'title and artist are required'}), 400
    
    search_query = f"{artist_name} {song_title}"
    
    # 建立安全的檔案名稱
    safe_filename = re.sub(r'[^\w\s-]', '', f"{artist_name} - {song_title}").strip()
    safe_filename = re.sub(r'[-\s]+', '-', safe_filename)
    output_path = DOWNLOAD_FOLDER / f"whisper_{safe_filename}.mp3"
    
    try:
        # 1. 使用統一助手下載音訊 (不再重複下載)
        # prefix='temp' 以便與純下載區分，但跨 API 共享
        output_path = _download_song_audio(artist_name, song_title, prefix='temp')
        
        if not output_path.exists():
            return jsonify({'error': '音訊下載失敗'}), 500
        
        try:
            # 2. 使用 Faster-Whisper 辨識
            model = get_whisper_model()
            lang_hint = get_lang_hint(f"{song_title} {artist_name}")
            
            print(f"--- 啟動全量強制辨識模式 ---")
            print(f"語言提示: {lang_hint}, 目標檔案: {output_path.name}")

            # 使用 Smart Language Hint：
            # 1. 若識別出歌手（如 NewJeans），鎖定為 'ko'，這能讓 AI 正確處理韓文+英文（在韓文模式下容許英文）。
            # 2. 若自動偵測誤判為英文（因為開頭是英文），韓文部分會全毀，所以指定語言更安全。
            
            # 台語與多語言特殊處理
            transcribe_lang = lang_hint
            
            # 預設提示詞：如果不知道語言，就不要給太強烈的中文提示，以免誤傷英文歌
            # 只有當 lang_hint 為 'zh' 時才強調 Traditional Chinese
            prompt = None 
            
            if lang_hint == 'tw':
                transcribe_lang = 'zh'
                # 台語：範例式提示 (Style Prompting)
                prompt = "伊是咱的寶貝，毋是別人的；花若離枝，隨風飄去。佗位有你的消息？"
                print("偵測到台語歌手，已切換至閩南語範例引導模式")
            elif lang_hint == 'ko':
                # 韓語
                prompt = "다음은 가사입니다. 한국어와 영어가 포함되어 있습니다."
                print("偵測到韓語歌手，已切換至 K-Pop 優化模式")
            elif lang_hint == 'ja':
                # 日語
                prompt = "以下は歌詞です。日本語と英語が含まれています。"
            elif lang_hint == 'en':
                 # 英語：明確指示
                # 英語：明確指示
                prompt = "Here are the lyrics, including punctuation."
                print("偵測到英語歌手，已切換至歐美優化模式")
            elif lang_hint == 'zh' or (lang_hint is None):
                prompt = "以下是歌詞，包含標點符號與 Traditional Chinese。"
            
            segments, info = model.transcribe(
                str(output_path),
                language=transcribe_lang, # 優先使用歌手/關鍵字提示，無提示則為 None (自動)
                beam_size=3,
                # 使用者要求關閉 VAD，寧可有幻覺也不要漏歌詞
                vad_filter=False,
                initial_prompt=prompt
            )
            segment_list = list(segments)
            
            # Smart Fallback 已移除，因為預設已關閉 VAD
            
            # 3. 解析結果為動態歌詞格式
            lyrics = []
            is_chinese = (info.language == 'zh')
            
            for segment in segment_list:
                text = segment.text.strip()
                if is_chinese:
                    text = cc.convert(text)
                
                lyrics.append({
                    'time': segment.start,
                    'text': text
                })

            if not lyrics:
                # 即使沒偵測到人聲，也給予友善提示而非拋出錯誤
                lyrics = [{'time': 0, 'text': "(純音樂或無法辨識人聲)"}]
                print(f"提示: 未能在音訊中找到明確人聲段落。")
            
            print(f"辨識完成: {len(lyrics)} 句, 使用語言: {info.language}")
            return jsonify({
                'success': True,
                'lyrics': lyrics,
                'language': info.language,
                'duration': segment_list[-1].end if segment_list else 0
            })
            
        except Exception as e:
            print(f"Transcription logic error: {e}")
            return jsonify({'error': f'語音辨識邏輯錯誤: {str(e)}'}), 500
        finally:
            # 不再立即刪除，保留幾秒給副歌偵測複用，或讓下一次呼叫自動覆蓋
            pass
        
    except Exception as e:
        print(f"General transcription error: {e}")
        return jsonify({'error': f'轉錄程序失敗: {str(e)}'}), 500

@app.route('/api/download-mp3', methods=['POST'])
def api_download_mp3():
    """下載歌曲為 MP3 檔案"""
    data = request.get_json()
    song_title = data.get('title')
    artist_name = data.get('artist')
    
    if not song_title or not artist_name:
        return jsonify({'error': 'title and artist are required'}), 400
    
    search_query = f"{artist_name} {song_title}"
    
    # 建立安全的檔案名稱
    safe_filename = re.sub(r'[^\w\s-]', '', f"{artist_name} - {song_title}").strip()
    safe_filename = re.sub(r'[-\s]+', '-', safe_filename)
    output_path = DOWNLOAD_FOLDER / f"{safe_filename}.mp3"
    
    try:
        # 強制清理所有舊的暫存檔
        print(f"清理舊的下載資源: {output_path.stem}*")
        for p in DOWNLOAD_FOLDER.glob(f"{output_path.stem}*"):
            try:
                p.unlink()
            except:
                pass

        ydl_opts = {
            'format': 'bestaudio/best',
            'quiet': True,
            'default_search': 'ytsearch1',
            'nocheckcertificate': True,
            'cachedir': False,
            'nopart': True,
            'continuedl': False,
            'overwrites': True,
            'ffmpeg_location': str(FFMPEG_DIR.absolute()) if FFMPEG_DIR.exists() else None,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'referer': 'https://www.google.com/',
            'extractor_args': {'youtube': {'player_client': ['android', 'web']}}, # 繞過某些地區限制
            'outtmpl': str(output_path.with_suffix('')),  # yt-dlp 會自動加副檔名
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'prefer_ffmpeg': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            result = ydl.extract_info(search_query, download=True)
            if not result or not result.get('entries'):
                raise ValueError("YouTube search returned no results.")
        
        # 檢查檔案是否存在
        if not output_path.exists():
            return jsonify({'error': '檔案下載失敗'}), 500
            
        return jsonify({
            'success': True,
            'filename': output_path.name,
            'filepath': str(output_path)
        })
        
    except Exception as e:
        print(f"Download error: {e}")
        return jsonify({'error': f'下載失敗: {str(e)}'}), 500

@app.route('/api/download-file/<filename>')
def api_download_file(filename):
    """提供檔案下載服務"""
    try:
        file_path = DOWNLOAD_FOLDER / filename
        if not file_path.exists():
            return jsonify({'error': '檔案不存在'}), 404
        
        return send_file(
            file_path,
            as_attachment=True,
            download_name=filename,
            mimetype='audio/mpeg'
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/get-chorus', methods=['POST'])
def api_get_chorus():
    """偵測歌曲副歌位置"""
    data = request.get_json()
    song_title = data.get('title')
    artist_name = data.get('artist')
    
    if not song_title or not artist_name:
        return jsonify({'error': 'title and artist are required'}), 400
    
    search_query = f"{artist_name} {song_title}"
    safe_filename = re.sub(r'[^\w\s-]', '', f"{artist_name} - {song_title}").strip()
    safe_filename = re.sub(r'[-\s]+', '-', safe_filename)
    
    # 1. 優先從快取檢查結果 (極速模式)
    cache = _load_chorus_cache()
    cache_key = f"{artist_name} - {song_title}"
    if cache_key in cache:
        print(f"快取命中: {cache_key} -> {cache[cache_key]['start']}s")
        # 即使命中快取，我們仍可能需要下載原始檔供後續剪輯（如果檔案不在了）
        audio_path = _download_song_audio(artist_name, song_title, prefix='temp')
        return jsonify({
            'success': True,
            'chorus_start': cache[cache_key]['start'],
            'chorus_duration': 30,
            'audio_filename': audio_path.name
        })

    try:
        # 1. 下載音訊（共享下載助手）
        audio_path = _download_song_audio(artist_name, song_title, prefix='temp')

        # 2. 執行副歌偵測 (效能優化版)
        import librosa
        import pychorus
        print(f"正在分析音訊特徵 (Ultra-Fast Mode): {audio_path}")
        
        # 載入音訊檔案 (使用 11025Hz 極低採樣率，對副歌偵測已足夠且快 4 倍)
        y, sr = librosa.load(str(audio_path), sr=11025)
        song_length_sec = librosa.get_duration(y=y, sr=sr)
        
        # 計算 Chroma 特徵 (使用較輕量的 chroma_stft 替代 cens)
        chroma = librosa.feature.chroma_stft(y=y, sr=sr, n_fft=2048)
        
        print(f"正在偵測副歌位置...")
        chorus_start = pychorus.find_chorus(chroma, sr, song_length_sec, 30)
        
        if chorus_start is None:
            chorus_start = min(60, song_length_sec / 3)
            print("副歌偵測失敗，使用預設值")

        # 3. 存入快取
        cache[cache_key] = {'start': float(chorus_start)}
        _save_chorus_cache(cache)

        return jsonify({
            'success': True,
            'chorus_start': chorus_start,
            'chorus_duration': 30,
            'audio_filename': audio_path.name
        })

    except Exception as e:
        print(f"Chorus detection error: {e}")
        return jsonify({'error': f'副歌偵測失敗: {str(e)}'}), 500

@app.route('/api/clip-chorus', methods=['POST'])
def api_clip_chorus():
    """剪輯並提供副歌下載"""
    data = request.get_json()
    filename = data.get('filename')
    start_time = data.get('start_time')
    duration = data.get('duration', 30)
    song_title = data.get('title', 'Unknown')
    artist_name = data.get('artist', 'Unknown')

    if not filename or start_time is None:
        return jsonify({'error': 'filename and start_time are required'}), 400

    input_path = DOWNLOAD_FOLDER / filename
    output_filename = f"highlight_{filename}"
    output_path = DOWNLOAD_FOLDER / output_filename

    try:
        if not input_path.exists():
            return jsonify({'error': '原始音訊檔已遺失'}), 404

        # 使用 ffmpeg 進行剪輯
        ffmpeg_bin = "ffmpeg"
        if FFMPEG_DIR.exists():
            ffmpeg_bin = str(FFMPEG_DIR / "ffmpeg")

        print(f"正在剪輯副歌: {start_time}s -> {duration}s")
        cmd = [
            ffmpeg_bin, '-y',
            '-ss', str(start_time),
            '-t', str(duration),
            '-i', str(input_path),
            '-acodec', 'copy', # 快速剪輯，不重新編碼
            str(output_path)
        ]
        
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        return jsonify({
            'success': True,
            'filename': output_filename,
            'download_name': f"{artist_name} - {song_title} (Highlight).mp3"
        })

    except Exception as e:
        print(f"Clipping error: {e}")
        return jsonify({'error': f'剪輯失敗: {str(e)}'}), 500

@app.route('/api/transcribe', methods=['POST'])
def api_transcribe():
    """使用 Whisper 將 MP3 轉換為歌詞"""
    try:
        # 檢查是否有上傳檔案
        if 'file' in request.files:
            file = request.files['file']
            if file.filename == '':
                return jsonify({'error': '未選擇檔案'}), 400
            
            # 儲存上傳的檔案
            filename = f"temp_{file.filename}"
            filepath = DOWNLOAD_FOLDER / filename
            file.save(filepath)
        elif 'filepath' in request.form:
            # 使用現有檔案
            filepath = Path(request.form['filepath'])
            if not filepath.exists():
                return jsonify({'error': '檔案不存在'}), 404
        else:
            return jsonify({'error': '需要提供檔案或檔案路徑'}), 400
        
        # 載入 Whisper 模型
        model = get_whisper_model()
        
        # 執行語音辨識
        print(f"正在辨識音訊檔案: {filepath}")
        result = model.transcribe(
            str(filepath),
            language=None,  # 自動偵測語言（支援中、英、日、韓）
            task='transcribe',
            word_timestamps=True  # 取得詞級時間戳
        )
        
        # 解析結果並生成帶時間戳的歌詞
        lyrics = []
        for segment in result['segments']:
            lyrics.append({
                'time': segment['start'],
                'text': segment['text'].strip()
            })
        
        # 如果是暫存檔案，刪除它
        if 'file' in request.files and filepath.exists():
            filepath.unlink()
        
        return jsonify({
            'success': True,
            'lyrics': lyrics,
            'language': result.get('language', 'unknown'),
            'duration': result['segments'][-1]['end'] if result['segments'] else 0
        })
        
    except Exception as e:
        print(f"Transcription error: {e}")
        return jsonify({'error': f'語音辨識失敗: {str(e)}'}), 500


if __name__ == '__main__':
    create_disc_image()
    app.run(debug=True, port=5000)