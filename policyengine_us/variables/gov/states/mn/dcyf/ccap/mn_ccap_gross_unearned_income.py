from policyengine_us.model_api import *


class mn_ccap_gross_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Minnesota CCAP gross unearned income"
    definition_period = YEAR
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256P.06",
        "https://www.revisor.mn.gov/rules/3400.0170/",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.ccap.income.countable_income
        person = spm_unit.members
        member = person("mn_ccap_family_member", period)
        return spm_unit.sum(add(person, period, p.unearned) * member)
