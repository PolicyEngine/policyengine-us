from policyengine_us.model_api import *


class ri_medicaid_ltss_reduced_va_pension(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island Medicaid LTSS reduced VA nursing-facility pension"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly amount of an already-reduced $90 VA improved nursing-facility "
        "pension (38 U.S.C. § 5503(d)) received by an institutionalized Rhode "
        "Island Medicaid LTSS applicant. Under 210-RICR-50-00-8 §§ 8.6(A)(1)(b) "
        "and 8.6(D), this reduced VA pension is excluded from countable income "
        "and replaces (rather than stacks on top of) Rhode Island's standard "
        "$75 personal needs allowance. Report other federally excluded "
        "non-income (such as qualifying restitution payments) separately in "
        "medicaid_ltss_excluded_non_income without double-counting the reduced "
        "VA pension here. A monthly formula resets this input to 0 in "
        "unspecified months."
    )
    reference = "https://rules.sos.ri.gov/regulations/part/210-50-00-8"

    def formula(person, period, parameters):
        return 0
