"""Assemble la vidéo de démonstration : séquences animées (video/clips/) + capture d'écran de la démo.

    python scripts/montage_video.py --demo capture_demo.mp4
    python scripts/montage_video.py --demo capture_demo.mp4 --voix voix_off.m4a   # voix off enregistrée à part

Ordre : intro (10 s) -> architecture (20 s) -> démo -> résultats (25 s) -> fin (6 s), en 1920x1080, 30 i/s.
Le son de la capture est gardé (micro enregistré pendant la démo) ; les séquences animées sont muettes.
Avec --voix, la piste fournie remplace tout le son (à caler sur la durée totale affichée).
La consigne demande 3 à 5 minutes : le script affiche la durée finale et prévient si elle sort de cet intervalle.
Nécessite ffmpeg et ffprobe dans le PATH.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLIPS = ROOT / "video" / "clips"
AVANT = ["intro.mp4", "architecture.mp4"]
APRES = ["resultats.mp4", "fin.mp4"]


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    return float(data["format"]["duration"]), any(s["codec_type"] == "audio" for s in data["streams"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--demo", required=True, help="capture d'écran de la démo (n'importe quelle résolution)")
    p.add_argument("--voix", help="voix off pour toute la vidéo (remplace le son)")
    p.add_argument("--out", default=str(ROOT / "video" / "coach-course_demo.mp4"))
    args = p.parse_args()

    segments = [CLIPS / c for c in AVANT] + [Path(args.demo)] + [CLIPS / c for c in APRES]
    for s in segments:
        if not s.exists():
            sys.exit(f"Fichier introuvable : {s}")

    cmd, filters, labels = ["ffmpeg", "-y"], [], []
    for s in segments:
        cmd += ["-i", str(s)]
    total = 0.0
    for i, s in enumerate(segments):
        duration, has_audio = probe(s)
        total += duration
        filters.append(f"[{i}:v]scale=1920:1080:force_original_aspect_ratio=decrease,"
                       f"pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0x0b1020,fps=30,format=yuv420p,setsar=1[v{i}]")
        if has_audio:
            filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo[a{i}]")
        else:
            filters.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={duration:.3f}[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    filters.append("".join(labels) + f"concat=n={len(segments)}:v=1:a=1[v][a]")

    audio_map = "[a]"
    if args.voix:
        cmd += ["-i", args.voix]
        filters.append(f"[{len(segments)}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=duration={total:.3f},apad=whole_dur={total:.3f}[voix]")
        filters.append("[a]anullsink")   # son des séquences remplacé par la voix off
        audio_map = "[voix]"
    cmd += ["-filter_complex", ";".join(filters), "-map", "[v]", "-map", audio_map,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart", args.out]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(cmd, check=True)

    m, s = divmod(round(total), 60)
    print(f"\nÉcrit : {args.out} ({m} min {s:02d} s)")
    if not 180 <= total <= 300:
        print("Attention : la consigne demande 3 à 5 minutes. Ajuster la longueur de la capture de démo.")


if __name__ == "__main__":
    main()
