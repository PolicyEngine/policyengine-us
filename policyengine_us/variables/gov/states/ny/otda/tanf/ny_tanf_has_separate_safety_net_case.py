from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.otda.safety_net_assistance.ny_safety_net_assistance_replaces_family_assistance import (
    reports_safety_net_assistance,
)


class ny_tanf_has_separate_safety_net_case(Variable):
    value_type = bool
    entity = Person
    label = "Has a Safety Net case apart from the family's New York TANF case"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-352.30",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-352.32",
    )
    documentation = (
        "An adult named in census_group_income_sources_received as the "
        "recipient of this month's Safety Net Assistance, who isn't a parent "
        "or caretaker. The two cases are taken not to share income as one "
        "family. When someone in one case is legally responsible for someone "
        "in the other, 18 NYCRR 352.32(e)(1) prorates the allowances, which "
        "is not modeled."
    )

    def formula(person, period, parameters):
        paid = person.spm_unit("ny_safety_net_assistance", period) > 0
        if not np.any(paid):
            return paid
        year = period.this_year
        named = (
            paid
            & (person("age", year) >= 18)
            & ~person("ny_safety_net_assistance_parent_or_caretaker", year)
            & reports_safety_net_assistance(person, year)
        )
        # Someone must be left for a family's case to exist.
        return named & person.spm_unit.any(~named)
