from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_ak_pfd_payment_timing import (
    scheduled_relief_month,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    magi_dependents,
    one_time_energy_relief,
)
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    dependent_positive_income,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    dependent_income_and_deductions,
)


class medicaid_adjusted_gross_income_person(Variable):
    value_type = float
    entity = Person
    label = "Federal adjusted gross income for Medicaid MAGI household rules"
    unit = USD
    documentation = (
        "Medicaid gross income with Alaska's one-time energy relief counted "
        "only on receipt for filers, less deductions, plus taxable basic "
        "income. The head and spouse share "
        "return deductions. Where tax roles agree a dependent deducts "
        "their own allowable capital and business losses. A loss can "
        "offset other household income before the household floor."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/62",
        "https://www.law.cornell.edu/cfr/text/42/435.603#e",
    )

    def formula(person, period, parameters):
        # 42 CFR 435.603(e)(1) applies to the one-time relief. The
        # recurring dividend stays in gross income throughout the year.
        dependent = magi_dependents(person, period)
        relief = one_time_energy_relief(person, period, parameters)
        gross_income = person("medicaid_irs_gross_income", period) - relief
        if relief.any():
            timing = person("medicaid_ak_pfd_payment_timing", period)
            received = timing == timing.possible_values.INCOME_MONTH
            use_schedule = timing == timing.possible_values.USE_SCHEDULE
            if use_schedule.any():
                received = received | use_schedule & scheduled_relief_month(
                    person, period, parameters
                )
            # Annual ACA income uses the dependent's person MAGI directly
            # and restores their relief once. Keep that shared amount annual.
            received = received & ~dependent
            # If a reform lists both names, remove both gross-income
            # entries above but annualize the same payment only once.
            sources = parameters(period).gov.irs.gross_income.sources
            if "ak_energy_relief" in sources and "taxable_ak_energy_relief" in sources:
                relief = max_(
                    0,
                    max_(
                        person("ak_energy_relief", period),
                        person("taxable_ak_energy_relief", period),
                    ),
                )
            gross_income = gross_income + where(received, MONTHS_IN_YEAR * relief, 0)

        deductions = person("above_the_line_deductions_person", period)
        agi = gross_income - deductions

        if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
            agi += person("basic_income_person", period)

        if not dependent.any():
            return agi

        # Both income measures below omit Social Security and care benefits
        # and use the same wages and unemployment compensation. The difference
        # accounts for allowable losses and taxable basic income. Apply it to
        # Medicaid gross income so supplied amounts and the Medicaid treatment
        # of taxable benefits and waiver payments survive.
        positive = dependent_positive_income(person, period, parameters)
        income, _ = dependent_income_and_deductions(person, period, parameters)
        dependent_agi = gross_income + (income - positive) - deductions
        return where(dependent, dependent_agi, agi)
