from typing import Literal
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from urllib.parse import quote

from services.calculator import (
    calculate_salary,
    calculate_gross_from_net,
    calculate_vacation,
    calculate_sick_leave,
    calculate_ip_tax,
    calculate_payroll,
)
from services.payroll_excel import build_payroll_workbook
from services.transport_tax import TransportRequest, TransportResult, calculate_transport_tax

router = APIRouter(prefix="/api/calculator", tags=["calculator"])


@router.post("/transport", response_model=TransportResult)
async def transport_calculator(body: TransportRequest):
    return calculate_transport_tax(body)


class SalaryRequest(BaseModel):
    year: Literal[2026, 2027] = 2027
    taxable_ytd: int = Field(0, ge=0)
    opvr_exempt: bool = False
    sn_partial_month: bool = False
    social_deduction: int = Field(0, ge=0)
    apply_base_deduction: bool = True
    gross_salary: float = Field(..., gt=0)
    has_child_deduction: bool = False
    children_count: int = Field(0, ge=0, le=10)
    entity_type: str = "ТОО"
    alimony_children: int = Field(0, ge=0, le=10)


class ReverseRequest(BaseModel):
    year: Literal[2026, 2027] = 2027
    taxable_ytd: int = Field(0, ge=0)
    opvr_exempt: bool = False
    sn_partial_month: bool = False
    social_deduction: int = Field(0, ge=0)
    apply_base_deduction: bool = True
    net_salary: float = Field(..., gt=0)
    has_child_deduction: bool = False
    children_count: int = Field(0, ge=0, le=10)
    entity_type: str = "ТОО"
    alimony_children: int = Field(0, ge=0, le=10)


class VacationRequest(BaseModel):
    earnings: float = Field(..., gt=0)
    worked_days: int = Field(..., gt=0, le=366)
    vacation_days: int = Field(..., gt=0, le=365)


class SickLeaveRequest(BaseModel):
    earnings: float = Field(..., gt=0)
    worked_days: int = Field(..., gt=0, le=366)
    sick_days: int = Field(..., gt=0, le=31)
    year: Literal[2026, 2027] = 2027


class IpRequest(BaseModel):
    income: float = Field(..., ge=0)
    mode: Literal["simplified"] = "simplified"
    year: Literal[2026, 2027] = 2027
    social_income: int = Field(..., ge=0)
    prior_income: int = Field(0, ge=0)
    rate: float = Field(4, ge=2, le=6)
    opvr_exempt: bool = False
    months: int = Field(6, ge=1, le=12)


class IpTaxOut(BaseModel):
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


class EmployerOut(BaseModel):
    opvr: int
    so: int
    osms_employer: int
    sn: int
    total_cost: int


class SalaryOut(BaseModel):
    gross: int
    opv: int
    osms_employee: int
    ipn_base: int
    ipn: int
    net_salary: int
    employer: EmployerOut
    alimony: int = 0
    alimony_rate: float = 0.0
    executor_fee: int = 0
    salary_after_alimony: int = 0


class VacationOut(BaseModel):
    gross_monthly: int
    vacation_days: int
    avg_daily: int
    vacation_pay: int


class SickLeaveOut(BaseModel):
    gross_monthly: int
    sick_days: int
    avg_daily: int
    coefficient: float
    seniority_label: str
    sick_pay: int


def _salary_to_out(result) -> SalaryOut:
    return SalaryOut(
        gross=result.gross,
        opv=result.opv,
        osms_employee=result.osms_employee,
        ipn_base=result.ipn_base,
        ipn=result.ipn,
        net_salary=result.net_salary,
        employer=EmployerOut(
            opvr=result.employer.opvr,
            so=result.employer.so,
            osms_employer=result.employer.osms_employer,
            sn=result.employer.sn,
            total_cost=result.employer.total_cost,
        ),
        alimony=result.alimony,
        alimony_rate=result.alimony_rate,
        executor_fee=result.executor_fee,
        salary_after_alimony=result.salary_after_alimony,
    )


@router.post("/salary", response_model=SalaryOut)
async def salary_calculator(body: SalaryRequest):
    return _salary_to_out(calculate_salary(
        gross=body.gross_salary,
        has_child_deduction=body.has_child_deduction,
        children_count=body.children_count,
        entity_type=body.entity_type,
        alimony_children=body.alimony_children,
        year=body.year, taxable_ytd=body.taxable_ytd, opvr_exempt=body.opvr_exempt,
        sn_partial_month=body.sn_partial_month, social_deduction=body.social_deduction,
        apply_base_deduction=body.apply_base_deduction,
    ))


