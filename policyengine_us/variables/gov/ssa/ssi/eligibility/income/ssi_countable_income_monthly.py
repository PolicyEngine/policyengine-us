from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_need_based_pension import (
    ssi_need_based_pension,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_counts_pay_by_month import (
    PAY,
    ssi_income_in_month,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def _countable_income(
    person, period, parameters, pension, *, earned_income=None, unearned_income=None
):
    """The month's SSI budget, with a VA pension based on need counted in full."""
    if not np.any(pension):
        return ssi_countable_income(
            person,
            period,
            parameters,
            earned_income=earned_income,
            unearned_income=unearned_income,
        )

    if unearned_income is None:
        unearned_income = person("ssi_marital_unearned_income", period)
    # An eligible couple's budget holds both spouses' pensions.
    couple = person("ssi_couple_computation_applies", period)
    spouse = np.maximum(_ssi_spouse_index(person, period.this_year), 0)
    pension = min_(
        pension + where(couple, pension[spouse], 0), max_(unearned_income, 0)
    )
    # Take the exclusions off the other income, then count the pension in full.
    other = ssi_countable_income(
        person,
        period,
        parameters,
        earned_income=earned_income,
        unearned_income=unearned_income - pension,
    )
    share = where(couple, pension / 2, pension)
    return other + where(person("is_ssi_aged_blind_disabled", period), share, 0)


class ssi_countable_income_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382a#b",
        "https://www.law.cornell.edu/cfr/text/20/416.1124#c_12",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830302",
    )
    documentation = """
    Calculates total countable income for SSI:
      - Earned (after ignoring blind/disabled student exclusion)
      - Unearned
      - Parental deemed if child
      - Spousal deemed if married to an ineligible spouse
      - In-kind support and maintenance (ISM) via the PMV rule for Status A
      - Applies standard SSI exclusions ($20 general, $65 earned, 50% earned).

    A VA pension based on need counts in full, and the $20 comes off other income.
    ISM is added to unearned income BEFORE exclusions per 20 CFR § 416.1140.
    The PMV formula includes $20 so that after the general exclusion applies,
    the net countable ISM equals 1/3 FBR (matching POMS SI 00835.901 values).
    """

    def formula(person, period, parameters):
        supplied = annual_input(person, period, "ssi_countable_income")
        if supplied is not None:
            entered = reported(person, "ssi_countable_income", period.this_year)
            supplied = supplied / MONTHS_IN_YEAR
            # Neutralized budgets and arrays without individual records
            # still apply to the whole population.
            if np.all(entered) or not np.any(entered):
                return supplied

        pension = ssi_need_based_pension(person, period)
        countable = _countable_income(person, period, parameters, pension)
        if supplied is not None:
            countable = where(entered, supplied, countable)
        # A complete year of pay must include this month.
        if not any(
            has_input_for_period(person.simulation, name, period) for name in PAY
        ):
            return countable
        by_month = person("ssi_counts_pay_by_month", period.this_year)
        if not np.any(by_month):
            return countable
        # 20 CFR 416.1111(a) and 416.1123(a) count wages and unemployment pay in
        # the month they are received. uncapped_ssi dates the payment
        # separately under 416.420(a)-(b).
        in_month = _countable_income(
            person,
            period,
            parameters,
            pension,
            earned_income=ssi_income_in_month(
                person, period, "monthly_employment_income"
            ),
            unearned_income=ssi_income_in_month(
                person, period, "monthly_unemployment_compensation"
            ),
        )
        return where(by_month, in_month, countable)
