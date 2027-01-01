from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.vt.dcf.reach_up.income.vt_reach_up_student import (
    entered as has_own_entry,
)


class md_tca_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA countable unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=ghu&section=5-310&enactments=false",
        "https://dhs.maryland.gov/documents/FIA/Action%20Transmittals-AT%20-%20Information%20Memo-IM/AT-IM2019/19-19-AT-CHILD%20SUPPORT%20PASS-THROUGH%20INITIATIVE.pdf",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.06.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.07.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0903%20Unearned%20Income%2011.22.doc",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.13.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0907%20Income%20Calculation%20of%20Ineligible%20Member%20rev%2011.22.doc",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        gross = person("tanf_gross_unearned_income", period)
        children = spm_unit.sum(tca_child(person, period))
        support = min_(person("child_support_received", period), max_(gross, 0))
        return spm_unit.sum(gross) - disregard(
            children, spm_unit.sum(support), period, parameters
        )

    def formula_2022_11(spm_unit, period, parameters):
        on_ssi = spm_unit.members("ssi", period) > 0
        return countable_unearned(spm_unit, period, parameters, on_ssi, on_ssi)

    def formula_2022_12_01(spm_unit, period, parameters):
        on_ssi = spm_unit.members("ssi", period) > 0
        status = spm_unit.members("immigration_status", period.this_year)
        outside = on_ssi | (status == status.possible_values.UNDOCUMENTED)
        return countable_unearned(spm_unit, period, parameters, on_ssi, outside)


def countable_unearned(spm_unit, period, parameters, on_ssi, outside):
    # COMAR .06 C(12) and Manual 907.2 B exclude the SSI recipient's
    # own income. Attribute an SSI parent's receipts to the unit only
    # when no child at home is outside it.
    person = spm_unit.members
    # Pregnancy can confer eligibility without adding a child to the allowance.
    p = parameters(period).gov.states.md.tca.income
    year = period.this_year
    # Full-time status for someone else can mask a pupil's school attendance.
    student = person("is_in_secondary_school", year) & (
        person("age", year) < p.child_student_age_limit
    )
    child = (
        (person("is_child", year) | student)
        & ~person("is_tax_unit_head_or_spouse", year)
        & ~person("md_tca_excluded_adult_child", period)
    )
    children = spm_unit.sum(child & ~outside)
    ambiguous = spm_unit.any(child & outside)
    own, adult_support, child_support = monthly_unearned(person, period, parameters)
    for_self = person("md_tca_support_for_self", period.this_year)
    counted = where(on_ssi & (for_self | spm_unit.project(ambiguous)), 0, adult_support)
    gross = spm_unit.sum(where(on_ssi, 0, own) + counted)
    # An undocumented child's own support stays in the prorated income.
    support = spm_unit.sum(counted + child_support * ~outside)
    return gross - disregard(children, support, period, parameters)


def child_by_age_or_school(person, year, p):
    # Expected graduation during the year the student turns 19 is unknown.
    # A pupil without an entry for full-time school counts as full time. An
    # entry for somebody else makes is_full_time_student false for that pupil.
    full_time = person("is_full_time_student", year) | ~has_own_entry(
        person, "is_full_time_student", year
    )
    student = (
        person("is_in_secondary_school", year)
        & full_time
        & (person("age", year) < p.child_student_age_limit)
    )
    return person("is_child", year) | student


def tca_child(person, period):
    return person("is_person_demographic_tanf_eligible", period) & ~person(
        "is_tax_unit_head_or_spouse", period.this_year
    )


def disregard(children, support, period, parameters):
    p = parameters(period).gov.states.md.tca.income.child_support_disregard
    limit = max_(p.amount.calc(children), p.share * support)
    return where(children > 0, min_(max_(support, 0), limit), 0)


def annual_cents(amount):
    # Restore whole cents only if they round-trip to the stored value.
    value = amount.astype(np.float64)
    cents = np.round(value * 100)
    return where((cents / 100).astype(amount.dtype) == amount, cents, value * 100)


def monthly_unearned(person, period, parameters):
    year = period.this_year
    child = person("is_child", year) & ~person("is_tax_unit_head_or_spouse", year)
    divisor = 100 * MONTHS_IN_YEAR
    support = np.trunc(annual_cents(person("child_support_received", year)) / divisor)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        # Manual 903.3 converts each benefit to monthly whole dollars.
        total += np.trunc(annual_cents(person(source, year)) / divisor)
    gross = "tanf_gross_unearned_income"
    if has_input_for_period(person.simulation, gross, period):
        # Zero may be padding for another family. Honor it only if this
        # person reports a nonzero total in another month of the year.
        entered = person(gross, period).astype(np.float64)
        reported = entered != 0
        for month in year.get_subperiods(MONTH):
            if month != period and has_input_for_period(
                person.simulation, gross, month
            ):
                reported |= person(gross, month) != 0
        total = where(reported, np.trunc(entered), total)
        support = where(reported, max_(0, min_(support, total)), support)
    include = ~person("md_tca_excluded_adult_child", period)
    total = where(include, total, 0)
    support = where(include, support, 0)
    adult_support = support * ~child
    return total - adult_support, adult_support, support * child
