#!/usr/bin/env python3
"""Rebuild the logo and the videos shown when something cannot be played.

Needs rsvg-convert and ffmpeg. The results are committed, so this only has to run after
changing the drawing or the texts below.
"""

import subprocess
import tempfile
from pathlib import Path

STATIC = Path(__file__).parents[1] / "redalia" / "static"

TEXTS = {
    "invalid_key": (
        ("Chiave non valida", "Controlla chiave e abbonamento", "nella pagina di configurazione."),
        ("Key not valid", "Check your key and subscription", "on the configuration page."),
    ),
    "new_device": (
        ("Accesso da autorizzare", "Apri l'email del tuo servizio debrid", "e conferma, poi riprova."),
        ("Access to be allowed", "Open the email of your debrid service", "and confirm, then try again."),
    ),
    "not_cached": (
        ("Non è pronta", "Questa release non è nella cache", "del servizio. Provane un'altra."),
        ("Not ready", "This release is not cached", "on the service. Try another one."),
    ),
    "downloading": (
        ("Download in corso", "Il servizio sta scaricando questa", "release. Riprova più tardi."),
        ("Downloading", "The service is downloading this", "release. Try again later."),
    ),
    "limit": (
        ("Limite raggiunto", "Il tuo account ha raggiunto un limite", "del servizio. Riprova più tardi."),
        ("Limit reached", "Your account reached a limit", "of the service. Try again later."),
    ),
    "blocked": (
        ("Release rifiutata", "Il servizio non permette", "questa release. Provane un'altra."),
        ("Release refused", "The service does not allow", "this release. Try another one."),
    ),
    "no_file": (
        ("Episodio non trovato", "Questa release non contiene", "il video richiesto. Provane un'altra."),
        ("Episode not found", "This release does not contain", "the video. Try another one."),
    ),
    "error": (
        ("Qualcosa non ha funzionato", "Il servizio non ha risposto bene.", "Riprova tra poco."),
        ("Something went wrong", "The service did not answer properly.", "Try again soon."),
    ),
}  # fmt: skip


def petals(count: int, offset: float, path: str, color: str) -> str:
    shapes = "".join(
        f'<path d="{path}" transform="rotate({offset + i * 360 / count:g})"/>' for i in range(count)
    )
    return f'<g fill="{color}" transform="translate(128 128)">{shapes}</g>'


def flower() -> str:
    """Dalia's flower, with a play button for a heart."""
    return (
        petals(16, 0, "M0 -40C-21.25 -67.3 -17 -102.4 0 -118C17 -102.4 21.25 -67.3 0 -40Z", "#7A1F3D")
        + petals(16, 11.25, "M0 -32C-18.75 -54.4 -15 -83.2 0 -96C15 -83.2 18.75 -54.4 0 -32Z", "#A32A4E")
        + petals(12, 0, "M0 -22C-17.5 -40.2 -14 -63.6 0 -74C14 -63.6 17.5 -40.2 0 -22Z", "#C8446A")
        + '<circle cx="128" cy="128" r="42" fill="#F2C14E"/>'
        '<path d="M117 109L148 128L117 147Z" fill="#7A1F3D" stroke="#7A1F3D" '
        'stroke-width="8" stroke-linejoin="round"/>'
    )  # fmt: skip


def slide(lines: tuple[str, str, str]) -> str:
    title, *body = lines
    rows = "".join(f'<text x="560" y="{400 + i * 48}" font-size="36">{t}</text>'
                   for i, t in enumerate(body))  # fmt: skip
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720">'
        '<rect width="1280" height="720" fill="#2B0A17"/>'
        f'<g transform="translate(110 170) scale(1.48)">{flower()}</g>'
        '<g fill="#FBE4EA" font-family="Noto Sans, DejaVu Sans, sans-serif">'
        f'<text x="560" y="325" font-size="50" font-weight="700">{title}</text>{rows}</g></svg>'
    )


def png(svg: Path, out: Path, *size: str) -> None:
    subprocess.run(["rsvg-convert", *size, "-o", out, svg], check=True)  # noqa: S603, S607


def main() -> None:
    logo = STATIC / "logo.svg"
    logo.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" role="img" '
        f'aria-label="ReDalia">{flower()}</svg>\n'
    )
    png(logo, STATIC / "logo.png", "-w", "256")
    videos = STATIC / "videos"
    videos.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        svg, still = Path(tmp, "slide.svg"), Path(tmp, "slide.png")
        for name, translations in TEXTS.items():
            for language, lines in zip(("it", "en"), translations, strict=True):
                svg.write_text(slide(lines))
                png(svg, still)
                command = (
                    f"ffmpeg -v error -y -loop 1 -framerate 5 -i {still} "
                    "-f lavfi -i anullsrc=r=44100:cl=stereo -t 15 -c:v libx264 -preset veryslow "
                    "-tune stillimage -crf 28 -pix_fmt yuv420p -c:a aac -b:a 32k -shortest "
                    f"-movflags +faststart {videos / f'{name}.{language}.mp4'}"
                )
                subprocess.run(command.split(), check=True)  # noqa: S603


if __name__ == "__main__":
    main()
