from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def capi_received(person, period):
    """Each person's CAPI for the month, as far as the family receives it.

    A person's entry for a month counts as entered. The rest of the family's
    entered total goes to the people and months without one, in proportion to
    what the model works out for them. Without a family total the model's
    amount counts, but ca_capi_person can be positive in a family that fails
    the resource test, and for a person whose status bars CAPI (WIC 18938).
    """
    year = period.this_year
    unit = person.spm_unit.reference_entity
    entered = modeled = np.zeros(unit.count)
    for month in year.get_subperiods(MONTH):
        amount = person("ca_capi_person", month)
        known = reported(person, "ca_capi_person", month)
        entered = entered + unit.sum(where(known, amount, 0))
        modeled = modeled + unit.sum(where(known, 0, amount))
    family_entry = reported(unit, "ca_capi", year)
    rest = where(
        family_entry,
        max_(unit("ca_capi", year) - entered, 0),
        unit("ca_capi_eligible", year) * modeled,
    )
    share = np.zeros(unit.count)
    paid = modeled > 0
    share[paid] = rest[paid] / modeled[paid]
    settled = unit.project(family_entry) | person(
        "ca_ala_general_assistance_immigration_status_eligible", period
    )
    amount = person("ca_capi_person", period)
    return where(
        reported(person, "ca_capi_person", period),
        amount,
        settled * amount * unit.project(share),
    )


class ca_ala_general_assistance_countable_income_person(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Alameda County General Assistance countable income for each person"
    defined_for = "in_ala"
    reference = (
        # GA Regulations 9-4-1.1, income of both spouses.
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=27",
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=29",
        # GA Regulations 9-5-1.14 and 9-5-1.56, unearned income and CAPI.
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=30",
        # GA Regulations 9-5-1.78, "The income of an SSI/SSP spouse".
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=31",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.local.ca.ala.general_assistance.countable_income
        income = add(person, period, p.sources)
        # Remove each rental loss before combining the income of a couple.
        income = income - min_(person("rental_income", period), 0)
        income = income + capi_received(person, period)
        receives_ssi_or_ssp = (
            (person("ssi", period) > 0)
            | person("receives_ssi", period)
            | (person("ca_state_supplement_person", period) > 0)
        )
        return income * ~receives_ssi_or_ssp
