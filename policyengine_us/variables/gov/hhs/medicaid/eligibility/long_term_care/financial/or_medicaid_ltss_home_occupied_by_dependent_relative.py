from policyengine_us.model_api import *


class or_medicaid_ltss_home_occupied_by_dependent_relative(Variable):
    value_type = bool
    entity = Person
    label = "Oregon Medicaid LTSS home occupied by a dependent relative"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Flags whether a relative dependent on the applicant for support "
        "occupies the applicant's primary home. Under OAR 461-145-0220(2)(a)(B)(i), "
        "Oregon excludes home equity for a dependent relative, which governs "
        "only acute-care-only coverage determinations "
        "(or_medicaid_ltss_is_acute_care_only_determination) in this screen; "
        "under 42 USC 1396p(f), CMS SMD-14-001, and Oregon SPA OR-23-0040, "
        "it does not override the federal LTSS home-equity payment bar for "
        "nursing-facility or hospital swing-bed LTSS requests."
    )
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0220",
    )
