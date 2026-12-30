from policyengine_us.model_api import *


class medicaid_covered_in_month_if_enrolled(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Medicaid coverage in this month if enrolled"
    documentation = (
        "Apply the purchase decision only in buy-in months. An annual "
        "enrollment reported outside the federal categories has no inferred "
        "gap unless the caller supplies a monthly determination."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
    )

    def formula(person, period, parameters):
        current = person("medicaid_category_monthly", period)
        group = current.possible_values
        worker = current == group.WORKING_DISABLED_BUY_IN
        covered = (current != group.NONE) & (
            ~worker
            | person("takes_up_medicaid_buy_in", period)
            | (
                person("medicaid_postpartum_renewal_month", period.this_year)
                > period.start.month
            )
        )
        if has_input_for_period(person.simulation, "medicaid_category_monthly", period):
            return covered
        annual = person("medicaid_category", period.this_year)
        return covered | (annual == annual.possible_values.NONE)
