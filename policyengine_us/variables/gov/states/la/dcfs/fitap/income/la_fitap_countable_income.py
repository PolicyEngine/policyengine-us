from policyengine_us.model_api import *


class la_fitap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Louisiana FITAP countable income"
    documentation = (
        "Enter child support with the child for whom it is paid. Support entered "
        "with a parent without SSI counts in full, even if part is for a child "
        "on SSI. Support entered with an adult on SSI counts only if the home "
        "has children and none receives SSI."
    )
    unit = USD
    definition_period = MONTH
    # LAC 67:III.1229(A)(27), printed page 19.
    reference = (
        "https://www.doa.la.gov/media/oq1j3hys/67.docx",
        "https://www.doa.la.gov/media/gvbfvsfx/9912.pdf#page=77",
        "https://public.powerdms.com/LADCFS/documents/399052",
    )
    defined_for = StateCode.LA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov
        income = add(
            person,
            period,
            ["la_fitap_earned_income_after_disregard", "tanf_gross_unearned_income"],
        )
        excluded = person("la_fitap_ssi_recipient_excluded", period)
        child_support = add(person, period, ["child_support_received"])
        # B-620-49 excludes all income belonging solely to the SSI recipient.
        if p.states.la.dcfs.fitap.income.exclude_ssi_recipient_income:
            excluded_income = 0
        else:
            restricted = add(person, period, ["social_security", "veterans_benefits"])
            excluded_income = income - restricted - child_support

        # B-620-8: an adult's entry identifies the included children's share
        # only when no child in the home is excluded.
        limit = p.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", period)
        child = person("age", period.this_year) < where(
            student, limit.student, limit.non_student
        )
        all_children_included = spm_unit.any(child) & ~spm_unit.any(child & excluded)
        adult_support = spm_unit.sum(where(excluded & ~child, child_support, 0))
        return spm_unit.sum(where(excluded, excluded_income, income)) + where(
            all_children_included, adult_support, 0
        )
