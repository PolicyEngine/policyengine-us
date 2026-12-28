from policyengine_us.model_api import *


class ca_cvrp(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "California Clean Vehicle Rebate Project"
    unit = USD
    documentation = (
        "California Clean Vehicle Rebate Project (CVRP) benefit by application "
        "year. The annual calculation treats 2023 as the final application year."
    )
    reference = (
        "https://cleanvehiclerebate.org/en/eligibility-guidelines",
        "https://ww2.arb.ca.gov/our-work/programs/clean-vehicle-rebate-project",
    )
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.calepa.carb.cvrp
        # CARB closed new applications on November 8, 2023. Annual parameters
        # resolve on January 1, so 2024 is the first fully closed year.
        if p.applications_closed:
            return 0

        # Calculate normal rebate.
        normal_eligible = person("is_ca_cvrp_normal_rebate_eligible", period)
        vehicle_amount = person("ca_cvrp_vehicle_rebate_amount", period)
        normal_amount = normal_eligible * vehicle_amount
        # Calculate increased rebate (more means-tested).
        increased_eligible = person("is_ca_cvrp_increased_rebate_eligible", period)
        bought_qualifying_ev = vehicle_amount > 0
        increased_amount = (
            increased_eligible & bought_qualifying_ev
        ) * p.increased_rebate.amount
        return normal_amount + increased_amount
