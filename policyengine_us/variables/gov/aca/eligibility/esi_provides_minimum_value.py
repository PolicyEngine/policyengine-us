from policyengine_us.model_api import *


class esi_provides_minimum_value(Variable):
    value_type = bool
    entity = Person
    label = "Own employer's plan provides minimum value"
    documentation = (
        "Whether the eligible employer-sponsored plan the person's own "
        "employer offers them (offered_esi) provides minimum value: the "
        "plan's share of the total allowed costs of benefits it provides is "
        "at least 60 percent. Defaults to true; it matters only when "
        "offered_esi is true."
    )
    definition_period = YEAR
    default_value = True
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(vi)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-6",
        "https://www.law.cornell.edu/uscode/text/26/36B#c_2_C_ii",
    )
