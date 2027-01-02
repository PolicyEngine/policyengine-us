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
        "below the $10 minimum. Entries of is_tanf_enrolled and then of "
        "takes_up_tanf_if_eligible decide whether it gets aid. Without them an "
        "entered payment of $0 means that it doesn't."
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
        # What is said about enrollment decides, then what is said about take-up.
        # Without either, an entered payment of $0 means no aid.
        # tanf_if_takes_up is only the amount that taking it up would bring.
        says_enrolled = reported(spm_unit, "is_tanf_enrolled", period)
        enrolled = spm_unit("is_tanf_enrolled", period)
        says_takes_up = reported(spm_unit, "takes_up_tanf_if_eligible", year)
        paid = reported(spm_unit, "la_fitap", period) | reported(spm_unit, "tanf", year)
        takes_up = spm_unit("takes_up_tanf_if_eligible", year) & (says_takes_up | ~paid)
        gets_fitap = where(says_enrolled, enrolled, takes_up)
        return gets_fitap & (spm_unit("la_fitap", period) == 0)
