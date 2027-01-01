"""Personal passenger cars, 2025–2027. Legal audit: docs/transport-tax.md."""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from pydantic import BaseModel, Field, StrictBool, model_validator


MRP = {2025: 3932, 2026: 4325, 2027: 4693}
# Inclusive upper bound, MRP rate, lower bound for the 7 tenge supplement.
STANDARD = ((1100, 1, 0), (1500, 2, 1100), (2000, 3, 1500),
            (2500, 6, 2000), (3000, 9, 2500), (4000, 15, 3000),
            (None, 117, 4000))
SPECIAL_2025 = ((3200, 35, 3000), (3500, 46, 3200),
                (4000, 66, 3500), (5000, 130, 4000), (None, 200, 5000))


class TransportRequest(BaseModel):
    tax_year: Literal[2025, 2026, 2027]
    engine_cc: int = Field(strict=True, gt=0, le=20000)
    manufacture_year: int = Field(strict=True, ge=1900, le=2027)
    acquired_on: date
    disposed_on: date | None = None
    post_2013_import_or_production: StrictBool | None = None
    exemption: Literal["none", "disability", "veteran", "awards", "mother"] = "none"
    exemption_vehicle_confirmed: StrictBool = False
    exemption_from: date | None = None
    exemption_to: date | None = None

    @model_validator(mode="after")
    def validate_periods(self):
        if self.manufacture_year > min(self.tax_year, self.acquired_on.year):
            raise ValueError("Год выпуска не может быть позже года приобретения или налогового года")
        if self.acquired_on > date(self.tax_year, 12, 31):
            raise ValueError("Автомобиль приобретён после выбранного налогового года")
        if self.disposed_on is not None:
            if self.disposed_on < self.acquired_on:
                raise ValueError("Дата продажи не может предшествовать приобретению")
            if self.disposed_on < date(self.tax_year, 1, 1):
                raise ValueError("Автомобиль продан до выбранного налогового года")
        if self.tax_year == 2025 and self.engine_cc > 3000:
            if self.post_2013_import_or_production is None:
                raise ValueError("Укажите, ввезён или произведён в РК автомобиль после 31.12.2013")
            if not self.post_2013_import_or_production and self.manufacture_year > 2013:
                raise ValueError("Для автомобиля выпуска после 2013 года требуется повышенная ставка за 2025 год")
        if self.exemption != "none":
            if not self.exemption_vehicle_confirmed:
                raise ValueError("Подтвердите выбор единственного автомобиля для льготы")
            if self.exemption_from is None:
                raise ValueError("Укажите дату возникновения права на льготу")
            if self.exemption_to is not None and self.exemption_to < self.exemption_from:
                raise ValueError("Дата прекращения льготы не может предшествовать её началу")
        return self


class TransportResult(BaseModel):
    tax_year: int
    mrp: int
    rate_mrp: int
    lower_bound_cc: int
    supplement: int
    age: int
    coefficient: float
    ownership_months: int
    exempt_months: int
    taxable_months: int
    annual_tax: float
    tax: int
    due_date: date
    formula: str
    warnings: list[str]
    source_url: str


def _month_index(value: date) -> int:
    return value.year * 12 + value.month - 1


def calculate_transport_tax(body: TransportRequest) -> TransportResult:
    year, volume = body.tax_year, body.engine_cc
    table = SPECIAL_2025 if year == 2025 and volume > 3000 and body.post_2013_import_or_production else STANDARD
    _, rate, lower = next(row for row in table if row[0] is None or volume <= row[0])
    supplement = (volume - lower) * 7 if volume > 1500 else 0
    age = year - body.manufacture_year
    coefficient = Decimal("1")
    if year >= 2026:
        coefficient = Decimal("0.5") if age > 20 else Decimal("0.7") if age > 10 else Decimal("1")
    start = max(year * 12, _month_index(body.acquired_on))
    end = min((year + 1) * 12, _month_index(body.disposed_on) if body.disposed_on else (year + 1) * 12)
    months = max(0, end - start)
    exempt = 0
    warnings = []
    if year == 2027:
        warnings.append("1 апреля 2028 приходится на субботу; уточните перенос срока по официальному календарю 2028 года.")
    if body.exemption != "none":
        if volume > 4000 and body.acquired_on > date(2013, 12, 31):
            warnings.append("Льгота не применяется: объём свыше 4 000 см³ и смена собственника после 31.12.2013.")
        else:
            relief_start = max(start, _month_index(body.exemption_from))
            relief_end = min(end, _month_index(body.exemption_to) if body.exemption_to else end)
            exempt = max(0, relief_end - relief_start)
    taxable = months - exempt
    annual = Decimal(rate * MRP[year] + supplement) * coefficient
    tax = int((annual * taxable / 12).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if months == 0:
        warnings.append("Налогооблагаемых месяцев владения нет: месяц прекращения права не учитывается.")
    return TransportResult(
        tax_year=year, mrp=MRP[year], rate_mrp=rate, lower_bound_cc=lower,
        supplement=supplement, age=age, coefficient=float(coefficient),
        ownership_months=months, exempt_months=exempt, taxable_months=taxable,
        annual_tax=float(annual), tax=tax, due_date=date(year + 1, 4, 1),
        formula=f"({rate} × {MRP[year]} + {supplement}) × {coefficient} × {taxable} / 12",
        warnings=warnings,
        source_url="https://adilet.zan.kz/rus/docs/" + ("K1700000120" if year == 2025 else "K2500000214"),
    )
