from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.ky.dcbs.ktap.income.ky_ktap_gross_earned_income import (
    gross_without_losses,
    stored_cents,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class ky_ktap_attributed_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Income of a stepparent or other nonmember left for the Kentucky K-TAP group after the Section 7 deductions"
    unit = USD
    documentation = (
        "Mark ky_ktap_stepparent_without_common_child on the person even when "
        "entering the group's surplus, or wages may also count. Enter the net "
        "Section 7 amount, including zero, for other income or deductions. "
        "The estimate assumes one marked wage earner with only personal needs. "
        "From 2016, unless ky_ktap_attributed_income is entered, the estimate "
        "excludes recipients of SSI or state supplementation and students "
        "under 20, and uses the "
        "month's tanf_gross_earned_income when entered."
    )
    definition_period = MONTH
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=6",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=8",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=8",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=10",
    )
    defined_for = StateCode.KY

    def formula(spm_unit, period, parameters):
        return wage_surplus(spm_unit, period, parameters)


def wage_surplus(spm_unit, period, parameters):
    person = spm_unit.members
    marked = person("ky_ktap_stepparent_without_common_child", period)
    if not marked.any():
        return np.zeros(spm_unit.count)
    gov = parameters(period).gov
    p = gov.states.ky.dcbs.ktap
    sources = gov.hhs.tanf.cash.income.sources
    if "earned" not in sources or "unearned" not in sources:
        return np.zeros(spm_unit.count)
    # The oldest text read for both rules took effect on November 18, 2015.
    if period.start.year >= 2016:
        # Section 5(2)(bb) and (dd) exclude the income of these recipients.
        receives_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        supplement = person("ky_ktap_receives_state_supplementation", period)
        # Section 5(2)(w) excludes school attendees' earnings before
        # Section 7 determines any surplus available to the group.
        age = each_age_in_month(person, period)
        student = (age < p.income.deductions.student_earnings_age_limit) & person(
            "ky_ktap_attends_school", period
        )
        marked = marked & ~receives_ssi & ~supplement & ~student
        # Read the month's earnings as the group's own are read.
        monthly = gross_without_losses(
            person,
            period,
            "earned",
            sources,
            (
                "self_employment_income_before_lsr",
                "sstb_self_employment_income_before_lsr",
            ),
        )
    else:
        wages = stored_cents(person("employment_income_before_lsr", period.this_year))
        monthly = wages / (100 * MONTHS_IN_YEAR)
    # Section 7 uses earnings before the member exclusion. Other income,
    # dependants and multiple stepparents require a reported surplus.
    simple = (spm_unit.sum(marked) == 1) & (
        spm_unit.sum(~spm_unit.members("ky_ktap_benefit_group_member", period)) == 1
    )
    if not (marked & (monthly > 0)).any():
        return np.zeros(spm_unit.count)
    for source in (*sources.earned, *sources.unearned):
        if source != "employment_income_before_lsr":
            simple &= ~spm_unit.any(marked & (person(source, period.this_year) != 0))
    earnings = spm_unit.sum(where(marked, monthly, 0))
    after_work = max_(earnings - p.income.deductions.work_expense, 0)
    return where(simple, max_(after_work - p.benefit.standard_of_need["1"], 0), 0)


def attributed_income(spm_unit, period, parameters):
    """Recover the estimate where another unit entered a surplus."""
    name = "ky_ktap_attributed_income"
    entered = reported(spm_unit, name, period)
    amount = spm_unit(name, period)
    if entered.any() and not entered.all():
        return where(entered, amount, wage_surplus(spm_unit, period, parameters))
    return amount
