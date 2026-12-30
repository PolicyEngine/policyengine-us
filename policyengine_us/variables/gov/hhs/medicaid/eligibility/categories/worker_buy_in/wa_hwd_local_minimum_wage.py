from policyengine_us.model_api import *


class wa_hwd_local_minimum_wage(Variable):
    entity = Person
    value_type = float
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WA
    label = "Local hourly minimum wage for Washington HWD medical improvement coverage"
    documentation = (
        "Enter the hourly minimum applicable to the worker's job in each "
        "month, accounting for the worksite, employer size and industry. "
        "Washington's statewide minimum applies if no higher rate is "
        "reported. Residence alone does not determine the local wage."
    )
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-511-1200",
        "https://lni.wa.gov/workers-rights/wages/minimum-wage/local-minimum-wage-rates",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.WA
        return p.minimum_wage
