from policyengine_us.model_api import *
from policyengine_us.tools.general import earliest_input_year
from policyengine_us.variables.gov.usda.snap.eligibility.snap_last_certification_date import (
    snap_certification_dates,
)


class ga_snap_actual_utility_expense(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Georgia SNAP countable average actual utility expense"
    defined_for = StateCode.GA
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/snap/3617/#actual-utilities",
        "https://pamms.dhs.ga.gov/dfcs/snap/3635/",
    )

    def formula(spm_unit, period, parameters):
        # Reported expenses are treated as verified. Chart 3617.2: "If the
        # actual expense is not verified, do not allow the deduction". A
        # separately billed excess non-heating charge, which earns the limited
        # standard allowance instead, cannot be identified.
        expenses = parameters(period).gov.states.ga.dfcs.snap.actual_utility_expenses
        certification = snap_certification_dates(spm_unit, period)
        interim = spm_unit("ga_snap_utility_interim_review_date", period)
        determination = np.maximum(certification, interim).astype("datetime64[M]")
        # A future date cannot contribute a bill that has not yet been incurred.
        month = np.datetime64(period.start.date, "M")
        offsets = np.minimum(0, (determination - month).astype(int))

        # Bills for a discontinued service do not establish current liability.
        active = {
            expense: spm_unit(expense, period.this_year) > 0 for expense in expenses
        }
        first_input_year = earliest_input_year(spm_unit.simulation)
        average = 0
        for offset in np.unique(offsets):
            review = period.offset(int(offset))
            # A completed year's average estimates unreported monthly bills.
            # Inputs never carry back to an earlier year, so when no input
            # reaches back to the prior year, a later year's annual amount
            # stands in for it.
            source = review.last_year
            if first_input_year is not None and source.start.year < first_input_year:
                source = source.offset(first_input_year - source.start.year, "year")
            annual_cost = 0
            for expense, incurred in active.items():
                cost = spm_unit(expense, source)
                if expense == "pre_subsidy_electricity_expense":
                    cost = cost - spm_unit("ga_power_iqd_spm_unit", source)
                annual_cost = annual_cost + incurred * cost
            estimate = max_(0, annual_cost) / MONTHS_IN_YEAR

            total = 0
            for months_ago in range(1, MONTHS_IN_YEAR + 1):
                bill_month = review.offset(-months_ago)
                bill = spm_unit("ga_snap_verified_utility_bill", bill_month)
                zero_bill = spm_unit(
                    "ga_snap_has_verified_zero_utility_bill", bill_month
                )
                total = total + where((bill > 0) | zero_bill, max_(0, bill), estimate)
            average = where(offsets == offset, total / MONTHS_IN_YEAR, average)

        # 7 CFR 273.11(c)(2)(iii) and section 3635 leave out an ineligible
        # member's share of an actual shelter expense paid by or billed to
        # that member. No input identifies who pays the bill, so it follows
        # the same per capita payer assumption as rent.
        expense_share = spm_unit("snap_expense_counted_share", period)
        has_current_bill = np.logical_or.reduce(list(active.values()))
        return where(has_current_bill, average * expense_share, 0)
