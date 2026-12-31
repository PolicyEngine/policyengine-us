from policyengine_us.model_api import *


class projected_year_reweighted(Variable):
    value_type = float
    entity = Household
    label = "Weights reweighted for this projected year"
    documentation = (
        "1 where this year's household weights were reweighted to projected "
        "population totals by age and sex, 0 where they were carried from the "
        "base year with uniform population growth. A dataset stores it for "
        "each reweighted projected year; dataset extension drops it from the "
        "years it generates. With "
        "gov.simulation.project_reported_social_security_retirement on, a "
        "dataset run that projects or grows a reported retirement benefit "
        "from an earlier data year needs it stored for the scoring year "
        "itself and equal to 1 for every household."
    )
    definition_period = YEAR
    # An indicator: a month's value is the year's.
    quantity_type = STOCK
    default_value = 0
    set_input = None
