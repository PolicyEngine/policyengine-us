from policyengine_us.model_api import *


class is_tanf_non_cash_hheod(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Elderly or disabled for TANF non-cash benefit"
    documentation = "Whether the household is considered elderly or disabled for TANF non-cash benefit for SNAP BBCE"
    definition_period = MONTH

    def formula(spm_unit, period, parameters):
        state = spm_unit.household("state_code_str", period)
        bbce = parameters(period).gov.hhs.tanf.non_cash
        requires_all = bbce.requires_all_for_hheod[state].astype(bool)
        all_adults = bbce.all_adults_for_hheod[state].astype(bool)
        has_member = spm_unit("has_snap_elderly_disabled_member", period)
        person = spm_unit.members
        adult_member = person("is_adult", period.this_year) & ~person(
            "is_snap_excluded_member", period
        )
        elderly_or_disabled = person("is_usda_elderly", period.this_year) | person(
            "is_usda_disabled", period.this_year
        )
        return select(
            [all_adults, requires_all],
            [
                has_member & ~spm_unit.any(adult_member & ~elderly_or_disabled),
                spm_unit("has_all_usda_elderly_disabled", period),
            ],
            default=has_member,
        )
