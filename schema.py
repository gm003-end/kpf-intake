"""
Схема полей заявки — единый источник правды для промптов экстракции и скрининга.
Соответствует структуре формы из раздела 3 ТЗ (сокращённый набор из ключевых
обязательных и опциональных полей, достаточный для скрининга и валюации).
"""

FIELD_SCHEMA = [
    {"key": "company_name", "label": "Название компании", "critical": True, "cat": "О компании"},
    {"key": "industry", "label": "Отрасль", "critical": True, "cat": "О компании"},
    {"key": "stage", "label": "Стадия развития", "critical": True, "cat": "О компании"},
    {"key": "business_model", "label": "Бизнес-модель", "critical": True, "cat": "О компании"},

    {"key": "arr", "label": "Выручка (ARR/LTM)", "critical": True, "cat": "Финансы"},
    {"key": "yoy_growth", "label": "Рост YoY, %", "critical": True, "cat": "Финансы"},
    {"key": "gross_margin", "label": "Валовая маржа, %", "critical": True, "cat": "Финансы"},
    {"key": "burn_rate", "label": "Burn rate/мес.", "critical": True, "cat": "Финансы"},
    {"key": "cash_balance", "label": "Остаток денег", "critical": True, "cat": "Финансы"},
    {"key": "runway_months", "label": "Runway, мес.", "critical": True, "cat": "Финансы"},

    {"key": "customers_count", "label": "Кол-во клиентов", "critical": True, "cat": "Unit economics"},
    {"key": "cac", "label": "CAC", "critical": True, "cat": "Unit economics"},
    {"key": "ltv", "label": "LTV", "critical": True, "cat": "Unit economics"},
    {"key": "churn_rate", "label": "Churn rate", "critical": True, "cat": "Unit economics"},
    {"key": "payback_period", "label": "Payback, мес.", "critical": True, "cat": "Unit economics"},

    {"key": "tam", "label": "TAM", "critical": True, "cat": "Рынок"},
    {"key": "sam", "label": "SAM", "critical": False, "cat": "Рынок"},
    {"key": "som", "label": "SOM", "critical": False, "cat": "Рынок"},
    {"key": "market_cagr", "label": "CAGR рынка, %", "critical": False, "cat": "Рынок"},
    {"key": "competitors", "label": "Конкуренты", "critical": False, "cat": "Рынок"},

    {"key": "founders", "label": "Фаундеры и роли", "critical": True, "cat": "Команда"},
    {"key": "cap_table", "label": "Cap table", "critical": True, "cat": "Команда"},
    {"key": "vesting", "label": "Вестинг", "critical": False, "cat": "Команда"},

    {"key": "ask_amount", "label": "Запрашиваемая сумма", "critical": True, "cat": "Сделка"},
    {"key": "pre_money", "label": "Оценка pre-money", "critical": True, "cat": "Сделка"},
    {"key": "equity_offered", "label": "Доля инвестору, %", "critical": True, "cat": "Сделка"},
    {"key": "instrument_type", "label": "Тип инструмента", "critical": False, "cat": "Сделка"},

    {"key": "legal_disputes", "label": "Суд. споры", "critical": True, "cat": "Юридика"},
    {"key": "ip_rights", "label": "Права на ИС", "critical": True, "cat": "Юридика"},
]

CRITICAL_KEYS = [f["key"] for f in FIELD_SCHEMA if f["critical"]]
