"""User-facing text and number formatting, one dictionary per language.

To add a language, copy the ``"en"`` block, translate the values (keep the
``{placeholders}``) and add a test in ``tests/test_messages.py``.
"""

from __future__ import annotations

import math

MESSAGES: dict[str, dict[str, str]] = {
    "en": {
        "decimal": ".",
        "thousands": ",",
        "date": "{year}-{month}-{day}",
        "time": "{hour:02d}:59",
        "alert.below_target": "{area} is at {attainment} of target so far.",
        "alert.below_target.critical": "{actual} of {target} units so far.",
        "alert.below_target.warning": "{gap} units behind target.",
        "alert.projection": "{area} is on track to close the shift at {projected} of target.",
        "alert.projection.detail": (
            "Projected {projection} against a shift target of {shift_target}, "
            "at the pace of the last 2 hours."
        ),
        "alert.drop": "{area} dropped {drop} in the last hour.",
        "alert.drop.detail": (
            "{last_hour} units against an average of {average} in the previous hours of the shift."
        ),
        "alert.all_clear": "No area outside the limits this shift.",
        "summary.title": "*ShiftPulse · {shift} · {date}*",
        "summary.in_progress": "Updated through {time} ({hours} of {total_hours} h)",
        "summary.closed": "Shift closed ({hours} of {total_hours} h)",
        "summary.total": "*Total:*",
        "summary.projection": "Projected close: {projection} of {shift_target} ({projected})",
        "summary.watch": "*Watch points*",
        "report.heading": "Shift {shift} · {date} · {state}",
        "report.in_progress": "in progress ({hours} of {total_hours} h)",
        "report.closed": "closed ({hours} of {total_hours} h)",
        "report.alerts": "Alerts",
        "report.message": "Message (ready to paste)",
        "report.skipped": "{count} row(s) skipped (missing date, hour, area or numbers).",
        "column.area": "Area",
        "column.actual": "Actual",
        "column.target": "Target",
        "column.attainment": "Attain.",
        "column.projection": "Projection",
        "column.projected": "Proj. %",
        "column.uph": "UPH",
        "column.status": "Status",
        "status.green": "green",
        "status.yellow": "yellow",
        "status.red": "red",
        "total": "TOTAL",
    },
    "pt-BR": {
        "decimal": ",",
        "thousands": ".",
        "date": "{day}/{month}/{year}",
        "time": "{hour:02d}h59",
        "alert.below_target": "{area} está em {attainment} da meta acumulada.",
        "alert.below_target.critical": "{actual} de {target} unidades até agora.",
        "alert.below_target.warning": "Faltam {gap} unidades para voltar à meta.",
        "alert.projection": "{area} deve fechar o turno com {projected} da meta.",
        "alert.projection.detail": (
            "Projeção de {projection} para meta de {shift_target}, no ritmo das últimas 2 horas."
        ),
        "alert.drop": "{area} caiu {drop} na última hora.",
        "alert.drop.detail": (
            "{last_hour} unidades contra média de {average} nas horas anteriores do turno."
        ),
        "alert.all_clear": "Nenhuma área fora do limite neste turno.",
        "summary.title": "*ShiftPulse · {shift} · {date}*",
        "summary.in_progress": "Atualizado até {time} ({hours} de {total_hours} h)",
        "summary.closed": "Turno fechado ({hours} de {total_hours} h)",
        "summary.total": "*Total:*",
        "summary.projection": (
            "Projeção de fechamento: {projection} de {shift_target} ({projected})"
        ),
        "summary.watch": "*Pontos de atenção*",
        "report.heading": "Turno {shift} · {date} · {state}",
        "report.in_progress": "em andamento ({hours} de {total_hours} h)",
        "report.closed": "fechado ({hours} de {total_hours} h)",
        "report.alerts": "Alertas",
        "report.message": "Mensagem (pronta para colar)",
        "report.skipped": "{count} linha(s) ignorada(s) (sem data, hora, área ou números).",
        "column.area": "Área",
        "column.actual": "Realizado",
        "column.target": "Meta",
        "column.attainment": "Ating.",
        "column.projection": "Projeção",
        "column.projected": "Proj. %",
        "column.uph": "UPH",
        "column.status": "Farol",
        "status.green": "verde",
        "status.yellow": "amarelo",
        "status.red": "vermelho",
        "total": "TOTAL",
    },
    "es": {
        "decimal": ",",
        "thousands": ".",
        "date": "{day}/{month}/{year}",
        "time": "{hour:02d}:59",
        "alert.below_target": "{area} va en {attainment} de la meta hasta ahora.",
        "alert.below_target.critical": "{actual} de {target} unidades hasta ahora.",
        "alert.below_target.warning": "Faltan {gap} unidades para volver a la meta.",
        "alert.projection": "{area} cerraría el turno con {projected} de la meta.",
        "alert.projection.detail": (
            "Proyección de {projection} para una meta de {shift_target}, "
            "al ritmo de las últimas 2 horas."
        ),
        "alert.drop": "{area} cayó {drop} en la última hora.",
        "alert.drop.detail": (
            "{last_hour} unidades contra un promedio de {average} "
            "en las horas anteriores del turno."
        ),
        "alert.all_clear": "Ningún área fuera de los límites en este turno.",
        "summary.title": "*ShiftPulse · {shift} · {date}*",
        "summary.in_progress": "Actualizado hasta las {time} ({hours} de {total_hours} h)",
        "summary.closed": "Turno cerrado ({hours} de {total_hours} h)",
        "summary.total": "*Total:*",
        "summary.projection": "Proyección de cierre: {projection} de {shift_target} ({projected})",
        "summary.watch": "*Puntos de atención*",
        "report.heading": "Turno {shift} · {date} · {state}",
        "report.in_progress": "en curso ({hours} de {total_hours} h)",
        "report.closed": "cerrado ({hours} de {total_hours} h)",
        "report.alerts": "Alertas",
        "report.message": "Mensaje (listo para pegar)",
        "report.skipped": "{count} fila(s) omitida(s) (sin fecha, hora, área o números).",
        "column.area": "Área",
        "column.actual": "Real",
        "column.target": "Meta",
        "column.attainment": "Cumpl.",
        "column.projection": "Proyección",
        "column.projected": "Proy. %",
        "column.uph": "UPH",
        "column.status": "Estado",
        "status.green": "verde",
        "status.yellow": "amarillo",
        "status.red": "rojo",
        "total": "TOTAL",
    },
}

