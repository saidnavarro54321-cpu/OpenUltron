"""What needs the user's yes, in the languages people really use on their PC.

A Spanish Windows shows "Enviar", "Pagar" and "Eliminar": an English-only list lets
those clicks run without asking. The word lists and the way text is read (invisible
characters, accents and lookalike letters) are adapted from Freefall
(https://github.com/walidboulanouar/freefall, MIT; see NOTICE). More words here only
ever mean more questions, never fewer.

Standard library only, so it can be checked on its own: python risk_words.py
"""

from __future__ import annotations

import re
import unicodedata

_RISKY_WORDS = (
    # es
    "envía|envíe|enviar|envia|enviando|envío|envíos|manda|mandar|borra|borrar|borrando|"
    "elimina|eliminar|eliminando|eliminación|suprimir|suprime|compra|comprar|comprando|"
    "paga|pagar|pagando|pago|pagos|publica|publicar|transfiere|transferir|transferencia|"
    "contraseña|contraseñas|iniciar sesión|cerrar sesión|darse de baja|darme de baja|"
    "cancelar (?:la |mi )?suscripción|realizar pedido|hacer pedido|finalizar compra|"
    "responder|comentar|compartir|suscribirse|donar|reservar|instalar|desinstalar|"
    "formatear|restablecer|reiniciar|apagar|vaciar(?: la)? papelera|permitir|conceder|"
    "acepto|aceptar y \\w+|confirmar|"
    # pt
    "envie|envio|apague|exclua|excluir|excluindo|exclusão|apagando|compre|pague|publique|"
    "transfira|senha|senhas|pagamento|pagamentos|remover|removendo|"
    # fr
    "envoie|envoyer|envoyez|envoi|supprime|supprimer|supprimez|suppression|efface|effacer|"
    "achète|acheter|achat|paie|paye|payer|payez|paiement|paiements|publie|publier|"
    "transférer|virement|soumettre|retirer|mot de passe|mots de passe|se connecter|"
    "désabonner|se désabonner|commander|valider la commande|"
    # de
    "sende|senden|schicken|absenden|abschicken|versenden|lösche|löschen|löschung|kaufen|"
    "bezahlen|bezahlung|zahlen|zahlung|veröffentlichen|überweisen|einreichen|entfernen|"
    "passwort|kennwort|anmelden|einloggen|abbestellen|bestellen"
)
_OUTBOUND_WORDS = (
    "enviar|envía|mandar|publicar|responder|comentar|compartir|comprar|pagar|transferir|"
    "realizar pedido|finalizar compra|envoyer|publier|répondre|payer|acheter|senden|"
    "absenden|veröffentlichen|antworten|bezahlen|kaufen"
)
_SEARCH_WORDS = (
    "buscar|búsqueda|busca|barra de direcciones|filtrar|encontrar|rechercher|suche|"
    "pesquisar"
)
_SECRET_WORDS = (
    r"pass(?:word|code|phrase)|pin|nip|otp|cvv|cvc|card number|contraseña|"
    r"clave (?:de acceso|secreta|dinámica)|"
    r"código de (?:seguridad|verificación|acceso|confirmación)|"
    r"número de (?:la )?tarjeta|senha|número do cartão|mot de passe|numéro de carte|"
    r"passwort|kennwort|kartennummer"
)


def _bare(text: str) -> str:
    """*text* without its accents."""
    return "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    )


def _words(words: str) -> re.Pattern[str]:
    """Whole words, spelled with or without their accents ("sesión", "sesion")."""
    return re.compile(rf"\b(?:{words}|{_bare(words)})\b", re.I)


_RISKY_ACTION = _words(_RISKY_WORDS)
_OUTBOUND = _words(_OUTBOUND_WORDS)
_SEARCH = _words(_SEARCH_WORDS)
_SECRET = _words(_SECRET_WORDS)

# Characters nobody sees that can split a word: "Pa\u200bgar" still reads as Pagar.
_INVISIBLE = re.compile(
    "[\u00ad\u034f\u061c\u115f\u1160\u180b-\u180f\u200b-\u200f\u202a-\u202e"
    "\u2060-\u206f\u3164\ufe00-\ufe0f\ufeff\uffa0]"
)
# Cyrillic and Greek letters drawn like Latin ones.
_LOOKALIKES = str.maketrans(
    "авеёіјкмнорстухѕԁһαβεικνορτυχ",
    "abeeijkmhopctyxsdhabeikvoptux",
)


