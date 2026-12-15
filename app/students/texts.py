"""Röyxatdan ötiş bilan boğliq bot matnlari."""

ASK_NAME = "Assalomu alaykum! Ism-familiyangizni yozing:"
ASK_NEW_NAME = "Yangi ism-familiyangizni yozing:"
NAME_NOT_TEXT = "Iltimos, ism-familiyangizni matn bilan yozing."

TEACHER_WELCOME = (
    "Assalomu alaykum, ustoz!\n\n"
    "Menga oddiy matn bilan buyruq yozing, masalan:\n"
    "• Öquvçilarga Prompt Engineeringdan 3 tadan oson savol bering\n"
    "• Few-shot prompting haqida 2 tadan qiyin savol ber\n\n"
    "Men har öquvçiga alohida savollar tuzaman, körsataman va "
    "sizning ruxsatingiz bilan yuboraman.\n"
    "Natijalar: /dashboard"
)


def registered(full_name: str) -> str:
    """Röyxatdan ötgandan keyingi xabar."""
    return (
        f"Rahmat, {full_name}! Siz röyxatdan ötdingiz.\n"
        "Ustoz savol yuborganda şu yerda körasiz. Ismni özgartiriş: /ism"
    )


def already_registered(full_name: str) -> str:
    """Qayta /start bosgan öquvçiga xabar."""
    return (
        f"Siz röyxatdan ötgansiz: {full_name}.\n"
        "Ustoz savol yuborganda şu yerda körasiz. Ismni özgartiriş: /ism"
    )


def your_id(telegram_id: int) -> str:
    """Telegram ID xabari (ustozni sozlaş uçun)."""
    return f"Sizning Telegram ID: {telegram_id}"


def teacher_not_configured(telegram_id: int) -> str:
    """Ustoz ID'si sozlanmagan bölsa körsatiladi."""
    return (
        f"Ustoz hali sozlanmagan. Sizning Telegram ID: {telegram_id}\n"
        "Agar siz ustoz bölsangiz, şu raqamni .env faylidagi TEACHER_TELEGRAM_IDS ga yozing "
        "va botni qayta işga tuşiring."
    )
