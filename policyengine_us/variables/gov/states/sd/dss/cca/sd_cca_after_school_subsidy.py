from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.cca.sd_cca import (
    covered_expenses,
    regular_ceiling,
)


class sd_cca_after_school_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "South Dakota Child Care Assistance paid for after-school care"
    definition_period = MONTH
    defined_for = "sd_cca_eligible"
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:47:01:16",
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=45",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.rates
        person = spm_unit.members
        eligible = person("sd_cca_eligible_child", period)
        regular = covered_expenses(spm_unit, period, eligible)
        ceiling = spm_unit.sum(regular_ceiling(person, period, p) * eligible)
        # Apply the ceiling and family fee to regular care first.
        copay = spm_unit("sd_cca_copay", period)
        regular_paid = max_(min_(regular, ceiling) - copay, 0)
        return max_(spm_unit("sd_cca", period) - regular_paid, 0)
