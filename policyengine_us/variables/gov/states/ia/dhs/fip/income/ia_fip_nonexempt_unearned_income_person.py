from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import drop_third_digit


class ia_fip_nonexempt_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Iowa FIP nonexempt unearned income by person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        # PDF pages 17-18, 25
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=17",
        "https://hhs.iowa.gov/media/3970/download#page=7",
        # PDF pages 43, 99
        "https://hhs.iowa.gov/media/3970/download#page=43",
    )
    documentation = (
        "Leaves out the first $50 a month of child support per eligible group, "
        "shared among its members by what they receive. A person outside the "
        "group has an exemption of their own. The model can't tell past-due "
        "support, which has no exemption, from current support."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip.income
        unearned = drop_third_digit(add(person, period, p.unearned))
        support = drop_third_digit(person("child_support_received", period))
        grouped = person("ia_fip_income_included", period)
        received = where(grouped, person.spm_unit.sum(grouped * support), support)
        exempt = min_(received, p.child_support_exemption)
        share = support / where(received > 0, received, 1)
        return unearned - exempt * share
