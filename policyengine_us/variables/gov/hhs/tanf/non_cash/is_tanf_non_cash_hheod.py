from policyengine_us.model_api import *


class is_tanf_non_cash_hheod(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Elderly or disabled for TANF non-cash benefit"
    documentation = "Whether the household is considered elderly or disabled for TANF non-cash benefit for SNAP BBCE"
    definition_period = MONTH
    # (j)(2)(ix): an ineligible student, among others, isn't "a member in any
    # household which is otherwise categorically eligible".
    reference = "https://www.law.cornell.edu/cfr/text/7/273.2#j_2_ix"

    def formula(spm_unit, period, parameters):
        state = spm_unit.household("state_code_str", period)
        bbce = parameters(period).gov.hhs.tanf.non_cash
        requires_all = bbce.requires_all_for_hheod[state].astype(bool)
        has_member = spm_unit("has_snap_elderly_disabled_member", period)
        person = spm_unit.members
        included = ~person("is_snap_excluded_member", period)
        aged_18_or_over = person("is_adult", period.this_year) & included
        # Georgia SNAP Policy Manual 3105: an adult is "age 18 and over" or
        # "head of the AU if under 18". A minor heads the unit only when it has
        # no member aged 18 or over, so the head flag counts only then.
        minor_head = (
            person("is_household_head", period)
            & included
            & ~spm_unit.project(spm_unit.any(aged_18_or_over))
        )
        adult_member = aged_18_or_over | minor_head
        elderly_or_disabled = person("is_usda_elderly", period.this_year) | person(
            "is_usda_disabled", period.this_year
        )
        # 7 CFR 273.2(j)(2)(ix) excludes students and noncitizens who are
        # ineligible and people sanctioned under 273.7. An adult past the
        # 273.24 time limit still counts as a member under 273.11(c)(2).
        outside = (
            person("is_snap_ineligible_student", period)
            | ~person("is_snap_immigration_status_eligible", period)
            | ~person("meets_snap_general_work_requirements", period)
        )
        return select(
            [is_in(state, bbce.all_adults_hheod_states), requires_all],
            [
                has_member & ~spm_unit.any(adult_member & ~elderly_or_disabled),
                spm_unit("has_all_usda_elderly_disabled", period)
                | (has_member & ~spm_unit.any(~outside & ~elderly_or_disabled)),
            ],
            default=has_member,
        )
