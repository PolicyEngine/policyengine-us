from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._application_family import (
    adults_application,
)
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    is_in_adults_family,
    is_in_adults_care,
    parents_meet_need,
)


class ia_cca_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Iowa CCA based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = [
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=6",
        "https://www.legis.iowa.gov/docs/code/237A.13.pdf",
    ]

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.hhs.cca.activity_requirements
        # From 2027 the statute requires special needs care on this
        # application for the lower hours (13-G p. 27, example 7).
        person = spm_unit.members
        has_special_needs_child = spm_unit("ia_cca_has_special_needs_child", period)
        if period.start.year >= 2027:
            has_special_needs_child = spm_unit.any(
                is_in_adults_care(person, period)
                & person("is_disabled", period.this_year)
            )
        min_hours = where(
            has_special_needs_child,
            p.weekly_hours_special_needs,
            p.weekly_hours,
        )
        return adults_meet_need(
            spm_unit, period, parameters, spm_unit.project(min_hours)
        )


def adults_meet_need(spm_unit, period, parameters, min_hours):
    """Each applying parent must qualify, with the CCDF approved activity fallback."""
    person = spm_unit.members
    applies, _, _ = adults_application(person, period, parameters)
    is_parent = (
        applies | person("is_tax_unit_head_or_spouse", period.this_year)
    ) & is_in_adults_family(person, period, parameters)
    return (
        spm_unit.any(is_parent)
        & parents_meet_need(spm_unit, period, is_parent, min_hours)
    ) | spm_unit("meets_ccdf_activity_test", period.this_year)
