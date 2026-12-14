from policyengine_us.model_api import *


class ks_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch79/079_032_0120.html",
        "https://www.ksrevenue.gov/pdf/ip17.pdf#page=14",
        # PDF pages 14-15
        "https://www.ksrevenue.gov/pdf/ip25.pdf#page=14",
        # Schedule A lines 5 and 6
        "https://www.ksrevenue.gov/pdf/ip26.pdf#page=14",
    )
    defined_for = StateCode.KS

    def formula(tax_unit, period, parameters):
        # K.S.A. 79-32,120(a) limits the Kansas itemized deduction to four
        # federal categories, each at a year-specific share. Other federal
        # itemized deductions (investment interest, casualty and theft losses,
        # wagering losses and miscellaneous deductions) do not count.
        # Property taxes are not limited by the federal cap on state and
        # local taxes. They include personal property taxes (Schedule A line
        # 6) as well as real estate taxes (line 5).
        p = parameters(period).gov.states.ks.tax.income.deductions.itemized.rate
        charitable = tax_unit("charitable_deduction", period)
        medical = tax_unit("medical_expense_deduction", period)
        # 26 U.S.C. 163(h)(3)(E) treats deductible mortgage insurance premiums
        # as qualified residence interest.
        qualified_residence_interest = add(
            tax_unit,
            period,
            ["deductible_mortgage_interest", "deductible_mortgage_insurance_premiums"],
        )
        property_taxes = add(
            tax_unit, period, ["real_estate_taxes", "ks_personal_property_taxes"]
        )
        return (
            p.charitable_contributions * charitable
            + p.medical_expenses * medical
            + p.qualified_residence_interest * qualified_residence_interest
            + p.property_taxes * property_taxes
        )
