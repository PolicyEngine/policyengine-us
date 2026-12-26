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


def _months_followed(period, parameters):
    """Yield the months in which to follow each family's records, oldest first.

    An approval that was in force when the shares took effect began in the year
    before, or earlier if its last renewal is not recorded. Start two years
    before the shares, but follow no family for longer than a child can get care.
    That also ends the walk if a reform applies the shares at every date.
    """
    ccs = parameters.gov.states.ok.dhs.ccs
    longest = ccs.eligibility.child_age_limit(period.start) * MONTHS_IN_YEAR
    months = 2 * MONTHS_IN_YEAR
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
    # OAC 340:40-3-1(a)(1)(B): a family has to apply again when its case was
    # closed for more than 30 days.
    reopening_months = parameters(
        period
    ).gov.states.ok.dhs.ccs.eligibility.reopening_months
    approved = assumed = refused = closed = np.zeros(spm_unit.count, dtype=bool)
    months_since = months_over = np.zeros(spm_unit.count)
    for month in _months_followed(period, parameters):
        recorded = spm_unit("ok_ccs_certified_assets", month) >= 0
        months_since = months_since + 1
        approval_ends = months_since >= MONTHS_IN_YEAR
        # A closed case does not renew. An assumed approval ends with it. A
        # recorded one keeps its limit for its 12 months.
        approved = approved & ~(closed & (assumed | approval_ends))
        refused = refused & ~recorded & ~approval_ends
        # If no renewal is recorded when an approval ends, assume that the family
        # renews in that month.
        renewal_assumed = approved & approval_ends & ~recorded
        determined = recorded | renewal_assumed
        # A renewal is due after 12 months (OAC 340:40-9-1(b)), so it falls in the
        # last month of an approval or later. A family recorded earlier than that
        # left and applies again, or its case was reopened within a month. A
        # family that renews early to match its food benefits enters
        # ok_ccs_enrolled.
        early = months_since < MONTHS_IN_YEAR - 1
        applies_again = recorded & early & (months_since > reopening_months)
        enrolled = spm_unit("ok_ccs_enrolled", month) & ~refused
        renews = (approved & ~closed & ~applies_again) | enrolled
        if month.start == period.start:
            return approved & ~determined, renews

        if determined.any():
            passed = _approved(spm_unit, month, parameters, renews)
            approved = where(determined, passed, approved)
            assumed = where(determined, renewal_assumed, assumed)
            refused = where(recorded, ~passed, refused)
            closed = closed & ~determined
            months_since = where(determined, 0, months_since)
        if approved.any():
            # Income over the chart limit closes the case (OAC 340:40-9-2(f)).
            income = spm_unit("ok_ccs_countable_income", month)
            over = approved & (income > _chart_limit(spm_unit, month, parameters))
            if over.any():
                over = over & ~income_test_waived(spm_unit, month)
            months_over = where(over, months_over + 1, 0)
            closed = closed | (months_over > reopening_months)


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
        "https://www.law.cornell.edu/regulations/oklahoma/Okla-Admin-Code-SS-340-40-3-1",
        "https://www.law.cornell.edu/regulations/oklahoma/Okla-Admin-Code-SS-340-40-9-1",
        "https://www.law.cornell.edu/regulations/oklahoma/Okla-Admin-Code-SS-340-40-9-2",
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
        # renews, and in every month for a family with no approval on record.
        # "Continued eligibility at renewal for families already enrolled" is up
        # to 70%. A family is already enrolled if its last application or renewal
        # was approved and its case was not closed since.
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
