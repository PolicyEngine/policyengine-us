from policyengine_us.model_api import *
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


def _entered_or(entity, name, period, calculated):
    """An entered result, where there is one, instead of the calculated one."""
    if not has_input_for_period(entity.simulation, name, period):
        return calculated
    # Whoever left the entry out reads as zero.
    entered = entity(name, period)
    return where(entered > 0, entered, calculated)


class va_eap_cooling_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Eligible for Virginia EAP cooling assistance electric bill payment"
    documentation = "Virginia takes applications from June 15 to August 15, and a household may apply more than once. SSI in June, July or August counts. All tests must pass in the same month."
    reference = (
        # PDF page 15 (application period)
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=15",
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
        limit = spm_unit("va_eap_cooling_income_limit", period)
        person = spm_unit.members
        # Manual J.4: "A household may apply more than one time", for example
        # "in June and for an electric payment in August". Test each month of
        # the application period.
        eligible_in_window = spm_unit.filled_array(False)
        for month in va_eap_cooling_months(period):
            receives_ssi = va_eap_ssi(person, month)
            disabled = _entered_or(
                person,
                "va_eap_disabled",
                period,
                va_eap_disability_test(person, period, month),
            )
            income = _entered_or(
                spm_unit,
                "va_eap_countable_income",
                period,
                va_eap_income_after_deductions(spm_unit, period, parameters, disabled),
            )
            # Manual J.3.c: "at least one vulnerable person (a person who is
            # age 60 or older, under age 6 or disabled)". Each of these
            # conditions scores positive vulnerability points.
            points = _entered_or(
                spm_unit,
                "va_eap_vulnerability_points",
                period,
                va_eap_vulnerability_score(spm_unit, period, parameters, disabled),
            )
            eligible_in_window = eligible_in_window | (
                va_eap_income_test(spm_unit, income, limit, receives_ssi) & (points > 0)
            )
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
        # zero". The annual electricity bill stands in for the balance owed.
        has_electric_bill = spm_unit("pre_subsidy_electricity_expense", period) > 0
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
