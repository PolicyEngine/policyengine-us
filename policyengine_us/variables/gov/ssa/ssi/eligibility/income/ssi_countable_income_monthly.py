from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_counts_pay_by_month import (
    PAY,
    ssi_income_in_month,
)


class ssi_countable_income_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.law.cornell.edu/uscode/text/42/1382a#b"
    documentation = """
    Calculates total countable income for SSI:
      - Earned (after ignoring blind/disabled student exclusion)
      - Unearned
      - Parental deemed if child
      - Spousal deemed if married to an ineligible spouse
      - In-kind support and maintenance (ISM) via the PMV rule for Status A
      - Applies standard SSI exclusions ($20 general, $65 earned, 50% earned).

    ISM is added to unearned income BEFORE exclusions per 20 CFR § 416.1140.
    The PMV formula includes $20 so that after the general exclusion applies,
    the net countable ISM equals 1/3 FBR (matching POMS SI 00835.901 values).
    """

    def formula(person, period, parameters):
        supplied = annual_input(person, period, "ssi_countable_income")
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        countable = ssi_countable_income(person, period, parameters)
        # A complete year of pay must include this month.
        if not any(
            has_input_for_period(person.simulation, name, period) for name in PAY
        ):
            return countable
        by_month = person("ssi_counts_pay_by_month", period.this_year)
        if not np.any(by_month):
            return countable
        # 20 CFR 416.1111(a) and 416.1123(a) count wages and unemployment pay in
        # the month they are received. NOTE: SSA generally pays on income two
        # months earlier (416.420(a)). Use current income as in hi_oss because
        # the entries omit last November and December.
        in_month = ssi_countable_income(
            person,
            period,
            parameters,
            earned_income=ssi_income_in_month(
                person, period, "monthly_employment_income"
            ),
            unearned_income=ssi_income_in_month(
                person, period, "monthly_unemployment_compensation"
            ),
        )
        return where(by_month, in_month, countable)
