from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_ssi_income_left_out,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
    get_wa_support_and_care_deduction,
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
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0105",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        left_out = get_wa_ssi_income_left_out(person, period, parameters)
        unearned = person("tanf_gross_unearned_income", period)
        earned = spm_unit("wa_tanf_countable_earned_income", period)
        income = earned + spm_unit.sum(where(left_out, 0, unearned))
        return income - get_wa_support_and_care_deduction(spm_unit, period, parameters)
