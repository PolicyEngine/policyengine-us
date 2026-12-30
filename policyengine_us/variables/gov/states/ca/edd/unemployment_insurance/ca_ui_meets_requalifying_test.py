from policyengine_us.model_api import *


class ca_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the California UI requalifying test for a later benefit year"
    documentation = """
    The Cal. Unemp. Ins. Code §§ 1277 and 1277.1 test for a claimant with an
    earlier claim. The new claim is valid only if, during the 52 weeks that
    began with the earlier claim, the claimant "earned or was paid sufficient
    wages to meet the eligibility requirements of subdivision (a) of Section
    1281 and performed some work".

    Section 1281(a) asks for $1,300 in the highest quarter, or for $900 in that
    quarter and total pay of at least 1.25 times it. Here both amounts are
    measured in those 52 weeks, not in the new base period. Pay is
    compared in whole cents, and 1.25 times the quarter is never rounded down.
    The model reads the larger of the two shared pay inputs as the total.

    A claimant with no earlier benefit year, the default, meets the test
    whatever the other inputs say. So does one marked in
    ca_ui_exempt_from_requalifying_test. The test applies whether or not the
    earlier claim paid anything, and it uses no weekly benefit amount. ca_ui
    says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.1.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1281.",
        "https://edd.ca.gov/en/UIBDG/Miscellaneous_MI_15",
        "https://cases.justia.com/california/court-of-appeal/2019-h043742.pdf#page=20",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.edd.unemployment_insurance.eligibility
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        exempt = person("ca_ui_exempt_from_requalifying_test", period)
        high_quarter_wages = person(
            "ca_ui_high_quarter_wages_in_prior_benefit_year", period
        ).astype(np.float64)
        # Pay from any work includes pay from insured work.
        wages = max_(
            person("unemployment_insurance_wages_since_prior_benefit_year", period),
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            ),
        ).astype(np.float64)
        high_quarter_cents = np.round(high_quarter_wages * 100).astype(int)
        wage_cents = np.round(wages * 100).astype(int)
        # The total must reach the multiple, so a fraction of a cent rounds up. The
        # inner rounding only removes floating-point noise.
        threshold_cents = np.ceil(
            np.round(p.base_period_wages_multiplier * high_quarter_cents, 6)
        ).astype(int)
        high_quarter_test = high_quarter_cents >= np.round(
            p.high_quarter_minimum * 100
        ).astype(int)
        alternative_test = (
            high_quarter_cents
            >= np.round(p.alternative_high_quarter_minimum * 100).astype(int)
        ) & (wage_cents >= threshold_cents)
        has_requalified = high_quarter_test | alternative_test
        return ~has_prior_benefit_year | exempt | has_requalified
