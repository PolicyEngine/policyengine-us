from policyengine_us.model_api import *


def participation_history(spm_unit, period, parameters):
    """Return months in scope and prior admissions still valid for each unit."""
    start = np.datetime64(period.start.date, "D")
    year = period.this_year
    january = np.datetime64(year.start.date, "D")
    seen = spm_unit.filled_array(False)
    excluded = spm_unit.filled_array(False)
    blank = np.datetime64("1970-01-01")
    admitted = np.full(spm_unit.count, blank)
    turned_down = spm_unit.filled_array(False)

    for month in year.get_subperiods(MONTH):
        applied = spm_unit("oh_owf_application_date", month)
        ceased = spm_unit("oh_owf_cessation_date", month)
        in_month = applied.astype("datetime64[M]") == np.datetime64(
            month.start.date, "M"
        )
        if not np.any(in_month):
            continue

        if month.start > period.start:
            # A first application implies no prior participation unless it
            # records an exit this year. Later returns identify gaps.
            before_first = ~seen & (ceased < january)
            after_exit = (ceased != blank) & (ceased <= start)
            excluded |= in_month & (before_first | after_exit)
        else:
            # The return itself is tested by oh_owf_received_tanf_recently.
            admitted[in_month & (ceased > admitted)] = blank
            # A new application is tested in its own month.
            turned_down &= ~in_month
            if month.start < period.start:
                eligible = spm_unit("oh_owf_eligible", month)
                refused = in_month & ~eligible & (admitted == blank)
                # The county has 30 days to decide (OAC 5101:1-2-01(J)), so after
                # the first of a month an application can start aid in the next.
                first_day = np.datetime64(month.start.date, "D")
                undecided = refused & (applied > first_day)
                following = month.offset(1)
                if following.start < period.start:
                    undecided &= spm_unit("oh_owf_eligible", following)
                    eligible = eligible | undecided
                # After a refusal nothing is paid until the next application.
                turned_down |= refused & ~undecided
                in_month = in_month & eligible
                admitted[in_month] = applied[in_month]
        seen |= in_month

    continuing = admitted != blank
    if np.any(continuing):
        p = parameters(period).gov.states.oh.odjfs.owf.continuing_eligibility
        # Four months out puts the last eligible month five months back.
        lookback = min(period.start.month - 1, p.reapplication_window_months + 1)
        recent = spm_unit.filled_array(False)
        for offset in range(1, lookback + 1):
            recent |= spm_unit("oh_owf_eligible", period.offset(-offset))
        continuing &= recent

    participating = ~(excluded | turned_down) | (start < np.datetime64("2016-10-01"))
    return participating, continuing


class oh_owf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Ohio OWF income eligibility"
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-5107.10",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20",
    )

    def formula(spm_unit, period, parameters):
        enrolled = spm_unit("is_tanf_enrolled", period)
        received_recently = spm_unit("oh_owf_received_tanf_recently", period)

        # The initial test compares gross income with 50% of the poverty guideline.
        initial_eligible = spm_unit("oh_owf_initial_income_eligible", period)

        # Ongoing eligibility test: countable income < payment standard
        countable_income = spm_unit("oh_owf_countable_income", period)
        payment_standard = spm_unit("oh_owf_payment_standard", period)
        # Compare whole cents in double precision, because float error at equality
        # could leave a family eligible.
        ongoing_eligible = np.round(countable_income.astype(np.float64), 2) < np.round(
            payment_standard.astype(np.float64), 2
        )

        participating, admitted = participation_history(spm_unit, period, parameters)
        return (enrolled | participating) & where(
            enrolled | received_recently | admitted,
            ongoing_eligible,
            initial_eligible & ongoing_eligible,
        )
