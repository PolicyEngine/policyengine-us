from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class in_tanf_minimum_grant_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Indiana TANF minimum grant"
    documentation = (
        "A caretaker is a parent or other adult, but not a son or daughter of "
        "someone in the unit. The model knows a grown son or daughter from "
        "parent_1_id or parent_2_id, or as an 18-year-old tax unit dependent. "
        "Otherwise enter in_tanf_is_nonrecipient for them. It knows an "
        "18-year-old dependent as a parent only from own_children_in_household "
        "or their child's parent id."
    )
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

        # The caretaker must be a parent or other adult who receives
        # assistance. A grown child of the family isn't one.
        unit = person.spm_unit.members_entity_id
        child_age_limit = p.hhs.tanf.cash.eligibility.age_limit.student
        grown_child = person("is_tax_unit_dependent", year) & (
            person("age", year) < child_age_limit
        )
        for parent in co_resident_parent_indices(person, period):
            grown_child |= (parent >= 0) & (unit[parent] == unit)
        caretaker = person("is_parent", year) | (
            person("is_adult", year) & ~grown_child
        )
        # 8 U.S.C. 1613 bars qualified noncitizens for five years, apart from
        # the exempt statuses and military connections. The list of exempt
        # statuses leaves out Compact residents (1613(b)(3)) and trafficking
        # victims (22 U.S.C. 7105).
        status = person("immigration_status", year)
        statuses = status.possible_values
        exempt = (
            np.isin(status.decode_to_str(), p.hhs.tanf.bar_exempt_immigration_statuses)
            | (status == statuses.CITIZEN)
            | (status == statuses.COFA_RESIDENT)
            | (status == statuses.T_STATUS_OR_PRIMA_FACIE_APPLICATION)
            | person("is_snap_alien_military_connected", year)
        )
        in_first_years = (
            person("years_since_us_entry", year) < p.hhs.tanf.five_year_bar_years
        )
        barred = in_first_years & ~exempt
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
