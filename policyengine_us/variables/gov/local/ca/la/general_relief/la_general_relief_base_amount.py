from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.la.general_relief.eligibility.immigration.la_general_relief_immigration_status_eligible_person import (
    admitted_status,
)
from policyengine_us.variables.gov.local.ca.la.general_relief.eligibility.la_general_relief_spouse_case import (
    CASES_START,
    SCHEDULE_START,
    receives_other_cash_aid,
    spouse_members,
)
from policyengine_us.variables.gov.local.ca.la.general_relief.la_general_relief_gross_income import (
    annual_income,
    income_members,
    dollars,
    yearly_cash,
)
from policyengine_us.variables.gov.local.ca.la.general_relief.la_general_relief_net_income import (
    annual_earnings,
    withholding,
    spouse_excess,
)
from policyengine_us.variables.gov.local.ca.la.general_relief.eligibility.net_income.la_general_relief_net_income_limit import (
    earnings_exemption,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)


EARNINGS = (
    "irs_employment_income",
    "self_employment_income",
    "sstb_self_employment_income",
)


def separate_cases(spm_unit, month, parameters):
    person = spm_unit.members
    year = month.this_year
    p = parameters(month).gov.local.ca.la.general_relief
    couple_case = spm_unit("la_general_relief_spouse_case", month)
    _, pair, eligible = spouse_members(spm_unit, month)
    dependent = person("is_tax_unit_dependent", year)
    age = person("age", year)
    # GR 44-203 keeps full-time secondary pupils aged 18 with their parents.
    pupil = (
        (age < 19)
        & person("is_in_secondary_school", year)
        & person("is_full_time_student", year)
    )
    child = dependent & ((age < 18) | pupil)
    # Other adult dependents have separate cases under GR 44-203.
    adult_dependent = (
        dependent
        & ~child
        & admitted_status(person, year)
        & ~receives_other_cash_aid(person, month)
    )
    # GR 40-106.5 directs both parents to CalWORKs even on separate returns.
    with_child = eligible & person.tax_unit.any(child)
    with_child |= person.marital_unit.any(with_child)
    with_child |= is_parent_of_child_in_spm_unit(person, year, child)
    claims = (eligible | adult_dependent) & ~with_child
    other = yearly_cash(person, year, p.other_income_sources)
    unearned = annual_income(person, year, parameters, ("ssi", "tanf", *EARNINGS))
    _, responsible = income_members(spm_unit, month)
    assigned, _, _ = withholding(spm_unit, year, annual_earnings(person, year))
    excess = spouse_excess(
        spm_unit,
        month,
        parameters,
        annual_income(person, year, parameters) + other,
        assigned,
        responsible,
    )
    # GR 44-203: only spouses share a budget. The existing couple
    # reduction already includes the original unearned income sources.
    couple = pair & spm_unit.project(couple_case)
    own = (unearned + other) / 12 + (pair & eligible) * spm_unit.project(excess)
    separate = spm_unit.sum((claims & ~couple) * max_(p.amount.single - own, 0))
    couple_claims = spm_unit.any(claims & couple)
    couple_other = spm_unit.sum(couple * other) / 12
    # With multiple couples the existing grant cannot be attributed.
    known = ~couple_case | spm_unit.any(couple)
    return couple_claims, couple_other, separate, known


class la_general_relief_base_amount(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Los Angeles County General Relief base amount"
    definition_period = MONTH
    defined_for = "la_general_relief_eligible"
    reference = (
        "https://drive.google.com/file/d/1Oc7UuRFxJj-eDwTeox92PtmRVGnG9RjW/view?usp=sharing",
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/gr/issuance/aid-payments.html",
        "https://file.lacounty.gov/SDSInter/dpss/1147880_intake-packet-gr-english.pdf#page=7",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.ca.la.general_relief
        spouse_case = spm_unit("la_general_relief_spouse_case", period)
        base_amount = where(spouse_case, p.amount.married, p.amount.single)
        # The base amount phases out for recipients
        net_income = spm_unit("la_general_relief_net_income", period)
        excess_net_income = max_(net_income - p.phase_out.start, 0)
        phase_out_width = p.phase_out.max - p.phase_out.start
        reduction_percent = min_(excess_net_income / phase_out_width, 1)
        recipient = spm_unit("la_general_relief_recipient", period)
        if period.start.date < SCHEDULE_START:
            reduction = recipient * where(
                spouse_case,
                max_(net_income - earnings_exemption(spm_unit, period, parameters), 0),
                base_amount * reduction_percent,
            )
            return max_(base_amount - reduction, 0)
        # GR 44-101 and County Code 2.102.100(A), (I) also apply at intake.
        year = period.this_year
        person = spm_unit.members
        _, responsible = income_members(spm_unit, period)
        assigned, _, _ = withholding(spm_unit, year, annual_earnings(person, year))
        excess = spouse_excess(
            spm_unit,
            period,
            parameters,
            annual_income(person, year, parameters),
            assigned,
            responsible,
        )
        monthly = dollars(spm_unit("la_general_relief_net_income", year)) / 12
        # GR 44-101: an unaided spouse's income above that spouse's own budget
        # comes off in full. A recipient's own income follows the phase-out.
        charge = min_(monthly, excess)
        own_excess = max_(monthly - charge - p.phase_out.start, 0)
        own_percent = min_(own_excess / phase_out_width, 1)
        reduction = where(
            spouse_case,
            max_(monthly - earnings_exemption(spm_unit, period, parameters), 0),
            charge + recipient * base_amount * own_percent,
        )
        grant = max_(base_amount - reduction, 0)
        if period.start.date < CASES_START:
            return grant
        couple_claims, couple_other, separate, known = separate_cases(
            spm_unit, period, parameters
        )
        own_cases = (
            couple_claims * max_(base_amount - reduction - couple_other, 0) + separate
        )
        in_la = spm_unit.household("in_la", period)
        return where(known & in_la, min_(grant, own_cases), grant)
