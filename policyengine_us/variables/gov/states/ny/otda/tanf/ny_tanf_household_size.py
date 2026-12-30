from policyengine_us.model_api import *


class ny_tanf_household_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "New York TANF household size"
    definition_period = MONTH
    # No defined_for: the allowance formulas look this size up in tables that
    # start at one, and they run for every unit when any of them is in New York.
    reference = "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-352.30"
    documentation = (
        "The SPM unit without adults who have a Safety Net case of their own. "
        "18 NYCRR 352.30(a) counts the people who apply together."
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        return size - add(spm_unit, period, ["ny_tanf_has_separate_safety_net_case"])
