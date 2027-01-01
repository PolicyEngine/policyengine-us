from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_blind_or_disabled_working_student_exclusion_monthly import (
    state_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_earned_income import (
    ssi_earned_income_before_nese_deduction,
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
        # COMAR 07.03.07.07 and .08 apply the disregards to the individual's
        # own income. The assistance unit contains one person.
        earned = ssi_earned_income_before_nese_deduction(person, period, parameters)
        student_exclusion = state_student_exclusion(
            person,
            period,
            parameters,
            lambda month: ssi_earned_income_before_nese_deduction(
                person, month, parameters
            ),
        )
        adjusted_earned = max_(earned - student_exclusion, 0)
        # COMAR 07.03.07.07 B(10) counts "dividends, interest", which SSI
        # excludes (20 CFR 416.1124(c)(22)).
        unearned = person("ssi_gross_unearned_income", period) + person(
            "ssi_in_kind_support_and_maintenance_monthly", period
        )
        return _apply_ssi_exclusions_monthly(
            adjusted_earned, unearned, parameters, period
        )
