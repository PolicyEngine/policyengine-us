from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.ok.dhs.ccs.eligibility._determination import (
    income_test_waived,
    meets_nonincome_tests,
)
from policyengine_us.variables.gov.states.ok.dhs.ccs.eligibility.ok_ccs_certified_assets import (
    certifications,
)


def _chart_limit(spm_unit, period, parameters):
    limit = parameters(period).gov.states.ok.dhs.ccs.income.limit
    return limit.calc(spm_unit("spm_unit_size", period.this_year))


def _determination_limit(spm_unit, period, parameters, renews):
    """Return the limit to renew, or to enter for a family that does not renew."""
    p = parameters(period).gov.states.ok.dhs.ccs.income
    if not p.smi_rate.in_effect:
        return _chart_limit(spm_unit, period, parameters)
    # The notice sets one share of the state median income to enter and another
    # to renew. Appendix C-4 rounds to the nearest dollar and stops at its
    # largest family size.
    rate = where(renews, p.smi_rate.renewal, p.smi_rate.entry)
    size = min_(spm_unit("spm_unit_size", period.this_year), p.limit.thresholds[-1])
    state = spm_unit.household("state_code_str", period.this_year)
    monthly_smi = smi(size, state, period, parameters) / MONTHS_IN_YEAR
    return np.floor(monthly_smi * rate + 0.5)


def _approved(spm_unit, month, parameters):
    """Return whether a family that applied or renewed this month was approved.

    These are the tests in ok_ccs_eligible. Reading that variable for an earlier
    month would make ok_ccs_income_eligible depend on itself.
    """
    renews = spm_unit("ok_ccs_enrolled", month)
    limit = _determination_limit(spm_unit, month, parameters, renews)
    meets_income_test = spm_unit("ok_ccs_countable_income", month) <= limit
    return meets_nonincome_tests(spm_unit, month, parameters) & (
        meets_income_test | income_test_waived(spm_unit, month)
    )


class ok_ccs_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma Child Care Subsidy income eligible"
    definition_period = MONTH
    defined_for = StateCode.OK
    reference = (
        "https://okrules.elaws.us/oac/340:40-7-13",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/searchcenter/okdhsformresults/c-4.pdf#page=2",
        "https://oklahoma.gov/okdhs/newsroom/2026/september/comm252026.html",
        "https://www.ecfr.gov/current/title-45/section-98.21#p-98.21(a)(1)",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.ccs.income
        countable_income = spm_unit("ok_ccs_countable_income", period)
        # The adjusted monthly income is compared to the Appendix C-4 income
        # threshold for the family size; income above the threshold closes
        # the case (OAC 340:40-7-13).
        chart_limit = _chart_limit(spm_unit, period, parameters)
        if not p.smi_rate.in_effect:
            return countable_income <= chart_limit

        # The entry and renewal shares apply in the month a family enters or
        # renews, and in a month with no application or renewal recorded in the
        # last twelve.
        # 45 CFR 98.21(a)(1): between determinations, a family stays eligible
        # while its income is at most 85% of the state median income, which is
        # the chart limit. The latest certification before this month counts as
        # an approval only if the family passed that month's tests. If it did
        # not, the family is a new applicant, even if it was enrolled before.
        in_approval_period = np.zeros(spm_unit.count, dtype=bool)
        refused = np.zeros(spm_unit.count, dtype=bool)
        for month, assets in certifications(spm_unit, period):
            certified = assets >= 0
            if month.start == period.start:
                in_approval_period = in_approval_period & ~certified
                refused = refused & ~certified
            else:
                approved = _approved(spm_unit, month, parameters)
                in_approval_period = where(certified, approved, in_approval_period)
                refused = where(certified, ~approved, refused)
        renews = spm_unit("ok_ccs_enrolled", period) & ~refused
        determination_limit = _determination_limit(spm_unit, period, parameters, renews)
        return countable_income <= where(
            in_approval_period, chart_limit, determination_limit
        )
