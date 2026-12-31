from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    magi_dependents,
    one_time_energy_relief,
)
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    dependent_positive_income,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    dependent_income_and_deductions,
    waiver_pay_outside_dependent_agi,
)


class medicaid_adjusted_gross_income_person(Variable):
    value_type = float
    entity = Person
    label = "Federal adjusted gross income for Medicaid MAGI household rules"
    unit = USD
    documentation = (
        "Each person's Medicaid gross income less Alaska's one-time energy "
        "relief and their above-the-line deductions, plus taxable basic "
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
        # 42 CFR 435.603(e)(1) counts a lump sum only in the month received.
        gross_income = person(
            "medicaid_irs_gross_income", period
        ) - one_time_energy_relief(person, period, parameters)
        deductions = person("above_the_line_deductions_person", period)
        agi = gross_income - deductions

        if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
            agi += person("basic_income_person", period)

        dependent = magi_dependents(person, period)
        if not dependent.any():
            return agi

        # Both income measures below omit Social Security and care benefits
        # and use the same wages and unemployment compensation, once the waiver
        # pay that only the second leaves out is added back. The difference
        # accounts for allowable losses and taxable basic income. Apply it to
        # Medicaid gross income so supplied amounts and the Medicaid treatment
        # of taxable benefits and waiver payments survive.
        positive = dependent_positive_income(person, period, parameters)
        income, _ = dependent_income_and_deductions(person, period, parameters)
        waiver_pay = waiver_pay_outside_dependent_agi(person, period, parameters)
        dependent_agi = gross_income + (income - positive + waiver_pay) - deductions
        return where(dependent, dependent_agi, agi)
