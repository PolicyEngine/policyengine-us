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
        "it: dataset extension drops it from the years it generates, and "
        "neither a value carried from an earlier year nor an input for any "
        "period other than the calendar year (a month, a run of months, or "
        "twelve months from another month) counts. Store true or false for "
        "every household: a missing value raises as a dataset or set_input "
        "stores it, since NaN would otherwise read as true. With "
        "gov.simulation.project_reported_social_security_retirement on, a "
        "dataset run that projects a reported retirement benefit from an "
        "earlier data year requires it, and any run that would project one "
        "into a period core does not store as a calendar year raises."
    )
    definition_period = YEAR
    default_value = False
    # No helper to spread an input for months over years: the store hook
    # then sees each input's raw value and period, before core casts NaN to
    # true, and only an input for the calendar year counts for that year.
    set_input = None
