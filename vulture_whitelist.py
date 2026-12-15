"""Vulture whitelist: kodda öqilmaydigan, lekin kerakli nomlar.

- Audit ustunlari: bazada saqlanadi (keyin hisobot uçun), Python kodida öqilmaydi.
- API javob maydonlari: JSON orqali brauzer öqiydi.
"""

from app.core.health import HealthOut
from app.llm import LLMCall
from app.quizzes import Answer, QuizSession, SessionParticipant
from app.stats.schemas import Kpis, Overview, TrendPoint
from app.students import Group

LLMCall.created_at
Group.created_at
QuizSession.closed_at
SessionParticipant.finished_at
Answer.graded_at
HealthOut.build
Kpis.answer_rate
TrendPoint.date
Overview.kpis
Overview.trend
Overview.by_topic
Overview.by_difficulty
Overview.top_students
