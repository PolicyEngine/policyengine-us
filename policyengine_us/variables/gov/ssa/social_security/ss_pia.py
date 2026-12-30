from policyengine_us.model_api import *
from policyengine_us.tools.social_security.always_on import (
    FIRST_SUPPORTED_YEAR,
    LAST_PROJECTED_YEAR,
    basic_amounts,
    counted_birth_years,
    eligibility_years,
    entered_eligibility_years,
    whole_dollar_aime,
)


class ss_pia(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Primary Insurance Amount (PIA)"
    documentation = (
        "Monthly basic amount for a retired worker: the formula of the year "
        "in which the worker turns 62, then every cost-of-living increase "
        "first paid by the end of the year asked for. An entered year of "
        "eligibility comes first, for the retirement record or shared by the "
        "worker's records. Otherwise it is the birth year plus 62, and "
        "a birthday entered as January 1 counts in the year before, as the "
        "law says. A worker younger than 62 "
        "gets the formula of the year asked for, as somebody whose disability "
        "or death makes them eligible in that year would. A worker who turned "
        "62 before 1983 or a payment year before 1983 is unsupported. "
        "These cases retain the payment year scale without increases. "
        "Cost-of-living increases after "
        "the published ones follow the projected price index, which ends in "
        "2100, so later years get the amount of 2100."
    )
    unit = USD
    reference = (
        "https://www.ssa.gov/OACT/COLA/piaformula.html",
        "https://uscode.house.gov/us/usc/t42/s415/",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapII-sec415.htm",
    )

    def formula(person, period, parameters):
        year = period.start.year
        aime = person("ss_aime", period)
        reduction = person("ss_wep_reduction", period)
        tree = person.simulation.tax_benefit_system.parameters
        supported = np.zeros(len(aime), dtype=bool)
        if year >= FIRST_SUPPORTED_YEAR:
            birth_year = counted_birth_years(person, period)
            entered = entered_eligibility_years(person, period)
            minimum_age = tree.gov.ssa.social_security.minimum_retirement_age
            age_before = minimum_age(f"{FIRST_SUPPORTED_YEAR - 1}-01-01")
            first_year = where(entered > 0, entered, birth_year + age_before)
            supported = first_year >= FIRST_SUPPORTED_YEAR

        result = np.empty(len(aime))
        if not supported.all():
            # Preserve the legacy approximation, including fractional AIME.
            scale = parameters(period).gov.ssa.social_security.pia.formula_factors
            legacy = scale.calc(aime[~supported]) - reduction[~supported]
            result[~supported] = np.floor(legacy * 10) / 10
        if supported.any():
            year = min(year, LAST_PROJECTED_YEAR)
            result[supported] = basic_amounts(
                tree,
                whole_dollar_aime(aime[supported]),
                reduction[supported],
                eligibility_years(
                    tree, birth_year[supported], year, entered[supported]
                ),
                year,
            )
        return result
