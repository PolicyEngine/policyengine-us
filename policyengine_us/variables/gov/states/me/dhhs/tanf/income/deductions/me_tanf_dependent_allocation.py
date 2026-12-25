from policyengine_us.model_api import *


class me_tanf_dependent_allocation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF dependent allocation"
    documentation = (
        "Income that adults in the assistance unit keep for a spouse or child who "
        "is left out of the unit because of SSI. The need comes from the regular "
        "chart when a spouse is one of the people supported, whatever the spouse's "
        "age or schooling, and from the child-only chart otherwise. The amount "
        "depends on whose income it is. An amount entered for the whole unit, in "
        "me_tanf_countable_earned_income or me_tanf_countable_unearned_income, "
        "doesn't show that, so nothing is set aside from it. An amount entered "
        "directly in me_tanf_earned_income_after_disregard_person or "
        "me_tanf_unearned_income_person counts even for someone on SSI."
    )
    unit = USD
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. IV, Section B(4)(a)
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=4"
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.me.dhhs.tanf
        person = spm_unit.members
        member = person("me_tanf_is_assistance_unit_member", period)
        child = person("me_tanf_is_dependent_child", period)

        # Each adult in the unit can set income aside only for the people that
        # adult must support by law. The model takes these to be a spouse and
        # children in the adult's tax unit, so it works out one amount for
        # each tax unit. The rule covers people "living in the home", so a tax
        # unit spread over two SPM units counts as two.
        # NOTE: The rule also skips people with assets above Maine's limit,
        # which the model doesn't check. Since October 2023 that limit has
        # been above SSI's own, so nobody on SSI should exceed it.
        _, first_member, group = np.unique(
            person.tax_unit.members_entity_id.astype(np.int64) * (spm_unit.count + 1)
            + spm_unit.members_entity_id,
            return_index=True,
            return_inverse=True,
        )

        def group_sum(values):
            return np.bincount(group, weights=values)

        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        # An adult is anyone aged 18 or older here, students included.
        payer = member & head_or_spouse & person("is_adult", period.this_year)
        supported = ~member & (child | head_or_spouse)
        supported_count = group_sum(supported)

        # The rule deducts "the appropriate full need standard". Use the
        # regular chart when a spouse is one of the people supported, whatever
        # the spouse's age or schooling, and the child-only chart otherwise.
        capped_count = clip(supported_count, 1, p.max_unit_size).astype(int)
        base_need = where(
            group_sum(supported & head_or_spouse) > 0,
            p.standard_of_need.amount[capped_count],
            p.standard_of_need.child_only_amount[capped_count],
        )
        additional_people = max_(supported_count - p.max_unit_size, 0)
        need = where(
            supported_count > 0,
            base_need + additional_people * p.standard_of_need.additional_person,
            0,
        )

        # Only the adults' own income can be allocated. Child support is the
        # child's income (Section D(7)). These are the same amounts that
        # me_tanf_countable_income adds up, so nothing comes off twice.
        earned = payer * person("me_tanf_earned_income_after_disregard_person", period)
        unearned = payer * person("me_tanf_unearned_income_person", period)

        # The child care deduction is one amount for the household, and the
        # model doesn't know who pays for the care. Split it in proportion to
        # each tax unit's earnings, so the parts add up to the whole deduction.
        group_earned = group_sum(earned)
        total_earned = spm_unit.project(spm_unit.sum(earned))[first_member]
        child_care = spm_unit.project(spm_unit("me_tanf_child_care_deduction", period))[
            first_member
        ]
        earnings_share = np.divide(
            group_earned,
            total_earned,
            out=np.zeros_like(group_earned),
            where=total_earned > 0,
        )
        income = max_(group_earned - child_care * earnings_share, 0) + group_sum(
            unearned
        )
        allocation = min_(need, income)

        # Add up the tax units in each SPM unit.
        return np.bincount(
            spm_unit.members_entity_id[first_member],
            weights=allocation,
            minlength=spm_unit.count,
        )
