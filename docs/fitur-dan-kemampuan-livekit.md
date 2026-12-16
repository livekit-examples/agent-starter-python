# Fitur dan Kemampuan Dasar LiveKit (Untuk Sistem Transkripsi Multi-User)

Dokumen ini merangkum kemampuan bawaan (*out-of-the-box*) yang disediakan oleh **LiveKit** dan **LiveKit Agents Python SDK (`1.9.2`)**, fitur yang sudah diuji pada proyek ini (`src/agent.py`), serta batas kemampuan yang perlu ditangani atau dimodifikasi di sisi aplikasi.

---

## 1. Gambaran Arsitektur LiveKit

LiveKit memisahkan sistem menjadi dua lapisan utama:

1. **Lapisan Transport Media (WebRTC / LiveKit Server & Cloud):** Mengelola room, peserta, koneksi WebRTC, publikasi/langganan track audio-video secara terpisah per peserta, serta pengiriman pesan teks/data.
2. **Lapisan Orkestrasi Agent (`livekit-agents`):** Framework worker untuk menjalankan bot/programmatic participant (`AgentServer` & `AgentSession`) yang dapat mendengar audio peserta, menjalankan VAD, *turn detection*, *noise cancellation*, STT, LLM, dan TTS.

---

## 2. Kemampuan Bawaan Lapisan Transport & Room (`livekit.rtc`)

- **Pemisahan Track Audio per Peserta:** Setiap peserta yang bergabung ke room mempublikasikan track audio sendiri (`rtc.TrackKind.KIND_AUDIO`), sehingga server/agent tidak menerima satu campuran audio tunggal, melainkan stream terpisah per `participant.identity`.
- **Langganan Media Selektif (`AutoSubscribe.AUDIO_ONLY`):** Agent dapat memilih hanya berlangganan audio tanpa mengunduh video peserta, sehingga menghemat bandwidth.
- **Manajemen Event Room Real-Time:** Menyediakan event bawaan seperti `participant_connected`, `participant_disconnected`, `track_subscribed`, dan `track_unsubscribed` untuk menangani peserta yang masuk, keluar, atau *mute/unmute* secara dinamis.
- **Akses Frame Audio Mentah (`rtc.AudioStream`):** Mengalirkan frame audio PCM (`sample_rate`, `num_channels`, `samples_per_channel`, `to_wav_bytes()`) untuk diproses secara custom maupun diteruskan ke model STT/VAD.
- **Text Streams (`lk.transcription` & `lk.chat`):**
  - Topik `lk.transcription` membawa atribut standar (`lk.transcribed_track_id`, `lk.transcription_final`, `lk.segment_id`) untuk menampilkan transkrip interim maupun final di client.
  - Topik `lk.chat` dapat dipakai lewat `local_participant.send_text(..., topic="lk.chat")` untuk mengirim teks langsung ke panel Chat pada LiveKit Meet / frontend.
- **WebRTC Client-Side Processing:** SDK frontend/browser mendukung `echoCancellation` dan `noiseSuppression` bawaan WebRTC melalui `AudioCaptureOptions`.
- **Recording & Egress (LiveKit Cloud):** Mendukung perekaman sesi agent (*session recording*), *Track Egress* (rekaman per track), dan *RoomComposite Egress*.

---

## 3. Kemampuan Bawaan `livekit-agents` (`1.9.2`)

### A. Siklus Hidup Worker & Dispatch (`AgentServer`)
- **Isolasi Job & `prewarm` (`setup_fnc`):** Worker menerima job per room dan mendukung `prewarm(proc)` untuk memuat model berat (seperti `silero.VAD.load()`) sekali sebelum menangani room, agar tidak memblokir event loop saat peserta masuk.
- **Automatic & Explicit Dispatch:**
  - Jika `agent_name=""` (kosong), LiveKit otomatis memanggil agent setiap kali room baru dibuat.
  - Jika `agent_name` diisi, agent dipanggil secara eksplisit lewat token peserta atau API/CLI `lk dispatch create`.
- **Isolasi Deployment (`lk agent dev`):** Secara default, `lk agent dev` mendaftarkan worker ke deployment acak `dev-xxxx` agar terpisah dari traffic *production* (gunakan `--deployment production` untuk melayani room standar, dan `--legacy-auth` jika ingin langsung memakai API key dari `.env.local` alih-alih *token mode*).

