from policyengine_us.model_api import *


def _whole_household_equity(spm_unit, period, parameters):
    # Household equity can belong to the case only if it is the whole household.
    p = parameters(period).gov.states.ok.dhs.tanf.resources
    equity = spm_unit.household("household_vehicles_equity", period.this_year)
    countable = max_(equity - p.vehicle_equity_exclusion, 0)
    whole_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()
    return where(whole_household, countable, 0)


class ok_tanf_countable_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF countable vehicle equity"
    documentation = (
        "Use household equity when everyone belongs to the case. If only "
        "children are excluded, mark the sole vehicle's owner with "
        "ok_tanf_owns_household_vehicle to count a member's car. Otherwise "
        "unallocated equity counts as zero. For several cars, a home shared "
        "with another family, or an adult outside the case, enter each "
        "case's own countable equity directly for the month. Subtract up to "
        "$5,000 from one car only and add the full equity of the others."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = (
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os56.pdf#page=115",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/340-10%20Circulation%20AFS%20TANF%20Perm.pdf#page=22",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=18",
    )
    defined_for = StateCode.OK

    def formula_1997_09_01(spm_unit, period, parameters):
        # Nobody is calculated to be outside the case before October 2015, so
        # these months need neither the owner nor the age limits, which start
        # in July 2010.
        member = spm_unit.members("ok_tanf_is_assistance_unit_member", period)
        equity = _whole_household_equity(spm_unit, period, parameters)
        return where(spm_unit.any(~member), 0, equity)

    def formula_2010_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        owner = person("ok_tanf_owns_household_vehicle", period)
        # Match the extended child age in ok_tanf_has_adult.
        year = period.this_year
        student = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        adult = person("age", year) >= where(student, limit.student, limit.non_student)
        member_owns_car = (spm_unit.sum(owner) == 1) & spm_unit.any(member & owner)
        use_equity = ~spm_unit.any(~member) | (
            ~spm_unit.any(~member & adult) & member_owns_car
        )
        equity = _whole_household_equity(spm_unit, period, parameters)
        return where(use_equity, equity, 0)
