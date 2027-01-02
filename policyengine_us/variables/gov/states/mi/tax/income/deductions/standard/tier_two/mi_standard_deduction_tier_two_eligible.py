from policyengine_us.model_api import *


class mi_standard_deduction_tier_two_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Michigan tier two standard deduction"
    definition_period = YEAR
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-30",  # (9)(b) & (c)
        "https://web.archive.org/web/20250202140014/https://www.michigan.gov/taxes/iit/retirement-and-pension-benefits/michigan-standard-deduction",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/BOOK_MI-1040.pdf#page=15",
    )
    defined_for = StateCode.MI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mi.tax.income.deductions.standard.tier_two

        older_spouse_birth_year = tax_unit("older_spouse_birth_year", period)
        older_spouse_age = period.start.year - older_spouse_birth_year
        return p.birth_year.calc(older_spouse_birth_year) & (
            older_spouse_age >= p.age_threshold
        )
