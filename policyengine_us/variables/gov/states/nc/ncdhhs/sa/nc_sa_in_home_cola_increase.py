from policyengine_us.model_api import *


class nc_sa_in_home_cola_increase(Variable):
    value_type = float
    entity = Person
    label = "North Carolina SA in-home countable benefit increase from the current COLA"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NC
    documentation = (
        "Enter the verified increase in monthly countable RSDI, SSI and VA "
        "income after federal offsets. For full-rate individual SSI alone, "
        "the annual change in the federal rate supplies the increase."
    )
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/daas-17-03.pdf#page=2",
        "https://policies.ncdhhs.gov/wp-content/uploads/2020-cola-_daas-administrative-letter_.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.sa.in_home
        if not p.cola_deferred:
            return person.empty_array()
        current = parameters(period).gov.ssa.ssi.amount.individual
        previous = parameters(period.this_year.last_year).gov.ssa.ssi.amount.individual
        full_rate = (person("ssi", period) == current) & ~person(
            "ssi_claim_is_joint", period.this_year
        )
        return where(full_rate, max_(0, current - previous), 0)
