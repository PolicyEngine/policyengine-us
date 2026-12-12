from policyengine_us.model_api import *


class in_lake_county_residential_income_tax_credit_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana income for the Lake County residential income tax credit"
    documentation = (
        "Indiana adjusted gross income under IC 6-3-1-3.5 (IC 6-3.1-20-1), "
        "before the IC 6-3-2 deductions from adjusted gross income and "
        "without the homeowner's residential property tax deduction, which "
        "a claimant of the credit cannot take. The 2015 and 2016 IT-40 "
        "booklets compute it with the Indiana AGI Worksheet. From 2017 the "
        "booklets use Form IT-40 line 7 plus any homeowner's deduction "
        "(candidate us-in:lake-county-credit-income-before-agi-deductions)."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3.1-20-1",
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3.1-1-1",
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-1-3.5",
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3.1-20-4",
        # 2015 IT-40 booklet, Indiana AGI Worksheet
        "https://forms.in.gov/Download.aspx?id=12512#page=38",
        # 2016 IT-40 booklet, Indiana AGI Worksheet
        "https://forms.in.gov/Download.aspx?id=12997#page=36",
        "https://forms.in.gov/Download.aspx?id=17336#page=31",
    )
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["in"].tax.income
        deductions_from_agi = p.credits.lake_county_residential.deductions_from_agi
        # Subtract only the deductions that are part of adjusted gross income,
        # leaving out the homeowner's deduction so this income does not depend
        # on whether the credit is claimed.
        agi_deductions = [
            deduction
            for deduction in p.deductions.deductions
            if deduction != "in_homeowners_property_tax_deduction"
            and deduction not in deductions_from_agi
        ]
        return (
            tax_unit("adjusted_gross_income", period)
            + tax_unit("in_add_backs", period)
            - add(tax_unit, period, agi_deductions)
            - tax_unit("in_exemptions", period)
        )
