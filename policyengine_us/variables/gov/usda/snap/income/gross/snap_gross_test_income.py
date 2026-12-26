from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.gross.snap_gross_income_helpers import (
    recounted_gross_income,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    ROUND_TO_CENTS,
    keep_cents,
    snap_rounding,
)


class snap_gross_test_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP gross income for the gross income test"
    documentation = (
        "Gross income compared with the gross income limits: income as the "
        "state rounds it, or actual income if that is lower. "
        "Income entered directly is tested as entered."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#c",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(3)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        # Certain states count the full income of certain ineligible aliens
        # under the gross income test while prorating it under the net
        # income test. Their child support payments count in full as well.
        person = spm_unit.members
        full_count = person("is_snap_gross_test_full_income_count_alien", period)
        share = where(full_count, 1, person("snap_income_counted_share", period))
        rounding = snap_rounding(spm_unit, period, parameters)

        def tested(rounding):
            return recounted_gross_income(
                spm_unit, period, parameters, share, rounding
            ).total

        # 7 USC 2014(c) bars a household whose income exceeds the limit. One
        # whose actual income is at the limit doesn't, though rounding two of
        # its amounts up can add a dollar. Where amounts round to the nearest
        # cent, actual income counts: two that round down can hide a cent.
        actual = tested(keep_cents(rounding))
        return where(
            rounding.amount == ROUND_TO_CENTS, actual, min_(tested(rounding), actual)
        )
