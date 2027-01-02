from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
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
        # The grant's default six months do not establish unused months.
        person = spm_unit.members
        months = person("ma_tafdc_full_disregard_months", period.this_year)
        in_unit = person("ma_tafdc_assistance_unit_member", period) & ~person(
            "ma_tafdc_excluded_from_teen_parent_unit", period
        )
        # Without relationship information a separately filing adult could
        # be a sibling or a second parent. Retain the prior income test here.
        year = period.this_year
        limits = parameters(period).gov.states.ma.dta.tcap.tafdc.eligibility.age_limit
        adult = person("age_in_month", period) >= where(
            person("is_in_secondary_school", year),
            limits.student_dependent,
            limits.dependent,
        )
        relationships = (
            has_parent_ids(person, year)
            | (person("own_children_in_household", year) > 0)
            | person("is_parent", year)
        )
        ambiguous = (
            ~spm_unit.any(relationships)
            & (spm_unit.sum(adult) > 1)
            & spm_unit.any(adult & (person.tax_unit.nb_persons() == 1))
            & spm_unit.any(~adult)
        )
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
