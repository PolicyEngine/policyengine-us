from policyengine_us.model_api import *


class ca_medicaid_ltss_maintenance_need_allowance(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    default_value = -1
    label = "California Medi-Cal LTSS maintenance need allowance override"
    documentation = (
        "Optional explicit monthly maintenance need allowance under 22 CCR "
        "§ 50605 (e.g., partial-month § 50603 maintenance need, verified "
        "6-month home upkeep under § 50605(b)-(c), or disabled relative "
        "support under § 50605(d)-(e)). Negative sentinel (-1) uses $35 plus "
        "any § 50605(a)(2) therapeutic-wages allowance."
    )
    reference = ("https://www.law.cornell.edu/regulations/california/22-CCR-50605",)

    def formula(person, period, parameters):
        return person.empty_array() - 1.0
