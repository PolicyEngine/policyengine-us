from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.ma.dta.tcap.tafdc.ma_tafdc_assistance_unit_member import (
    parent_of_dependent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    has_parent_ids,
)


class ma_tafdc_financial_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) due to income"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-260",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-281",
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        # 106 CMR 704.260(B)(1)(c) excludes income disregarded under
        # 704.270, 704.275, 704.280 and 704.281. An explicit enrollment
        # answer overrides reported receipt only for that filing unit.
        enrolled = where(
            reported(spm_unit, "is_tanf_enrolled", period),
            spm_unit("is_tanf_enrolled", period),
            spm_unit("receives_tanf", period),
        )
        # For clients without a duration, apply 704.281(B) for eligibility.
        person = spm_unit.members
        months = person("ma_tafdc_full_disregard_months", period.this_year)
        in_unit = person("ma_tafdc_assistance_unit_member", period) & ~person(
            "ma_tafdc_excluded_from_teen_parent_unit", period
        )
        # A link to one parent cannot establish another adult's role.
        year = period.this_year
        limits = parameters(period).gov.states.ma.dta.tcap.tafdc.eligibility.age_limit
        adult = person("age_in_month", period) >= where(
            person("is_in_secondary_school", year),
            limits.student_dependent,
            limits.dependent,
        )
        child = in_unit & ~adult
        related = person("is_tafdc_related_to_head_or_spouse", year)
        parent = parent_of_dependent(person, period, child & related)
        spouse = (person.marital_unit.nb_persons() == 2) & person.marital_unit.any(
            parent
        )
        # Without IDs use the child's return, guarding against a grown
        # dependent inferred to be the head's spouse from age alone.
        head = person("is_tax_unit_head", year)
        age = person("age_in_month", period)
        head_age = person.tax_unit.max(where(head, age, 0))
        marriage = person.marital_unit.reference_entity.members_entity_id
        with_head = marriage == person.tax_unit.max(where(head, marriage, -1))
        # A shared return alone cannot establish a spouse when a single
        # non-head explicitly reports no children.
        single_nonparent = (
            ~head
            & (person.marital_unit.nb_persons() == 1)
            & reported(person, "own_children_in_household", year)
            & (person("own_children_in_household", year) == 0)
        )
        filer = (
            person.tax_unit.any(child & ~has_parent_ids(person, year))
            & ~single_nonparent
            & person("is_tax_unit_head_or_spouse", year)
            & ~person("is_tax_unit_dependent", year)
            & (with_head | (head_age < age + PARENT_AGE_GAP))
        )
        known = person("is_pregnant", year) | parent | spouse | filer
        ambiguous = spm_unit.any(in_unit & adult & ~known) & spm_unit.any(~adult)
        partial = person("ma_tafdc_partially_disregarded_earned_income", period)
        earned = where(
            months >= 0,
            person("ma_tafdc_countable_earned_income", period),
            partial * in_unit,
        )
        unearned = spm_unit("ma_tafdc_countable_unearned_income", period)
        total_countable_income = where(
            enrolled & ~ambiguous,
            spm_unit.sum(earned) + unearned,
            spm_unit("ma_tafdc_applicable_income_for_financial_eligibility", period),
        )
        # PolicyEngine's payment standard is built from the TAFDC income-limit
        # (Need Standard) tables, so it is the applicable Need Standard for this
        # test. Per 106 CMR 704.260, the filing unit is financially eligible
        # when total countable income "does not exceed" (is equal to or less
        # than) the applicable Need Standard, so the boundary is inclusive.
        payment_standard = spm_unit("ma_tafdc_payment_standard", period)

        return total_countable_income <= payment_standard
