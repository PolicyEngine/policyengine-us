from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.ok.dhs.ccs.eligibility._determination import (
    income_test_waived,
    meets_nonincome_tests,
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


def _approved(spm_unit, month, parameters, renews):
    """Return whether a family that applied or renewed this month was approved.

    These are the tests in ok_ccs_eligible. Reading that variable for an earlier
    month would make ok_ccs_income_eligible depend on itself.
    """
    limit = _determination_limit(spm_unit, month, parameters, renews)
    meets_income_test = spm_unit("ok_ccs_countable_income", month) <= limit
    return meets_nonincome_tests(spm_unit, month, parameters) & (
        meets_income_test | income_test_waived(spm_unit, month)
    )


def _has_enrolled_entry(spm_unit, month):
    """Return whether ok_ccs_enrolled has an entry this month, for any family."""
    return any(
        has_input_for_period(spm_unit.simulation, "ok_ccs_enrolled", period)
        for period in (month, month.this_year)
    )


def _months_followed(period, parameters):
    """Yield the months in which to follow each family's records, oldest first.

    The first renewals under the shares follow approvals made 12 months before.
    Start there, but follow no family for longer than a child can get care. That
    also ends the walk if a reform applies the shares at every date.
    """
    ccs = parameters.gov.states.ok.dhs.ccs
    longest = ccs.eligibility.child_age_limit(period.start) * MONTHS_IN_YEAR
    months = MONTHS_IN_YEAR
    month = period
    while months < longest and ccs.income.smi_rate.in_effect(month.start):
        months += 1
        month = month.offset(-1, MONTH)
    for months_ago in reversed(range(months)):
        yield period.offset(-months_ago, MONTH)


def _follow_records(spm_unit, period, parameters):
    """Follow each family's applications and renewals up to this month.

    Return whether the family is within an approval this month, and whether it
    renews if it is not.
    """
    approved = refused = closed = np.zeros(spm_unit.count, dtype=bool)
    months_since = np.zeros(spm_unit.count)
    for month in _months_followed(period, parameters):
        recorded = spm_unit("ok_ccs_certified_assets", month) >= 0
        months_since = months_since + 1
        entered = _has_enrolled_entry(spm_unit, month)
        enrolled = spm_unit("ok_ccs_enrolled", month)
        if entered and not enrolled.any():
            # An entry for one family sets this input for all of them, so false is
            # sure to be an entry only if no family has true. Then the family left.
            closed = closed | approved
        # A renewal is due 12 months after the last one (OAC 340:40-9-1(b)), so a
        # family recorded in that month renews, unless ok_ccs_enrolled has an entry.
        # In any other month, the records do not show whether the family renews or
        # applies again, and they do not show whether a case closed over the chart
        # limit was reopened. Then ok_ccs_enrolled decides.
        renewal_due = approved & ~closed & (months_since == MONTHS_IN_YEAR)
        renewal_due = renewal_due & (not entered)
        within_12_months = ~recorded & (months_since < MONTHS_IN_YEAR)
        approved = approved & within_12_months
        refused = refused & within_12_months
        renews = (recorded & renewal_due) | (enrolled & ~refused)
        if month.start == period.start:
            return approved, renews

        if recorded.any():
            passed = _approved(spm_unit, month, parameters, renews)
            approved = where(recorded, passed, approved)
            refused = where(recorded, ~passed, refused)
            closed = closed & ~recorded
            months_since = where(recorded, 0, months_since)
        if approved.any():
            # Income over the chart limit closes the case (OAC 340:40-9-2(f)).
            income = spm_unit("ok_ccs_countable_income", month)
            over = approved & (income > _chart_limit(spm_unit, month, parameters))
            if over.any():
                over = over & ~income_test_waived(spm_unit, month)
            closed = closed | over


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
        # OAC 340:40-3-1, 340:40-9-1 and 340:40-9-2, as amended effective 9-15-26
        "https://prod-ok-administrativerules.tecuity.com/api/BlobStorageGetFile?storageContainer=TitleHtml&name=Title_340.html",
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
        # last twelve. "Continued eligibility at renewal for families already
        # enrolled" is up to 70%.
        # 45 CFR 98.21(a)(1): between determinations, a family stays eligible
        # while its income is at most 85% of the state median income, which is
        # the chart limit. A recorded month counts as an approval only if the
        # family passed that month's tests. If it did not, the family is a new
        # applicant, even if it was enrolled before.
        within_approval, renews = _follow_records(spm_unit, period, parameters)
        determination_limit = _determination_limit(spm_unit, period, parameters, renews)
        return countable_income <= where(
            within_approval, chart_limit, determination_limit
        )
