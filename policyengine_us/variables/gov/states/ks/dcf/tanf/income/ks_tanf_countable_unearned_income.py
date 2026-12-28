from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_storage_helpers import (
    ANNUAL_CENTS_PER_MONTHLY_DOLLAR,
    unearned_cents,
)


class ks_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kansas TANF countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-30-4-110",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm4113.htm",
    )
    defined_for = StateCode.KS

    def formula(spm_unit, period, parameters):
        # SSI recipients are excluded from the assistance unit (KEESM 4113), so
        # their unearned income is not counted.
        return (
            unearned_cents(spm_unit, period, parameters)
            / ANNUAL_CENTS_PER_MONTHLY_DOLLAR
        )
