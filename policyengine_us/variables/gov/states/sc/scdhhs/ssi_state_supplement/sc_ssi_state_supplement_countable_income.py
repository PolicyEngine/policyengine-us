from policyengine_core.data_storage.store_history import next_sequence_number

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


class sc_ssi_state_supplement_countable_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "South Carolina SSI State Supplement countable income excluding SSI"
    unit = USD
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=29",
        "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_403.docx",
    )

    def formula(person, period, parameters):
        # Honor explicit SSI countable income supplied for the OSS budget.
        monthly_income = "ssi_countable_income_monthly"
        simulation = person.simulation
        holder = simulation.get_holder(monthly_income)
        # Track input presence when a branch later supplies a monthly amount.
        holder._record_store(period, next_sequence_number())
        if (
            holder.variable.is_neutralized
            or parameters(period).gov.abolitions.ssi_countable_income_monthly
            or has_input_for_period(simulation, monthly_income, period)
            or annual_input(person, period, "ssi_countable_income") is not None
        ):
            return person(monthly_income, period)

        # MPPM 403.05 budgets each applicant's own income.
        earned_income = person("ssi_earned_income", period)
        student_exclusion = person(
            "ssi_blind_or_disabled_working_student_exclusion", period
        )
        # MPPM 403.05.02 excludes in-kind support and maintenance.
        unearned_income = person("ssi_unearned_income", period) + person(
            "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
        )
        return _apply_ssi_exclusions_monthly(
            max_(earned_income - student_exclusion, 0),
            unearned_income,
            parameters,
            period,
        )
