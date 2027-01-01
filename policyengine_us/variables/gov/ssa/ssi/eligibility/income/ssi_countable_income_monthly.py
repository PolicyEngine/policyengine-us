from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_need_based_pension import (
    ssi_need_based_pension,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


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
            return supplied / MONTHS_IN_YEAR

        pension = ssi_need_based_pension(person, period)
        if not np.any(pension):
            return ssi_countable_income(person, period, parameters)

        # An eligible couple's budget holds both spouses' pensions.
        couple = person("ssi_couple_computation_applies", period)
        spouse = np.maximum(_ssi_spouse_index(person, period.this_year), 0)
        unearned = person("ssi_marital_unearned_income", period)
        pension = min_(pension + where(couple, pension[spouse], 0), max_(unearned, 0))
        # Take the exclusions off the other income, then count the pension in full.
        other = ssi_countable_income(
            person, period, parameters, unearned_income=unearned - pension
        )
        share = where(couple, pension / 2, pension)
        return other + where(person("is_ssi_aged_blind_disabled", period), share, 0)
