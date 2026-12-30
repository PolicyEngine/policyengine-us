from policyengine_us.model_api import *


class nd_tanf_court_ordered_support_paid(Variable):
    value_type = float
    entity = Person
    label = "Court-ordered support paid for North Dakota TANF"
    documentation = (
        "Monthly amount of child_support_expense and alimony_expense paid "
        "under a court order. Enter zero when none was court-ordered. "
        "Leave blank (-1) when unknown to keep the usual deduction for a "
        "single type of payment and no household deduction for mixed payments."
    )
    unit = USD
    definition_period = MONTH
    default_value = -1
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_40_55.htm",
    )

    def formula(person, period, parameters):
        return person.filled_array(-1)


def deductible_support(person, period, mixed=False):
    paid = max_(add(person, period, ["child_support_expense", "alimony_expense"]), 0)
    ordered = person("nd_tanf_court_ordered_support_paid", period)
    return where(ordered >= 0, min_(ordered, paid), where(mixed, 0, paid))
