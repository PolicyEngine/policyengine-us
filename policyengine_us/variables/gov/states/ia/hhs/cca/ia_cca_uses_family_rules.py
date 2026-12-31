from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    has_in_home_provider,
    is_child_on_minors_application,
    needs_aid,
)


class ia_cca_uses_family_rules(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Iowa CCA follows the family that the entries show"
    documentation = """
    This is true if the family isn't the whole SPM unit, if a special needs
    child and a child in basic care give the family two income limits, or if the
    children share the in-home rate. Then the limits use the poverty guideline
    in effect and compare to the cent, and a child in free care doesn't count
    for the fee.
    """
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = [
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=4",
        "https://www.legis.iowa.gov/docs/code/237A.13.pdf",
    ]

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        outside = person("ia_cca_outside_family", period)
        on_adults_application = (
            needs_aid(person, period)
            & ~is_child_on_minors_application(person, period)
            & ~outside
        )
        in_basic_care = on_adults_application & ~person("is_disabled", period.this_year)
        has_two_limits = spm_unit("ia_cca_has_special_needs_child", period) & (
            spm_unit.any(in_basic_care)
        )
        return spm_unit("ia_cca_minor_parent_is_known", period) | (
            spm_unit("ia_cca_is_one_family", period)
            & (
                spm_unit.any(outside)
                | has_two_limits
                | spm_unit.any(
                    on_adults_application & has_in_home_provider(person, period)
                )
            )
        )
