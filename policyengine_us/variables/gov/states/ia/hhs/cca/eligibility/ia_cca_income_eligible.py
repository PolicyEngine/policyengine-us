from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    is_in_adults_care,
    is_within_income_limit,
)


class ia_cca_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Iowa CCA based on income"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=3"

    def formula(spm_unit, period, parameters):
        # The family standard rises if any eligible child receives
        # special-needs care. Iowa Code 237A.13(2)"a" sets the higher limit
        # "for children needing special needs care". If the entries show the
        # family, that child must be in care on the adults' application. A
        # family between the two limits gets aid only for that child
        # (ia_cca_covers_basic_care).
        person = spm_unit.members
        uses_family_rules = spm_unit("ia_cca_uses_family_rules", period)
        has_special_needs_child = where(
            uses_family_rules,
            spm_unit.any(
                is_in_adults_care(person, period)
                & person("is_disabled", period.this_year)
            ),
            spm_unit("ia_cca_has_special_needs_child", period),
        )

        # ia_cca_family_size falls back to the SPM unit size. Both use
        # July's guideline and apply the median ceiling only at entry.
        return is_within_income_limit(
            spm_unit, period, parameters, has_special_needs_child
        )
