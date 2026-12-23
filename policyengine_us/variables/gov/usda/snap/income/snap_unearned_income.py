from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    add_in_snap_dollars,
    round_to_snap_dollar,
)


class snap_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP unearned income"
    documentation = "Unearned income for calculating the SNAP benefit"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(2)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)(A)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        unearned = person("snap_unearned_income_person", period)
        share = person("snap_income_counted_share", period)
        p = parameters(period).gov.usda.snap.income.sources
        unit_level = add_in_snap_dollars(spm_unit, period, p.unearned_spm_unit)
        return spm_unit.sum(round_to_snap_dollar(unearned * share)) + unit_level
