from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.tanf.income.ok_tanf_dependent_care_deduction import (
    earnings_after_care,
)
from policyengine_us.variables.gov.states.ok.dhs.tanf.income.ok_tanf_income_from_outside_case import (
    outside_income_beside,
)


class ok_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=8",
        # PDF pages 564-565
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=564",
        # The income of somebody on SSI doesn't count: 2022 packet, item 15
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=35",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        # Per OAC 340:10-3-39: Unearned income counted at gross amount
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        unearned_income = spm_unit.sum(
            member * person("tanf_gross_unearned_income", period)
        )
        earned_income = spm_unit("ok_tanf_countable_earned_income", period)
        # OAC 340:10-3-33(b) exempts dependent care expenses from earnings.
        earned_after_care = earnings_after_care(spm_unit, period, earned_income)
        # OAC 340:10-3-57(e)(5) adds what counts from adults outside the case.
        outside_income = outside_income_beside(
            spm_unit, period, parameters, earned_income
        )
        return max_(earned_after_care + unearned_income + outside_income, 0)
