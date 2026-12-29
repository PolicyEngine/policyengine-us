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
        gross_income = person("medicaid_irs_gross_income", period)
        sources = parameters(period).gov.irs.gross_income.sources
        if (
            "ak_permanent_fund_dividend" in sources
            or "taxable_ak_energy_relief" in sources
        ):
            relief = (
                max_(0, person("taxable_ak_energy_relief", period))
                if "taxable_ak_energy_relief" in sources
                else 0
            )
            timing = person("medicaid_ak_pfd_payment_timing", period)
            known_timing = timing != timing.possible_values.UNKNOWN
            in_receipt_month = timing == timing.possible_values.INCOME_MONTH
            dividend = dividend_received = 0
            if "ak_permanent_fund_dividend" in sources:
                dividend = max_(0, person("ak_permanent_fund_dividend", period))
                reported = person("medicaid_ak_pfd_dividend_received", period)
                dor = parameters(period).gov.states.ak.dor
                scheduled_month = where(
                    relief > 0,
                    dor.combined_pfd_payment_month,
                    dor.pfd_payment_month,
                )
                # Only the current year's scheduled dividend belongs in its
                # receipt month by default.
                scheduled_dividend = where(
                    scheduled_month > 0,
                    min_(dividend, dor.permanent_fund_dividend),
                    dividend,
                )
                dividend_received = where(
                    reported >= 0,
                    min_(reported, dividend),
                    where(in_receipt_month, scheduled_dividend, 0),
                )
            # Replace annual receipts with annualized receipts in the assessed
            # month (42 CFR 435.603(e)(1)). The filing check continues to use
            # the annual amounts.
            monthly_receipts = dividend_received + where(in_receipt_month, relief, 0)
            gross_income = gross_income + where(
                ((dividend + relief) > 0) & known_timing,
                monthly_receipts * MONTHS_IN_YEAR - dividend - relief,
                0,
            )

        deductions = person("above_the_line_deductions_person", period)
        agi = gross_income - deductions

        if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
            agi += person("basic_income_person", period)

        dependent = magi_dependents(person, period)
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
