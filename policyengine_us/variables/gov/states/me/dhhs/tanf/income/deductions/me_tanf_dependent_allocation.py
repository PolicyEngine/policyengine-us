from policyengine_us.model_api import *


class me_tanf_dependent_allocation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF dependent allocation"
    documentation = "Income that adults in the assistance unit keep for a spouse or child who is left out of the unit because of SSI."
    unit = USD
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. IV, Section B(4)(a)
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=4"
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.me.dhhs.tanf
        person = spm_unit.members
        tax_unit = person.tax_unit
        member = person("me_tanf_is_assistance_unit_member", period)
        child = person("me_tanf_is_dependent_child", period)

        # Each adult in the unit can set income aside only for the people that
        # adult must support by law. The model takes these to be a spouse and
        # children in the adult's tax unit, so it works out one amount for
        # each tax unit. The rule also skips people with assets above Maine's
        # limit. SSI's own limit is lower, so nobody here is.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        payer = member & ~child & head_or_spouse
        supported = ~member & (child | head_or_spouse)
        supported_count = tax_unit.sum(supported)

        # The rule deducts "the appropriate full need standard". Use the
        # child-only chart for children and the regular chart with a spouse.
        capped_count = clip(supported_count, 1, p.max_unit_size).astype(int)
        base_need = p.standard_of_need.amount[capped_count]
        if p.child_only_chart_available:
            base_need = where(
                tax_unit.any(supported & ~child),
                base_need,
                p.standard_of_need.child_only_amount[capped_count],
            )
        additional_people = max_(supported_count - p.max_unit_size, 0)
        need = where(
            supported_count > 0,
            base_need + additional_people * p.standard_of_need.additional_person,
            0,
        )

        # Only the adults' own income can be allocated. Child support is the
        # child's income (Section D(7)).
        earned = payer * person("me_tanf_earned_income_after_disregard_person", period)
        unearned = payer * (
            person("me_tanf_gross_unearned_income", period)
            - person("child_support_received", period)
        )

        # The child care deduction is one amount for the household, and the
        # model doesn't know who pays for the care. Split it in proportion to
        # each tax unit's earnings, so the parts add up to the whole deduction.
        tax_unit_earned = tax_unit.sum(earned)
        total_earned = person.spm_unit.sum(earned)
        earnings_share = np.zeros_like(total_earned)
        mask = total_earned > 0
        earnings_share[mask] = tax_unit_earned[mask] / total_earned[mask]
        child_care = person.spm_unit("me_tanf_child_care_deduction", period)
        income = max_(tax_unit_earned - child_care * earnings_share, 0) + tax_unit.sum(
            unearned
        )
        allocation = min_(need, max_(income, 0))

        # Count each tax unit's amount once, through one of its paying adults.
        first_payer = person.get_rank(tax_unit, -person("age", period.this_year), payer)
        return spm_unit.sum(allocation * (first_payer == 0))
