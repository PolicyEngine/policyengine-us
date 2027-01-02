from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    is_in_adults_care,
    is_within_income_limit,
)
from policyengine_us.variables.gov.states.ia.hhs.cca.eligibility.ia_cca_activity_eligible import (
    adults_meet_need,
)


class ia_cca_covers_basic_care(Variable):
    value_type = bool
    entity = SPMUnit
    label = "The adults' Iowa CCA application covers basic care"
    documentation = """
    The income limit is higher for special needs care than for basic care. A
    family between the two limits gets aid only for the child with special
    needs. From 2027 basic care also requires its own activity threshold.
    """
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = [
        "https://www.legis.iowa.gov/docs/code/237A.13.pdf",
        "https://www.legis.iowa.gov/docs/code/237A.14.pdf",
        "https://hhs.iowa.gov/media/3816/download#page=57",
        "https://hhs.iowa.gov/media/3816/download#page=59",
    ]

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        has_special_needs_care = spm_unit.any(
            is_in_adults_care(person, period) & person("is_disabled", period.this_year)
        )
        is_between_limits = has_special_needs_care & ~is_within_income_limit(
            spm_unit, period, parameters, False
        )
        covered = ~is_between_limits | ~spm_unit("ia_cca_uses_family_rules", period)
        if period.start.year >= 2027:
            activity = parameters(period).gov.states.ia.hhs.cca.activity_requirements
            # Basic-only applications already face the full hours test in
            # eligibility. Filter charges here when special care can still pay.
            covered &= ~has_special_needs_care | adults_meet_need(
                spm_unit, period, parameters, activity.weekly_hours
            )
        return covered | spm_unit("ia_cca_income_exception", period)
