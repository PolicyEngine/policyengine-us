from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_blind_or_disabled_working_student_exclusion_monthly import (
    state_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
    supplied_budget_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._ssi_monthly_spousal_deeming import (
    ssi_spouse_deemed_income,
    ssi_spouse_deemed_earned_income,
    ssi_spouse_deemed_unearned_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
    _ssi_spouse_index,
    ssi_abd_couple,
)
from policyengine_us.variables.gov.states.ky.dcbs.ssp.ky_ssp_earned_income_deemed_from_ineligible_spouse import (
    _ky_ssp_spouse_deemed_earned_income,
)


class ky_ssp_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Kentucky SSP countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        # 921 KAR 2:015 §8(8): "The SSI twenty (20) dollar general exclusion
        # shall not be an allowable deduction from income."
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
        # OMVOLV MS 2300: "The $20 general exclusion from unearned income and
        # deductions for medical expenses are not allowed in State
        # Supplementation."
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=5",
    )

    def formula(person, period, parameters):
        # Kentucky applies the $65 and half-earnings exclusions to its own
        # earnings under 921 KAR 2:015 §8. It skips the $20 general exclusion.
        student_exclusion = state_student_exclusion(
            person,
            period,
            parameters,
            lambda month: person("ky_ssp_earned_income", month),
        )
        # SI 00820.510 E.2: one exclusion comes off the couple's combined earnings.
        couple = person("ssi_couple_computation_applies", period)
        spouse = np.maximum(_ssi_spouse_index(person, period.this_year), 0)
        budget_exclusion = student_exclusion + where(
            couple, student_exclusion[spouse], 0
        )
        earned = max_(
            _ssi_couple_income(person, period, "ky_ssp_earned_income")
            - budget_exclusion,
            0,
        )
        unearned = (
            person("ssi_marital_unearned_income", period)
            + person(
                "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
            )
            + person("ssi_in_kind_support_and_maintenance_monthly", period)
        )
        p = parameters(period).gov.ssa.ssi.income.exclusions
        countable_earned = max_(earned - p.earned, 0) * (1 - p.earned_share)
        personal_countable = unearned + countable_earned

        year = period.this_year
        is_eligible_individual = person("is_ssi_eligible_individual", year)
        spousal_deemed = _ky_ssp_spouse_deemed_income(
            person, period, parameters, is_eligible_individual, student_exclusion
        )

        # NOTE: ssi_countable_income now zeroes only people who are not aged,
        # blind or disabled. This keeps SSI's eligibility gate, which changes
        # nothing because KY SSP requires is_ssi_eligible.
        is_eligible = is_eligible_individual | person("is_ssi_eligible_spouse", year)
        return where(
            ~is_eligible,
            0,
            where(
                couple,
                personal_countable / 2,
                personal_countable + spousal_deemed,
            ),
        )


def _ky_ssp_spouse_deemed_income(
    person, period, parameters, is_eligible_individual, student_exclusion
):
    supplied = supplied_budget_value(
        person,
        period,
        "ssi_income_deemed_from_ineligible_spouse_monthly",
        "ssi_income_deemed_from_ineligible_spouse",
    )
    if supplied is not None:
        return supplied

    # Apply the monthly SSI deeming steps to both spouses' Kentucky
    # earnings. Section 8(6) combines earnings before the earned disregard.
    supplied_earned = annual_input(
        person, period, "ky_ssp_earned_income_deemed_from_ineligible_spouse"
    )
    spouse_earned = (
        _ky_ssp_spouse_deemed_earned_income(person, period, parameters)
        if supplied_earned is None
        else supplied_earned / MONTHS_IN_YEAR
    )
    spouse_unearned = person(
        "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", period
    )
    deeming_applies = supplied_budget_value(
        person, period, "is_ssi_spousal_deeming_applies_monthly"
    )
    if deeming_applies is None:
        deeming_applies = annual_input(person, period, "is_ssi_spousal_deeming_applies")
    if deeming_applies is None:
        # As in SSI, no spouse's income counts in a month at the $30 facility
        # rate (20 CFR 416.1163(f)(5)), or while a facility separates two aged,
        # blind or disabled spouses (416.1160(a)(1), 416.414(b)(3)).
        arrangement = person("ssi_federal_living_arrangement", period)
        deeming_applies = (
            person("is_ssi_aged_blind_disabled", period)
            & (arrangement != arrangement.possible_values.MEDICAL_TREATMENT_FACILITY)
            & ~ssi_abd_couple(person, period, separated=True)
        )
    # §8(3)-(6) conserves income after the joint disregard, also where the
    # deeming decision is supplied.
    reserve = parameters(period).gov.ssa.ssi.amount.individual / 2
    children = person("ssi_spousal_deeming_child_allocations", period)
    if np.any(children):
        # Child allocations already reflect the children's own income.
        # Rebuild gross amounts before allocations for this budget only.
        if (
            supplied_earned is None
            and supplied_budget_value(
                person,
                period,
                "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
                "ssi_earned_income_deemed_from_ineligible_spouse",
            )
            is None
        ):
            spouse_earned = ssi_spouse_deemed_earned_income(
                person,
                period,
                parameters,
                earned_income=person("ky_ssp_earned_income", period),
                allocations=0,
            )
        if (
            supplied_budget_value(
                person,
                period,
                "ssi_unearned_income_deemed_from_ineligible_spouse_monthly",
                "ssi_unearned_income_deemed_from_ineligible_spouse",
            )
            is None
        ):
            spouse_unearned = ssi_spouse_deemed_unearned_income(
                person, period, allocations=0
            )
        reserve = reserve + children
    contribution = ssi_spouse_deemed_income(
        person,
        period,
        parameters,
        # As in SSI, the claimant's own student wages stay out of both budgets.
        individual_earned=max_(
            0,
            person("ky_ssp_earned_income", period) - student_exclusion,
        ),
        spouse_earned=spouse_earned,
        spouse_unearned=spouse_unearned,
        deeming_applies=deeming_applies & is_eligible_individual,
        general_exclusion=0,
    )
    return max_(0, contribution - reserve)
