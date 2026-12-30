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
        unearned = (
            _ssi_couple_income(person, period, "ssi_gross_unearned_income")
            + person("ssi_unearned_income_deemed_from_ineligible_parent", period)
            + person("ssi_in_kind_support_and_maintenance_monthly", period)
        )
        personal_countable = _apply_ssi_exclusions_monthly(
            adjusted_earned,
            unearned,
            parameters,
            period,
        )

        both_eligible = person("ssi_couple_computation_applies", period)
        # COMAR 07.03.07.07 counts the individual's income. An ineligible
        # spouse's deemed income affects federal SSI only.
        return where(both_eligible, personal_countable / 2, personal_countable)
