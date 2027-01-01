"""SSI figures a state supplement reads for a child on the combined-coverage rate.

SSA pays a child who is limited to $30 only because of private insurance the
state supplement "that would apply to them if they were not subject to the
$30 payment limit" (POMS SI 00520.011 C.6 and F.4). This is for supplements
that SSA pays. A state that pays its own follows its own rule and reads the
actual SSI figures.
"""

from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import temporary_override_branch

COMBINED_COVERAGE = "ssi_medical_facility_rate_due_to_combined_coverage"
PARENTS_INCOME = "ssi_unearned_income_deemed_from_ineligible_parent_monthly"


def supplement_ignores_limit(person, period):
    """Children whose state supplement is worked out without the $30 limit.

    F.4 does so for private medical facilities. In a public one these children
    get a supplement only where the state has a rate that includes them, so
    they keep the federal arrangement.
    """
    return person(COMBINED_COVERAGE, period) & ~person(
        "ssi_in_public_institution_full_month", period
    )


def in_medicaid_facility(person, period):
    """People in a medical facility where Medicaid pays most of the care.

    SSA's federal code D also holds children whose $30 rate depends on private
    insurance. A state's rate for Medicaid facilities doesn't include them,
    in a private facility or a public one (F.4 and its note).
    """
    arrangement = person("ssi_federal_living_arrangement", period)
    return (
        arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
    ) & ~person(COMBINED_COVERAGE, period)


def before_combined_limit(person, period, name):
    """A monthly SSI variable as it would be without the $30 limit.

    A branch without the limit gives these children's values, so their rate
    and in-kind support follow the usual rules. Their parents' income stays
    out: 20 CFR 416.1165(g)(6) doesn't deem it in these months, 416.2025(b)
    counts income for the supplement as for SSI, and F.4 codes the child as in
    an own household (FLA-A), not a parent's. Everyone else keeps their own
    value.
    """
    value = person(name, period)
    exempt = supplement_ignores_limit(person, period)
    if not exempt.any():
        return value
    # The branch is removed after use, so a later input change is never missed.
    with temporary_override_branch(
        person.simulation,
        f"ssi_before_combined_limit_{period}",
        period,
        {
            COMBINED_COVERAGE: person(COMBINED_COVERAGE, period) & ~exempt,
            PARENTS_INCOME: person(PARENTS_INCOME, period),
        },
    ) as branch:
        return where(exempt, branch.person(name, period), value)