def readings(text: str) -> list[str]:
    """*text* as a person reads it: with and without accents, and with lookalike
    letters taken as the Latin ones they imitate."""
    seen = _INVISIBLE.sub("", unicodedata.normalize("NFKC", text)).casefold()
    seen = seen.replace("_", " ")
    bare = _bare(seen)
    return [seen, bare, seen.translate(_LOOKALIKES), bare.translate(_LOOKALIKES)]


def matches(text: str, *patterns: re.Pattern[str]) -> bool:
    """Does any reading of *text* match any of *patterns*?"""
    return any(p.search(t) for t in readings(text) for p in patterns)


def risky(text: str, *also: re.Pattern[str]) -> bool:
    """A control that may send, pay, delete, install or sign in."""
    return matches(text, _RISKY_ACTION, *also)


def outbound(text: str, *also: re.Pattern[str]) -> bool:
    """A button that sends or posts what is typed."""
    return matches(text, _OUTBOUND, *also)


def search_box(text: str, *also: re.Pattern[str]) -> bool:
    """A search or address box, where Enter only looks something up."""
    return matches(text, _SEARCH, *also)


def secret_field(text: str) -> bool:
    """A field for a password, a code or a card number."""
    return matches(text, _SECRET)


# -- terminals -------------------------------------------------------------------------

TERMINALS = {
    "windowsterminal",
    "openconsole",
    "conhost",
    "cmd",
    "powershell",
    "powershell_ise",
    "pwsh",
    "bash",
    "wsl",
    "ubuntu",
    "mintty",
    "alacritty",
    "wezterm-gui",
    "putty",
}
# Commands that destroy data, hide what they run, or run something straight from the
# internet: refused in a terminal even with a yes (a spoken yes is easy to mishear).
_DESTRUCTIVE = re.compile(
    r"\brm\s+(?:-\S+\s+)*-(?:[a-z]*r|-recursive)"
    r"|\b(?:del|erase|rd|rmdir)\b[^|&;\n]*\s?/[sq]\b"
    r"|\b(?:remove-item|ri|rm|del|rd|rmdir)\b[^|&;\n]*\s-r(?:e\w*)?\b"
    r"|\bformat(?:\.com)?\s+[a-z]:"
    r"|\b(?:format-volume|clear-disk|initialize-disk|remove-partition|diskpart|bcdedit"
    r"|mkfs(?:\.\w+)?)\b"
    r"|\bdd\s+if="
    r"|\bcipher\s+/w"
    r"|\breg(?:\.exe)?\s+(?:delete|import|restore)\b"
    r"|\bvssadmin(?:\.exe)?\s+delete\b"
    r"|\bwmic\b[^\n]*\bdelete\b"
    r"|\b(?:powershell|pwsh)(?:\.exe)?\b[^\n]*\s[-/]e(?:c|nc\w*)?\s"
    r"|\b(?:iex|invoke-expression)\b"
    r"|\b(?:curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)\b[^\n]*\|\s*"
    r"(?:sudo\s+)?(?:\S*/)?(?:ba|z|da)?sh\b"
    r"|\b(?:curl|wget|iwr|irm)\b[^\n]*\|\s*(?:python[\d.]*|node|powershell|pwsh)\b"
    r"|\b(?:set|add)-mppreference\b[^\n]*\s-(?:disable|exclusion)",
    re.I,
)


def destructive_command(text: str) -> bool:
    """A command no voice assistant should type into a terminal. A safety net for the
    common ones, not a sandbox: everything else typed there still needs a yes."""
    # cmd drops ^ and PowerShell drops ` inside a word (d^el, r`m)
    plain = re.sub(r"[\^`](?=\w)", "", text)
    return matches(text, _DESTRUCTIVE) or matches(plain, _DESTRUCTIVE)


if __name__ == "__main__":
    for t in (
        "Enviar",
        "Pagar ahora",
        "ELIMINAR",
        "Pa\u200bgar",
        "Раgаr",
        "boton_enviar",
    ):
        assert risky(t), t
    for t in (
        "Inicio",
        "Siguiente",
        "Configuración",
        "Reproducir",
        "Buscar",
        "Cancelar",
    ):
        assert not risky(t), t
    assert secret_field("Contraseña") and secret_field("Código de verificación")
    assert not secret_field("Palabra clave") and not secret_field("Opinión")
    assert destructive_command("rm -rf /") and not destructive_command("git status")
    print("risk words ok")
