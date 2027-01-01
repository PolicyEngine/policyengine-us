from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import (
    has_eitc_qualifying_child,
    meets_eitc_maximum_age,
)


class md_local_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "MD local earned income credit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-704&enactments=false",
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=26",
    )

    def formula(tax_unit, period, parameters):
        # § 10-704(d): the credit against the county income tax equals the
        # lesser of the federal earned income credit, or the credit "that
        # would have been allowable but for the limitation under § 32(m)",
        # multiplied by 10 times the applicable county income tax rate, or the
        # county income tax.
        p = parameters(period).gov.states.md.tax.income.credits.eitc.local
        # 10-704(c)(3)(i) and Instruction 19 waive the minimum age here
        # too. Keep the ordinary take-up test if either spouse already
        # meets the federal age test. The pro forma retains the maximum.
        needs_age_waiver = (
            ~has_eitc_qualifying_child(tax_unit, period)
            & ~tax_unit("eitc_childless_age_eligible", period)
            & meets_eitc_maximum_age(tax_unit, period, parameters)
        )
        federal_eitc = where(
            needs_age_waiver,
            tax_unit("federal_eitc_without_age_minimum", period),
            tax_unit("md_federal_eitc_without_ssn_requirement", period),
        )
        rate = tax_unit("md_applicable_local_tax_rate", period)
        uncapped = federal_eitc * p.rate_multiplier * rate
        local_tax = tax_unit("md_local_income_tax_before_credits", period)
        return min_(uncapped, local_tax)
