from policyengine_us.model_api import *


class ca_cvrp_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "Railroad benefits counted by California CVRP"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://ww2.arb.ca.gov/sites/default/files/classic/msprog/aqip/fundplan/proposed_fy16-17_fundingplan_full.pdf#page=208"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.calepa.carb.cvrp.income
        counted = person("age", period) >= p.age_threshold
        railroad = person("railroad_benefits_excluding_retroactive_lump_sum", period)
        return counted * railroad
