from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


def money(value):
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


PARAMETERS = {2026: (4325, 85000, 0.035), 2027: (4693, 110000, 0.045)}

# Ставки алиментов от чистой зарплаты (ст.139 Кодекса РК о браке и семье)
ALIMONY_RATES = {1: 0.25, 2: 1 / 3}
ALIMONY_RATE_3_PLUS = 0.50


@dataclass
class EmployerCosts:
    opvr: int
    so: int
    osms_employer: int
    sn: int
    total_cost: int


@dataclass
class SalaryResult:
    gross: int
    opv: int
    osms_employee: int
    ipn_base: int
    ipn: int
    net_salary: int
    employer: EmployerCosts
    alimony: int = 0
    alimony_rate: float = 0.0
    executor_fee: int = 0
    salary_after_alimony: int = 0


def _calc_ipn(base: int, threshold: int) -> int:
    return money(min(base, threshold) * 0.10 + max(0, base - threshold) * 0.15)


def calculate_salary(
    gross: float,
    has_child_deduction: bool = False,
    children_count: int = 0,
    entity_type: str = "ТОО",
    alimony_children: int = 0,
    year: int = 2027,
    taxable_ytd: int = 0,
    opvr_exempt: bool = False,
    sn_partial_month: bool = False,
    apply_base_deduction: bool = True,
    social_deduction: int = 0,
) -> SalaryResult:
    mrp, mzp, opvr_rate = PARAMETERS[year]
    gross = money(gross)
    opv = money(min(gross, mzp * 50) * 0.10)
    osms_employee = money(min(gross, mzp * 20) * 0.02)
    # Social deductions must be confirmed by payroll, not inferred from number of children.
    ipn_base = max(0, gross - opv - osms_employee - (mrp * 30 if apply_base_deduction else 0) - social_deduction)
    threshold = mrp * 8500
    ipn = _calc_ipn(taxable_ytd + ipn_base, threshold) - _calc_ipn(taxable_ytd, threshold)
    net = gross - opv - osms_employee - ipn
    opvr = money(min(max(gross, mzp), 50 * mzp) * opvr_rate) if gross and not opvr_exempt else 0
    so = money(min(max(gross - opv, mzp), 7 * mzp) * .05) if gross else 0
    osms = money(min(gross, 40 * mzp) * .03)
    sn_base = max(gross - opv - osms_employee, 0 if sn_partial_month else 14 * mrp)
    sn = money(sn_base * .06) if gross else 0
    alimony_rate = ALIMONY_RATES.get(alimony_children, ALIMONY_RATE_3_PLUS) if alimony_children else 0
    alimony = money(net * alimony_rate)
    return SalaryResult(gross, opv, osms_employee, ipn_base, ipn, net,
                        EmployerCosts(opvr, so, osms, sn, gross + opvr + so + osms + sn),
                        alimony, alimony_rate, 0, net - alimony)


def calculate_gross_from_net(net: float, **kwargs) -> SalaryResult:
    target = money(net)
    lo, hi = target, target * 3 + 10
    while lo < hi:
        mid = (lo + hi) // 2
        if calculate_salary(mid, **kwargs).net_salary < target:
            lo = mid + 1
        else:
            hi = mid
    # Independent levy rounding can make adjacent gross amounts non-monotone by 1.
    candidates = [calculate_salary(n, **kwargs) for n in range(max(0, lo-10), lo+11)]
    return min(candidates, key=lambda r: (abs(r.net_salary-target), r.gross))


@dataclass
class IpTaxResult:
    mode: str
    income: int
    period_months: int
    ip_tax: int
    opv: int
    opvr: int
    osms: int
    so: int
    total: int
    income_limit: int
    income_remaining: int


def calculate_ip_tax(income: float, mode: str = "simplified", months: int = 6,
                     year: int = 2027, social_income: int = 0, rate: float = 4,
                     prior_income: int = 0, opvr_exempt: bool = False) -> IpTaxResult:
    if mode != "simplified":
        raise ValueError("Патент не применяется с 2026 года")
    mrp, mzp, opvr_rate = PARAMETERS[year]
    income = money(income)
    base = max(social_income, mzp) if social_income else 0
    opv = money(min(base, mzp * 50) * .1) * months
    opvr = money(min(base, mzp * 50) * opvr_rate) * months if not opvr_exempt else 0
    osms = money(mzp * .07) * months
    # Normative base; administrative interpretation may differ (see docs).
    so = money(min(base, mzp * 7) * .05) * months
    tax = money(income * rate / 100)
    limit = mrp * 600000
    return IpTaxResult(mode, income, months, tax, opv, opvr, osms, so,
                       tax + opv + opvr + osms + so, limit, max(0, limit-prior_income-income))


