from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    group_member_indices,
    linked_child_count,
)


def dependent_nonparents(person, year, income_year):
    # PAO-44(1). Keep earnings when ordinary or ECEAP links identify
    # a parent, even if the applicant's family size remains unresolved.
    is_child = person("is_child", year)
    age = person("age", year)
    oldest_adult = person.tax_unit.max(where(is_child, 0, age))
    # A partial input for is_parent can mask the formula for other families.
    exclude = (
        is_child
        & ~person("is_tax_unit_head", year)
        & ~person("is_tax_unit_spouse", year)
        & ~person("is_parent", year)
        & (person("own_children_in_household", year) <= 0)
        & (linked_child_count(person, year) == 0)
        & (person.marital_unit.nb_persons() == 1)
        & (oldest_adult - age >= PARENT_AGE_GAP)
    )
    # PAO-45(3) payments are reported only for an applicant's parents
    # or guardians, including a minor paying support to another household.
    exclude &= person("wa_eceap_child_support_paid", income_year) <= 0
    if income_year != year:
        exclude &= person("wa_eceap_child_support_paid", year) <= 0
    if exclude.any():
        ids = person("person_id", year)
        first = person("wa_eceap_parent_or_guardian_1_id", year)
        second = person("wa_eceap_parent_or_guardian_2_id", year)
        for member in group_member_indices(person.household):
            linked = (ids == first[member]) | (ids == second[member])
            exclude &= ~((member >= 0) & (ids != 0) & linked)
    return exclude


def eceap_countable_family_income(
    spm_unit,
    person,
    period,
    parameters,
    unrelated=False,
    application_year=None,
    family_rules=True,
):
    sources = parameters(period).gov.states.wa.dcyf.eceap.income_sources
    income = 0
    for name in sources:
        variable = person.entity.get_variable(name, check_existence=True)
        if variable.entity.is_person:
            values = add(person, period, [name])
            if name == "market_income" and family_rules:
                exclude = dependent_nonparents(
                    person, application_year or period, period
                )
                values = values - where(exclude, person("earned_income", period), 0)
            amount = spm_unit.sum(where(unrelated, 0, values))
        else:
            amount = add(spm_unit, period, [name])
        income = income + amount

    # PAO-45(4)(h): Social Security issued in a child's name is excluded.
    # Child status is is_child in the income year. A child at application was
    # a child in the year before too. For somebody who has turned 18 since,
    # supply the income-year age or is_child: absent an is_child input, an
    # omitted age defaults to 40, so that person's benefit counts
    # (PolicyEngine/policyengine-us#12304). Only a child's positive benefit is
    # excluded; a net repayment still counts, as before.
    is_child = person("is_child", period)
    if application_year is not None:
        is_child = is_child | person("is_child", application_year)
    benefit = person("social_security", period)
    child_benefit = where(is_child & ~unrelated, min_(benefit, 0), benefit)
    social_security = spm_unit.sum(where(unrelated, 0, child_benefit))
    # PAO-45(3): the input is limited to documented, court-ordered payments
    # made by parents or guardians of ECEAP applicants in the family.
    support_paid = spm_unit.sum(max_(person("wa_eceap_child_support_paid", period), 0))
    return max_(income + social_security - support_paid, 0).astype(np.float32)


class wa_eceap_family_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington ECEAP family income"
    unit = USD
    definition_period = YEAR
    # A missing unit in a partially supplied array differs from verified zero.
    default_value = -1
    documentation = (
        "An entered total covers the whole SPM unit, including applicants "
        "with named parents, and uses the unit size. Nonzero prior income "
        "details supersede its prior total only for a named family that isn't "
        "the whole unit. "
        "Verified application cents take precedence over yearly totals. "
        "Calendar-year ordinary countable income of the SPM family. Omit "
        "a minor's earnings only when an adult on the same return is at least "
        "12 years older, the minor files as neither head nor spouse, lives in "
        "a one-person marital unit and has no parent or guardian marker. Exclude "
        "Social Security issued in a child's name, using is_child (age under "
        "18) in the income year, and deduct positive qualifying support paid, "
        "with income floored at zero. SSI remains countable. A directly "
        "supplied amount is treated as verified countable income. The family "
        "may have lived in another state in its income year. From July 2024 "
        "the ordinary monthly assessment excludes unrelated placements."
    )
    reference = (
        # PDF pages 44-45.
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        "https://www.dcyf.wa.gov/sites/default/files/forms/05-006.pdf#page=8",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=49",
    )

    def formula(spm_unit, period, parameters):
        return eceap_countable_family_income(
            spm_unit, spm_unit.members, period, parameters
        )
