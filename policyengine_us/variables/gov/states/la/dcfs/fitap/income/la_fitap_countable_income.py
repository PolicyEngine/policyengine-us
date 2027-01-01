from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    income_is_in_case,
)


def _farm_rent(person, year):
    # B-620-39 treats rent without work by the owner as unearned.
    rent = max_(person("farm_rent_income", year), 0)
    if not np.any(rent > 0):
        return rent
    parent = person("is_tax_unit_head_or_spouse", year)
    return where(parent & income_is_in_case(person, year), rent, 0)


class la_fitap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Louisiana FITAP countable income"
    documentation = (
        "Enter a child's support and Social Security with that child. From "
        "January 2011, an adult can identify all support recorded on them "
        "as belonging to an excluded SSI recipient in the same SPM unit. "
        "Exclude it in months with such a recipient, even under the previous "
        "calculation when la_fitap_ssi_income_rule_applies is false. Under "
        "the yearly rule, unmarked support reported by an adult on SSI "
        "counts when all children are included. Eligibility can still change "
        "if the only child receives SSI."
    )
    unit = USD
    definition_period = MONTH
    # LAC 67:III.1229(A)(27), printed page 19.
    reference = (
        "https://www.doa.la.gov/media/oq1j3hys/67.docx",
        "https://www.doa.la.gov/media/gvbfvsfx/9912.pdf#page=80",
        "https://public.powerdms.com/LADCFS/documents/399052",
    )
    defined_for = StateCode.LA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov
        income = add(
            spm_unit,
            period,
            ["la_fitap_earned_income_after_disregard", "tanf_gross_unearned_income"],
        )
        farm_rent = spm_unit.sum(_farm_rent(person, period.this_year)) / MONTHS_IN_YEAR
        income = income + farm_rent
        excluded = person("la_fitap_ssi_recipient_excluded", period)
        child_support = add(person, period, ["child_support_received"])
        previous = income - spm_unit.sum(where(excluded, child_support, 0))
        # Match the start of la_fitap_ssi_income_rule_applies.
        if period.start < (2011, 1, 1):
            return previous

        # B-620-8 counts only the included children's share.
        limit = p.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", period)
        child = person("age", period.this_year) < where(
            student, limit.student, limit.non_student
        )
        for_excluded_recipient = person(
            "la_fitap_support_for_excluded_recipient", period.this_year
        )
        identified = (
            ~excluded
            & ~child
            & for_excluded_recipient
            & spm_unit.project(spm_unit.any(excluded))
        )
        identified_support = where(identified, child_support, 0)
        previous = previous - spm_unit.sum(identified_support)
        applies = spm_unit("la_fitap_ssi_income_rule_applies", period.this_year)
        if not np.any(applies):
            return previous

        earned = person("la_fitap_earned_income_after_disregard", period)
        unearned = person("tanf_gross_unearned_income", period) - identified_support
        if p.states.la.dcfs.fitap.income.exclude_ssi_recipient_income:
            # B-620-49 excludes all income belonging solely to the recipient.
            earned = where(excluded, 0, earned)
            unearned = where(excluded, 0, unearned)
        else:
            # Sum unrestricted sources directly to avoid losing a dollar
            # when the deficit is rounded down under section 1229(E).
            restricted = {
                "social_security",
                "veterans_benefits",
                "child_support_received",
            }
            sources = [
                source
                for source in p.hhs.tanf.cash.income.sources.unearned
                if source not in restricted
            ]
            unearned = where(excluded, add(person, period, sources), unearned)

        all_children_included = spm_unit.any(child) & ~spm_unit.any(child & excluded)
        adult_support = spm_unit.sum(
            where(excluded & ~child & ~for_excluded_recipient, child_support, 0)
        )
        countable = (
            spm_unit.sum(earned)
            + spm_unit.sum(unearned)
            + farm_rent
            + where(all_children_included, adult_support, 0)
        )
        return where(applies, countable, previous)
