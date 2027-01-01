from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
    supplied_budget_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_earned_in_month,
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    ssi_separate_budgets,
)


def state_student_exclusion(person, period, parameters, earnings):
    """Apply the monthly and remaining annual limits to a state's own earnings."""
    supplied = supplied_budget_value(
        person,
        period,
        "ssi_blind_or_disabled_working_student_exclusion_monthly",
        "ssi_blind_or_disabled_working_student_exclusion",
    )
    if supplied is not None:
        return supplied
    eligible = person(
        "is_ssi_blind_or_disabled_working_student_exclusion_eligible", period.this_year
    )
    return ssi_student_exclusion(
        person,
        period,
        parameters,
        lambda month: where(eligible, max_(0, earnings(month)), 0),
    )


def ssi_budget_earned_in_month(person, month):
    """A month's earnings after the excess business loss of a co-resident spouse."""
    if monthly_input(person, month, "ssi_earned_income") is not None:
        return ssi_earned_in_month(person, month)
    return person("ssi_earned_income_after_spousal_loss", month)


def ssi_student_budget_earnings(person, month):
    """A month's wages to which a blind or disabled student's exclusion applies."""
    eligible = person(
        "is_ssi_blind_or_disabled_working_student_exclusion_eligible",
        month.this_year,
    )
    earned = ssi_budget_earned_in_month(person, month)
    own = max_(0, ssi_earned_in_month(person, month))
    if np.any(earned != own):
        # A spouse's loss reduces wages in a budget the spouses share,
        # not in separate budgets (20 CFR 416.414(b)(3)).
        earned = where(ssi_separate_budgets(person, month), own, earned)
    return where(eligible, max_(0, earned), 0)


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

        return ssi_student_exclusion(
            person,
            period,
            parameters,
            lambda month: ssi_student_budget_earnings(person, month),
        )
