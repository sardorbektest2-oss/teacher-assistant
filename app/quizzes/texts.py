"""Savol sessiyasi bot matnlari (ustoz va öquvçi uçun)."""

from app.quizzes.answers import Progress, Rejection
from app.quizzes.closing import QuizSummary
from app.quizzes.models import DIFFICULTY_LABELS, Difficulty
from app.quizzes.service import PreviewInfo, QuestionToSend

TOP_COUNT = 3
SILENT_LIMIT = 15

PARSING = "Buyruqni tahlil qilyapman…"
GENERATING = "Savollar tayyorlanmoqda… (taxminan 20–60 soniya)"
NOT_UNDERSTOOD = (
    "Buyruqni tuşunmadim. Misol:\nÖquvçilarga Prompt Engineeringdan 3 tadan oson savol bering"
)
AI_UNAVAILABLE = "AI hozir javob bermadi. Birozdan keyin qayta urinib köring."
NO_STUDENTS = "Hozirça öquvçilar yöq. Öquvçilar botga /start yozib, ismini kiritişi kerak."
CHOOSE_GROUP = "Savollarni kimga yuboray?"
CANCELLED = "Bekor qilindi."
ALREADY_CLOSED = "Bu sessiya allaqaçon yakunlangan."
WAIT_FOR_GRADE = "Iltimos, kuting: oldingi javobingiz baholanmoqda."
NO_ACTIVE_QUIZ = "Hozir oçiq savol yöq. Ustoz savol yuborganda şu yerda körasiz."
NOT_REGISTERED = "Avval /start bosib, ismingizni kiriting."
NOT_PARTICIPANT = "Siz bu sessiyaga qöşilmagansiz — keyingi savollarni kuting."
ALREADY_FINISHED = "Siz barça savollarga javob berdingiz. Rahmat!"
GRADE_FAILED = "Javobingiz saqlandi, baho keyinroq keladi."
EVERYONE = "Hammaga"

REJECTIONS = {
    Rejection.NOT_REGISTERED: NOT_REGISTERED,
    Rejection.NO_ACTIVE_QUIZ: NO_ACTIVE_QUIZ,
    Rejection.NOT_PARTICIPANT: NOT_PARTICIPANT,
    Rejection.FINISHED: ALREADY_FINISHED,
    Rejection.WAIT: WAIT_FOR_GRADE,
}


def level(difficulty: Difficulty) -> str:
    """Daraja nomi özbekça."""
    return DIFFICULTY_LABELS[difficulty]


def group_not_found(name: str) -> str:
    """Buyruqda aytilgan guruh yöq."""
    return f'"{name}" guruhi topilmadi. {CHOOSE_GROUP}'


def preview(topic: str, difficulty: Difficulty, audience: str, info: PreviewInfo) -> str:
    """Yuborişdan oldingi köriniş."""
    per_student = info.questions // info.students if info.students else 0
    samples = "\n".join(f"{i}. {text}" for i, text in enumerate(info.samples, start=1))
    return (
        f"Mavzu: {topic}\nDaraja: {level(difficulty)}\nKimga: {audience} "
        f"({info.students} öquvçi)\nHar öquvçiga: {per_student} ta savol\n\n"
        f"{info.questions} ta savol tayyor. Namunalar:\n{samples}"
    )


def another_active(active_id: int) -> str:
    """Boşqa sessiya oçiq."""
    return f"#{active_id} sessiya hali oçiq. Avval uni yakunlang."


def question(item: QuestionToSend, topic: str, difficulty: Difficulty) -> str:
    """Öquvçiga savol (1-savolda kiriş qismi bilan)."""
    body = f"Savol {item.position}/{item.total}:\n{item.text}"
    if item.position == 1:
        return (
            f"Yangi savollar! Mavzu: {topic} ({level(difficulty)})\n"
            f"Jami {item.total} ta savol. Har biriga bitta xabar bilan javob yozing.\n\n{body}"
        )
    return body


def feedback(score: int, comment: str) -> str:
    """Javob bahosi."""
    return f"Baho: {score}/10\n{comment}"


def student_finished(score: int, max_score: int) -> str:
    """Öquvçi hamma savolga javob berdi."""
    return f"Barça savollar tugadi! Natijangiz: {score}/{max_score}. Rahmat!"


def student_closed(score: int, max_score: int) -> str:
    """Sessiya öquvçi tugatmasdan yopildi."""
    return f"Sessiya yakunlandi. Natijangiz: {score}/{max_score}. Rahmat!"


def started(quiz_id: int, topic: str, item: Progress) -> str:
    """Ustozdagi jonli holat."""
    return (
        f"#{quiz_id} sessiya boşlandi: {topic}\n"
        f"Tugatdi: {item.finished}/{item.participants} öquvçi\n"
        f"Javoblar: {item.answered}/{item.total_questions}"
        + (f"\nYetib bölmadi: {item.unreachable}" if item.unreachable else "")
    )


def summary(quiz_id: int, data: QuizSummary) -> str:
    """Ustozga yakuniy xulosa."""
    answered = [r for r in data.results if r.answered]
    silent = [r.name for r in data.results if not r.answered]
    average = f"{data.average:.1f} / 10" if data.average is not None else "—"
    top = "\n".join(
        f"{i}. {r.name} — {r.score}/{r.max_score}"
        for i, r in enumerate(answered[:TOP_COUNT], start=1)
    )
    lines = [
        f"#{quiz_id} sessiya yakunlandi: {data.topic} ({level(data.difficulty)})",
        f"Kimga: {data.audience}",
        f"Javob berdi: {len(answered)}/{len(data.results)} öquvçi",
        f"Örtaça ball: {average}",
    ]
    if top:
        lines.append(f"Eng yaxşi natijalar:\n{top}")
    if silent:
        more = f" va yana {len(silent) - SILENT_LIMIT}" if len(silent) > SILENT_LIMIT else ""
        lines.append("Javob bermaganlar: " + ", ".join(silent[:SILENT_LIMIT]) + more)
    if data.ungraded:
        lines.append(f"Baholanmagan javoblar: {data.ungraded}")
    lines.append("Batafsil: /dashboard")
    return "\n".join(lines)


def dashboard(url: str) -> str:
    """Dashboard havolasi."""
    return f"Dashboard: {url}\n(Faqat şu kompyuterda oçiladi — bot işlayotgan joyda.)"
