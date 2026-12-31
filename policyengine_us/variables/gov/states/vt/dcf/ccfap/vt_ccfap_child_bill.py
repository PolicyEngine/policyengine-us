from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def reports_childcare_charge(person, year):
    """Whether the household entered this person's charge, 0 for free care included.

    When any family itemizes, Core fills omitted charges with -0.0.
    """
    charge = "pre_subsidy_childcare_expenses"
    return has_input_for_period(person.simulation, charge, year) & ~np.signbit(
        person(charge, year)
    )


def itemizes_childcare_charges(spm_unit, year):
    """Whether the SPM unit reports a positive charge for any one member."""
    person = spm_unit.members
    charge = person("pre_subsidy_childcare_expenses", year)
    return spm_unit.any(reports_childcare_charge(person, year) & (charge > 0))


def restore_vt_pooled_bill(spm_unit, year, bill, minors_only):
    """Vermont's unit bill, for a unit that enters no positive charge of its own.

    Once anyone in the simulation enters a charge, Core stops splitting every
    unit's bill among its children, and the charges it adds up come to zero.
    vt_ccfap_child_bill still splits it, so the bill counts here too. That
    variable can also give a share to an 18-year-old in care whom
    shares_childcare_bill leaves out.
    """
    person = spm_unit.members
    charge = "pre_subsidy_childcare_expenses"
    if minors_only and not has_input_for_period(person.simulation, charge, year):
        return bill
    unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
    reports_charge = reports_childcare_charge(person, year)
    if minors_only:
        shares_bill = person("shares_childcare_bill", year) & person("is_child", year)
    else:
        shares_bill = add(person, year, ["vt_ccfap_child_bill"]) > 0
    pooled = (unit_bill > 0) & ~itemizes_childcare_charges(spm_unit, year)
    return where(pooled, unit_bill * spm_unit.any(shares_bill & ~reports_charge), bill)


class vt_ccfap_child_bill(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Monthly bill for the person's child care for Vermont CCFAP"
    documentation = (
        "The person's own charge or, when no one in the SPM unit has a positive "
        "charge of their own, an equal share of the unit's bill. The children "
        "with a care schedule or an after-school bill split the unit's bill. "
        "When no child young enough for CCFAP has a schedule, the members in "
        "shares_childcare_bill split it. A child in reported free care takes no "
        "share. If that leaves no one, the bill goes to the other children CCFAP "
        "covers."
    )
    reference = "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=13"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dcf.ccfap
        spm_unit = person.spm_unit
        year = period.this_year
        # Bill allocation describes attendance even when assets prevent payment.
        eligible_child = person("vt_ccfap_child_before_assets", period) | person(
            "vt_ccfap_eligible_child", period
        )
        child_attends = person("vt_ccfap_has_care_schedule", period)
        # A schedule for anyone 13 or older whom the program doesn't cover, such as
        # a parent under 18, says nothing about which covered child attends. Nor
        # does a schedule for a child in reported free care say who runs up the
        # bill.
        age = person("age_in_month", period)
        minor = age < 18
        young_enough = (age < p.age_threshold.base) | eligible_child
        # Only a positive charge in this unit displaces its pooled bill. A
        # separate after-school bill shows that its child shares the pooled bill.
        charges = person("pre_subsidy_childcare_expenses", year)
        reports_charge = reports_childcare_charge(person, year)
        itemizes = itemizes_childcare_charges(spm_unit, year)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        split_bill = (unit_bill > 0) & ~itemizes
        after_school = person("after_school_expenses", year) > 0
        unit_has_schedule = spm_unit.any(child_attends & young_enough & ~reports_charge)
        shares_bill = (
            where(
                unit_has_schedule,
                child_attends | (after_school & minor),
                person("shares_childcare_bill", year),
            )
            & ~reports_charge
        )
        # shares_childcare_bill passes over a covered 18-year-old whenever the
        # unit has someone under 18, even one in reported free care.
        minor_in_free_care = spm_unit.any(minor & reports_charge)
        no_sharer = ~spm_unit.any(shares_bill) & minor_in_free_care
        shares_bill = shares_bill | (no_sharer & eligible_child & ~reports_charge)
        per_child = unit_bill / max_(spm_unit.sum(shares_bill), 1)
        annual_bill = where(split_bill, per_child * shares_bill, charges)
        return annual_bill / MONTHS_IN_YEAR
