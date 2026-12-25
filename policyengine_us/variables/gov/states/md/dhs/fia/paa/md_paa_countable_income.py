from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
)


class md_paa_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Maryland PAA countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/07.03.07.07",
        "https://regs.maryland.gov/us/md/exec/comar/07.03.07.08",
        "https://regs.maryland.gov/us/md/exec/comar/07.03.07.09",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Public%20Assistance%20to%20Adults%20%28PAA%29%20Manual/PAA%20900%20Calculation%20of%20Benefits%20rev%2011.22.docx",
    )

    def formula(person, period, parameters):
        # PAA mirrors the SSI $20 unearned / $65 earned / 50% earned
        # exclusions, but it must count income for every PAA eligibility
        # pathway. Using ssi_countable_income would zero out SSDI-only
        # recipients unless an input also marks them as SSI-disabled.
        # _ssi_couple_income and both_eligible read the same month's couple
        # status, so a month in which one spouse stays in a medical facility
        # counts each spouse's own income (20 CFR 416.414(b)(3)).
        earned = _ssi_couple_income(person, period, "ssi_earned_income")
        student_exclusion = person(
            "ssi_blind_or_disabled_working_student_exclusion", period
        )
        adjusted_earned = max_(earned - student_exclusion, 0)
        # COMAR 07.03.07.07 B(10) counts "dividends, interest", which SSI
        # excludes (20 CFR 416.1124(c)(22)).
        # A child limited to $30 because of private insurance keeps the parents'
        # income that would count without the limit (POMS SI 00520.011 C.6).
        parental_deemed = where(
            person("ssi_medical_facility_rate_due_to_combined_coverage", period),
            person(
                "ssi_unearned_income_deemed_from_ineligible_parent_monthly_before_combined_limit",
                period,
            ),
            person("ssi_unearned_income_deemed_from_ineligible_parent", period),
        )
        unearned = (
            _ssi_couple_income(person, period, "ssi_gross_unearned_income")
            + parental_deemed
            + person(
                "ssi_in_kind_support_and_maintenance_monthly_before_combined_limit",
                period,
            )
        )
        personal_countable = _apply_ssi_exclusions_monthly(
            adjusted_earned,
            unearned,
            parameters,
            period,
        )

        both_eligible = person("ssi_couple_computation_applies", period)
        # COMAR 07.03.07.07 counts the individual's own income and has no
        # spousal deeming, so people who fail SSI's citizen or
        # qualified-noncitizen test count their own income alone, including
        # those who report SSI receipt.
        # NOTE: for citizens and qualified noncitizens the SSI deemed amount is
        # still added, although their imputed SSI already reflects it. This
        # predates the noncitizen change and is a known limitation.
        immigration_status = person("immigration_status", period)
        is_citizen = immigration_status == immigration_status.possible_values.CITIZEN
        is_qualified_noncitizen = person("is_ssi_qualified_noncitizen", period)
        meets_ssi_immigration_test = is_citizen | is_qualified_noncitizen
        # The deemed amount comes from the same month as the income above:
        # ssi_income_deemed_from_ineligible_spouse_monthly counts that month's
        # in-kind support in the couple's budget and in the claimant's.
        spousal_deemed = where(
            meets_ssi_immigration_test,
            person("ssi_income_deemed_from_ineligible_spouse_monthly", period),
            0,
        )
        return where(
            both_eligible,
            personal_countable / 2,
            personal_countable + spousal_deemed,
        )
