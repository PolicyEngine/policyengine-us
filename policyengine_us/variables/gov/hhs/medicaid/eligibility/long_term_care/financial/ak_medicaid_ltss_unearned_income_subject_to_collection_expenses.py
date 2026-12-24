from policyengine_us.model_api import *


class ak_medicaid_ltss_unearned_income_subject_to_collection_expenses(Variable):
    value_type = float
    entity = Person
    label = "Alaska unearned income payment subject to qualifying collection expenses"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Gross monthly amount of the specific unearned income payment (such "
        "as a settlement installment or retroactive award) for which "
        "ak_medicaid_ltss_unearned_income_collection_expenses were incurred "
        "(7 AAC 40.320(a)(7); 20 CFR 416.1123(b)(3); POMS SI 00830.100). "
        "Under federal SSI rules, collection expenses cannot exceed the "
        "countable portion of the related unearned income payment or offset "
        "unrelated income such as a pension. Required (> 0) for any Alaska "
        "collection-expense exclusion to apply; defaults to 0 each month."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-40.320",
        "https://www.law.cornell.edu/cfr/text/20/416.1123",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
