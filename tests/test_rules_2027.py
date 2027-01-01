import unittest
from datetime import date
from services.calculator import (calculate_salary, calculate_gross_from_net,
    calculate_ip_tax, calculate_payroll, calculate_vacation, calculate_sick_leave)
from services.rules_2027 import deadlines_2027, working_due

class Rules2027(unittest.TestCase):
    def test_salary_200k(self):
        r = calculate_salary(200000, year=2027)
        self.assertEqual((r.opv, r.osms_employee, r.ipn_base, r.ipn, r.net_salary), (20000,4000,35210,3521,172479))
        self.assertEqual((r.employer.opvr,r.employer.so,r.employer.osms_employer,r.employer.sn,r.employer.total_cost),(9000,9000,6000,10560,234560))
    def test_2026(self):
        self.assertEqual(calculate_salary(200000,year=2026).net_salary,171375)
    def test_minimums(self):
        r=calculate_salary(110000)
        self.assertEqual((r.net_salary,r.employer.total_cost),(96800,129558))
        self.assertEqual(calculate_salary(0).employer.total_cost,0)
        self.assertEqual(calculate_salary(50000).employer.opvr,4950)
        self.assertEqual(calculate_salary(50000,opvr_exempt=True).employer.opvr,0)
    def test_caps(self):
        r=calculate_salary(6000000)
        self.assertEqual((r.net_salary,r.employer.total_cost),(4879479,6742360))
    def test_progressive(self):
        r=calculate_salary(200000,taxable_ytd=39890500-10000)
        self.assertEqual(r.ipn,4782)
    def test_reverse(self):
        r=calculate_gross_from_net(200000)
        self.assertEqual((r.gross,r.net_salary),(234749,200000))
    def test_alimony(self):
        r=calculate_salary(200000,alimony_children=2)
        self.assertEqual((r.alimony,r.executor_fee),(57493,0))
    def test_payroll_year(self):
        e=[dict(id="1",name="Test",gross_salary=200000)]
        self.assertEqual(calculate_payroll(e,2027).totals.net_salary,172479)
        self.assertEqual(calculate_payroll(e,2026).totals.net_salary,171375)
    def test_ip(self):
        r=calculate_ip_tax(0,months=1,social_income=0)
        self.assertEqual((r.total,r.income_limit),(7700,2815800000))
        r=calculate_ip_tax(1000000,months=1,social_income=110000,rate=3,prior_income=1000000)
        self.assertEqual((r.ip_tax,r.opv,r.opvr,r.so,r.osms,r.income_remaining),(30000,11000,4950,5500,7700,2813800000))
    def test_average(self):
        self.assertEqual(calculate_vacation(2400000,20,240).vacation_pay,200000)
        self.assertEqual(calculate_sick_leave(2400000,20,240).sick_pay,117325)
        self.assertEqual(calculate_sick_leave(2400000,20,240,2026).sick_pay,108125)
    def test_api(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.calculator import router
        app=FastAPI()
        app.include_router(router)
        with TestClient(app) as c:
            for year, net in [(2026,171375),(2027,172479)]:
                r=c.post("/api/calculator/salary",json={"gross_salary":200000,"year":year})
                self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(r.json()["net_salary"],net)
            r=c.post("/api/calculator/payroll",json={"year":2027,"employees":[{"id":"1","name":"Test","gross_salary":200000}]})
            self.assertEqual(r.json()["totals"]["net_salary"],172479)
            r=c.post("/api/calculator/payroll/export",json={"year":2027,"period":"Январь 2027","employees":[{"id":"1","name":"Test","gross_salary":200000}]})
            self.assertEqual(r.status_code,200,r.text[:100] if not r.is_success else "")
            self.assertEqual(r.content[:2],b"PK")
            r=c.post("/api/calculator/sick-leave",json={"earnings":2400000,"worked_days":240,"sick_days":20,"year":2027})
            self.assertEqual(r.json()["sick_pay"],117325)
            self.assertEqual(c.post("/api/calculator/ip",json={"income":1000,"mode":"patent","social_income":0}).status_code,422)
    def test_transport(self):
        from services.transport_tax import TransportRequest, calculate_transport_tax
        r=calculate_transport_tax(TransportRequest(tax_year=2027,engine_cc=1998,manufacture_year=2016,acquired_on="2016-01-01"))
        self.assertEqual((r.mrp,r.coefficient,r.tax),(4693,.7,12296))
    def test_calendar(self):
        self.assertEqual(working_due(date(2027,8,15)),date(2027,8,16))
        rows=deadlines_2027()
        self.assertTrue(any(r["form_code"]=="910.00" and r["due_date"]==date(2027,2,15) for r in rows))
        self.assertTrue(any(r["tax_type"]=="Транспорт" and r["due_date"]==date(2027,4,1) for r in rows))

if __name__ == "__main__":
    unittest.main()
