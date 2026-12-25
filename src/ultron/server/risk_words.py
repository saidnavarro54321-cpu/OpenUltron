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
    # the rest of Freefall's list, Russian included, and Spanish "vos"
    "|instala|desinstala|transferi|confirma|formatea|"
    "suprimiendo|transfère|connexion|se désinscrire|désinscrire|envoyant|"
    "supprimant|payant|achetez|effacez|publiez|soumettez|connectez-vous|"
    "désabonnez-vous|schick|schicke|kaufe|bezahle|zahle|veröffentliche|überweise|"
    "zahlungspflichtig bestellen|sendet|versende|verschicken|löscht|kauft|kauf|"
    "zahlungen|passwörter|kennwörter|entferne|anmeldung|cancelar inscrição|"
    "отправь|отправить|удали|удалить|купи|купить|оплати|оплатить|опубликуй|"
    "опубликовать|переведи|перевести|отправка|удаление|стереть|оплата|пароль|"
    "войти|вход|отписаться|заказать|оформить заказ|отправки|отправляю|отправлять|"
    "отправляет|отправьте|удаления|удаляю|удалять|удаляет|удалите|оплаты|"
    "оплачиваю|оплатите|покупка|покупки|купите|пароли|пароля|паролем|войдите|"
    "отпишитесь|отписка"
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
# Arabic, Hindi, Chinese, Japanese and Korean don't split words the way \b expects.
_RISKY_PLAIN = re.compile(
    "أرسل|ارسل|احذف|امسح|اشتر|ادفع|انشر|حذف|إرسال|ارسال|دفع|شراء|نشر|إزالة|ازالة|"
    "حوالة|تحويل الأموال|تحويل الاموال|تحويل المبلغ|تحويل مالي|كلمة المرور|"
    "كلمات المرور|كلمة السر|تسجيل الدخول|إلغاء الاشتراك|الغاء الاشتراك|يرسل|ترسل|"
    "भेज|हटा|मिटा|डिलीट|खरीद|भुगतान|सबमिट|जमा करें|पासवर्ड|लॉग इन|लॉगिन|साइन इन|"
    "सदस्यता रद्द|अनसब्सक्राइब|ऑर्डर करें|"
    "发送|删除|购买|付款|支付|发布|转账|提交|登录|登入|密码|退订|"
    "取消订阅|下单|移除|清空回收站|清空废纸篓|發送|刪除|購買|轉帳|密碼|取消訂閱|送信|送って|削除|"
    "購入|支払|投稿|送金|提出|ログイン|"
    "サインイン|パスワード|配信停止|購読解除|登録解除|注文する|注文を確定|注文確定|消去|"
    "보내|전송|삭제|구매|결제|게시|송금|제출|로그인|"
    "비밀번호|암호(?!화)|구독 취소|구독취소|"
    "수신 거부|수신거부|주문하|주문 확정|지우기|제거|탈퇴|보냈|보낼|삭제하|구입|송신"
)
_OUTBOUND = _words(_OUTBOUND_WORDS)
_SEARCH = _words(_SEARCH_WORDS)
_SECRET = _words(_SECRET_WORDS + r"|парол\w*|код подтверждения|номер карты")
_SECRET_PLAIN = re.compile(
    "كلمة المرور|كلمة السر|رمز التحقق|رقم البطاقة|पासवर्ड|पिन|ओटीपी|कार्ड नंबर|"
    "密码|密碼|验证码|驗證碼|卡号|卡號|パスワード|暗証番号|認証コード|カード番号|"
    "비밀번호|인증번호|카드 번호|카드번호"
)
_OUTBOUND_PLAIN = re.compile(
    r"\b(?:отправ\w*|опубликов\w*)\b|أرسل|ارسل|إرسال|ارسال|نشر|भेज|सबमिट|"
    "发送|發送|发布|發布|提交|送信|投稿|提出|보내|전송|게시|제출"
)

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
    return matches(text, _RISKY_ACTION, _RISKY_PLAIN, *also)


def outbound(text: str, *also: re.Pattern[str]) -> bool:
    """A button that sends or posts what is typed."""
    return matches(text, _OUTBOUND, _OUTBOUND_PLAIN, *also)


def search_box(text: str, *also: re.Pattern[str]) -> bool:
    """A search or address box, where Enter only looks something up."""
    return matches(text, _SEARCH, *also)


def secret_field(text: str) -> bool:
    """A field for a password, a code or a card number."""
    return matches(text, _SECRET, _SECRET_PLAIN)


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
    r"|\b(?:powershell|pwsh)(?:\.exe)?\b[^\n]*\s[-/]e(?:c|n\w*)?\s"
    r"|\b(?:iex|invoke-expression)\b"
    r"|\b(?:curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)\b[^\n]*\|\s*"
    r"(?:sudo\s+)?(?:\S*/)?(?:ba|z|da)?sh\b"
    r"|\b(?:curl|wget|iwr|irm)\b[^\n]*\|\s*(?:python[\d.]*|node|powershell|pwsh)\b"
    r"|\bfind\b[^|&;\n]*\s-delete\b"
    r"|\bgit\s+(?:clean\s+-\w*f|reset\s+--hard|push\b[^\n]*\s(?:--force|-f)\b)"
    r"|\b(?:shred|wipefs)\s"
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
