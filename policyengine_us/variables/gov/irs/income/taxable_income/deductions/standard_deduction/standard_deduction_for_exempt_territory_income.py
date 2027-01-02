from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    gross_capital_gains,
)
from policyengine_us.variables.gov.irs.income.dependent_gross_income_expense_add_back import (
    expenses_beyond_losses,
)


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
        "https://www.irs.gov/pub/irs-prior/p570--2024.pdf#page=31",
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
        # Publication 570 (2024), p. 31 counts gains before losses and business
        # receipts before expenses, so restore what the net amounts leave out.
        person = tax_unit.members
        restored = expenses_beyond_losses(person, period, parameters)
        if "capital_gains" in parameters(period).gov.irs.gross_income.sources:
            net_gain = max_(0, person("capital_gains", period))
            restored += gross_capital_gains(person, period) - net_gain
        gross = tax_unit.sum(
            person("irs_gross_income", period).astype(np.float64)
            + on_federal_return(person, period) * restored
        )
        share = np.divide(min_(exempt, gross), gross, out=nothing, where=gross > 0)
        return tax_unit("standard_deduction", period) * share
