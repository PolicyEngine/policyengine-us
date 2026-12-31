from policyengine_us.model_api import *


class pr_earned_income_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Puerto Rico earned income credit eligible unit"
    definition_period = YEAR
    reference = "https://hacienda.pr.gov/sites/default/files/schedule_ct_rev._jul_5_23_informative_-_instructions.pdf#page=1"

    def formula_2021_01_01(tax_unit, period, parameters):
        # list of eligible people in the tax unit from the adds function
        num_eligible_people = add(
            tax_unit, period, ["pr_earned_income_credit_eligible_person"]
        )
        # Schedule CT, requirement 2: the return must include the social
        # security numbers of the taxpayer, the spouse and the qualified
        # dependents. It asks for "a valid Social Security number" and doesn't
        # mention work. No input shows a number that isn't valid for work, so
        # this applies the federal credit's test, as eitc_child_count does.
        filer_has_ssn = tax_unit("filer_meets_eitc_identification_requirements", period)
        # Schedule CT, Part I requires residence throughout the year.
        resident = tax_unit("has_home_in_puerto_rico_for_federal_credits", period)
        return resident & (num_eligible_people > 0) & filer_has_ssn
