from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def capi_received(person, period):
    """Each person's CAPI for the month, as far as the family receives it.

    ca_capi_person can be positive in a family that fails the resource test,
    and for a person whose status bars CAPI (WIC 18938). An entry of the
    person's or of the family's CAPI goes before what the model works out.
    The only eligible member without an entry gets the rest of the family total.
    """
    year = period.this_year
    unit = person.spm_unit.reference_entity
    computed = add(unit, year, ["ca_capi_person"])
    family_entry = reported(unit, "ca_capi", year)
    total = where(
        family_entry,
        unit("ca_capi", year),
        unit("ca_capi_eligible", year) * computed,
    )
    share = np.zeros(unit.count)
    paid = computed > 0
    share[paid] = total[paid] / computed[paid]
    settled = (
        reported(person, "ca_capi_person", period)
        | unit.project(family_entry)
        | person("ca_ala_general_assistance_immigration_status_eligible", period)
    )
    amount = person("ca_capi_person", period)
    in_proportion = amount * unit.project(share)
    # Core stores zero for everybody without an entry once one person has
    # one, so the shares would put the family's whole total on that person.
    # Keep each entered amount. If just one other member can get CAPI, the
    # rest of the entered family total is theirs.
    entered = np.zeros(person.count, dtype=bool)
    for month in year.get_subperiods(MONTH):
        entered = entered | reported(person, "ca_capi_person", month)
    own = unit.sum(entered * add(person, year, ["ca_capi_person"]))
    rest = unit("ca_capi", year) - own
    other = ~entered & person("ca_capi_eligible_person", year)
    splits = family_entry & unit.any(entered) & (unit.sum(other) == 1) & (rest > 0)
    by_entry = where(entered, amount, other * unit.project(rest) / MONTHS_IN_YEAR)
    return where(settled, where(unit.project(splits), by_entry, in_proportion), 0)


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
