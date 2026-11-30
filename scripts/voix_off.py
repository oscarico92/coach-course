"""Génère la voix off de la vidéo avec edge-tts (voix neuronales Microsoft, accès Internet requis).

    pip install edge-tts
    python scripts/voix_off.py                 # un fichier MP3 par séquence dans video/voix/
    python scripts/voix_off.py --voix en-US-GuyNeural

Les textes et leurs créneaux (secondes dans la vidéo montée) sont dans video/voix_off.json.
Si ffmpeg est installé, le script assemble aussi video/voix/voix_off.wav, calée sur ces créneaux (une séquence trop
longue pour son créneau est légèrement accélérée), à passer à scripts/montage_video.py --voix.
"""
import argparse
import asyncio
import json
import shutil
import subprocess
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "video" / "voix_off.json"
OUT = ROOT / "video" / "voix"


async def generer(segments, voix, refaire=False):
    """Un MP3 par séquence. Ceux déjà générés avec la même voix sont gardés (relancer après une coupure réseau
    ne refait que les manquants) ; jusqu'à 3 essais par séquence."""
    OUT.mkdir(parents=True, exist_ok=True)
    marque = OUT / "voix.txt"
    if refaire or not marque.exists() or marque.read_text(encoding="utf-8") != voix:
        for f in OUT.glob("*.mp3"):
            f.unlink()
        marque.write_text(voix, encoding="utf-8")
    for s in segments:
        chemin = OUT / f"{s['id']}.mp3"
        if chemin.exists() and chemin.stat().st_size > 0:
            print(f"  {chemin.name} (déjà là)")
            continue
        for essai in range(3):
            try:
                await edge_tts.Communicate(s["texte"], voix).save(str(chemin))
                break
            except Exception as e:   # coupure réseau, limite du service
                chemin.unlink(missing_ok=True)
                if essai == 2:
                    raise SystemExit(f"Échec sur {s['id']} : {e}. Relancer le script : les séquences faites sont gardées.")
                await asyncio.sleep(3)
        print(f"  {chemin.name}")


def duree(chemin):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(chemin)],
                         capture_output=True, text=True, check=True).stdout
    return float(out)


def assembler(segments):
    """Place chaque séquence à son début (adelay), accélère au plus de 25 % celles qui dépassent leur créneau."""
    cmd, filtres, labels = ["ffmpeg", "-y"], [], []
    for i, s in enumerate(segments):
        chemin = OUT / f"{s['id']}.mp3"
        cmd += ["-i", str(chemin)]
        creneau = s["fin"] - s["debut"]
        tempo = min(max(duree(chemin) / creneau, 1.0), 1.25)
        if tempo > 1.0:
            print(f"  {s['id']} : {duree(chemin):.1f} s pour {creneau:.1f} s, accéléré x{tempo:.2f}")
        ms = int(s["debut"] * 1000)
        filtres.append(f"[{i}:a]atempo={tempo:.3f},adelay={ms}|{ms}[a{i}]")
        labels.append(f"[a{i}]")
    filtres.append("".join(labels) + f"amix=inputs={len(segments)}:normalize=0:duration=longest,apad=whole_dur={segments[-1]["fin"]:.2f}[out]")
    cmd += ["-filter_complex", ";".join(filtres), "-map", "[out]", "-c:a", "pcm_s16le", str(OUT / "voix_off.wav")]
    subprocess.run(cmd, check=True, capture_output=True)
    print(f"\nÉcrit : {OUT / 'voix_off.wav'}\nPuis : python scripts/montage_video.py --demo video/capture_demo.mp4 --voix video/voix/voix_off.wav")


def main():
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    p = argparse.ArgumentParser()
    p.add_argument("--voix", default=spec["voix"])
    p.add_argument("--refaire", action="store_true", help="régénère toutes les séquences")
    args = p.parse_args()
    print(f"Voix : {args.voix}")
    asyncio.run(generer(spec["segments"], args.voix, args.refaire))
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        assembler(spec["segments"])
    else:
        print("\nffmpeg absent : les MP3 sont dans video/voix/, à assembler ailleurs.")


if __name__ == "__main__":
    main()
