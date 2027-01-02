from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.tanf.eligibility.ok_tanf_is_assistance_unit_member import (
    _before_birth,
)


class ok_tanf_countable_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF countable vehicle equity"
    documentation = (
        "Use household equity when everyone belongs to the case. If somebody "
        "is outside it, mark the sole vehicle's owner with "
        "ok_tanf_owns_household_vehicle to count a member's car. Otherwise "
        "unallocated equity counts as zero. Somebody left out only for age or "
        "immigration status (ok_tanf_left_out_by_age_or_status) changes this "
        "only when marked as the owner. For several cars, a shared car or "
        "a home shared with another family, enter each case's own countable "
        "equity directly for the month. Subtract up to $5,000 from one car "
        "only and add the full equity of the others."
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
        p = parameters(period).gov.states.ok.dhs.tanf.resources
        equity = spm_unit.household("household_vehicles_equity", period.this_year)
        countable = max_(equity - p.vehicle_equity_exclusion, 0)
        # The input covers the whole household, so it can't be split between
        # this unit and other people at home.
        whole_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        # OAC 340:10-3-2(b) counts what members own. With somebody outside
        # the case, only a named owner shows whose car it is.
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        present = ~_before_birth(person, period)
        owner = present & person("ok_tanf_owns_household_vehicle", period)
        member_owns_car = (spm_unit.sum(owner) == 1) & spm_unit.any(member & owner)
        # Nobody says whose car it is when a dependent of 19 or a parent
        # without qualifying status lives here, so it still counts then.
        left_out = person("ok_tanf_left_out_by_age_or_status", period)
        everyone_belongs = ~spm_unit.any(present & ~member & (owner | ~left_out))
        return where(
            whole_household & (everyone_belongs | member_owns_car), countable, 0
        )
