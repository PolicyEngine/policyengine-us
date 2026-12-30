from policyengine_us.model_api import *


class snap_gross_self_employment_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP self-employment receipts before costs per person"
    documentation = (
        "Enter gross receipts directly to override the estimate for this "
        "person. Otherwise SNAP adds each business's reported tax expenses "
        "back to its net profit. Without those expenses, profit alone is "
        "the proxy for receipts. Household SNAP costs are never added back."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )
    unit = USD

    def formula(person, period, parameters):
        # 7 CFR 273.11(a)(2)(ii) offsets losses against other household
        # income only for farming operations. The self-employment income
        # modeled here is non-farm, so each enterprise's loss is floored
        # at zero rather than netted against other members' income.
        regular = person("self_employment_income_before_lsr", period)
        sstb = person("sstb_self_employment_income_before_lsr", period)
        regular_costs = max_(person("self_employment_tax_expenses", period), 0)
        sstb_costs = max_(person("sstb_self_employment_tax_expenses", period), 0)
        return max_(regular + regular_costs, 0) + max_(sstb + sstb_costs, 0)
