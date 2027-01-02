from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.eap.cooling.va_eap_cooling_balance import (
    va_eap_cooling_bill,
)
from policyengine_us.variables.gov.states.va.dss.eap.va_eap_countable_income import (
    va_eap_income_after_deductions,
)
from policyengine_us.variables.gov.states.va.dss.eap.va_eap_disabled import (
    va_eap_cooling_months,
    va_eap_disability_test,
    va_eap_ssi,
)
from policyengine_us.variables.gov.states.va.dss.eap.va_eap_vulnerability_points import (
    va_eap_vulnerability_score,
)
from policyengine_us.variables.gov.states.va.dss.eap.va_eap_income_eligible import (
    va_eap_income_test,
)


def _wage_records(spm_unit, period, parameters, months):
    person = spm_unit.members
    wages = [person("va_eap_cooling_wages", month.offset(-1)) for month in months]
    # A zero is an affirmative report. Never pool months across workers.
    reported = np.asarray(wages) >= 0
    adult = (
        person("age", period)
        >= parameters(period).gov.states.va.dss.eap.income.child_earnings_age_limit
    )
    provided = adult & reported.any(axis=0)
    required = provided | (adult & (person("employment_income", period) > 0))
    complete = spm_unit.any(provided) & ~spm_unit.any(required & ~reported.all(axis=0))
    return complete, wages


def _passes(spm_unit, period, parameters, month, **income_basis):
    """The income and vulnerability tests of an application in that month."""
    person = spm_unit.members
    receives_ssi = va_eap_ssi(person, month)
    # Winter disability, deductions and points can change by summer.
    disabled = va_eap_disability_test(person, month)
    income = va_eap_income_after_deductions(
        spm_unit, period, parameters, disabled, **income_basis
    )
    limit = spm_unit("va_eap_cooling_income_limit", period)
    # Manual J.3.c: "at least one vulnerable person (a person who is age 60 or
    # older, under age 6 or disabled)". Each of these conditions scores
    # positive vulnerability points.
    points = va_eap_vulnerability_score(spm_unit, period, parameters, disabled)
    return va_eap_income_test(spm_unit, income, limit, receives_ssi) & (points > 0)


class va_eap_cooling_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Eligible for Virginia EAP cooling assistance electric bill payment"
    documentation = (
        "Manual A.9 and J.3–4 allow repeat applications June 15 through August 15. "
        "With complete May through July gross wages, C.5.a uses the preceding "
        "month's pay and SSI with that application's B.6.c deductions and "
        "vulnerability. Other annual sources remain estimates. A positive balance "
        "supports August. With neither a complete wage record nor a bill "
        "report, retain the June and July annual income proxy and prior-month "
        "test, including the existing June exception. J.7.g excludes paid accounts."
    )
    reference = (
        # PDF page 15 (application period)
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=15",
        # PDF page 37 (income of the month before the application)
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=37",
        # PDF pages 120-122, 127-128
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=120",
        # PDF pages 11-12
        "https://liheapch.acf.gov/docs/2026/state-plans/VA_Plan_2026.pdf#page=11",
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter680/section63/",
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter680/section10/",
    )
    defined_for = StateCode.VA

    def formula(spm_unit, period, parameters):
        # Manual J.3.a applies the Chapter B.6-8 income and citizenship
        # criteria; no heating fuel is required.
        has_eligible_member = spm_unit("va_eap_household_size", period) > 0
        # Manual J.4: "A household may apply more than one time", for example
        # "in June and for an electric payment in August". The year's income
        # stands in for the month's, with June's deductions or July's.
        june, july = va_eap_cooling_months(period)
        bill, outstanding = va_eap_cooling_bill(spm_unit, period)
        by_year = _passes(spm_unit, period, parameters, june) | _passes(
            spm_unit, period, parameters, july
        )
        # The year's income spreads new SSI over twelve months and has no whole
        # dollars. So one application month has to pass by itself, too. Manual
        # C.5.a.1 counts "regular income received in the calendar month prior to
        # the month of application".
        by_month = spm_unit.filled_array(False)
        for month in (june, july, july.offset(1)):
            by_month = by_month | _passes(
                spm_unit, period, parameters, month, income_month=month.offset(-1)
            )
        # A household that passes in June on the amounts as stored needs no more.
        passes_in_june = _passes(spm_unit, period, parameters, june, as_stored=True)
        eligible_in_window = passes_in_june | (by_year & by_month)
        if outstanding.any():
            august = july.offset(1)
            eligible_in_window |= outstanding & _passes(
                spm_unit, period, parameters, august, income_month=july
            )
        # The repository dates the C.5.a income sources to May 2025.
        if period.start.year >= 2025:
            months = (june, july, july.offset(1))
            complete, wages = _wage_records(spm_unit, period, parameters, months)
            if complete.any():
                passes = spm_unit.filled_array(False)
                for month, pay in zip(months, wages):
                    qualifies = _passes(
                        spm_unit,
                        period,
                        parameters,
                        month,
                        income_month=month.offset(-1),
                        monthly_wages=pay,
                    )
                    if month == months[-1]:
                        qualifies &= outstanding
                    passes |= qualifies
                eligible_in_window = where(complete, passes, eligible_in_window)
        # Manual J.3.f.1: households without a regular cooling expense
        # (living arrangements B and F) receive equipment only. Plan 3.3:
        # subsidized households whose cooling is in rent are not eligible.
        # Renters whose cooling is in an unsubsidized rent (living
        # arrangement E) have no separate cooling expense here and are not
        # modeled. A subsidized household whose heat is in its rent but which
        # pays a separate cooling cost is eligible, following manual J.3.a
        # (Chapter B sections 6-8 only) and plan 3.3; candidate
        # us-va:eap-cooling-subsidized-heat-in-rent.
        has_cooling_expense = spm_unit("has_cooling_expense", period)
        # Manual J.7.g: the application is denied "If the current balance is
        # zero". "The LDSS will not process any payments for $0.99 or less."
        # Use the same cents as the payment calculation.
        p = parameters(period).gov.states.va.dss.eap.cooling
        has_electric_bill = bill > p.small_bill_limit
        # Manual J.3.f.2: shelter residents and homeless households receive
        # only a security deposit.
        homeless = spm_unit.household("is_homeless", period)
        return (
            has_eligible_member
            & eligible_in_window
            & has_cooling_expense
            & has_electric_bill
            & ~homeless
        )
