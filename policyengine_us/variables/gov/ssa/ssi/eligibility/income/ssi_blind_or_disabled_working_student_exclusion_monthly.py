from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_earned_in_month,
    ssi_student_exclusion,
)


def ssi_budget_earned_in_month(person, month):
    """A month's earnings after the excess business loss of a co-resident spouse."""
    if monthly_input(person, month, "ssi_earned_income") is not None:
        return ssi_earned_in_month(person, month)
    return person("ssi_earned_income_after_spousal_loss", month)


class ssi_blind_or_disabled_working_student_exclusion_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI working student earned income exclusion in the month"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-sec416-1112.pdf",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820510",
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_blind_or_disabled_working_student_exclusion"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        eligible = person(
            "is_ssi_blind_or_disabled_working_student_exclusion_eligible",
            period.this_year,
        )

        def student_earnings(month):
            earned = ssi_budget_earned_in_month(person, month)
            own = max_(0, ssi_earned_in_month(person, month))
            if np.any(earned != own):
                # A spouse's loss reduces wages in a budget the spouses share,
                # not in separate budgets (20 CFR 416.414(b)(3)).
                separate = person("ssi_claim_is_joint", month) & ~person(
                    "ssi_couple_computation_applies", month
                )
                earned = where(separate, own, earned)
            return where(eligible, max_(0, earned), 0)

        return ssi_student_exclusion(person, period, parameters, student_earnings)
