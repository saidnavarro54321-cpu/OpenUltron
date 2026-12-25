"""Spanish (with Nicaraguan voseo) works wherever Ultron acts on the user's words."""

import types

import pytest

from ultron import spanish
from ultron.server import assistant_tools
from ultron.server import ultron_brain as b


@pytest.mark.parametrize(
    "text",
    [
        "Listo.",
        "Sí",
        "Hola, ¿cómo estás?",
        "Abrí la calculadora",
        "borrá ese correo",
        "Tenés dos reuniones hoy.",
        "recordame llamar a mi mama manana",
        "pasame el PDF del cliente que mandó ayer",
    ],
)
def test_spanish_is_recognised(text):
    assert spanish.is_spanish(text)


@pytest.mark.parametrize(
    "text",
    [
        "Done.",
        "Yes, sir?",
        "Open the LA Times",
        "No, let me see it",
        "Send an email to José about the invoice",
        "It's 5:12 PM.",
        "Haan sir, koi aur baat?",
        "Você não precisa",
        "Opening YouTube now.",
    ],
)
def test_other_languages_are_not_spanish(text):
    assert not spanish.is_spanish(text)


@pytest.mark.parametrize(
    ("said", "english"),
    [
        ("¿Qué hora es?", "what time is it"),
        ("Ultron, subile al volumen pues", "volume up"),
        ("subile", "volume up"),
        ("bajá el volumen un poco", "volume down"),
        ("Poné el volumen al 30%", "volume 30"),
        ("volumen al 30 por ciento", "volume 30"),
        ("oye Ultron, abrime la calculadora por favor", "open calculadora"),
        ("Abre Spotify", "open spotify"),
        ("bajá la página", "scroll down"),
        ("bloqueá la compu", "lock pc"),
        ("activá el modo piloto", "pilot mode"),
        ("quitá el modo piloto", "stop pilot mode"),
        ("aprendé mi voz", "learn my voice"),
    ],
)
def test_instant_commands(said, english):
    assert spanish.command(said) == english
    text = b._FILLER.sub("", english)
    assert any(p.fullmatch(text) for p, _ in b._INSTANT), english


@pytest.mark.parametrize(
    "said",
    [
        "abrí el correo y borrá todo lo de ayer, el primero no",
        "qué opinás de esto",
        "no subás el volumen",
    ],
)
def test_longer_requests_go_to_the_model(said):
    assert spanish.command(said) is None


def test_the_time_is_asked_and_told_in_spanish(monkeypatch):
    monkeypatch.setattr(b, "_run_tool", lambda *a: pytest.fail("no tool needed"))
    out = "".join(b.reply_stream("es1", [{"role": "user", "content": "¿qué hora es?"}]))
    assert out.startswith(("Son las", "Es la"))
    out = "".join(
        b.reply_stream("es2", [{"role": "user", "content": "qué día es hoy"}])
    )
    assert out.startswith("Hoy es") and " de " in out


@pytest.mark.parametrize(
    "said", ["Sí", "dale pues", "sí, dale", "hacelo", "mandalo pues"]
)
def test_yes(said):
    assert b._says_yes(said)


@pytest.mark.parametrize(
    "said",
    [
        "sí pero esperá",
        "dale volumen",
        "si podés mañana",
        "no",
        "mejor no",
        "para nada",
    ],
)
def test_not_a_yes(said):
    assert not b._says_yes(said)


def test_a_yes_in_spanish_runs_the_pending_action_and_a_no_drops_it(monkeypatch):
    ran = []
    mod = types.SimpleNamespace(
        __name__="fake", execute=lambda action, args: ran.append(action) or "Done."
    )
    monkeypatch.setattr(b, "_modules", lambda: [mod])
    monkeypatch.setattr(b, "log_action", lambda *a: None)
    draft = {"kind": "pc", "mod": "fake", "action": "x", "args": {}, "say": "Click?"}

    def say(text):
        b._DRAFTS["es3"] = {**draft, "ts": b.time.time()}
        return "".join(b.reply_stream("es3", [{"role": "user", "content": text}]))

    assert say("mejor no") == "Va, cancelado." and ran == []
    assert say("dale pues") == "Listo." and ran == ["x"]


