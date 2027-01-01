"""Confirmed 2027 budget/rates and baseline calendar data (see docs/2027-update.md)."""
from datetime import date, timedelta

BUDGET = "https://www.gov.kz/article/17157?lang=ru"
NK = "https://adilet.zan.kz/rus/docs/K2500000214"
SOC = "https://adilet.zan.kz/rus/docs/K2300000224"

def rates_2027(previous):
    overrides = {
        "mrp": (4693, "Общий МРП 2027; специальный МРП для ряда выплат — 4325", BUDGET),
        "mzp": (110000, "МЗП 2027", BUDGET),
        "opvr": (4.5, "База от 1 до 50 МЗП; с учётом законных исключений", SOC),
        "ipn": (10, "До 8 500 МРП облагаемого дохода нарастающим итогом за год (39 890 500 тг)", NK),
        "ipn_high": (15, "Только с превышения 8 500 МРП за год", NK),
        "nds": (16, "Общая ставка; порог обязательного учёта на ОУР 10 000 МРП (46 930 000 тг)", NK),
        "vychet_base": (30, "140 790 тг в месяц, до 360 МРП в год", NK),
    }
    rows = []
    for old in previous:
        if old["code"] == "kpn_small":
            continue
        row = dict(old, valid_from=date(2027, 1, 1), valid_to=None)
        if row["code"] in overrides:
            row["value"], row["description"], row["source"] = overrides[row["code"]]
        rows.append(row)
    for code, name, value, unit, description, source in [
        ("mrp_social", "Специальный МРП для отдельных социальных выплат", 4325, "tenge", "Не использовать для налогов", BUDGET),
        ("pm", "Прожиточный минимум", 55173, "tenge", "Общий показатель; специальный для отдельных выплат 50 851", BUDGET),
        ("nds_med", "НДС (медицинские товары и услуги)", 10, "percent", "Только предусмотренные НК облагаемые операции; освобождения сохраняются", NK),
        ("kpn_social", "КПН (организации социальной сферы)", 10, "percent", "При выполнении условий НК, ст. 357", NK),
        ("single_payment", "Единый платёж", 25.8, "percent", "Только для имеющих право на применение", SOC),
        ("simplified", "СНР упрощённая декларация", 4, "percent", "Маслихат может изменить на 50% (2–6%)", NK),
        ("simplified_limit", "Годовой лимит СНР", 600000, "mrp", "2 815 800 000 тенге", NK),
        ("vat_limit", "Порог регистрации НДС на ОУР", 10000, "mrp", "46 930 000 тенге", NK),
    ]:
        rows.append(dict(code=code, name=name, value=value, unit=unit, description=description,
                         source=source, valid_from=date(2027,1,1), valid_to=None))
    return rows

# Five-day calendar; transfers confirmed by official production calendar.
HOLIDAYS = {(1,1),(1,2),(1,4),(1,7),(3,8),(3,15),(3,21),(3,22),(3,23),(3,24),
            (5,1),(5,3),(5,7),(5,9),(5,10),(5,16),(7,5),(7,6),(10,25),(12,16),(12,17)}
WORKING_WEEKENDS = {(7,3),(12,11)}
def working_due(day):
    while day.year == 2027 and ((day.weekday() >= 5 and (day.month,day.day) not in WORKING_WEEKENDS)
                               or (day.month,day.day) in HOLIDAYS):
        day += timedelta(days=1)
    return day

def deadlines_2027():
    rows = []
    def add(title, day, tax, entity="ТОО", regime="Общий", form=None):
        rows.append(dict(title=title, due_date=working_due(day), entity_type=entity, tax_regime=regime,
                         tax_type=tax, form_code=form))
    for month in range(1,13):
        prev = date(2027, month, 1) - timedelta(days=1)
        period = prev.strftime("%m.%Y")
        add(f"ИПН у источника выплаты за {period}", date(2027,month,25), "ИПН")
        add(f"ОПВ, ОПВР, СО, ВОСМС, ООСМС, СН за {period}", date(2027,month,25), "СО/СН/ОСМС")
        add(f"Социальные платежи ИП за {period}", date(2027,month,25), "СО/СН/ОСМС", "ИП", "УСН")
    for month, quarter in [(2,"IV кв. 2026"),(5,"I кв. 2027"),(8,"II кв. 2027"),(11,"III кв. 2027")]:
        add(f"Декларация НДС — {quarter}",date(2027,month,15),"НДС",form="300.00")
        add(f"Уплата НДС — {quarter}",date(2027,month,25),"НДС")
        add(f"Декларация ИПН и СН — {quarter}",date(2027,month,15),"ИПН",form="200.00")
    for month, half in [(2,"II полугодие 2026"),(8,"I полугодие 2027")]:
        add(f"Упрощённая декларация ИП — {half}", date(2027,month,15),"ИПН","ИП","УСН","910.00")
        add(f"Уплата налога по упрощённой декларации — {half}",date(2027,month,25),"ИПН","ИП","УСН")
    add("КПН — декларация за 2026 год",date(2027,3,31),"КПН",form="100.00")
    add("Уплата налога на транспорт физических лиц за 2026 год",date(2027,4,1),"Транспорт","ФЛ",None)
    add("Уплата налога на имущество физических лиц за 2026 год",date(2027,10,1),"Имущество","ФЛ",None)
    add("ИПН лиц, занимающихся частной практикой за декабрь 2026",date(2027,1,5),"ИПН","ФЛ",None)
    add("Декларация по акцизу",date(2027,1,15),"Акциз",form="400.00")
    add("Заявление о ввозе и уплате косвенных налогов за декабрь 2026",date(2027,1,20),"НДС",form="328.00")
    add("Уплата акциза и НДС при импорте ЕАЭС за декабрь 2026",date(2027,1,20),"НДС")
    add("Авансовые платежи КПН и удержания КПН за декабрь 2026",date(2027,1,25),"КПН")
    return rows