@dataclass
class VacationResult:
    gross_monthly: int
    vacation_days: int
    avg_daily: int
    vacation_pay: int


def calculate_vacation(earnings: float, vacation_days: int, worked_days: int) -> VacationResult:
    avg = earnings / worked_days
    return VacationResult(money(earnings), vacation_days, money(avg), money(avg * vacation_days))


@dataclass
class SickLeaveResult:
    gross_monthly: int
    sick_days: int
    avg_daily: int
    coefficient: float
    seniority_label: str
    sick_pay: int


def calculate_sick_leave(earnings: float, sick_days: int, worked_days: int, year: int = 2027) -> SickLeaveResult:
    avg = earnings / worked_days
    return SickLeaveResult(money(earnings), sick_days, money(avg), 1.0, "Общий случай, один месяц",
                           min(money(avg * sick_days), PARAMETERS[year][0] * 25))


# ─── Пакетный расчёт зарплаты (ведомость) ─────────────────────────────────────

@dataclass
class PayrollEmployeeResult:
    id: str
    name: str
    position: str
    gross: int
    opv: int
    osms_employee: int
    ipn_base: int
    ipn: int
    net_salary: int
    alimony: int
    executor_fee: int
    to_pay: int        # net_salary − alimony − executor_fee
    opvr: int
    so: int
    osms_employer: int
    sn: int
    total_cost: int    # затраты работодателя (gross + начисления)


@dataclass
class PayrollTotals:
    gross: int
    opv: int
    osms_employee: int
    ipn: int
    net_salary: int
    alimony: int
    executor_fee: int
    to_pay: int
    opvr: int
    so: int
    osms_employer: int
    sn: int
    total_cost: int


@dataclass
class PayrollResult:
    employees: list[PayrollEmployeeResult]
    totals: PayrollTotals


def calculate_payroll(
    employees: list[dict],
    year: int = 2027,
) -> PayrollResult:
    """
    Пакетный расчёт зарплаты.
    employees — список словарей с полями:
        id, name, position, gross_salary, children, alimony_children
    """
    rows: list[PayrollEmployeeResult] = []

    for emp in employees:
        r = calculate_salary(
            gross=emp["gross_salary"],
            year=year,
            taxable_ytd=emp.get("taxable_ytd", 0),
            opvr_exempt=emp.get("opvr_exempt", False),
            social_deduction=emp.get("social_deduction", 0),
            apply_base_deduction=emp.get("apply_base_deduction", True),
            sn_partial_month=emp.get("sn_partial_month", False),
            alimony_children=emp.get("alimony_children", 0),
        )
        rows.append(PayrollEmployeeResult(
            id=emp["id"],
            name=emp["name"],
            position=emp.get("position", ""),
            gross=r.gross,
            opv=r.opv,
            osms_employee=r.osms_employee,
            ipn_base=r.ipn_base,
            ipn=r.ipn,
            net_salary=r.net_salary,
            alimony=r.alimony,
            executor_fee=r.executor_fee,
            to_pay=r.salary_after_alimony,
            opvr=r.employer.opvr,
            so=r.employer.so,
            osms_employer=r.employer.osms_employer,
            sn=r.employer.sn,
            total_cost=r.employer.total_cost,
        ))

    def _sum(field: str) -> int:
        return sum(getattr(row, field) for row in rows)

    totals = PayrollTotals(
        gross=_sum("gross"),
        opv=_sum("opv"),
        osms_employee=_sum("osms_employee"),
        ipn=_sum("ipn"),
        net_salary=_sum("net_salary"),
        alimony=_sum("alimony"),
        executor_fee=_sum("executor_fee"),
        to_pay=_sum("to_pay"),
        opvr=_sum("opvr"),
        so=_sum("so"),
        osms_employer=_sum("osms_employer"),
        sn=_sum("sn"),
        total_cost=_sum("total_cost"),
    )

    return PayrollResult(employees=rows, totals=totals)
