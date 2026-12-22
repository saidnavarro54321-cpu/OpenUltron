"""Spanish next to English, for someone who speaks both and mixes them.

Ultron decides many things by the user's own words ("remind me", "open", "stop"), and
those lists were English. This holds their Spanish side, with Nicaraguan voseo (abrí,
poné, recordame, dale pues) as well as tú and usted. Everything is compared without
accents, because speech-to-text drops them and typing does too.

Standard library only.
"""

from __future__ import annotations

import os
import re
import unicodedata
from typing import Any


def bare(text: str) -> str:
    """Lower case, no accents: "Subí" -> "subi", "mañana" -> "manana"."""
    return "".join(
        c
        for c in unicodedata.normalize("NFD", text.lower())
        if unicodedata.category(c) != "Mn"
    )


class Either:
    """An English pattern and its Spanish twin, used like one compiled pattern. The
    Spanish one sees the text without accents."""

    def __init__(self, english: re.Pattern[str], spanish: str):
        self.english, self.spanish = english, re.compile(spanish, re.I)

    def search(self, text: str) -> re.Match[str] | None:
        return self.english.search(text) or self.spanish.search(bare(text))

    def match(self, text: str) -> re.Match[str] | None:
        return self.english.match(text) or self.spanish.match(bare(text))

    def fullmatch(self, text: str) -> re.Match[str] | None:
        return self.english.fullmatch(text) or self.spanish.fullmatch(bare(text))


# -- which language is this? -----------------------------------------------------------

# Words that are Spanish and nothing else here; then words English or a name also has.
_STRONG = set(
    "abre abri abrime abreme abierto ahi ahora alguna alguno anda aqui asi ayer "
    "bajale bueno buenas buenos busca buscame calle cerra cierra clima como "
    "correo correos cual cuando cuanto cuantos cuanta dale deci decime dime del "
    "desde despues donde ella ellos encontre entonces eres eso esta estan estas "
    "este esto estoy fecha gracias hace hacelo hacer haceme hacia hasta hay hazlo "
    "hizo hola hoy jueves lista listo llama lluvia lo los lunes luego manana "
    "mandale martes mensaje mensajes mi miercoles mira mis mucho muy nada "
    "necesito nunca otra otro pantalla para pero podes poder ponele pone poneme "
    "por porque pregunta pues puede puedes que queres quien quiero quieres "
    "recordame sabado senor siempre siguiente sos subi subile tarea tarde "
    "temprano tenes tengo tiene tienes todas todo todos tus una unas unos usted "
    "vamos veces ventana viernes vos voy y ya hecho cancela cancelado cerrado "
    "enviado perdon si mejor dejalo espera detente callate borra borrar apaga "
    "prende"
    " volumen brillo compu bloqueada baje buscando abriendo".split()
)
_WEAK = set("a al con de el en es la las le me no o se son sin su te tu un va".split())


def is_spanish(text: str) -> bool:
    """Spanish rather than English, also for one short sentence. A Spanish name inside
    an English sentence doesn't count."""
    if re.search("[¿¡]|\\w*ñ", text):
        return True
    if re.search("[ãõçèêœ\u0900-\u097f]", text.lower()):  # Portuguese, French, Hindi
        return False
    words = re.findall(r"[a-z']+", bare(text))
    strong = sum(w in _STRONG for w in words)
    # "abrí", "apagá": an accented lower-case word is Spanish; "José" is a name.
    strong += sum(
        bare(w) not in _STRONG for w in re.findall(r"\b[a-z]*[áéíóú][a-z]*\b", text)
    )
    weak = sum(w in _WEAK for w in words)
    return strong >= 1 and strong + weak >= 0.35 * len(words)


def languages() -> list[str]:
    """The languages the user speaks (ULTRON_LANGUAGES, "es,en" unless set). Empty:
    let Whisper choose among all of them."""
    raw = os.environ.get("ULTRON_LANGUAGES", "es,en")
    return [p for p in re.split(r"[\s,]+", raw.strip().lower()) if p]


def heard_language(model: Any, audio: Any) -> str | None:
    """Which of the user's languages this audio is. Whisper guessing among 99 takes an
    accent or a short "sí" for Portuguese or Italian; between two it rarely misses."""
    mine = languages()
    if len(mine) < 2:
        return mine[0] if mine else None
    try:
        _best, _p, every = model.detect_language(audio)
        chance = dict(every)
        return max(mine, key=lambda code: chance.get(code, 0.0))
    except Exception:  # an English-only model, or an older library: it decides alone
        return None


