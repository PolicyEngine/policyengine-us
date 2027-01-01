from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.ok.dhs.ccs.ok_ccs import attendance_days
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.ok.dhs.ccs.eligibility._determination import (
    family_size,
    income_test_waived,
    meets_nonincome_tests,
)


def _chart_limit(spm_unit, period, parameters):
    limit = parameters(period).gov.states.ok.dhs.ccs.income.limit
    return limit.calc(family_size(spm_unit, period, parameters))


def _determination_limit(spm_unit, period, parameters, renews):
    """Return the limit to renew, or to enter for a family that does not renew."""
    p = parameters(period).gov.states.ok.dhs.ccs.income
    if not p.smi_rate.in_effect:
        return _chart_limit(spm_unit, period, parameters)
    # The notice sets one share of the state median income to enter and another
    # to renew. Appendix C-4 rounds to the nearest dollar and stops at its
    # largest family size.
    rate = where(renews, p.smi_rate.renewal, p.smi_rate.entry)
    size = min_(family_size(spm_unit, period, parameters), p.limit.thresholds[-1])
    state = spm_unit.household("state_code_str", period.this_year)
    monthly_smi = smi(size, state, period, parameters) / MONTHS_IN_YEAR
    return np.floor(monthly_smi * rate + 0.5)


def _meets_income_test(spm_unit, month, parameters, renews):
    """Return whether income is within the limit to enter, or to renew."""
    limit = _determination_limit(spm_unit, month, parameters, renews)
    return spm_unit("ok_ccs_countable_income", month) <= limit


def _approved(spm_unit, month, parameters, renews):
    """Return whether a family that applied or renewed this month was approved.

    These are the tests in ok_ccs_eligible. Reading that variable for an earlier
    month would make ok_ccs_income_eligible depend on itself.
    """
    meets_income_test = _meets_income_test(spm_unit, month, parameters, renews)
    return meets_nonincome_tests(spm_unit, month, parameters) & (
        meets_income_test | income_test_waived(spm_unit, month)
    )


def _exempt_through_foster_care(person, month):
    """Return whether the child is in foster care or was adopted from it."""
    exemption = person("ok_ccs_financial_exemption", month)
    adopted = exemption.possible_values.ADOPTED_FROM_FOSTER_CARE
    return person("is_in_foster_care", month) | (exemption == adopted)


def _has_care_on_income(person, month):
    """Return whether the child has days of care and the family's income counts."""
    days = attendance_days(person, month)
    in_care = person("ok_ccs_eligible_child", month) & (days > 0)
    return in_care & ~_exempt_through_foster_care(person, month)


def _kept_care_on_income(spm_unit, month):
    """Return whether one child had care on income 12 months ago and has it now."""
    person = spm_unit.members
    approval = month.offset(-MONTHS_IN_YEAR, MONTH)
    return spm_unit.any(
        _has_care_on_income(person, approval) & _has_care_on_income(person, month)
    )


def _applies_again(spm_unit, month, open_on_income):
    """Return whether a family due to renew this month needs a new application.

    No income counts for a child adopted from foster care until the renewal after
    the child turns 6 (OAC 340:40-7-12(6)(D)). Then the family applies again,
    unless another child's care is open on the family's income (OAC
    340:40-3-1(a)(1)(D)). The model treats the end of foster care the same way.
    """
    person = spm_unit.members
    approval = month.offset(-MONTHS_IN_YEAR, MONTH)
    approved_child = person("ok_ccs_eligible_child", approval)
    was_exempt = approved_child & _exempt_through_foster_care(person, approval)
    child = person("ok_ccs_eligible_child", month)
    still_exempt = child & _exempt_through_foster_care(person, month)
    ended = spm_unit.any(was_exempt) & ~spm_unit.any(still_exempt)
    return ended & ~open_on_income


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
    # The reader stops at the last month, so this loop never runs out.
    for months_ago in reversed(range(months)):  # pragma: no branch
        yield period.offset(-months_ago, MONTH)


