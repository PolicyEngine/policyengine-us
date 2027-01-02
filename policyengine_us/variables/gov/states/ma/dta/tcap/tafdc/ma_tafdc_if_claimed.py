from policyengine_us.model_api import *


class ma_tafdc_if_claimed(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) benefit amount if claimed"
    definition_period = MONTH
    reference = (
        "https://www.mass.gov/how-to/transitional-aid-to-families-with-dependent-children-tafdc",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-236",
    )
    defined_for = "ma_tafdc_eligible"

    def formula(spm_unit, period, parameters):
        # The Infant Benefit and Clothing Allowance are mentioned in the TAFDC context
        # on the Mass.gov website: https://www.mass.gov/how-to/transitional-aid-to-families-with-dependent-children-tafdc
        # Per 106 CMR 704.236, a teen parent's parents and their other
        # dependents are not in the teen parent's filing unit, so their
        # allowances are paid only in the months they are in the unit. The same
        # holds for an unrelated child outside the unit.
        person = spm_unit.members
        in_unit = person("ma_tafdc_assistance_unit_member", period) & ~person(
            "ma_tafdc_excluded_from_teen_parent_unit", period
        )
        allowances = person("ma_tafdc_clothing_allowance", period) + person(
            "ma_tafdc_infant_benefit", period
        )
        main_benefit = spm_unit("ma_tafdc_potential_main_benefit", period)
        return main_benefit + spm_unit.sum(allowances * in_unit)
