from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_ssi_income_left_out,
)


class wa_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0165",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0020",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        left_out = get_wa_ssi_income_left_out(person, period, parameters)
        unearned = person("tanf_gross_unearned_income", period)
        earned = spm_unit("wa_tanf_countable_earned_income", period)
        return earned + spm_unit.sum(where(left_out, 0, unearned))
