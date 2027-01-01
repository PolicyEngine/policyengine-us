from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_payment_eligible_requirements import (
    il_tanf_ssi_hidden_by_entry,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.income.unearned.il_tanf_countable_unearned_income import (
    il_tanf_drop_cents,
)


class il_tanf_countable_gross_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable gross earned income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.dhs.state.il.us/page.aspx?item=15870"
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        adult = person("il_tanf_adult_in_filing_unit", period)
        return spm_unit.sum(adult * il_tanf_budgeted_earnings(person, period))


def il_tanf_budgeted_earnings(person, period):
    """Return each person's monthly earnings as the budget counts them.

    WAG 10-02-04 drops the cents from each gross paycheck of an active case. From
    October 2026 applicants' paychecks lose theirs too. Only monthly totals are
    available, so a month's earnings count as one paycheck.
    """
    earnings = person("il_tanf_gross_earned_income", period)
    # PM 10-04-04: these wages leave the parent on SSI with no liability.
    earnings = earnings * ~il_tanf_ssi_hidden_by_entry(person, period)
    whole_dollars = il_tanf_drop_cents(earnings)
    if period.start.date >= date(2026, 10, 1):
        return whole_dollars
    enrolled = person.spm_unit("is_tanf_enrolled", period)
    return where(enrolled, whole_dollars, earnings)
