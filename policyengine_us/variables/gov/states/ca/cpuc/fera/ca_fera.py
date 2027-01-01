from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cpuc.fera.ca_fera_eligible import (
    months_meeting_fera_size_requirement,
)


class ca_fera(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    unit = USD
    label = "California FERA"
    documentation = (
        "California's FERA program provides this electricity discount to "
        "eligible households. Only customers of Pacific Gas and Electric, "
        "Southern California Edison, and San Diego Gas & Electric can enroll. "
        "The model has no utility-territory input, so it applies FERA to every "
        "eligible California household."
    )
    reference = (
        "https://www.cpuc.ca.gov/industries-and-topics/electrical-energy/electric-costs/care-fera-program",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=PUC&sectionNum=739.12",
    )
    defined_for = "ca_fera_eligible"

    def formula(household, period, parameters):
        expense = add(household, period, ["pre_subsidy_electricity_expense"])
        p = parameters(period).gov.states.ca.cpuc.fera
        months = months_meeting_fera_size_requirement(household, period, parameters)
        # Spread the annual bill evenly. With zero qualifying months, only
        # directly supplied eligibility can give a discount, for the full year.
        share = where(months > 0, months / 12, 1)
        return p.discount * expense * share
