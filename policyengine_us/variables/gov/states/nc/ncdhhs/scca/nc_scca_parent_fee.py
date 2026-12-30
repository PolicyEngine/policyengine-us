from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.nc.ncdhhs.scca.nc_scca_level_of_care import (
    weekly_care_hours,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


def _monthly_fee_income(spm_unit, period, sources):
    # A directly supplied monthly amount takes precedence. Otherwise
    # recover cents before summing annual person inputs, since the public
    # float32 total can fall just below an exact dollar boundary.
    name = "nc_scca_countable_income"
    if has_input_for_period(spm_unit.simulation, name, period):
        return np.rint(spm_unit(name, period).astype(np.float64) * 100) / 100
    person = spm_unit.members
    cents = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        amount = person(source, period.this_year).astype(np.float64)
        cents += np.rint(amount * 100)
    active = person("nc_scca_works_in_partnership", period)
    partnership = person("partnership_income", period.this_year).astype(np.float64)
    cents += active * np.rint(partnership * 100)
    return spm_unit.sum(cents) / (100 * MONTHS_IN_YEAR)


def _in_care(spm_unit, year):
    person = spm_unit.members
    charge = person("pre_subsidy_childcare_expenses", year)
    reported = reports_childcare_charge(person, year) & (person("age", year) < 18)
    has_own_bill = reported & spm_unit.project(spm_unit.any(reported & (charge > 0)))
    own_bill = where(has_own_bill, charge, 0)
    family_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
    own_cents = spm_unit.sum(np.rint(own_bill.astype(np.float64) * 100))
    family_cents = np.rint(family_bill.astype(np.float64) * 100)
    # Without a complete itemization, a sibling may share the family bill.
    itemized = (own_cents > 0) & (own_cents >= family_cents)
    return (
        (weekly_care_hours(person, year) > 0)
        | (own_bill > 0)
        | ~spm_unit.project(itemized)
    )


class nc_scca_parent_fee(Variable):
    value_type = int
    entity = SPMUnit
    label = "North Carolina Subsidized Child Care Assistance Program parent fee"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NC
    # PDF pages 7-9
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-8-CN26-03-Parent-Fees-2-BLACK.pdf#page=7"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.scca
        person = spm_unit.members
        cps = person("nc_scca_cps_eligible", period)
        fee_waived = person("nc_scca_child_fee_waived", period)
        covered = person("nc_scca_child_care_covered", period)
        continuing_income = person("nc_scca_cps_fee_income", period)
        verified_income = spm_unit.max(where(cps & ~fee_waived, continuing_income, -1))
        # Chapter 8, PDF p. 7, revised April 27, 2026.
        if period.start >= (2026, 5, 1):
            income = _monthly_fee_income(spm_unit, period, p.income.sources)
            verified_income = np.rint(verified_income.astype(np.float64) * 100) / 100
            round_fee = np.floor
        else:
            income = spm_unit("nc_scca_countable_income", period)
            round_fee = np.round
        monthly_income = where(verified_income >= 0, verified_income, income)
        fee = round_fee(max_(monthly_income, 0) * p.parent_fee_rate.value)
        if period.start >= (2026, 5, 1):
            counts = covered & ~fee_waived & _in_care(spm_unit, period.this_year)
            level = person("nc_scca_level_of_care", period)
            part_time = spm_unit.any(counts) & ~spm_unit.any(counts & (level >= 1))
            fee = where(part_time, np.floor(fee * p.part_time_parent_fee_rate), fee)
        # The waiver covers the referred child's care. A sibling's care bears the fee.
        waive_fee = spm_unit.any(fee_waived) & ~spm_unit.any(covered & ~fee_waived)
        return where(waive_fee, 0, fee).astype(int)
