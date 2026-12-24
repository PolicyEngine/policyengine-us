from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    ssi_before_combined_limit,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_gross_unearned_sources import (
    ssi_gross_unearned_sources,
)


class wy_ssp_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Wyoming State Supplemental Payment"
    definition_period = MONTH
    defined_for = StateCode.WY
    reference = (
        "https://ecom.wyo.gov/m1800-other-programs/m1804-state-supplemental-payments",
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=7",
    )

    def formula(person, period, parameters):
        receives_ssi = (ssi_before_combined_limit(person, period, "ssi") > 0) | person(
            "receives_ssi", period
        )
        earned_sources = parameters(period).gov.ssa.ssi.income.sources.earned
        # W.S. 42-2-103(d) requires no other income in the month. The test
        # precedes SSI exclusions, so it reads the gross sources, which keep
        # interest and dividends. Only positive amounts count, so a loss in one
        # source cannot offset a positive payment from another source.
        # NOTE: noncash support and income sources absent from the federal SSI
        # income model are not separately evaluated.
        # NOTE: only the person's own sources count. Income deemed from a parent
        # or an ineligible spouse, and the other spouse's income in an eligible
        # couple, are not treated as the person's other income. The statute does
        # not define "income", and EOM M1804 lists child cases in a parent's
        # household (living arrangement C) among its pay-rate codes.
        sources = list(earned_sources) + ssi_gross_unearned_sources(parameters, period)
        has_other_income = np.zeros_like(receives_ssi)
        for source in sources:
            has_other_income = has_other_income | (person(source, period) > 0)
        return receives_ssi & ~has_other_income
