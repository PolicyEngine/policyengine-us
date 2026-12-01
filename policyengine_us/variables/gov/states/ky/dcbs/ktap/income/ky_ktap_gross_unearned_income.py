from policyengine_us.model_api import *


class ky_ktap_gross_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kentucky K-TAP monthly unearned income after gross income exclusions"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=8",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=8",
    )
    defined_for = StateCode.KY

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ky.dcbs.ktap.income.deductions
        person = spm_unit.members
        member = person("ky_ktap_benefit_group_member", period)
        gross_unearned = spm_unit.sum(
            where(member, person("tanf_gross_unearned_income", period), 0)
        )
        child_support = spm_unit.sum(
            where(member, person("child_support_received", period), 0)
        )
        child_support_exclusion = min_(child_support, p.child_support_disregard)
        return gross_unearned - child_support_exclusion
