from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    creditable_premiums,
    monthly_values,
)


class assigned_ca_premium_subsidy(Variable):
    value_type = float
    entity = TaxUnit
    label = "Assigned California Premium Subsidy for tax unit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        # Take-up-gated California Premium Subsidy, parallel to
        # assigned_aca_ptc. Program Design (a)/(c)(1) condition the benefit on
        # Covered California Exchange enrollment, which take-up captures.
        "https://board.coveredca.com/meetings/2025/July%2028,%202025/CoveredCA_2026_Premium_Subsidy_Program_Design_Final.pdf#page=1",
        "https://hbex.coveredca.com/data-research/Final-2027-California-Premium-Subsidy-Program-Design.pdf#page=1",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=100805.",
    )

    def formula(tax_unit, period, parameters):
        takes_up = tax_unit("effective_takes_up_aca", period) & tax_unit(
            "takes_up_ca_premium_subsidy_if_eligible", period
        )
        assigned = tax_unit("ca_premium_subsidy", period) * takes_up
        share = tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
        if not (share < 1).any():
            return assigned

        # As in paid_coverage_month_credit, exclude unpriced months only once.
        # Before 2027 the benchmark stands in for the enrolled plan premium.
        months = period.get_subperiods(MONTH)
        premiums = (
            creditable_premiums(tax_unit, months)
            if period.start.year >= 2027
            else monthly_values(tax_unit, months, "aca_ptc_slcsp")
        )
        premium_months = max_(1, (premiums > 0).sum(axis=0))
        return assigned * min_(1, MONTHS_IN_YEAR * share / premium_months)
