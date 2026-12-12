from policyengine_us.model_api import *


class ma_part_b_excess_exemption(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part B excess exemption"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter62/Section3",
        "https://www.mass.gov/info-details/personal-income-tax-exemptions",
    )
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        taxinc_before_exemption = tax_unit(
            "ma_part_b_taxable_income_before_exemption", period
        )
        total_exemption = tax_unit("ma_part_b_taxable_income_exemption", period)
        filing_status = tax_unit("ma_filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        # M.G.L. c. 62, § 3(A)(b) and § 3(C)(b) exclude separate filers.
        return where(separate, 0, max_(0, total_exemption - taxinc_before_exemption))
