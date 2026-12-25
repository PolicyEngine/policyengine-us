from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    adults_who_care_for,
    countable_income_with,
    lowest_in_unit,
    meets_status_rule,
)


class ma_eaedc_carer_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Carer of a disabled person who can apply for Massachusetts EAEDC"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "An adult head or spouse of the tax unit of a disabled dependent, who "
        "is not an elderly or disabled applicant, cannot get SSI, is not "
        "undocumented and is not reported as excluded from the assistance "
        "unit. When there are several in the home, the one with the lowest own "
        "and deemed income."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-310",  # (A)(4)
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-703-620",
    )

    def formula(person, period, parameters):
        disabled_dependent = person("ma_eaedc_eligible_disabled_dependent", period)
        report = person("ma_eaedc_reported_assistance_unit_membership", period)
        can_apply = (
            adults_who_care_for(person, period, parameters, disabled_dependent)
            & ~person("ma_eaedc_elderly_or_disabled_applicant", period)
            & (report != report.possible_values.EXCLUDED)
            & ~person("is_ssi_eligible", period)
            & meets_status_rule(person, period)
        )
        nobody_else = np.zeros(person.count, dtype=bool)
        own_income = countable_income_with(person, period, parameters, nobody_else)
        deemed = person("ma_eaedc_deemed_spouse_income", period)
        return lowest_in_unit(person, can_apply, own_income + deemed)
