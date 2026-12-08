from policyengine_us.model_api import *


class projected_year_reweighted(Variable):
    value_type = bool
    entity = Household
    label = "Weights reweighted for this projected year"
    documentation = (
        "Whether this year's household weights were reweighted to projected "
        "population totals by age and sex, rather than carried from the base "
        "year with uniform population growth. A dataset sets it for each "
        "reweighted projected year. It counts only in a year whose file sets "
        "it: dataset extension drops it from the years it generates, and a "
        "value carried from an earlier year does not count. With "
        "gov.simulation.project_reported_social_security_retirement on, a "
        "dataset run that projects a reported retirement benefit from an "
        "earlier data year requires it."
    )
    definition_period = YEAR
    default_value = False
