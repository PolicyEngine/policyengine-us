from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)


class la_fitap_grant_withheld(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Louisiana FITAP family whose grant is too small to be paid"
    documentation = (
        "Whether the family is eligible for FITAP and takes it up, but its grant is "
        "below the $10 minimum. An entered payment of $0 means that the family gets "
        "no aid, unless is_tanf_enrolled is entered as true."
    )
    definition_period = MONTH
    defined_for = "la_fitap_eligible"
    # B-641-1-FITAP: the unit is eligible, but no grant is paid.
    reference = "https://public.powerdms.com/LADCFS/documents/398921"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        amounts = ("tanf", "tanf_if_takes_up")
        ended = parameters(year).gov.hhs.tanf.abolish_tanf or _payment_decides(
            spm_unit, year, (), parameters, (*amounts, "la_fitap")
        )
        if ended:
            return spm_unit.filled_array(False, dtype=bool)
        entered = reported(spm_unit, "la_fitap", period)
        for amount in amounts:
            entered = entered | reported(spm_unit, amount, year)
        enrolled = reported(spm_unit, "is_tanf_enrolled", period) & spm_unit(
            "is_tanf_enrolled", period
        )
        takes_up = spm_unit("takes_up_tanf_if_eligible", year) & ~entered
        return (enrolled | takes_up) & (spm_unit("la_fitap", period) == 0)
