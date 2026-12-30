from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_income_standard_helpers import (
    exceeds_snap_gross_limit,
    snap_monthly_income_standard,
)


class meets_snap_gross_income_test(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets SNAP gross income test"
    documentation = "Whether this SPM unit meets the SNAP gross income test"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/7/2017#a",
        "https://www.law.cornell.edu/uscode/text/7/2014#c",
        "https://www.law.cornell.edu/cfr/text/7/273.9#a_3_i",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.usda.snap.income.limit
        # The gross test uses state-specific income counting for certain
        # ineligible aliens (7 CFR 273.11(c)(3)(i)).
        income = spm_unit("snap_gross_test_income", period)
        # 7 CFR 273.9(a)(3)(i): the monthly standard is 130% of the poverty
        # guideline divided by 12, rounded up to the next whole dollar, with
        # a separately rounded per-person increment for large households.
        limit = snap_monthly_income_standard(spm_unit, period, parameters, p.gross)
        # Households with an elderly or disabled unit member are exempt
        # from the gross income test; excluded members are not household
        # members under the 7 CFR 271.2 definition, so they do not confer
        # this status.
        has_elderly_disabled = spm_unit("has_snap_elderly_disabled_member", period)
        exceeds = exceeds_snap_gross_limit(spm_unit, period, parameters, income, limit)
        return has_elderly_disabled | ~exceeds
