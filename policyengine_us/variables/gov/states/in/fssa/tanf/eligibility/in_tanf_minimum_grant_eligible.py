from policyengine_us.model_api import *


class in_tanf_minimum_grant_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Indiana TANF minimum grant"
    definition_period = MONTH
    defined_for = "in_tanf_eligible"
    reference = (
        # PDF pages 41-42
        "https://www.in.gov/fssa/dfr/files/3400.pdf#page=41",
        # PDF pages 21-23
        "https://www.in.gov/fssa/dfr/files/3200.pdf#page=21",
        "https://www.in.gov/fssa/dfr/files/2400.pdf#page=12",
        "https://www.law.cornell.edu/uscode/text/8/1613",
    )

    def formula_2011_10_01(spm_unit, period, parameters):
        p = parameters(period).gov
        person = spm_unit.members
        year = period.this_year

        # The caretaker must be an adult or parent who receives assistance. A
        # recent permanent resident without a military connection doesn't.
        caretaker = person("is_adult", year) | person("is_parent", year)
        status = person("immigration_status", year)
        barred = (
            (status == status.possible_values.LEGAL_PERMANENT_RESIDENT)
            & (person("years_since_us_entry", year) < p.hhs.tanf.five_year_bar_years)
            & ~person("is_snap_alien_military_connected", year)
        )
        participates = (
            person("is_citizen_or_legal_immigrant", year)
            & ~barred
            & ~person("in_tanf_is_nonrecipient", period)
        )

        # The caretaker's earnings must be what reduces the grant to zero.
        earnings = max_(person("tanf_gross_earned_income", period), 0)
        rate = p.states["in"].fssa.tanf.income.deductions.benefit
        counted_share = 1 - rate.earned_income_disregard.rate
        caretaker_income = counted_share * spm_unit.sum(
            earnings * caretaker * participates
        )
        income = spm_unit("in_tanf_countable_income_for_payment", period)
        maximum = spm_unit("in_tanf_maximum_benefit", period)
        # Amounts are stored in single precision.
        no_regular_grant = np.round(income, 3) >= maximum
        due_to_earnings = np.round(income - caretaker_income, 3) < maximum

        return (
            spm_unit("is_tanf_enrolled", period)
            & no_regular_grant
            & due_to_earnings
            & ~spm_unit("in_tanf_minimum_grant_disqualified", period)
        )
