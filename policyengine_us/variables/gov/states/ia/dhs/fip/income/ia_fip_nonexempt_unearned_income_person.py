from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import monthly_amount
from policyengine_us.variables.gov.states.ia.dhs.fip.income._budget import (
    support_by_recipient,
)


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
        # PDF pages 43, 53, 97, 99
        "https://hhs.iowa.gov/media/3970/download#page=43",
    )
    documentation = (
        "Child support is income of the child it is for. After assigning any "
        "identified payments, support left on a parent or caretaker outside the "
        "eligible group counts here for the children in it. Where "
        "ia_fip_support_counts_as_entered says that it may be for someone else, the "
        "grant leaves it with the person it is entered on. For a parent whom "
        "immigration status keeps out, the part that the parent's own needs don't "
        "take up still counts. The $50 exemption isn't taken off here. It is for "
        "current support only, and the entries can't tell that from past-due support."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip.income
        other = [
            source for source in p.unearned if source != "tanf_child_support_income"
        ]
        unearned = sum(monthly_amount(person, source, period) for source in other)
        return unearned + support_by_recipient(person, period)
