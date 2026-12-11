from policyengine_us.model_api import *


class in_lake_county_residential_income_tax_credit_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana income for the Lake County residential income tax credit"
    documentation = (
        "Indiana adjusted gross income without the homeowner's residential "
        "property tax deduction, which a claimant of the credit cannot take "
        "(Modified Indiana AGI, IT-40 Schedule 5 line 7, Step 2)."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3.1-20-1",
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3.1-20-4",
        "https://forms.in.gov/Download.aspx?id=17336#page=31",
    )
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["in"].tax.income.deductions
        # Sum the Indiana deductions directly, leaving out the homeowner's
        # deduction, so this income does not depend on whether the credit
        # is claimed.
        other_deductions = [
            deduction
            for deduction in p.deductions
            if deduction != "in_homeowners_property_tax_deduction"
        ]
        return (
            tax_unit("adjusted_gross_income", period)
            + tax_unit("in_add_backs", period)
            - add(tax_unit, period, other_deductions)
            - tax_unit("in_exemptions", period)
        )
