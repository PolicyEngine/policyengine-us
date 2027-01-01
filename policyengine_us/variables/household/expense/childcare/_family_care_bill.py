from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.own_entries import reported
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)

# In these states the child care program pays on the family's own bill whoever
# else is in the calculation, so the bill less the aid is what the family pays.
# In the states left out, the program still loses the bill beside a family that
# lists charges, or another rule in get_childcare_bill restores it.
KEEPS_FAMILY_BILL = (
    "AK",
    "AZ",
    "CA",
    "CT",
    "DC",
    "DE",
    "FL",
    "HI",
    "ID",
    "IL",
    "IN",
    "KY",
    "MA",
    "MD",
    "ME",
    "MN",
    "MO",
    "MS",
    "ND",
    "NE",
    "NJ",
    "NM",
    "NV",
    "NY",
    "OK",
    "PA",
    "RI",
    "SC",
    "SD",
    "TN",
    "UT",
    "VA",
    "WA",
)
# The rules of these two changed during 2024. The model starts in 2025.
KEEPS_FAMILY_BILL_FROM_2025 = ("MO", "NV")


def shares_family_bill(person, year):
    """Who shares the family's bill, as if the family stood alone.

    Once anyone answers shares_childcare_bill, Core answers no for everyone
    else. In a family without an answer the children still share the bill.
    """
    name = "shares_childcare_bill"
    shares = person(name, year)
    answered = reported(person, name, year)
    if not answered.any():
        return shares
    return where(person.spm_unit.any(answered), shares, person("is_child", year))


def settled_by_answers(person, year):
    """Who is in paid care by the family's own answers, not by a schedule.

    An answer to shares_childcare_bill settles it for that child, and a yes
    settles it for the whole family.
    """
    name = "shares_childcare_bill"
    answered = reported(person, name, year)
    if not answered.any():
        return answered
    return answered | person.spm_unit.any(answered & person(name, year))


def own_weekly_hours(person, year):
    """Each person's weekly hours of care, whatever another family enters.

    Once anyone enters childcare_hours_per_week, Core answers zero for
    everyone who leaves it out. Their days times hours a day still count,
    unless the family's answers already settle who is in paid care.
    """
    name = "childcare_hours_per_week"
    hours = person(name, year)
    days = person("childcare_days_per_week", year)
    answered = reported(person, name, year) | (hours > 0)
    answered = answered | settled_by_answers(person, year)
    return where(answered, hours, days * person("childcare_hours_per_day", year))


def family_charges(person, year):
    """Each person's charge, as if the family stood alone in the calculation.

    Once anyone enters a charge by child, Core stops splitting every other
    family's bill. A family that enters no charge of its own gets the usual
    equal shares back here. Every other family keeps its entries.
    """
    name = "pre_subsidy_childcare_expenses"
    charge = person(name, year)
    simulation = person.simulation
    if not has_input_for_period(simulation, name, year) or holds_dataset_inputs(
        simulation
    ):
        return charge
    family = person.spm_unit
    bill = family("spm_unit_pre_subsidy_childcare_expenses", year)
    lost = (bill > 0) & ~family.any(reports_childcare_charge(person, year))
    if not lost.any():
        return charge
    shares = shares_family_bill(person, year)
    split = bill / max_(family.sum(shares), 1) * shares
    return where(lost & family.any(person("is_child", year)), split, charge)


def restore_family_bill(spm_unit, year, bill, minors_only):
    """The family's own bill where another family's entries set it to zero."""
    state = spm_unit.household("state_code_str", year)
    covered = np.isin(state, KEEPS_FAMILY_BILL)
    if year.start.year < 2025:
        covered = covered & ~np.isin(state, KEEPS_FAMILY_BILL_FROM_2025)
    missing = covered & (bill == 0)
    if not missing.any():
        return bill
    person = spm_unit.members
    charges = family_charges(person, year)
    if minors_only:
        charges = charges * person("is_child", year)
    return where(missing, spm_unit.sum(charges), bill)