# Shown to Whisper before the audio: it then expects these words.
STT_HINT = (
    "Ultron, abrí YouTube. Decime qué correos tengo. Poné música, subile al volumen, "
    "recordame la reunión de mañana. Dale pues. Telegram, Gmail, calendario, Chrome."
)


def reply_rule(said: str) -> str:
    """What the model is told about the language to answer in."""
    if os.environ.get("ULTRON_REPLY_LANGUAGE", "").strip() or not is_spanish(said):
        return ""
    return (
        " The user is speaking Spanish now: reply in natural Nicaraguan Spanish, with "
        "«vos» (decime, querés, podés, tenés), short and plain, and never say 'sir'. "
        "Names of buttons, apps and sites stay exactly as they are on screen."
    )


# -- instant commands ------------------------------------------------------------

_LEAD = re.compile(
    r"^\W*((oye|oi|ey|hey|ok|hola|mira|ve|bueno)\W+)?(ultron\W+)?"
    r"((por favor|porfa|podes|puedes|me podes|me puedes|podrias)\W+)?"
)
_TAIL = re.compile(r"(\W+(por favor|porfa|pues|ultron|hombre|ahora|ya))*\W*$")
_MACHINE = r"(pc|compu|computadora|laptop|maquina|pantalla)"
_ON = r"(activa|activa el|pone|pon|entra en|entra al|enciende|encende|prende)"
_OFF = r"(desactiva|desactiva el|quita|quita el|sal del|sali del|apaga|apaga el)"
# (the whole sentence, without accents) -> the English command Ultron already knows
_COMMANDS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(p), english)
    for p, english in [
        (r"(que hora es|que horas son|decime la hora|dime la hora)", "what time is it"),
        (
            r"(que (dia|fecha) (es( hoy)?|estamos)|a que estamos)",
            "what day is it",
        ),
        (
            r"(pone(le)?|pon(le)?|sube|subi|baja|deja)?( ?el)? ?volumen (al|a|en) "
            r"(?P<n>\d{1,3})( por ciento| ?%)?",
            r"volume \g<n>",
        ),
        (
            r"((sube|subi|aumenta)(me|le)?( mas)?( al| el| a el)? volumen|subile|"
            r"subele|mas volumen)( un poco| mas)?",
            "volume up",
        ),
        (
            r"((baja|reduci|reduce)(me|le)?( mas)?( al| el| a el)? volumen|bajale|"
            r"menos volumen)( un poco| mas)?",
            "volume down",
        ),
        (r"(silencia|silencialo|mutea|quita(le)? el (sonido|volumen))", "mute"),
        (
            r"(pausa|pausala|pausalo|pone(le)? pausa|ponle pausa|dale pausa)"
            r"( (a )?(la|el) (musica|cancion|video))?",
            "pause",
        ),
        (
            r"(reproduci|reproduce|dale play|pone(le)? play|ponle play|segui|sigue)"
            r"( (con )?(la|el) (musica|cancion|video))?",
            "play",
        ),
        (
            r"((pone|pon) )?(la )?(siguiente|proxima) (cancion|rola)|"
            r"(pasa|salta|cambia)(le)? (la|de) cancion",
            "next song",
        ),
        (r"((pone|pon) )?(la )?cancion anterior", "previous song"),
        (r"(baja|bajale|desliza)( en| a)?( la)? pagina|mas abajo", "scroll down"),
        (r"(sube|subi|subile)( en| a)?( la)? pagina|mas arriba", "scroll up"),
        (r"(la )?(siguiente|proxima) pestana|(la )?pestana siguiente", "next tab"),
        (r"(la )?pestana anterior", "previous tab"),
        (
            r"volve( a)?( atras)?|regresa(te)?|vuelve( a)?( atras)?|pagina anterior",
            "go back",
        ),
        (
            r"((pone|pon|sube|subi|baja)(le)? )?(el )?brillo (al|a|en) "
            r"(?P<n>\d{1,3})( por ciento| ?%)?",
            r"brightness \g<n>",
        ),
        (rf"(bloquea|bloqueame|bloqueala)( (la|mi) {_MACHINE})?", "lock pc"),
        (
            r"(que hay|que ves|que miras|que dice|lee|leeme|mira) (en )?"
            r"(la|mi) pantalla",
            "what's on my screen",
        ),
        (rf"({_ON} )?(el )?modo piloto", "pilot mode"),
        (rf"{_OFF} modo piloto", "stop pilot mode"),
        (rf"({_ON} )?(el )?modo (vision|camara)", "vision mode"),
        (rf"{_OFF} modo (vision|camara)", "stop vision mode"),
        (r"(aprende|aprendete|graba) mi voz", "learn my voice"),
        (r"(olvida|olvidate de|borra) mi voz", "forget my voice"),
        (r"reiniciate", "restart yourself"),
        (
            r"(abri|abre|abrime|abreme|abra) (la |el |los |las )?"
            r"(?P<app>[a-z][a-z ]{1,30})",
            r"open \g<app>",
        ),
    ]
]


