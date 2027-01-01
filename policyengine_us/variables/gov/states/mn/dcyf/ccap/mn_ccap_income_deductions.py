from policyengine_us.model_api import *


class mn_ccap_income_deductions(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Minnesota CCAP allowable income deductions"
    definition_period = YEAR
    defined_for = StateCode.MN
    reference = ("https://www.revisor.mn.gov/rules/3400.0170/",)

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.ccap.income.deductions
        person = spm_unit.members
        member = person("mn_ccap_family_member", period)
        return spm_unit.sum(add(person, period, p.sources) * member)
