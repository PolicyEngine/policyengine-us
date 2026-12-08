from policyengine_us.model_api import *


class projected_year_reweighted(Variable):
    value_type = bool
    entity = Household
    label = "Weights reweighted for this projected year"
    documentation = (
        "Whether this year's household weights were reweighted to projected "
        "population totals, rather than carried from the base year with "
        "uniform population growth. A dataset sets it for each reweighted "
        "projected year. It counts only in a year whose file sets it: dataset "
        "extension drops it from the years it generates, and the formula, "
        "which returns false, keeps it from carrying into later years. With "
        "gov.simulation.project_reported_social_security_retirement on, a "
        "dataset run that projects a reported retirement benefit from an "
        "earlier data year requires it."
    )
    definition_period = YEAR
    default_value = False

    def formula(household, period, parameters):
        # A formula, unlike an input-only variable, does not carry the last
        # stored year's value into later years.
        return np.zeros(household.count, dtype=bool)
