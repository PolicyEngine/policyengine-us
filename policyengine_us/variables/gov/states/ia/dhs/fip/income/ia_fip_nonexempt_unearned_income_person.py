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
        "Child support is income of the child it is for, so enter it on that "
        "child. What is entered on a parent or other caretaker outside the "
        "eligible group counts for the children who live with a caretaker, in "
        "equal parts. A child on SSI takes a part too, and that part doesn't "
        "count. The first $50 a month is left out once for all the people whose "
        "income ia_fip_income_included counts, shared by what they receive. For "
        "anyone else, such as a child whom immigration status keeps out, it is "
        "left out of that person's own support. The model can't tell past-due "
        "support, which has no exemption, from current support."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip.income
        other = [source for source in p.unearned if source != "child_support_received"]
        unearned = sum(monthly_amount(person, source, period) for source in other)
        support = support_by_recipient(person, period)
        grouped = person("ia_fip_income_included", period)
        received = where(grouped, person.spm_unit.sum(grouped * support), support)
        exempt = min_(received, p.child_support_exemption)
        share = support / where(received > 0, received, 1)
        return unearned + support - exempt * share
