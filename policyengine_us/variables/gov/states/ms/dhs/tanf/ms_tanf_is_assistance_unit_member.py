from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf.ms_tanf_case_is_unsettled import (
    split_couple,
)


class ms_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi TANF assistance unit member"
    documentation = (
        "Monthly case membership. By default, a family member who is a citizen "
        "or qualified noncitizen and doesn't receive SSI. A stepparent with "
        "nothing to deem is excluded when the revised grant falls below the "
        "lawful payment and the earlier grant exceeds it, or when the case with the "
        "stepparent would leave out the wages of a parent or stepparent under 18 who "
        "goes to school. If "
        "ms_tanf_case_is_unsettled is true, it is every relative who is a citizen "
        "or qualified noncitizen, also on SSI. Set is_related_to_head_or_spouse by "
        "Mississippi's own list of relatives. An entry for one person sets "
        "everybody without an entry to false, so enter it for each person in the "
        "run."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        # PDF pages 152, 192-193, 255, 457-458
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=255"
    )

    def formula(person, period, parameters):
        # The model works out these grants from 2015 on. Before that, limits that the
        # newer formula reads have no value.
        year = period.this_year
        related = person("is_related_to_head_or_spouse", year)
        return related & person("is_citizen_or_legal_immigrant", year)

    def formula_2015(person, period, parameters):
        year = period.this_year
        _, excluded_step = split_couple(person, period, parameters)
        counts = where(
            person.spm_unit("ms_tanf_case_is_unsettled", period),
            person("is_related_to_head_or_spouse", year),
            person("ms_tanf_is_family_member", period)
            & ~person("ms_tanf_receives_ssi", period)
            & ~excluded_step,
        )
        return counts & person("is_citizen_or_legal_immigrant", year)