def command(said: str) -> str | None:
    """A one-step Spanish command as the English one Ultron already runs, or None."""
    text = _TAIL.sub("", _LEAD.sub("", bare(said)))
    for pattern, english in _COMMANDS:
        if m := pattern.fullmatch(text):
            return m.expand(english)
    return None


_ANSWERS = [
    (r"It's (\d+:\d\d) AM\.", r"Son las \1 de la mañana."),
    (r"It's (12:\d\d|[1-6]:\d\d) PM\.", r"Son las \1 de la tarde."),
    (r"It's (\d+:\d\d) PM\.", r"Son las \1 de la noche."),
    (r"Done\.|Done: .*", "Listo."),
    (r"Volume set to about (\d+)%\.", r"Volumen al \1%."),
    (r"Volume up 10%\.", "Subí el volumen."),
    (r"Volume down 10%\.", "Bajé el volumen."),
    (r"PC locked\.", "Compu bloqueada."),
    (r"Okay, cancelled\.", "Va, cancelado."),
    (r"Opened Ultron's own browser\.", "Abrí el navegador de Ultron."),
    (r"Opened (.+)\.", r"Abrí \1."),
    (r"(.+) was already open; I brought it to the front\.", r"\1 ya estaba abierto."),
    (r"Searching Google for (.+)\.", r"Buscando \1 en Google."),
]
_DAYS = "lunes martes miércoles jueves viernes sábado domingo".split()
_MONTHS = (
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre "
    "diciembre"
).split()


def answer(text: str) -> str:
    """Ultron's short fixed replies in Spanish; anything else comes back unchanged."""
    from datetime import datetime

    if m := re.fullmatch(r"Today is (\w+, \d\d \w+ \d{4})\.", text):
        d = datetime.strptime(m[1], "%A, %d %B %Y")
        return f"Hoy es {_DAYS[d.weekday()]} {d.day} de {_MONTHS[d.month - 1]}."
    for pattern, spanish in _ANSWERS:
        if m := re.fullmatch(pattern, text):
            out = m.expand(spanish)
            return re.sub(r"^Son las (0?1:)", r"Es la \1", out)
    return text


# A yes or no to "say yes to do it". Only the whole sentence counts as a yes.
_YES = re.compile(
    r"\W*(si|claro|dale|adelante|confirmo|confirmado|hazlo|hacelo|hagalo|mandalo|"
    r"mandala|envialo|enviala)(\W+(si|dale|pues|hombre|senor|por favor|porfa|ultron))"
    r"{0,3}\W*"
)
_NO = re.compile(
    r"\W*(no|cancela(r|lo|la)?|deten(te|lo)|detenelo|dejalo|deja|para|espera|"
    r"mejor no)\b"
)


def yes(said: str) -> bool:
    return _YES.fullmatch(bare(said)) is not None


def no(said: str) -> bool:
    return _NO.match(bare(said)) is not None


# -- the user's own words that allow a tool -----------------------------------

REMEMBER = (
    r"\b(recorda|recuerda|recordate|acordate|acuerdate|anota|apunta|guarda (esto|eso)|"
    r"no (te )?olvides|tene en cuenta|ten en cuenta)\b"
)
FORGET = r"\b(olvida|olvidate|olvidalo|borra|elimina|quita)\b"
REMIND = (
    r"\b(recordame|recuerdame|recordarme|recordatorio|alarma|avisame|avisarme|"
    r"despertame|despiertame|acordame|haceme acordar|hazme acordar)\b"
)
SCREEN = r"\b(pantalla|monitor|ventana|que (es|dice) esto|(mira|ve|lee) esto)\b"
CLIPBOARD = r"\b(portapapeles|copie|copiado|copiaste|copia|pega|pegar|pegalo)\b"
