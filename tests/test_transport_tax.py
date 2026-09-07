import unittest
from datetime import date
from pydantic import ValidationError
from services.transport_tax import TransportRequest, calculate_transport_tax


def calculate(**overrides):
    values = dict(tax_year=2026, engine_cc=2000, manufacture_year=2020, acquired_on="2020-01-01")
    values.update(overrides)
    return calculate_transport_tax(TransportRequest(**values))


class TransportTests(unittest.TestCase):
    def test_standard_boundaries_both_years(self):
        cases = [(1, 1, 0), (1100, 1, 0), (1101, 2, 0), (1500, 2, 0),
                 (1501, 3, 7), (2000, 3, 3500), (2001, 6, 7),
                 (2500, 6, 3500), (2501, 9, 7), (3000, 9, 3500),
                 (3001, 15, 7), (4000, 15, 7000), (4001, 117, 7)]
        for year, mrp in [(2025, 3932), (2026, 4325)]:
            for cc, rate, extra in cases:
                with self.subTest(year=year, cc=cc):
                    r = calculate(tax_year=year, engine_cc=cc, manufacture_year=2013,
                                  post_2013_import_or_production=False)
                    self.assertEqual((r.rate_mrp, r.supplement, r.mrp), (rate, extra, mrp))
                    if year == 2025:
                        self.assertEqual(r.tax, rate * mrp + extra)

    def test_2025_special_boundaries(self):
        for cc, rate, extra in [(3001, 35, 7), (3200, 35, 1400), (3201, 46, 7),
                                (3500, 46, 2100), (3501, 66, 7), (4000, 66, 3500),
                                (4001, 130, 7), (5000, 130, 7000), (5001, 200, 7)]:
            with self.subTest(cc=cc):
                r = calculate(tax_year=2025, engine_cc=cc, post_2013_import_or_production=True)
                self.assertEqual((r.rate_mrp, r.supplement, r.tax), (rate, extra, rate * 3932 + extra))

    def test_special_not_used_in_2026(self):
        r = calculate(engine_cc=3200, post_2013_import_or_production=True)
        self.assertEqual(r.tax, 15 * 4325 + 1400)

    def test_age_boundaries(self):
        for age, coefficient in [(0, 1), (10, 1), (11, .7), (20, .7), (21, .5)]:
            with self.subTest(age=age):
                r = calculate(manufacture_year=2026-age, acquired_on="2026-01-01")
                self.assertEqual(r.coefficient, coefficient)
        self.assertEqual(calculate(tax_year=2025, manufacture_year=1980).coefficient, 1)

    def test_round_only_final_value(self):
        # 16475 * .7 = 11532.5, then / 12 = 961.0416..., not rounded annually.
        r = calculate(manufacture_year=2015, acquired_on="2026-12-31")
        self.assertEqual((r.annual_tax, r.tax), (11532.5, 961))
        self.assertEqual(calculate(manufacture_year=2015).tax, 11533)

    def test_ownership_months(self):
        cases = [("2020-01-01", None, 12), ("2026-04-30", None, 9),
                 ("2020-01-01", "2026-04-01", 3), ("2026-04-01", "2026-04-30", 0),
                 ("2026-12-31", None, 1), ("2020-01-01", "2026-01-31", 0),
                 ("2026-04-30", "2026-10-01", 6), ("2020-01-01", "2027-01-01", 12)]
        for acquired, disposed, months in cases:
            with self.subTest(acquired=acquired, disposed=disposed):
                r = calculate(acquired_on=acquired, disposed_on=disposed)
                self.assertEqual(r.ownership_months, months)

    def test_all_personal_exemption_categories(self):
        for category in ["disability", "veteran", "awards", "mother"]:
            r = calculate(exemption=category, exemption_vehicle_confirmed=True, exemption_from="2019-01-01")
            self.assertEqual((r.tax, r.exempt_months), (0, 12))

    def test_partial_exemption_intersection(self):
        r = calculate(acquired_on="2026-03-15", disposed_on="2026-11-01",
                      exemption="disability", exemption_vehicle_confirmed=True,
                      exemption_from="2026-05-31", exemption_to="2026-08-01")
        self.assertEqual((r.ownership_months, r.exempt_months, r.taxable_months), (8, 3, 5))

    def test_exemption_outside_ownership(self):
        r = calculate(exemption="mother", exemption_vehicle_confirmed=True,
                      exemption_from="2027-01-01")
        self.assertEqual(r.exempt_months, 0)

    def test_exemption_4000_and_registration_cutoff(self):
        for year in (2025, 2026):
            base = dict(tax_year=year, manufacture_year=2010, exemption="disability",
                        exemption_vehicle_confirmed=True, exemption_from="2010-01-01",
                        post_2013_import_or_production=False)
            self.assertEqual(calculate(**base, engine_cc=4000).tax, 0)
            self.assertEqual(calculate(**base, engine_cc=4001, acquired_on="2013-12-31").tax, 0)
            r = calculate(**base, engine_cc=4001, acquired_on="2014-01-01")
            self.assertGreater(r.tax, 0)
            self.assertEqual(len(r.warnings), 1)

    def test_invalid_inputs(self):
        for changes in [dict(engine_cc=-1), dict(engine_cc=0), dict(engine_cc="abc"),
                        dict(engine_cc=1.5), dict(engine_cc=True), dict(engine_cc=20001),
                        dict(tax_year=2027), dict(manufacture_year=2027),
                        dict(acquired_on="2027-01-01"), dict(acquired_on="2026-02-30"),
                        dict(disposed_on="2019-01-01"), dict(exemption="unknown"),
                        dict(exemption="mother"), dict(tax_year=2025, engine_cc=3500),
                        dict(tax_year=2025, engine_cc=3500, post_2013_import_or_production=False),
                        dict(exemption="mother", exemption_vehicle_confirmed=True,
                             exemption_from="2026-05-01", exemption_to="2026-04-01")]:
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                calculate(**changes)

    def test_deadlines(self):
        self.assertEqual(calculate().due_date, date(2027, 4, 1))
        self.assertEqual(calculate(tax_year=2025).due_date, date(2026, 4, 1))


if __name__ == "__main__":
    unittest.main()
