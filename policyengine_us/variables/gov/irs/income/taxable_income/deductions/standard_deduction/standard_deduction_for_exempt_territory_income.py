from policyengine_us.model_api import *


class standard_deduction_for_exempt_territory_income(Variable):
    value_type = float
    dtype = np.float64
    entity = TaxUnit
    label = "Standard deduction allocated to exempt territory income"
    unit = USD
    definition_period = YEAR
    documentation = (
        "This is the share of the federal standard deduction disallowed for "
        "income excluded under sections 931 and 933. It is zero when both "
        "puerto_rico_income and specified_possession_income are blank or zero. "
        "standard_deduction retains the full amount for the filing test and "
        "state tax calculations."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapN-partIII-subpartD-sec933.htm",
        "https://www.law.cornell.edu/uscode/text/26/931",
        "https://www.irs.gov/pub/irs-prior/p570--2024.pdf#page=34",
    )

    def formula(tax_unit, period, parameters):
        nothing = np.zeros(tax_unit.count, dtype=np.float64)
        p = parameters(period).gov.irs.deductions
        exclusions = above_the_line(
            parameters, period, ["specified_possession_income", "puerto_rico_income"]
        )
        # A reform can end the exclusion or remove the standard deduction.
        if not exclusions or "standard_deduction" not in p.deductions_if_not_itemizing:
            return nothing
        exempt = max_(add(tax_unit, period, exclusions), 0).astype(np.float64)
        # Gross income includes the territory income excluded above the line.
        # Losses do not reduce gross income.
        gross = tax_unit.sum(
            tax_unit.members("irs_gross_income", period).astype(np.float64)
        )
        share = np.divide(min_(exempt, gross), gross, out=nothing, where=gross > 0)
        return tax_unit("standard_deduction", period) * share
