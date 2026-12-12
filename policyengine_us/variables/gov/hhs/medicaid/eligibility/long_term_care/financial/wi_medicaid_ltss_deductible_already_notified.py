from policyengine_us.model_api import *


class wi_medicaid_ltss_deductible_already_notified(Variable):
    value_type = bool
    entity = Person
    label = "Wisconsin Medicaid LTSS deductible already determined and notified"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True in a prior month of an active 6-month Wisconsin SSI-related "
        "medically needy deductible period when the deductible period and "
        "amount were already determined and notified to the member before "
        "later-month income increases occurred. Under Approved Wisconsin "
        "State Plan SPA WI-25-0005 p. 90 and MEH § 24.6.1, all income changes "
        "known at initial deductible creation belong in the initial budget "
        "(supply wi_medicaid_ltss_notified_deductible_amount when the earlier "
        "notice already incorporated known future income increases), whereas "
        "post-determination income increases cannot raise an already "
        "determined deductible during the same 6-month period — even while "
        "the deductible remains unmet and is satisfied by later-month "
        "incurred expenses. Defaults to False."
    )
    reference = (
        "https://www.dhs.wisconsin.gov/mandatoryreports/mastateplan/macproforms.pdf#page=90",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/24/24.6.htm",
    )

    def formula(person, period, parameters):
        return False