### B. Multi-User Transcriber (`AgentSession` per Peserta)
- LiveKit menyediakan pola resmi *Multi-User Transcriber* (`AgentSession` per `RemoteParticipant`) menggunakan `room_io.RoomOptions`:
  - `participant_identity=participant.identity` mengikat satu `AgentSession` ke satu peserta tertentu dalam room yang sama.
  - `audio_output=False`, `text_input=False`, `text_output=True`, serta `raise StopResponse()` di `on_user_turn_completed` menjadikan agent sebagai pendengar/transcriber pasif tanpa membalas suara atau memanggil LLM.

### C. Pemrosesan Audio & Speech Intelligence
1. **Enhanced Noise Cancellation & Voice Isolation (`livekit-plugins-ai-coustics`):**
   - Dapat dipasang langsung pada `AudioInputOptions(noise_cancellation=...)` atau `rtc.AudioStream(..., noise_cancellation=...)`.
   - `EnhancerModel.QUAIL_L` (*Background Noise Suppression*): meredam suara latar non-bicara seperti kipas, lalu lintas, dan musik.
   - `EnhancerModel.QUAIL_VF_S` / `QUAIL_VF_L` (*Voice Isolation / Voice Focus*): menonjolkan suara pembicara utama dan menekan suara latar maupun suara orang lain.
   - Mendukung penyesuaian intensitas melalui `ModelParameters(enhancement_level=...)`.
2. **Voice Activity Detection (`livekit-plugins-silero`):**
   - Mendeteksi `START_OF_SPEECH` dan `END_OF_SPEECH` secara lokal (ONNX, 8 kHz / 16 kHz) untuk menyaring segmen hening sebelum dikirim atau diproses lebih lanjut.
3. **LiveKit Turn Detector (`inference.TurnDetector`):**
   - Model *end-of-turn* multimodal bawaan (otomatis memakai `v1` di cloud atau fallback lokal `v1-mini`) yang memprediksi apakah pembicara sudah selesai satu giliran atau masih berhenti sejenak di tengah kalimat.
   - Mendukung **14 bahasa termasuk Bahasa Indonesia (`id`)**.
   - Dapat disesuaikan sensitivitasnya lewat `TurnHandlingOptions` dan `EndpointingOptions` (`mode`, `min_delay`, `max_delay`).
4. **Speaker Diarization & `stt.MultiSpeakerAdapter`:**
   - Pada STT yang mendukung diarization (seperti `deepgram.STT(..., enable_diarization=True)` atau `inference.STT("deepgram/nova-3", extra_kwargs={"diarize": True})`), setiap segmen membawa `speaker_id` (`S0`, `S1`, dll.).
   - `MultiSpeakerAdapter` dapat mendeteksi pembicara utama dan menekan transkrip pembicara latar (`suppress_background_speaker=True`) atau menandainya dengan format khusus (`background_format`).
5. **Keyterm Management (`STTContextOptions`):**
   - `keyterms`: daftar kata khusus/nama diri statis untuk membantu akurasi ejaan STT.
   - `keyterm_detection`: deteksi kata kunci otomatis di latar belakang (memakai LLM tambahan pada LiveKit Inference).
6. **Abstraksi & Adapter STT:**
   - **LiveKit Inference (`inference.STT`):** akses ke berbagai model (seperti `deepgram/nova-3`, `cartesia/ink-whisper`, `speechmatics/linden-1`, `google/gemini-3.5-transcribe-live`, `openai/gpt-live-transcribe`, `xai/stt-1` yang mendukung `"id"`) cukup dengan kredensial LiveKit Cloud.
   - **Plugin Provider:** integrasi langsung dengan API key sendiri (mis. `livekit-plugins-deepgram`).
   - **`stt.StreamAdapter`:** membungkus STT non-streaming (mis. REST atau model lokal seperti `faster-whisper`) bersama `silero.VAD` agar bekerja sebagai streaming STT.
   - **`stt.FallbackAdapter`:** memindahkan aliran transkripsi otomatis ke STT cadangan ketika STT utama mengalami gangguan.
7. **Metrik & Observability Bawaan:**
   - `ChatMessage.metrics` menyediakan `started_speaking_at`, `stopped_speaking_at`, `transcription_delay`, `end_of_turn_delay`, serta `new_message.transcript_confidence`.
   - `session_usage_updated` melacak pemakaian sumber daya sesi, dan LiveKit Cloud Dashboard menyediakan *Agent Observability* (trace, log, dan rekaman sesi).

