from policyengine_us.model_api import *


class commodity_supplemental_food_program(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = YEAR
    label = "Commodity Supplemental Food Program"
    defined_for = "commodity_supplemental_food_program_eligible"

    def formula(person, period, parameters):
        amount = parameters(period).gov.usda.csfp.amount
        takes_up = person("takes_up_csfp_if_eligible", period)
        # A Texas senior who qualifies only through SNAP, SSI or Extra Help
        # gets a monthly package from the first month of that help through
        # December: certification begins the first month with benefits (Texas
        # CSFP Handbook, Section 3, page 17). Everyone else gets the packages
        # of the whole year.
        packages = 0
        certified = False
        for month in period.get_subperiods(MONTH):
            certified = certified | person("tx_dta_csfp_categorically_eligible", month)
            packages = packages + certified
        only_through_help = (packages > 0) & ~person(
            "tx_dta_csfp_income_eligible", period
        )
        share = where(only_through_help, packages / MONTHS_IN_YEAR, 1)
        return amount * takes_up * share
