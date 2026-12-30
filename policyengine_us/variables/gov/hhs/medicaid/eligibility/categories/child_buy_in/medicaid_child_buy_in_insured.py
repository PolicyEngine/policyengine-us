from policyengine_us.model_api import *


class medicaid_child_buy_in_insured(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Child enrolled in qualifying private coverage for Medicaid buy-in"
    documentation = (
        "Report enrollment and payment of any required share in the parent's "
        "employer plan when offered. In Louisiana report other creditable coverage "
        "for the child if no employer coverage is required."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#cc",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-115",
    )

    def formula(person, period, parameters):
        return False