@router.post("/reverse", response_model=SalaryOut)
async def reverse_calculator(body: ReverseRequest):
    return _salary_to_out(calculate_gross_from_net(
        net=body.net_salary,
        has_child_deduction=body.has_child_deduction,
        children_count=body.children_count,
        entity_type=body.entity_type,
        alimony_children=body.alimony_children,
        year=body.year, taxable_ytd=body.taxable_ytd, opvr_exempt=body.opvr_exempt,
        sn_partial_month=body.sn_partial_month, social_deduction=body.social_deduction,
        apply_base_deduction=body.apply_base_deduction,
    ))


@router.post("/vacation", response_model=VacationOut)
async def vacation_calculator(body: VacationRequest):
    r = calculate_vacation(body.earnings, body.vacation_days, body.worked_days)
    return VacationOut(
        gross_monthly=r.gross_monthly,
        vacation_days=r.vacation_days,
        avg_daily=r.avg_daily,
        vacation_pay=r.vacation_pay,
    )


@router.post("/sick-leave", response_model=SickLeaveOut)
async def sick_leave_calculator(body: SickLeaveRequest):
    r = calculate_sick_leave(body.earnings, body.sick_days, body.worked_days, body.year)
    return SickLeaveOut(
        gross_monthly=r.gross_monthly,
        sick_days=r.sick_days,
        avg_daily=r.avg_daily,
        coefficient=r.coefficient,
        seniority_label=r.seniority_label,
        sick_pay=r.sick_pay,
    )


@router.post("/ip", response_model=IpTaxOut)
async def ip_calculator(body: IpRequest):
    r = calculate_ip_tax(body.income, body.mode, body.months, body.year, body.social_income, body.rate, body.prior_income, body.opvr_exempt)
    return IpTaxOut(
        mode=r.mode,
        income=r.income,
        period_months=r.period_months,
        ip_tax=r.ip_tax,
        opv=r.opv,
        opvr=r.opvr,
        osms=r.osms,
        so=r.so,
        total=r.total,
        income_limit=r.income_limit,
        income_remaining=r.income_remaining,
    )


# ─── Пакетный расчёт (ведомость) ──────────────────────────────────────────────

class PayrollEmployeeIn(BaseModel):
    taxable_ytd: int = Field(0, ge=0)
    opvr_exempt: bool = False
    sn_partial_month: bool = False
    social_deduction: int = Field(0, ge=0)
    apply_base_deduction: bool = True
    id: str
    name: str
    position: str = ""
    gross_salary: int = Field(..., gt=0)
    children: int = Field(0, ge=0, le=10)
    alimony_children: int = Field(0, ge=0, le=10)


class PayrollRequest(BaseModel):
    year: Literal[2026, 2027] = 2027
    employees: list[PayrollEmployeeIn] = Field(..., min_length=1)


class PayrollEmployeeOut(BaseModel):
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
    to_pay: int
    opvr: int
    so: int
    osms_employer: int
    sn: int
    total_cost: int


class PayrollTotalsOut(BaseModel):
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


class PayrollOut(BaseModel):
    employees: list[PayrollEmployeeOut]
    totals: PayrollTotalsOut


@router.post("/payroll", response_model=PayrollOut)
async def payroll_calculator(body: PayrollRequest):
    result = calculate_payroll([e.model_dump() for e in body.employees], body.year)
    return PayrollOut(
        employees=[PayrollEmployeeOut(**vars(row)) for row in result.employees],
        totals=PayrollTotalsOut(**vars(result.totals)),
    )


class PayrollExportRequest(BaseModel):
    year: Literal[2026, 2027] = 2027
    employees: list[PayrollEmployeeIn] = Field(..., min_length=1)
    period: str = "Январь 2027"


@router.post("/payroll/export")
async def payroll_export(body: PayrollExportRequest):
    employees = [e.model_dump() for e in body.employees]
    result = calculate_payroll(employees, body.year)
    buf = build_payroll_workbook(result, body.period, employees)
    # RFC 5987: filename* с UTF-8 percent-encoding — все символы ASCII,
    # поэтому latin-1 кодировка заголовка не ломается
    ru_name = f"Ведомость_{body.period.replace(' ', '_')}.xlsx"
    encoded = quote(ru_name, encoding="utf-8")
    disposition = f"attachment; filename=\"Vedomost.xlsx\"; filename*=UTF-8''{encoded}"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": disposition},
    )
