from policyengine_us.model_api import *


class ak_medicaid_ltss_unearned_income_collection_expenses(Variable):
    value_type = float
    entity = Person
    label = "Alaska Medicaid LTSS ordinary and necessary expenses of obtaining unearned income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Ordinary and necessary expenses deductible against unearned income "
        "received in this month in Alaska (7 AAC 40.320(a)(7); 20 CFR "
        "416.1123(b)(3); SSA POMS SI 00830.100; Alaska OAH Decision rec=7312), "
        "excluded from countable unearned income under the SSI gross-income "
        "definition before comparing against the 300% special income limit. "
        "Because POMS SI 00830.100(B)(2) permits carrying unused excess "
        "expenses only to subsequent installments of the same unearned income "
        "payment (never to unrelated payments), callers must report any "
        "unused carryover expense in the subsequent installment month(s) of "
        "that same payment rather than expecting automatic cross-month "
        "carry-forward."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-40.320",
        "https://www.law.cornell.edu/cfr/text/20/416.1123",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830100",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