def test_tools_that_need_the_users_words_hear_spanish():
    asked = assistant_tools._asked
    assert asked("recordame pagar la luz a las 5", "nope", spanish.REMIND)
    assert asked("anotá que me gusta el café", "nope", spanish.REMEMBER)
    assert asked("olvidá eso", "nope", spanish.FORGET)
    assert asked("qué hay en mi pantalla", "nope", spanish.SCREEN)
    assert not asked("abrí el correo", "nope", spanish.REMIND)
    assert not asked("abrí el correo", "nope", spanish.FORGET)


def test_pc_tasks_and_live_questions():
    assert b._PC_TASK.search("dale clic al primero")
    assert b._PC_TASK.search("Buscá zapatos en Amazon")
    assert not b._PC_TASK.search("contame un chiste")
    assert b._WEATHER_ES.search("cómo está el clima en Managua")[1] == "Managua"
    assert b._LIVE_Q.search("a cuánto está el dólar")
    assert b._PERSONAL.search("tengo correos nuevos")


def test_the_model_is_told_to_use_vos(monkeypatch):
    monkeypatch.delenv("ULTRON_REPLY_LANGUAGE", raising=False)
    assert "«vos»" in spanish.reply_rule("abrí mi correo")
    assert spanish.reply_rule("open my mail") == ""


class _Whisper:
    def __init__(self, **chance):
        self.chance = chance

    def detect_language(self, _audio):
        best = max(self.chance, key=self.chance.get)
        return best, self.chance[best], list(self.chance.items())


def test_only_the_users_languages_are_heard(monkeypatch):
    monkeypatch.delenv("ULTRON_LANGUAGES", raising=False)
    # Whisper's first guess is Portuguese; the user doesn't speak it.
    assert spanish.heard_language(_Whisper(pt=0.6, es=0.3, en=0.1), None) == "es"
    assert spanish.heard_language(_Whisper(en=0.7, es=0.3), None) == "en"
    assert spanish.heard_language(object(), None) is None
    monkeypatch.setenv("ULTRON_LANGUAGES", "")
    assert spanish.heard_language(_Whisper(pt=1.0), None) is None


def test_the_voice_follows_the_sentence():
    voice = pytest.importorskip("ultron.ultron_voice")
    assert voice.voice_for("Listo, ya abrí tu correo.") == voice.SPANISH_VOICE
    assert voice.voice_for("Done.") == voice.VOICE
    assert voice.voice_for("नमस्ते") == voice.HINDI_VOICE


def test_stop_and_wake_words():
    desktop = pytest.importorskip("ultron.ultron_desktop")
    for said in ("pará", "Pará pues", "callate", "ya basta", "stop"):
        assert desktop._STOP.match(said), said
    assert not desktop._STOP.match("para mañana poneme una alarma")
    assert desktop._WAKE_PREFIX.sub("", "Oye Ultrón, abrí YouTube") == "abrí YouTube"


@pytest.mark.parametrize(
    "english",
    [
        "It's 3:05 PM.",
        "It's 1:05 PM.",
        "Today is Tuesday, 22 December 2026.",
        "Done.",
        "Volume set to about 50%.",
        "Volume up 10%.",
        "Volume down 10%.",
        "PC locked.",
        "Okay, cancelled.",
        "Opened Ultron's own browser.",
        "Opened Spotify.",
        "Spotify was already open; I brought it to the front.",
        "Searching Google for cats.",
    ],
)
def test_every_fixed_reply_gets_the_spanish_voice(english):
    reply = spanish.answer(english)
    assert reply != english and spanish.is_spanish(reply), reply
