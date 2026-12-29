from policyengine_us.model_api import *


class commodity_supplemental_food_program(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = YEAR
    label = "Commodity Supplemental Food Program"
    defined_for = "commodity_supplemental_food_program_eligible"

    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec247-9.pdf",
        "https://squaremeals.org/Portals/8/FND%20Forms/Program%20Handbooks/CSFP_Section_3_Managing_Program_V700_260410.pdf?ver=hmAK7EiGlUy3lzXNdvcXMQ%3D%3D#page=17",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.csfp
        takes_up = person("takes_up_csfp_if_eligible", period)
        # Entered eligibility covers the whole year regardless of monthly ages.
        entered = has_input_for_period(
            person.simulation, "commodity_supplemental_food_program_eligible", period
        )
        # The annual eligibility gate still checks December participation.
        # Only Texans above the direct income limit need certification
        # through SNAP, SSI or Extra Help (Texas Handbook, Section 3).
        months = period.get_subperiods(MONTH)
        helped = [
            person("tx_dta_csfp_categorically_eligible", month) for month in months
        ]
        needs_help = np.any(helped, axis=0) & ~person(
            "tx_dta_csfp_income_eligible", period
        )
        certified = ~needs_help
        packages = 0
        for month, participating in zip(months, helped):
            # 7 CFR 247.9(a) applies to every package. Certification starts
            # when both age and participation qualify, including a birthday
            # month, and lasts through December.
            old_enough = entered | (person("age_in_month", month) >= p.min_age)
            certified = certified | (old_enough & participating)
            packages = packages + (old_enough & certified)
        return p.amount * takes_up * (packages / MONTHS_IN_YEAR)
