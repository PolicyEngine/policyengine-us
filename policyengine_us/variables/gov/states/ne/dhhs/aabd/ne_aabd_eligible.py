from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
    _ssi_couple_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_age_reached,
    ssi_payment_deferred,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_living_arrangement import (
    NEAABDLivingArrangement,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd._budget import (
    liquid_cents,
    resources,
    cents,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd._essential import extra_resources
from policyengine_us.variables.gov.states.ne.dhhs.aabd._spouse import separate_budget
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_countable_income import (
    annual_countable_cents,
    earnings,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_standard_of_need import (
    annual_need_cents,
)


def ssi_receipt(person, period):
    # The SSI budgeting route uses reported or computed
    # SSI receipt.
    return (person("ssi", period) > 0) | person("receives_ssi", period)


def ssi_budget(person, period, parameters):
    receipt = ssi_receipt(person, period)
    # A float32 sum just above the federal limit can wrongly suppress
    # computed SSI. Recover the state route for an otherwise payable single.
    year = period.this_year
    federal = parameters(period).gov.ssa.ssi
    limit = federal.eligibility.resources.limit.individual
    raw = person("ssi_countable_resources", year)
    boundary = (raw > limit) & (
        liquid_cents(person, year, parameters) <= np.floor(limit * 100)
    )
    if not np.any(boundary) or federal.abolish_ssi:
        return receipt
    status = person("immigration_status", year)
    return receipt | (
        boundary
        & (_ssi_spouse_index(person, year) < 0)
        & (person("ssi_resources_deemed_from_ineligible_parent", period) == 0)
        & person("is_ssi_aged_blind_disabled", year)
        & ssi_age_reached(person, period, parameters)
        & (
            (status == status.possible_values.CITIZEN)
            | person("is_ssi_qualified_noncitizen", year)
        )
        & person("takes_up_ssi_if_eligible", year)
        & (
            person("ssi_countable_income_monthly", period)
            < person("ssi_amount_if_eligible", period)
        )
    )


def _ne_aabd_meets_non_ssi_conditions(person, period, parameters):
    year = period.this_year
    return (
        person("is_ssi_aged_blind_disabled", year)
        # 469 NAC 2-005.01(A): the aged qualify at 65, in the month they reach it.
        & ssi_age_reached(person, period, parameters)
        & person("is_citizen_or_legal_immigrant", year)
        & (~person("is_incarcerated", period) | person("ne_aabd_hospitalized", period))
        & ~separate_budget(person, period)
        & (
            (period.start.date.isoformat() >= "2022-06-06")
            | (earnings(person, period) == 0)
        )
    )


def _ssi_payable(person, period, parameters, spouse):
    # 469 NAC 2-010.01(B)(vi)(3), first full month after June 6, 2022.
    payable = person("ssi_if_takes_up", period) > 0
    year = period.this_year
    if (
        period.start.date.isoformat() < "2022-07-01"
        or parameters(period).gov.ssa.ssi.abolish_ssi
        or has_input_for_period(person.simulation, "ssi_if_takes_up", period)
        or has_input_for_period(person.simulation, "ssi_if_takes_up", year)
        or has_input_for_period(
            person.simulation, "ssi_countable_income_monthly", period
        )
        or has_input_for_period(person.simulation, "ssi_countable_income", year)
    ):
        return payable

    wages = person("ne_aabd_monthly_earnings", period)
    reported = (wages >= 0) & (spouse < 0) & person("is_ssi_aged", year)
    if not np.any(reported):
        return payable

    # Only replace the annual average when the federal budget is wages alone.
    wages_only = (
        reported
        & person("is_ssi_eligible", period)
        # An age-based claim is first paid the month after a person reaches 65.
        & np.logical_not(ssi_payment_deferred(person, period, parameters))
        & (person("ssi_earned_income", year) == person("employment_income", year))
        & (person("ssi_marital_unearned_income", period) == 0)
        & (person("ne_aabd_monthly_unearned_income", period) <= 0)
        & (person("ssi_in_kind_support_and_maintenance_monthly", period) == 0)
        & (
            person("ssi_unearned_income_deemed_from_ineligible_parent_monthly", period)
            == 0
        )
        & (person("ssi_income_deemed_from_ineligible_spouse_monthly", period) == 0)
        & (
            person("ssi_blind_or_disabled_working_student_exclusion_monthly", period)
            == 0
        )
    )
    countable = _apply_ssi_exclusions_monthly(wages, 0, parameters, period)
    return where(
        wages_only, countable < person("ssi_amount_if_eligible", period), payable
    )


def _state_entries_complete(person, period, parameters, spouse, spouse_row):
    # 469 NAC ch. 2, pp. 38-39. A pending claim satisfies the filing rule.
    year = period.this_year
    filed = ~_ssi_payable(person, period, parameters, spouse) | person(
        "ne_aabd_ssi_application_pending", period
    )
    joint = person("ne_aabd_couple_rate_applies", period)
    status = person("immigration_status", year)
    needs_amount = (person("age", year) < 18) | (
        status == status.possible_values.LEGAL_PERMANENT_RESIDENT
    )
    outside = (spouse >= 0) & ~joint
    if np.any(outside):
        # The unavailable spouse disregard schedule prevents inferring the
        # countable share from gross wages or other non-SSI income.
        income = (
            (person("ssi_unearned_income", year) != 0)
            | (person("market_income", year) != 0)
            | (person("employment_income", year) != 0)
            | (person("ssi_earned_income", year) != 0)
            | (earnings(person, period) != 0)
            | (person("ne_aabd_monthly_unearned_income", period) > 0)
        )
        needs_amount |= outside & income[spouse_row]
    complete = filed & (
        ~needs_amount | (person("ne_aabd_monthly_unearned_income", period) >= 0)
    )
    return where(joint, _ssi_couple_total(person, year, complete) == 2, complete)


class ne_aabd_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Nebraska Aid to the Aged, Blind, or Disabled"
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=1",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=26",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=39",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=6",
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=126",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ne.pdf#page=1",
    )

    def formula(person, period):
        return ssi_receipt(person, period)

    def formula_2021_01_01(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.aabd.resource_limit
        year = period.this_year
        balances = cents(resources(person, period, parameters))
        spouse = _ssi_spouse_index(person, year)
        spouse_row = np.maximum(spouse, 0)
        arrangement = person("ne_aabd_living_arrangement", period)
        receives_waiver = arrangement == NEAABDLivingArrangement.ASSISTED_LIVING_WAIVER
        pools_resources = (spouse >= 0) & ~(
            receives_waiver | receives_waiver[spouse_row]
        )
        count, extra, increment = extra_resources(person, period, parameters)
        available = (
            balances + where(pools_resources, balances[spouse_row], 0) + cents(extra)
        )
        size = 1 + pools_resources.astype(int) + count
        limit = where(size > 1, p.couple, p.individual) + max_(0, size - 2) * increment
        meets_resource_test = available <= np.floor(limit * 100)

        candidate = _ne_aabd_meets_non_ssi_conditions(
            person, period, parameters
        ) & _state_entries_complete(person, period, parameters, spouse, spouse_row)
        need = annual_need_cents(person, period, parameters)
        income = annual_countable_cents(person, period, parameters)
        # Half-counted earnings and a couple split can leave quarter cents.
        below_need = income < need
        return meets_resource_test & (
            ssi_budget(person, period, parameters) | (candidate & below_need)
        )
