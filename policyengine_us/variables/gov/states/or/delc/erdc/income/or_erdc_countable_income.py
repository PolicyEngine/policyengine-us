from policyengine_us.model_api import *


class or_erdc_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Oregon ERDC countable income"
    documentation = (
        "Covers the first application in the SPM unit only. When several "
        "families apply, or_erdc adds the payments of all of them."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0035"
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov.states["or"].delc.erdc.income.countable_income
        member = person("or_erdc_filing_group_member", period)
        return spm_unit.sum(member * add(person, period, p.sources))
