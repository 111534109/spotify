document.addEventListener('DOMContentLoaded', () => {
    // --- DOM Elements ---
    const searchInput = document.getElementById('search-input');
    const searchBtn = document.getElementById('search-btn');
    const searchResultsList = document.getElementById('search-results-list');
    const audioPlayer = document.getElementById('audio-player');
    const playPauseBtn = document.getElementById('play-pause-btn');
    const prevBtn = document.getElementById('prev-btn');
    const nextBtn = document.getElementById('next-btn');
    const currentSongTitle = document.getElementById('current-song-title');
    const currentSongArtist = document.getElementById('current-song-artist');
    const lyricsContainer = document.getElementById('lyrics-container'); // Restored
    const songDetailsContainer = document.getElementById('song-details-container');
    const detailsAlbumName = document.getElementById('details-album-name');
    const detailsArtistName = document.getElementById('details-artist-name');
    const discImage = document.getElementById('disc-image');
    const seekBar = document.getElementById('seek-bar');
    const currentTimeDisplay = document.getElementById('current-time-display');
    const durationDisplay = document.getElementById('duration-display');
    const viewToggleBtn = document.getElementById('view-toggle-btn');
    const viewContainer = document.getElementById('view-container');
    const volumeSlider = document.getElementById('volume-slider');
    const playlistList = document.getElementById('playlist-list');

    // 新功能元素
    const downloadMP3Btn = document.getElementById('download-mp3-btn');
    const clipChorusBtn = document.getElementById('clip-chorus-btn');
    const openTranscribeBtn = document.getElementById('open-transcribe-btn');
    const transcribePanel = document.getElementById('transcribe-panel');
    const closeTranscribeBtn = document.getElementById('close-transcribe-btn');
    const lyricsInput = document.getElementById('lyrics-input');
    const applyLyricsBtn = document.getElementById('apply-lyrics-btn');
    const clearLyricsBtn = document.getElementById('clear-lyrics-btn');

    // --- Global State ---
    let playlist = [];
    let currentSongIndex = -1;
    let currentLyrics = []; // Restored

    // --- Utility Functions ---
    const formatTime = (seconds) => {
        const minutes = Math.floor(seconds / 60);
        const secs = Math.floor(seconds % 60).toString().padStart(2, "0");
        return `${minutes}:${secs}`;
    };

    const safeJson = async (response) => {
        const text = await response.text();
        try {
            return JSON.parse(text);
        } catch (err) {
            console.error("❌ 後端回傳的不是 JSON：", text);
            throw new Error("後端未回傳 JSON，實際內容已在 Console 顯示");
        }
    };

    // --- Core Functions ---
    const search = async () => {
        const query = searchInput.value.trim();
        if (!query) return;

        searchResultsList.innerHTML = '<li class="loading">搜尋中...</li>';

        try {
            const response = await fetch(`/api/search?q=${encodeURIComponent(query)}`);
            const tracks = await safeJson(response);

            searchResultsList.innerHTML = '';

            if (tracks.error) {
                searchResultsList.innerHTML = `<li class="error">${tracks.error}</li>`;
                return;
            }

            if (tracks.length === 0) {
                searchResultsList.innerHTML = '<li>沒有找到結果</li>';
                return;
            }

            tracks.forEach(track => {
                const li = document.createElement('li');
                li.classList.add('song-card');

                let buttonsHtml = ``;
                if (track.previewUrl) {
                    buttonsHtml += `
                        <button class="play-preview-btn" title="播放預覽">
                            <i class="fas fa-play"></i>
                        </button>
                    `;
                }
                buttonsHtml += `
                    <button class="add-to-playlist-btn" title="加入播放清單">
                        <i class="fas fa-plus"></i>
                    </button>
                `;

                li.innerHTML = `
                    <img src="${track.albumArtUrl || 'static/images/disc.png'}" alt="Album Art">
                    <div class="track-info">
                        <div class="track-title">${track.title}</div>
                        <div class="track-artist">${track.artist}</div>
                    </div>
                    <div class="track-actions">
                        ${buttonsHtml}
                    </div>
                `;

                if (track.previewUrl) {
                    li.querySelector('.play-preview-btn').addEventListener('click', (e) => {
                        e.stopPropagation();
                        audioPlayer.src = track.previewUrl;
                        audioPlayer.play();
                        currentSongTitle.textContent = `預覽: ${track.title}`;
                        currentSongArtist.textContent = track.artist;
                        lyricsContainer.innerHTML = '<p class="lyric-line">預覽模式無歌詞</p>';
                        detailsAlbumName.textContent = `專輯: ${track.album}`;
                        detailsArtistName.textContent = `歌手: ${track.artist}`;
                        discImage.src = track.albumArtUrl || "static/images/disc.png";
                        seekBar.value = 0;
                        currentTimeDisplay.textContent = '0:00';
                        durationDisplay.textContent = '0:30';
                        seekBar.max = 30;
                    });
                }

                li.querySelector('.add-to-playlist-btn').addEventListener('click', (e) => {
                    e.stopPropagation();
                    playlist.push(track);
                    renderPlaylist();
                    if (playlist.length === 1 && currentSongIndex === -1) {
                        currentSongIndex = 0;
                        playSong(playlist[0]);
                    }
                });

                searchResultsList.appendChild(li);
            });
        } catch (error) {
            searchResultsList.innerHTML = `<li class="error">搜尋失敗: ${error}</li>`;
            console.error('Search error:', error);
        }
    };

    const renderPlaylist = () => {
        playlistList.innerHTML = '';

        playlist.forEach((song, index) => {
            const li = document.createElement('li');

            li.innerHTML = `
                <div class="list-item-details">
                    <div class="list-item-title">${song.title}</div>
                    <div class="list-item-artist">${song.artist}</div>
                </div>
                <button class="remove-from-playlist-btn" title="從播放清單移除">
                    <i class="fas fa-trash"></i>
                </button>
            `;

            li.querySelector('.list-item-details').addEventListener('click', () => {
                currentSongIndex = index;
                playSong(song);
            });

            li.querySelector('.remove-from-playlist-btn').addEventListener('click', (e) => {
                e.stopPropagation();

                if (index === currentSongIndex) {
                    audioPlayer.pause();
                    audioPlayer.src = '';
                    currentSongTitle.textContent = '未選擇歌曲';
                    currentSongArtist.textContent = '';
                    currentSongIndex = -1;
                }

                playlist.splice(index, 1);

                if (index < currentSongIndex) {
                    currentSongIndex--;
                } else if (index === currentSongIndex) {
                    currentSongIndex = playlist.length > 0 ? 0 : -1;
                }

                renderPlaylist();
            });

            playlistList.appendChild(li);
        });
    };

    const playSong = async (song) => {
        if (!song) return;

        currentSongTitle.textContent = '載入中...';
        currentSongArtist.textContent = song.artist;
        detailsAlbumName.textContent = `專輯: ${song.album}`;
        detailsArtistName.textContent = `歌手: ${song.artist}`;
        discImage.src = song.albumArtUrl || "static/images/disc.png";
        lyricsContainer.innerHTML = '<p class="lyric-line">AI 正在背景全速快聽中...</p>';

        try {
            const response = await fetch(
                `/api/play-info?title=${encodeURIComponent(song.title)}&artist=${encodeURIComponent(song.artist)}`
            );

            const data = await safeJson(response);

            if (data.error) throw new Error(data.error);

            audioPlayer.src = data.audioUrl;
            audioPlayer.play();

            currentSongTitle.textContent = song.title;
            // 由於後端不再提供外部歌詞，這裡預設為空，並觸發 AI 辨識
            currentLyrics = data.lyrics || [];

            durationDisplay.textContent = formatTime(data.duration);
            seekBar.max = data.duration;

            renderLyrics();

            // 100% 觸發 AI 語音辨識
            console.log("切換歌曲，啟動自動 AI 辨識...");
            transcribeWithWhisper(true);

        } catch (error) {
            currentSongTitle.textContent = '播放失敗';
            currentLyrics = [{ time: 0, text: '歌曲讀取失敗' }];
            renderLyrics();
            console.error('Play info error:', error);
        }
    };

    const renderLyrics = () => {
        lyricsContainer.innerHTML = '';
        if (!currentLyrics || currentLyrics.length === 0) {
            lyricsContainer.innerHTML = '<p class="lyric-line active">無歌詞</p>';
            return;
        }

        currentLyrics.forEach(line => {
            const p = document.createElement('p');
            p.classList.add('lyric-line');
            p.textContent = line.text;
            p.dataset.time = line.time;
            lyricsContainer.appendChild(p);
        });
    };

    const updateLyrics = () => {
        if (!currentLyrics || currentLyrics.length === 0) return;

        const currentTime = audioPlayer.currentTime;
        let activeLineIndex = -1;

        for (let i = 0; i < currentLyrics.length; i++) {
            if (currentTime >= currentLyrics[i].time) {
                activeLineIndex = i;
            } else {
                break;
            }
        }

        const lyricLines = lyricsContainer.querySelectorAll('.lyric-line');
        lyricLines.forEach((line, index) => {
            if (index === activeLineIndex) {
                if (!line.classList.contains('active')) {
                    line.classList.add('active');
                    line.scrollIntoView({ behavior: 'smooth', block: 'center' });
                }
            } else {
                line.classList.remove('active');
            }
        });
    };

    const playPause = () => {
        if (audioPlayer.paused) {
            if (audioPlayer.src) audioPlayer.play();
            else if (playlist.length > 0) {
                currentSongIndex = 0;
                playSong(playlist[0]);
            }
        } else {
            audioPlayer.pause();
        }
    };

    const playNext = () => {
        if (!playlist.length) return;
        currentSongIndex = (currentSongIndex + 1) % playlist.length;
        playSong(playlist[currentSongIndex]);
    };

    const playPrev = () => {
        if (!playlist.length) return;
        currentSongIndex = (currentSongIndex - 1 + playlist.length) % playlist.length;
        playSong(playlist[currentSongIndex]);
    };

    // --- Event Listeners ---
    searchBtn.addEventListener('click', search);
    searchInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') search();
    });

    playPauseBtn.addEventListener('click', playPause);
    nextBtn.addEventListener('click', playNext);
    prevBtn.addEventListener('click', playPrev);

    audioPlayer.addEventListener('play', () => {
        playPauseBtn.innerHTML = '<i class="fas fa-pause"></i>';
        discImage.classList.add('playing');
    });

    audioPlayer.addEventListener('pause', () => {
        playPauseBtn.innerHTML = '<i class="fas fa-play"></i>';
        discImage.classList.remove('playing');
    });

    audioPlayer.addEventListener('ended', playNext);

    audioPlayer.addEventListener('timeupdate', () => {
        const { currentTime, duration } = audioPlayer;
        if (!isNaN(duration)) {
            seekBar.value = currentTime;
            currentTimeDisplay.textContent = formatTime(currentTime);
            updateLyrics(); // Restored
        }
    });

    seekBar.addEventListener('input', () => {
        audioPlayer.currentTime = seekBar.value;
    });

    volumeSlider.addEventListener('input', () => {
        audioPlayer.volume = volumeSlider.value / 100;
    });

    viewToggleBtn.addEventListener('click', () => {
        viewContainer.classList.toggle('show-lyrics'); // Restored
        const icon = viewToggleBtn.querySelector('i');

        if (viewContainer.classList.contains('show-lyrics')) { // Restored
            icon.classList.remove('fa-music');
            icon.classList.add('fa-record-vinyl');
            viewToggleBtn.title = "切換封面/歌詞"; // Restored
        } else {
            icon.classList.remove('fa-record-vinyl');
            icon.classList.add('fa-music');
            viewToggleBtn.title = "切換歌詞/封面"; // Restored
        }
    });

    // --- MP3 下載功能 ---
    let currentDownloadData = null;

    const downloadMP3 = async () => {
        if (currentSongIndex === -1 || !playlist[currentSongIndex]) {
            alert('請先選擇一首歌曲');
            return;
        }

        const song = playlist[currentSongIndex];
        downloadMP3Btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
        downloadMP3Btn.disabled = true;

        try {
            const response = await fetch('/api/download-mp3', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    title: song.title,
                    artist: song.artist
                })
            });

            const data = await safeJson(response);

            if (data.error) throw new Error(data.error);

            currentDownloadData = data;

            // 觸發下載
            const downloadUrl = `/api/download-file/${data.filename}`;
            const a = document.createElement('a');
            a.href = downloadUrl;
            a.download = data.filename;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);

            downloadMP3Btn.innerHTML = '<i class="fas fa-check"></i>';
            setTimeout(() => {
                downloadMP3Btn.innerHTML = '<i class="fas fa-download"></i>';
            }, 2000);

        } catch (error) {
            alert(`下載失敗: ${error.message}`);
            downloadMP3Btn.innerHTML = '<i class="fas fa-download"></i>';
        } finally {
            downloadMP3Btn.disabled = false;
        }
    };

    downloadMP3Btn.addEventListener('click', downloadMP3);

    // --- 副歌剪輯功能 ---
    const clipChorus = async () => {
        if (currentSongIndex === -1 || !playlist[currentSongIndex]) {
            alert('請先選擇一首歌曲');
            return;
        }

        const song = playlist[currentSongIndex];
        clipChorusBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
        clipChorusBtn.disabled = true;
        clipChorusBtn.title = "正在偵測副歌...";

        try {
            // 1. 偵測副歌位置
            console.log("正在請求副歌偵測...");
            const detectResponse = await fetch('/api/get-chorus', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    title: song.title,
                    artist: song.artist
                })
            });

            const detectData = await safeJson(detectResponse);
            if (detectData.error) throw new Error(detectData.error);

            // 2. 執行剪輯
            clipChorusBtn.title = "正在剪輯音訊...";
            const clipResponse = await fetch('/api/clip-chorus', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    filename: detectData.audio_filename,
                    start_time: detectData.chorus_start,
                    duration: detectData.chorus_duration,
                    title: song.title,
                    artist: song.artist
                })
            });

            const clipData = await safeJson(clipResponse);
            if (clipData.error) throw new Error(clipData.error);

            // 3. 觸發下載
            const downloadUrl = `/api/download-file/${clipData.filename}`;
            const a = document.createElement('a');
            a.href = downloadUrl;
            a.download = clipData.download_name;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);

            clipChorusBtn.innerHTML = '<i class="fas fa-check"></i>';
            clipChorusBtn.title = "副歌剪輯完成！";
            setTimeout(() => {
                clipChorusBtn.innerHTML = '<i class="fas fa-scissors"></i>';
                clipChorusBtn.title = "剪輯副歌亮點";
            }, 2000);

        } catch (error) {
            console.error("Clip chorus error:", error);
            alert(`副歌剪輯失敗: ${error.message}`);
            clipChorusBtn.innerHTML = '<i class="fas fa-scissors"></i>';
            clipChorusBtn.title = "剪輯副歌亮點";
        } finally {
            clipChorusBtn.disabled = false;
        }
    };

    clipChorusBtn.addEventListener('click', clipChorus);

    // 當歌曲播放時顯示按鈕
    audioPlayer.addEventListener('play', () => {
        downloadMP3Btn.style.display = 'block';
        clipChorusBtn.style.display = 'block';
    });

    // --- 編輯歌詞功能 ---

    // 將 currentLyrics 轉換為 LRC 格式字串
    const convertLyricsToLRC = (lyrics) => {
        if (!lyrics || lyrics.length === 0) return '';
        
        return lyrics.map(line => {
            const minutes = Math.floor(line.time / 60);
            const seconds = (line.time % 60).toFixed(2);
            const paddedSeconds = seconds.padStart(5, '0');
            return `[${String(minutes).padStart(2, '0')}:${paddedSeconds}]${line.text}`;
        }).join('\n');
    };

    // 解析 LRC 格式歌詞
    const parseLRCLyrics = (text) => {
        const lines = text.split('\n');
        const lyrics = [];
        const lrcRegex = /^\[(\d{2}):(\d{2}\.\d{2})\](.*)$/;

        for (const line of lines) {
            const match = line.match(lrcRegex);
            if (match) {
                const minutes = parseInt(match[1]);
                const seconds = parseFloat(match[2]);
                const text = match[3].trim();
                if (text) {
                    lyrics.push({
                        time: minutes * 60 + seconds,
                        text: text
                    });
                }
            }
        }

        return lyrics;
    };

    // 解析純文字格式歌詞（自動分配時間）
    const parsePlainTextLyrics = (text) => {
        const lines = text.split('\n').filter(line => line.trim());
        if (lines.length === 0) return [];

        const duration = audioPlayer.duration || 180; // 預設 3 分鐘
        const timePerLine = duration / lines.length;

        return lines.map((line, index) => ({
            time: index * timePerLine,
            text: line.trim()
        }));
    };

    // 更新編輯面板中的歌曲資訊
    const updateTranscribeSongInfo = () => {
        const transcribeSongName = document.getElementById('transcribe-song-name');
        if (currentSongIndex >= 0 && playlist[currentSongIndex]) {
            const song = playlist[currentSongIndex];
            transcribeSongName.textContent = `${song.title} - ${song.artist}`;
            lyricsInput.disabled = false;
            applyLyricsBtn.disabled = false;
            clearLyricsBtn.disabled = false;
        } else {
            transcribeSongName.textContent = '請先選擇並播放一首歌曲';
            lyricsInput.disabled = true;
            applyLyricsBtn.disabled = true;
            clearLyricsBtn.disabled = true;
        }
    };

    // 開啟編輯面板
    openTranscribeBtn.addEventListener('click', () => {
        updateTranscribeSongInfo();
        
        // 如果有當前歌詞，載入到編輯區域
        if (currentLyrics && currentLyrics.length > 0) {
            lyricsInput.value = convertLyricsToLRC(currentLyrics);
        }
        
        transcribePanel.style.display = 'flex';
    });

    closeTranscribeBtn.addEventListener('click', () => {
        transcribePanel.style.display = 'none';
    });

    // 點擊背景關閉面板
    transcribePanel.addEventListener('click', (e) => {
        if (e.target === transcribePanel) {
            transcribePanel.style.display = 'none';
        }
    });

    // 套用修改的歌詞
    applyLyricsBtn.addEventListener('click', () => {
        const inputText = lyricsInput.value.trim();
        
        if (!inputText) {
            alert('請輸入歌詞內容');
            return;
        }

        let newLyrics = [];

        // 嘗試解析 LRC 格式
        newLyrics = parseLRCLyrics(inputText);

        // 如果不是 LRC 格式，當作純文字處理
        if (newLyrics.length === 0) {
            newLyrics = parsePlainTextLyrics(inputText);
        }

        if (newLyrics.length === 0) {
            alert('無法解析歌詞，請檢查格式');
            return;
        }

        // 更新當前歌詞並重新渲染
        currentLyrics = newLyrics;
        renderLyrics();
        
        // 關閉面板並切換到歌詞視圖
        transcribePanel.style.display = 'none';
        viewContainer.classList.add('show-lyrics');
        const icon = viewToggleBtn.querySelector('i');
        icon.classList.remove('fa-music');
        icon.classList.add('fa-record-vinyl');

        alert('✓ 歌詞已更新');
    });

    // 清除歌詞輸入
    clearLyricsBtn.addEventListener('click', () => {
        lyricsInput.value = '';
    });

    // --- AI 語音辨識功能（自動辨識，辨識後載入到編輯區） ---
    const transcribeWithWhisper = async (isAuto = false) => {
        if (currentSongIndex === -1 || !playlist[currentSongIndex]) {
            if (!isAuto) alert('請先選擇並播放一首歌曲');
            return;
        }

        const song = playlist[currentSongIndex];
        const autoStatus = document.getElementById('auto-transcribe-status');

        // 顯示進度
        if (autoStatus) {
            autoStatus.style.display = 'inline-flex';
            autoStatus.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 下載音訊中...';
        }

        try {
            if (autoStatus) {
                autoStatus.innerHTML = '<i class="fas fa-magic fa-spin"></i> AI 正在背景全速快聽中...';
            }

            const response = await fetch('/api/transcribe-song', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    title: song.title,
                    artist: song.artist
                })
            });

            const data = await safeJson(response);

            if (!data.success || !data.lyrics || data.lyrics.length === 0) {
                throw new Error(data.error || '辨識失敗');
            }

            // 如果目前放的還是這首歌，才套用歌詞
            if (currentSongIndex >= 0 && playlist[currentSongIndex].title === song.title) {
                currentLyrics = data.lyrics;
                renderLyrics();
            }

            // 關閉進度顯示
            if (autoStatus) {
                autoStatus.style.display = 'none';
            }

        } catch (error) {
            console.error("Transcription error:", error);
            let userMessage = error.message;
            if (error.name === 'TypeError' && error.message.includes('fetch')) {
                userMessage = "連線被重置或伺服器未回應。這可能是因為模型正在下載或辨識時間過長。請稍後再試。";
            }

            if (autoStatus) {
                autoStatus.innerHTML = '<i class="fas fa-exclamation-triangle"></i> 辨識失敗';
                setTimeout(() => { if (autoStatus) autoStatus.style.display = 'none'; }, 3000);
            }
        }
    };
});
