from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)


class nc_sa_countable_income(Variable):
    value_type = float
    entity = Person
    label = "North Carolina SA countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NC
    reference = (
        # 10A NCAC 71P .0905
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2071%20-%20adult%20and%20family%20support/subchapter%20p/subchapter%20p%20rules.pdf#page=16",
        # PDF pages 168, 185-196, 204
        "https://policies.ncdhhs.gov/wp-content/uploads/Special-Assistance-Manual-Rev-June-2026.pdf#page=168",
    )

    def formula(person, period, parameters):
        # SA is always a one-person budget: no spousal or parental deeming.
        # SA-3210 IV prints the $20, $65 and one-half exclusions as SA's own
        # rules; they match SSI's, so the SSI exclusion helper applies them.
        earned = max_(
            person("ssi_earned_income", period)
            - person("ssi_blind_or_disabled_working_student_exclusion", period),
            0,
        )
        # 10A NCAC 71P .0905 determines eligibility "using the income rules
        # governing the SSI Program found in ... 42 U.S.C. 1382a", so SSI's
        # interest and dividend exclusion (42 U.S.C. 1382a(b)(23)) applies
        # and ssi_unearned_income leaves them out. SA-3210 III.A lists them
        # as countable unearned income for people not on SSI.
        # Candidate: us-nc:special-assistance-interest-and-dividends until registered.
        unearned = max_(person("ssi_unearned_income", period), 0)
        other_income = (
            _apply_ssi_exclusions(
                earned * MONTHS_IN_YEAR, unearned * MONTHS_IN_YEAR, parameters, period
            )
            / MONTHS_IN_YEAR
        )
        federal = person("ssi_before_combined_limit", period)
        setting = person("nc_sa_care_setting", period)
        settings = setting.possible_values
        facility = (setting == settings.ADULT_CARE_HOME) | (
            setting == settings.SPECIAL_CARE_UNIT
        )
        # Ongoing facility budgets assume the appropriate full federal rate
        # while SSA restores a prior institutional or household reduction.
        # SSA couple computations remain an express exception to this rule
        # (SA-3210 V.D.1.e). A one-third-reduced SSI may be budgeted for at
        # most two months after admission (SA-3210 V.B.1.b); those first two
        # months are not modeled, so every facility month is an ongoing month.
        # The joint-claim test follows the marital unit: spouses who no longer
        # live together belong in separate marital units (see
        # nc_sa_care_setting), which also gives each the individual SSI amount.
        individual_claim = ~person("ssi_claim_is_joint", period.this_year)
        individual_fbr = parameters(period).gov.ssa.ssi.amount.individual
        federal = where(
            facility & individual_claim,
            max_(federal, max_(individual_fbr - other_income, 0)),
            federal,
        )
        return other_income + federal
