from policyengine_us.model_api import *


def receives_ssi(person, period):
    return (person("ssi", period) > 0) | person("receives_ssi", period)


class sd_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the South Dakota TANF assistance unit"
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A04.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A05.html",
    )
    defined_for = StateCode.SD

    def formula(person, period, parameters):
        child = person("sd_tanf_dependent_child", period)
        parent = person("sd_tanf_parent_of_dependent_child", period)
        # Preserve the parent schedule benchmark for units without children,
        # including pregnant applicants.
        no_children = ~person.spm_unit.any(child)
        eligible_status = person("is_citizen_or_legal_immigrant", period.this_year)
        return person.spm_unit("sd_tanf_uses_earlier_rules", period.this_year) | (
            (child | parent | no_children)
            & ~receives_ssi(person, period)
            & eligible_status
        )
