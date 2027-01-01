from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


class ca_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for California Unemployment Insurance"
    definition_period = YEAR
    documentation = """
    Whether a claimant meets the base-period wage test of Cal. Unemp. Ins. Code
    § 1281(a) and, with an earlier benefit year, the §§ 1277 and 1277.1 test of
    pay and work in the 52 weeks after the earlier claim began
    (ca_ui_meets_requalifying_test). A claimant who fails either one gets no
    benefits.
    """
    defined_for = StateCode.CA
    reference = (
        "https://www.leginfo.ca.gov/pub/07-08/bill/asm/ab_0751-0800/ab_798_bill_20071005_chaptered.html",
        "https://edd.ca.gov/siteassets/files/pdf_pub_ctr/DE44.pdf#page=92",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.1.",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.edd.unemployment_insurance.eligibility
        # Compare whole cents: float32 dollars can land on the wrong side of a limit.
        high_quarter_cents = whole_cents(person("ca_ui_high_quarter_wages", period))
        base_period_cents = whole_cents(person("ca_ui_base_period_wages", period))
        # CUIC § 1281(a): either high-quarter wages alone or the alternative
        # combination of high-quarter and total base-period wages.
        high_quarter_test = high_quarter_cents >= whole_cents(p.high_quarter_minimum)
        alternative_test = (
            high_quarter_cents >= whole_cents(p.alternative_high_quarter_minimum)
        ) & reaches_multiple(
            base_period_cents, p.base_period_wages_multiplier, high_quarter_cents
        )
        # CUIC §§ 1277 and 1277.1: pay and work since an earlier claim began.
        meets_requalifying_test = person("ca_ui_meets_requalifying_test", period)
        return (high_quarter_test | alternative_test) & meets_requalifying_test
