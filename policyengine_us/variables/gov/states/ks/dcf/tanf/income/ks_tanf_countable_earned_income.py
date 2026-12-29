from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_storage_helpers import (
    ANNUAL_CENTS_PER_MONTHLY_DOLLAR,
    earned_cents,
)


class ks_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kansas TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-30-4-110",
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-30-4-111",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm6410.htm",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm7110.htm",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm7200.htm",
    )
    defined_for = StateCode.KS

    def formula(spm_unit, period, parameters):
        # Per K.A.R. 30-4-110, KEESM 7110, and KEESM 7211:
        # Sum assistance-unit members' earned income after the $90 and 60%
        # deductions, then subtract care expenses. SSI recipients are excluded
        # from the assistance unit (KEESM 4113), so their earnings are not
        # counted. Add full non-exempt earnings of anyone excluded for
        # immigration status after deducting care (KEESM 6510 and 6520).
        #
        # Per KEESM 6410: a child's earned income is exempt as income in the
        # month received, so it is excluded from countable earned income.
        return (
            earned_cents(spm_unit, period, parameters) / ANNUAL_CENTS_PER_MONTHLY_DOLLAR
        )
