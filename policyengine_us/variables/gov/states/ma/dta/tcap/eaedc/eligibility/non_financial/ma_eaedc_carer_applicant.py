from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    adults_who_care_for,
    income_if_alone,
    lowest_in_unit,
    meets_status_rule,
    tafdc_comes_first,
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
        "unit. When both spouses could be the carer, the one with the lower "
        "own and deemed income. "
        "While TAFDC would pay the home, three groups do not apply unless "
        "reported as included: the heads and spouses of the tax unit of a TAFDC "
        "dependent child, their spouses who file separately, and the people in "
        "the SPM unit whom that child names in parent_1_id or parent_2_id. "
        "Without parent IDs, an unmarried parent who files alone can still apply."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-310",  # (A)(4)
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-703-620",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXVII/Chapter117A/Section3",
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
            & ~tafdc_comes_first(person, period)
        )
        income = income_if_alone(person, period, parameters)
        return lowest_in_unit(person, can_apply, income, person.tax_unit)
