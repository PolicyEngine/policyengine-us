from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_left_out_for_school,
    get_wa_ssi_income_deduction,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
    get_wa_loss_keeps_grant,
    get_wa_support_and_care_deduction,
)
from policyengine_us.variables.gov.states.wa.dshs.wa_cash_grant_helpers import (
    get_wa_countable_income,
    get_wa_issued_grant,
    get_wa_tanf_or_rca_grant,
    get_wa_unrounded_grant,
)


def _spouse_didnt_apply(spm_unit, period, parameters):
    """Whether the rule for a spouse who didn't apply covers a couple.

    It is WAC 388-450-0130(2), until July 2024. For a spouse without an eligible
    immigration status, WAC 388-450-0106 and 388-450-0116 held instead. A couple
    that keeps the grant for everybody next to a business loss gets no deduction.
    """
    in_effect = parameters(period).gov.states.wa.dshs.rca.one_person_standard_for_spouse
    person = spm_unit.members
    recipient = person("wa_rca_recipient", period)
    didnt_apply = (
        (person.marital_unit.nb_persons() >= 2)
        & ~recipient
        & person("wa_tanf_immigration_status_eligible", period)
    )
    return (
        in_effect
        & (spm_unit("spm_unit_size", period.this_year) == 2)
        & (spm_unit.sum(recipient) == 1)
        & spm_unit.any(didnt_apply)
        & ~get_wa_loss_keeps_grant(spm_unit, period, parameters)
    )


def get_wa_rca_deduction_for_others(spm_unit, period, parameters):
    """What comes off the income when somebody in the unit can't get RCA.

    WAC 388-450-0105(3) and 388-450-0130(3) take off the difference between the
    standard for everybody and the standard for those who get RCA. Until July
    2024, WAC 388-450-0130(2) took off the standard for one person for a spouse
    who didn't apply. Returns the deduction and the difference.
    """
    # Like get_wa_ssi_income_deduction: an earlier month has only an entered
    # standard, so there is nothing to take off.
    if period.start < instant("2015-01-01"):
        return 0, 0
    p = parameters(period).gov.states.wa.dshs
    standard = p.tanf.payment_standard.amount
    largest = p.tanf.maximum_family_size
    person = spm_unit.members
    # Somebody who isn't in TANF's unit because of part-time school isn't in this one.
    left_out = get_wa_left_out_for_school(person, period, parameters)
    size = spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(left_out).astype(
        int
    )
    recipients = spm_unit.sum(person("wa_rca_recipient", period) & ~left_out).astype(
        int
    )
    difference = (
        standard[clip(size, 1, largest)] - standard[clip(recipients, 1, largest)]
    )
    # Next to a business loss some families keep the grant for everybody.
    keeps_grant = get_wa_loss_keeps_grant(spm_unit, period, parameters)
    difference = where(keeps_grant, 0, difference)
    couple = _spouse_didnt_apply(spm_unit, period, parameters)
    if not np.any(couple):
        return difference, difference
    # WAC 388-450-0130 didn't name support paid then, so what has come off the
    # couple's income for it goes back.
    support = get_wa_support_and_care_deduction(spm_unit, period, parameters)
    return where(couple, standard["1"] - support, difference), difference


def _countable_income(spm_unit, period, parameters):
    """Income to take off the standard for the whole unit.

    The deduction for a spouse or others who can't get RCA comes off the income
    first. The rest reduces the standard for those who get RCA.
    """
    countable_income = get_wa_countable_income(
        spm_unit,
        period,
        parameters,
        "wa_tanf_countable_income",
        "wa_tanf_student_earnings_exempt",
    )
    deduction, difference = get_wa_rca_deduction_for_others(
        spm_unit, period, parameters
    )
    # wa_tanf_payment_standard leaves out everybody with SSI. The difference
    # already takes off the people who don't get RCA, so add that part back.
    return (
        max_(countable_income - deduction, 0)
        + difference
        - get_wa_ssi_income_deduction(spm_unit, period, parameters)
    )


class wa_rca(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington Refugee Cash Assistance"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0020",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-466-0120",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0105",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0130",
        # Until July 2024: the standard for one person.
        "https://lawfilesext.leg.wa.gov/law/wsr/2024/11/24-11-019.htm",
        # Then too: the difference for a spouse without an eligible status.
        "https://lawfilesext.leg.wa.gov/law/wsr/2013/19/13-18-007.htm",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-412-0005",
        # RCA pays TANF's levels by the size of the assistance unit.
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-IV/part-400/subpart-E/section-400.66",
    )
    defined_for = "wa_rca_eligible"

    def formula(spm_unit, period, parameters):
        countable_income = _countable_income(spm_unit, period, parameters)
        return get_wa_unrounded_grant(spm_unit, period, countable_income)

    def formula_1998_09_01(spm_unit, period, parameters):
        countable_income = _countable_income(spm_unit, period, parameters)
        # The rule for a spouse who didn't apply has no deduction for support paid,
        # so nothing is missing for such a couple.
        return where(
            _spouse_didnt_apply(spm_unit, period, parameters),
            get_wa_issued_grant(spm_unit, period, parameters, countable_income),
            get_wa_tanf_or_rca_grant(spm_unit, period, parameters, countable_income),
        )
