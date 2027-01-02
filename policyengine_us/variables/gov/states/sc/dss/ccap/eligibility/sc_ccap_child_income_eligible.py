from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.sc.dss.ccap._reported_person_input import (
    reported_person_input,
)
from policyengine_us.variables.gov.states.sc.dss.ccap.sc_ccap_countable_income import (
    person_annual_cents,
)


def known_child_charges(person, period, in_care):
    year = period.this_year
    name = "pre_subsidy_childcare_expenses"
    reported = reported_person_input(person, name, year)
    # A calculated share or a zero alone cannot identify the foster bill.
    charges = np.rint(person(name, year).astype(np.float64) * 100)
    paid = person.spm_unit.sum(where(in_care & reported, max_(charges, 0), 0))
    total = person.spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
    bill = np.rint(total.astype(np.float64) * 100)
    remaining = person.spm_unit.sum(in_care & ~reported)
    return (paid > 0) & ((paid >= bill) | (remaining == 1))


class sc_ccap_child_income_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.SC
    label = "Child meets the South Carolina CCAP income test"
    reference = (
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=84",
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=89",
        "https://scchildcare.org/media/l3mj1s4l/income-guidelines-effective-october12026.pdf#page=1",
    )

    def formula(person, period, parameters):
        return person.spm_unit("sc_ccap_income_eligible", period)

    def formula_2025_01_01(person, period, parameters):
        family = person.spm_unit("sc_ccap_income_eligible", period)
        eligible = person("sc_ccap_eligible_child", period)
        in_care = eligible & person("sc_ccap_in_care", period)
        # With no reported participation, consider all eligible children.
        considered = where(person.spm_unit.any(in_care), in_care, eligible)
        foster = person("is_in_foster_care", period)
        has_foster = person.spm_unit.any(considered & foster)
        has_other = person.spm_unit.any(considered & ~foster)
        separate = has_foster & ~has_other
        mixed = has_foster & has_other
        if np.any(mixed):
            known = known_child_charges(person, period, in_care)
            # With no reliable split, retain the original schedule test even
            # when only protected hours brought a sibling into mixed care.
            year = period.this_year
            scheduled = eligible & (
                (person("childcare_hours_per_week", year) > 0)
                | (person("childcare_hours_per_day", year) > 0)
                | (person("childcare_attending_days_per_month", year) > 0)
                | (person("childcare_days_per_week", year) > 0)
            )
            previously_foster_only = person.spm_unit.any(
                scheduled & foster
            ) & ~person.spm_unit.any(scheduled & ~foster)
            separate = separate | (mixed & ~known & previously_foster_only)
            mixed = mixed & known
        p = parameters(period).gov.states.sc.dss.ccap.income
        cents = person_annual_cents(person, period, parameters)
        state = person.household("state_code_str", period.this_year)
        if period.start < (2026, 10, 1):
            # The state median income changes each October, so read the month's.
            limit = np.floor(
                smi(1, state, period, parameters) * p.smi_rate / MONTHS_IN_YEAR + 0.5
            )
            qualifies = cents <= limit * 100 * MONTHS_IN_YEAR
        else:
            enters = person.spm_unit("sc_ccap_is_new_applicant", period)
            rate = where(enters, p.entrance_rate, p.smi_rate)
            limit = np.floor(smi(1, state, period, parameters) * rate + 0.5)
            qualifies = cents <= limit * 100
        return where(
            separate, foster & qualifies, where(mixed & foster, qualifies, family)
        )