def _enrollment_before(spm_unit, month):
    """Start the record walk with each family's last earlier answer."""
    simulation = spm_unit.simulation
    holder = simulation.get_holder("ok_ccs_enrolled")
    enrolled = np.zeros(spm_unit.count, dtype=bool)
    for earlier in sorted(holder.get_input_periods(simulation.branch_name)):
        if earlier.start >= month.start:
            break
        entered = reported(spm_unit, "ok_ccs_enrolled", earlier)
        stored = spm_unit("ok_ccs_enrolled", earlier)
        enrolled = where(entered, stored, enrolled | stored)
    return enrolled


def _follow_records(spm_unit, period, parameters):
    """Follow each family's applications and renewals up to this month.

    Return whether the family is within an approval this month, and whether it
    renews if it is not.
    """
    approved = refused = closed = np.zeros(spm_unit.count, dtype=bool)
    # Whether a child's care is open on the family's income: a child in care had no
    # exemption in the last recorded month, and income has met the limit since.
    open_on_income = np.zeros(spm_unit.count, dtype=bool)
    months_since = np.zeros(spm_unit.count)
    months_over = np.zeros(spm_unit.count)
    in_effect = parameters.gov.states.ok.dhs.ccs.income.smi_rate.in_effect
    # The last month returns below.
    months = list(_months_followed(period, parameters))
    enrolled = _enrollment_before(spm_unit, months[0])
    for month in months:  # pragma: no branch
        recorded = spm_unit("ok_ccs_certified_assets", month) >= 0
        months_since = months_since + 1
        # Only the family's own false entry during an approval shows it left.
        entered = reported(spm_unit, "ok_ccs_enrolled", month)
        stored = spm_unit("ok_ccs_enrolled", month)
        enrolled = where(entered, stored, enrolled | stored)
        closed = closed | (approved & entered & ~enrolled)
        # A renewal is due 12 months after the last one (OAC 340:40-9-1(b)), so a
        # family recorded in that month renews unless it has its own entry for
        # that month or needs a new application.
        # In any other month, the records do not show whether the family renews or
        # applies again, and they do not show whether a case closed over the chart
        # limit was reopened. Then ok_ccs_enrolled decides.
        renewal_due = approved & ~closed & (months_since == MONTHS_IN_YEAR)
        renewal_due = recorded & renewal_due & ~entered
        if renewal_due.any():
            kept_care = _kept_care_on_income(spm_unit, month)
            open_on_income = open_on_income & (kept_care | ~renewal_due)
            applies_again = _applies_again(spm_unit, month, open_on_income)
            renewal_due = renewal_due & ~applies_again
        within_12_months = ~recorded & (months_since < MONTHS_IN_YEAR)
        approved = approved & within_12_months
        refused = refused & within_12_months
        if in_effect(month.start):
            # A case closed for more than 30 days needs a new application (OAC
            # 340:40-3-1(a)(1)(B)). Two months in a row over the chart limit end
            # the approval. Before the shares, the family could enter again at
            # the same limit.
            approved = approved & (months_over < 2)
        renews = renewal_due | (enrolled & ~refused)
        if month.start == period.start:
            return approved, renews

        if recorded.any():
            passed = _approved(spm_unit, month, parameters, renews)
            approved = where(recorded, passed, approved)
            refused = where(recorded, ~passed, refused)
            closed = closed & ~recorded
            months_since = where(recorded, 0, months_since)
            # A child whose care was not open on income enters, even if the family
            # renews for an exempt child.
            renews_on_income = renews & (open_on_income | enrolled)
            met_limit = _meets_income_test(
                spm_unit, month, parameters, renews_on_income
            )
            in_care = spm_unit.any(_has_care_on_income(spm_unit.members, month))
            open_on_income = where(recorded, met_limit & in_care, open_on_income)
        if approved.any():
            # Income over the chart limit closes the case (OAC 340:40-9-2(f)).
            income = spm_unit("ok_ccs_countable_income", month)
            over = approved & (income > _chart_limit(spm_unit, month, parameters))
            open_on_income = open_on_income & ~over
            if over.any():
                over = over & ~income_test_waived(spm_unit, month)
            closed = closed | over
            months_over = where(over, months_over + 1, 0)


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
