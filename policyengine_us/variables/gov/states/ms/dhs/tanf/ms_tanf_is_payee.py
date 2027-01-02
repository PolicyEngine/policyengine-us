from policyengine_us.model_api import *


def is_payee(person, period, counts):
    """Who the payee is, if the adults among ``counts`` come before a parent."""
    year = period.this_year
    parent = person("is_parent", year)
    head = person("is_household_head", year)
    adult = person("is_adult", year)
    # A minor who lives alone with a child, even if nobody entered who the
    # child's parent is.
    oldest = person.get_rank(person.spm_unit, -person("age", year)) == 0
    minor_head = (
        oldest
        & ~person.spm_unit.any(adult)
        & (person.spm_unit("spm_unit_size", year) > 1)
    )
    return (parent & (head | ~person.spm_unit.any(adult & counts))) | minor_head


class ms_tanf_is_payee(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi TANF payee"
    documentation = (
        "Monthly payee status. By default, a parent who heads the household or "
        "has no adult in the assistance unit or on SSI, and the oldest minor in a "
        "family with no adult. An entry for one person sets everybody without an "
        "entry to false, so enter it for each person in the run."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=262",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=469",
    )

    def formula(person, period, parameters):
        # The model works out these grants from 2015 on. Before that, limits that the
        # newer formula reads have no value.
        in_unit = person("ms_tanf_is_assistance_unit_member", period)
        return is_payee(person, period, in_unit)

    def formula_2015(person, period, parameters):
        # A parent on SSI is out of the unit but still the payee (PDF page 262).
        on_ssi = (
            person("ms_tanf_is_family_member", period)
            & person("ms_tanf_receives_ssi", period)
            & ~person.spm_unit("ms_tanf_case_is_unsettled", period)
        )
        in_unit = person("ms_tanf_is_assistance_unit_member", period)
        return is_payee(person, period, in_unit | on_ssi)