---

## 4. Ringkasan Batas Gratis LiveKit Cloud (Paket *Build*)

Berdasarkan informasi harga resmi LiveKit (`lk docs pricing-info`):

| Komponen | Kuota Paket Build ($0/bulan) | Catatan |
| :--- | :--- | :--- |
| **WebRTC Minutes** | 5.000 menit / bulan | Agent self-hosted ikut terhitung sebagai peserta WebRTC |
| **Concurrent Connections** | 100 koneksi | Koneksi peserta bersamaan dalam room |
| **Agent Session Minutes** | 1.000 menit / bulan | Untuk agent yang di-deploy di LiveKit Cloud |
| **LiveKit Inference** | $2.50 credit, maks. 5 stream paralel | Contoh tarif STT `"id"`: `cartesia/ink-whisper` $0.003/mnt, `deepgram/nova-3` Multilingual $0.0058/mnt |
| **Background Noise Suppression** | Termasuk (*included*) | Berlaku untuk `ai-coustics` `QUAIL_L` & Krisp NC |
| **Voice Isolation** | 100 menit termasuk | Berlaku untuk `ai-coustics` `QUAIL_VF_S` / `QUAIL_VF_L` (setelah itu $0.0012/mnt) |
| **Agent Session Recordings** | 1.000 menit termasuk | Rekaman sesi di LiveKit Cloud |
| **Track Egress / Transcode** | 60 menit termasuk | Ekspor/rekaman audio-video per track |

*(Catatan teknis SDK: worker memakai `WORKER_PING_INTERVAL = 1.0s` dan `WORKER_PONG_TIMEOUT = 2.0s`, sehingga koneksi internet dengan jitter >2 detik dapat memicu warning `worker ping timed out` sebelum reconnect otomatis.)*

---

## 5. Batas Kemampuan Bawaan LiveKit (Yang Harus Dimodifikasi Sendiri)

Fitur-fitur berikut **tidak tersedia langsung** sebagai fitur jadi di LiveKit, sehingga harus dibangun atau dimodifikasi di kode aplikasi:

1. **Notulen Rapat 1 File & Ringkasan Otomatis:**
   - LiveKit menghasilkan stream transkrip per peserta secara real-time, bukan dokumen rapat gabungan.
   - Penggabungan transkrip seluruh peserta secara kronologis (`.txt`/`.md`) serta pembuatan ringkasan, poin keputusan, dan *action items* (misalnya dengan mengirim gabungan transkrip ke LLM saat sesi berakhir) harus diimplementasikan sendiri.
2. **Perbandingan Multi-STT Paralel pada Audio yang Sama:**
   - `AgentSession` hanya menjalankan satu STT aktif per sesi (`FallbackAdapter` bersifat cadangan saat gagal, bukan paralel).
   - Untuk membandingkan beberapa mesin STT secara bersamaan, audio dari `rtc.AudioStream` harus diduplikasi (*fan-out*) ke beberapa `RecognizeStream` secara manual.
3. **Kebocoran Akustik Lintas-Mikrofon (*Cross-Track Acoustic Bleed*):**
   - LiveKit memproses setiap track peserta secara independen dan tidak memiliki deduplikasi teks lintas-peserta.
   - Jika dua peserta berada dalam satu ruangan fisik tanpa headset sehingga suara satu orang masuk ke mikrofon peserta lain, transkrip ganda tetap bisa terjadi (meski `QUAIL_VF_S` dan `MultiSpeakerAdapter` membantu menekan suara yang lebih pelan).
4. **Kualitas Kosakata & Normalisasi Teks:**
   - Akurasi pengenalan bahasa daerah, istilah teknis, nama diri, maupun konsistensi format angka (kata vs digit) bergantung pada model STT yang dipakai serta pasca-pemrosesan (*post-processing*) di aplikasi.
5. **Evaluasi Riset (WER, CER, Ekspor CSV Terstruktur):**
   - Pencatatan terstruktur ke CSV/database dan perhitungan metrik evaluasi seperti *Word Error Rate* (WER) atau *Character Error Rate* (CER) terhadap *ground truth* harus dibuat di luar SDK inti.

---