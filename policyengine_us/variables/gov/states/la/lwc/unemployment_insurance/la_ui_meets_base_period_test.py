from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    reading_error_cents,
    ui_wage_record_fits,
    whole_cents,
)


class la_ui_meets_base_period_test(Variable):
    documentation = """
    Louisiana's base-period wage tests: base-period wages of at least $1,200
    (R.S. 23:1592(A)) and at least 1.5 times high-quarter wages
    (R.S. 23:1600(5)).

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period wages and high-quarter wages must meet the
    necessary conditions listed in the _ui_wage_records module docstring. This
    is an input-consistency check, not a statutory test. High-quarter wages
    left at zero make the claimant ineligible.
    """

    value_type = bool
    entity = Person
    label = "Meets the Louisiana UI base-period wage tests"
    definition_period = YEAR
    defined_for = StateCode.LA
    reference = (
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83605",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83614",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.la.lwc.unemployment_insurance
        bpw = claim_wages(person)("la_ui_base_period_wages", period)
        hqw = claim_wages(person)("la_ui_high_quarter_wages", period)
        wage_record_fits = ui_wage_record_fits(bpw, hqw)
        base_cents = whole_cents(bpw)
        # Wages carried from an earlier year grew with incomes, so they have
        # fractions of a cent. Those of a claim that began last year stay as entered.
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        all_entered = all(
            has_input_for_period(person.simulation, name, period)
            for name in ("la_ui_base_period_wages", "la_ui_high_quarter_wages")
        )
        have_grown = (start_day >= 0) & (not all_entered)
        # Keep the dollar comparisons for them, and where storage can lose a
        # whole cent.
        return wage_record_fits & where(
            have_grown
            | (reading_error_cents(bpw) > 0)
            | (reading_error_cents(hqw) > 0),
            (bpw >= p.eligibility.min_base_period_wages)
            & (bpw >= p.eligibility.high_quarter_wage_multiplier * hqw),
            (base_cents >= whole_cents(p.eligibility.min_base_period_wages))
            & reaches_multiple(
                base_cents, p.eligibility.high_quarter_wage_multiplier, whole_cents(hqw)
            ),
        )