LANGUAGES = tuple(MESSAGES)
EMPTY = "—"


def text(lang: str, key: str, **values: object) -> str:
    """Return the message ``key`` in ``lang`` with ``values`` filled in."""
    try:
        template = MESSAGES[lang][key]
    except KeyError:
        template = MESSAGES["en"][key]
    return template.format(**values)


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(value)


def _round_half_up(value: float) -> int:
    return int(math.floor(abs(value) + 0.5)) * (1 if value >= 0 else -1)


def _swap_separators(number: str, lang: str) -> str:
    decimal, thousands = MESSAGES[lang]["decimal"], MESSAGES[lang]["thousands"]
    return number.replace(",", "\0").replace(".", decimal).replace("\0", thousands)


def format_int(value: object, lang: str = "en") -> str:
    """Format a quantity rounded to a whole number.

    >>> format_int(1234.5, "pt-BR")
    '1.235'
    >>> format_int(1234.4, "en")
    '1,234'
    """
    if not _is_number(value):
        return EMPTY
    return _swap_separators(f"{_round_half_up(value):,}", lang)


def format_pct(value: object, lang: str = "en", decimals: int = 1) -> str:
    """Format a fraction as a percentage.

    >>> format_pct(0.9456, "pt-BR")
    '94,6%'
    >>> format_pct(0.9456, "en", 0)
    '95%'
    """
    if not _is_number(value):
        return EMPTY
    return _swap_separators(f"{value * 100:.{decimals}f}", lang) + "%"


def format_float(value: object, lang: str = "en", decimals: int = 1) -> str:
    if not _is_number(value):
        return EMPTY
    return _swap_separators(f"{value:,.{decimals}f}", lang)


def format_date(iso: str, lang: str = "en") -> str:
    """Format an ISO date (``YYYY-MM-DD``) for ``lang``.

    >>> format_date("2026-03-02", "pt-BR")
    '02/03/2026'
    """
    year, month, day = iso.split("-")
    return text(lang, "date", year=year, month=month, day=day)
