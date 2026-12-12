from policyengine_us.model_api import *
from policyengine_us.tools.general import earliest_input_year, has_input_for_period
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
        "https://pamms.dhs.ga.gov/dfcs/snap/3617/#_actual_utilities",
        "https://pamms.dhs.ga.gov/dfcs/snap/3635/",
    )

    def formula(spm_unit, period, parameters):
        expenses = parameters(period).gov.states.ga.dfcs.snap.actual_utility_expenses
        certification = snap_certification_dates(spm_unit, period)
        interim = spm_unit("ga_snap_utility_interim_review_date", period)
        determination = np.maximum(certification, interim).astype("datetime64[M]")
        # A future date cannot contribute a bill that has not yet been incurred.
        month = np.datetime64(period.start.date, "M")
        offsets = np.minimum(0, (determination - month).astype(int))

        def reported(variable, bill_month):
            # Only a bill verified for this exact month belongs in the average.
            if has_input_for_period(spm_unit.simulation, variable, bill_month):
                return spm_unit(variable, bill_month)
            return 0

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
                    cost = cost - spm_unit(
                        "ga_power_iqd_spm_unit", source, options=[ADD]
                    )
                annual_cost = annual_cost + incurred * cost
            estimate = max_(0, annual_cost) / MONTHS_IN_YEAR

            total = 0
            for months_ago in range(1, MONTHS_IN_YEAR + 1):
                bill_month = review.offset(-months_ago)
                bill = reported("ga_snap_verified_utility_bill", bill_month)
                zero_bill = reported(
                    "ga_snap_has_verified_zero_utility_bill", bill_month
                )
                total = total + where((bill > 0) | zero_bill, max_(0, bill), estimate)
            average = where(offsets == offset, total / MONTHS_IN_YEAR, average)

        person = spm_unit.members
        paid_share = clip(person("ga_snap_actual_utility_payer_share", period), 0, 1)
        counted_share = person("snap_income_counted_share", period)
        excluded_share = min_(1, spm_unit.sum(paid_share * (1 - counted_share)))
        has_current_bill = np.logical_or.reduce(list(active.values()))
        return where(has_current_bill, average * (1 - excluded_share), 0)
