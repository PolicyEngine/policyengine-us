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
        "Oregon excludes home equity without applying the home-equity cap when "
        "the applicant's child or a relative dependent on the applicant for "
        "support occupies the home."
    )
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0220",
    )
