"""
E2E test with real video: 2.mp4 -> FFmpeg -> whisper -> DB -> export
Run: SET PYTHONIOENCODING=utf-8 && py -3.11 tests/test_e2e_2mp4.py
"""
import os, sys, tempfile, shutil, time, subprocess

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT)
os.chdir(PROJECT)

TMP = tempfile.mkdtemp(prefix="e2e_2mp4_")
print(f"[TMP] {TMP}")

src = r"C:\Users\EKIA\Desktop\2.mp4"
video_copy = os.path.join(TMP, "2.mp4")
shutil.copy2(src, video_copy)
size_mb = os.path.getsize(video_copy) / 1024 / 1024
print(f"[OK] Copied 2.mp4 ({size_mb:.1f} MB)")

try:
    os.environ["WHISPER_DEBUG"] = "0"

    # 1. DB init
    from database.schema import init_database
    from database import repo as db_repo
    from config.models import Task, Segment, MediaInfo, TaskConfig

    db_path = os.path.join(TMP, "test.db")
    init_database(db_path)
    print("[OK] DB init")

    ffmpeg = os.path.join(PROJECT, "assets", "ffmpeg", "ffmpeg.exe")

    # 2. Get media info via ffprobe
    ffprobe = os.path.join(PROJECT, "assets", "ffmpeg", "ffprobe.exe")
    if os.path.isfile(ffprobe):
        r = subprocess.run(
            [ffprobe, "-v", "quiet", "-print_format", "json", "-show_format",
             "-show_streams", video_copy],
            capture_output=True, text=True, timeout=30
        )
        import json as _json
        info = _json.loads(r.stdout)
        duration = float(info["format"]["duration"])
        print(f"[OK] ffprobe: duration={duration:.1f}s, format={info['format']['format_name']}")
    else:
        duration = 0
        print("[WARN] ffprobe not found")

    # 3. FFmpeg extract audio -> 16kHz WAV
    extracted_wav = os.path.join(TMP, "extracted.wav")
    print("[..] Extracting audio with FFmpeg...")
    t0 = time.time()
    r = subprocess.run(
        [ffmpeg, "-y", "-i", video_copy,
         "-vn", "-ar", "16000", "-ac", "1", "-sample_fmt", "s16",
         extracted_wav],
        capture_output=True, text=True, timeout=300
    )
    if r.returncode == 0 and os.path.isfile(extracted_wav):
        wav_size = os.path.getsize(extracted_wav)
        wav_dur = wav_size / 16000 / 2  # 16-bit mono = 2 bytes/sample
        print(f"[OK] FFmpeg extracted: {wav_size} bytes (~{wav_dur:.1f}s audio) in {time.time()-t0:.1f}s")
    else:
        print(f"[FAIL] FFmpeg error: {r.stderr[:200]}")

    # 4. Save task
    task = Task(
        task_id="e2e-2mp4",
        media=MediaInfo(
            file_path=video_copy, file_name="2.mp4",
            duration=duration, file_size=os.path.getsize(video_copy),
            format="mp4", has_audio=True,
        ),
        config=TaskConfig(model_size="tiny", language="auto"),
        status="done",
    )
    db_repo.save_task(task)
    print(f"[OK] Task saved: {task.task_id}")

    # 5. Whisper transcribe
    import whisper
    print("[..] Loading whisper tiny model...")
    t0 = time.time()
    model = whisper.load_model("tiny")
    print(f"[OK] Model loaded in {time.time()-t0:.1f}s")

    print("[..] Transcribing (this may take a while)...")
    t0 = time.time()
    result = model.transcribe(extracted_wav, language="en", verbose=False)
    elapsed = time.time() - t0
    segs = result["segments"]
    print(f"[OK] Transcribed {len(segs)} segments in {elapsed:.1f}s")
    print(f"[OK] Detected language: {result.get('language', '?')}")

    # Print first 5 segments
    for i, seg in enumerate(segs[:5]):
        print(f"  [{seg['start']:.1f}-{seg['end']:.1f}] {seg['text'].strip()}")
    if len(segs) > 5:
        print(f"  ... and {len(segs)-5} more")

    # 6. Save segments to DB
    segments = []
    for i, seg in enumerate(segs):
        segments.append(Segment(
            segment_index=i,
            start=seg["start"], end=seg["end"],
            text=seg["text"].strip(),
            speaker="", is_edited=False, translated_text="",
        ))
    db_repo.save_segments(task.task_id, segments)

    # 7. Read back and verify
    loaded = db_repo.get_segments(task.task_id)
    assert len(loaded) == len(segments), f"Count mismatch: {len(loaded)} vs {len(segments)}"
    assert loaded[0].translated_text == ""
    print(f"[OK] DB roundtrip: {len(loaded)} segments, translated_text OK")

    # 8. Export all formats
    print("\n--- Exporting all formats ---")
    from core.exporter import Exporter
    from config.models import ExportConfig

    export_dir = os.path.join(TMP, "export")
    cfg = ExportConfig(
        output_dir=export_dir,
        include_speaker=False, include_timestamp=True,
    )
    os.makedirs(export_dir, exist_ok=True)

    count = 0
    for fmt in ["txt", "srt", "json", "md", "csv", "vtt", "lrc"]:
        ext = {"txt": ".txt", "srt": ".srt", "json": ".json", "md": ".md",
               "csv": ".csv", "vtt": ".vtt", "lrc": ".lrc"}[fmt]
        path = os.path.join(export_dir, f"2mp4_{fmt}{ext}")
        getattr(Exporter, f"_export_{fmt}")(segments, path, cfg)
        count += 1

    files = sorted(os.listdir(export_dir))
    total_bytes = sum(os.path.getsize(os.path.join(export_dir, f)) for f in files)
    print(f"[OK] {count} files, {total_bytes} total bytes:")
    for f in files:
        sz = os.path.getsize(os.path.join(export_dir, f))
        print(f"      {f} ({sz} bytes)")

    # 9. Verify TXT content
    txt_path = os.path.join(export_dir, "2mp4_txt.txt")
    if os.path.isfile(txt_path):
        content = open(txt_path, "r", encoding="utf-8").read()
        lines = content.strip().split("\n")
        print(f"[OK] TXT: {len(content)} chars, {len(lines)} lines")
        for line in lines[:5]:
            print(f"  > {line[:80]}")
        if len(lines) > 5:
            print(f"  > ... ({len(lines)-5} more lines)")

    print("\n" + "=" * 50)
    print("ALL CHECKS PASSED")
    print(f"Video: {size_mb:.1f} MB, Duration: {duration:.1f}s, Segments: {len(segs)}")
    print(f"Exports: {export_dir}")
    print("=" * 50)

except Exception as e:
    import traceback
    print(f"\n[FAIL] {e}")
    traceback.print_exc()
finally:
    pass  # keep TMP for inspection
    print(f"\n[TMP preserved] {TMP}")
