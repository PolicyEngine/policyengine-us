from policyengine_us.model_api import *


class mi_fip_countable_real_property(Variable):
    value_type = float
    entity = SPMUnit
    label = "Assessed value of countable Michigan FIP real property"
    definition_period = MONTH
    quantity_type = STOCK
    unit = USD
    defined_for = StateCode.MI
    reference = (
        "https://www.legislature.mi.gov/documents/2025-2026/publicact/pdf/2026-PA-0021.pdf#page=158",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-211-27a",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/400.pdf#page=5",
    )
    documentation = (
        "Enter the total assessed value of the FIP asset group's legally "
        "available ownership shares on the day tested in the benefit month. "
        "Include primary homes, rentals and other countable real property. "
        "Without a monthly total, the model uses SPM membership as a proxy "
        "for the asset group and estimates assessments from annual property "
        "values where needed. It uses household-level reports only when "
        "the SPM unit includes everyone in the household."
    )

    def formula(spm_unit, period, parameters):
        year = period.this_year
        assessed_home = spm_unit.sum(spm_unit.members("assessed_property_value", year))
        second_home = spm_unit.sum(spm_unit.members("second_residence_value", year))
        entire_household = spm_unit.nb_persons() == spm_unit.household(
            "household_size", year
        )
        rentals = spm_unit.household("household_rental_property_value", year)
        other_real_estate = spm_unit.household(
            "household_other_real_estate_value", year
        )
        # The household non-homestead total may already include second homes
        # and rentals. Use the larger report to avoid counting them twice.
        non_homestead = where(
            entire_household,
            max_(other_real_estate, second_home + rentals),
            second_home,
        )
        assessment_rate = parameters(period).gov.local.tax.assessment_rate.MI
        return assessed_home + non_homestead * assessment_rate
