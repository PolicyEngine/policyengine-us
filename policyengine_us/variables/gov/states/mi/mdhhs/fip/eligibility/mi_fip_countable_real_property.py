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
        "Total assessed value of the FIP asset group's ownership shares in "
        "homes, rentals and other countable real property on the day tested. "
        "Unless entered, it is estimated from yearly values. "
        "assessed_property_value is a person's total. When it is entered, it "
        "replaces the estimate from that person's market values, higher or "
        "lower, and the household-level reports are taken to be part of it. "
        "An entry of $0, or of exactly the assessed share of the person's "
        "primary home, can't be told from no entry. "
        "household_other_real_estate_value is the total for all non-homestead "
        "property, so second homes and rentals are taken to be part of it. "
        "Without that total, the larger of the two counts, because one parcel "
        "can be reported as both. Household-level reports have no owner and "
        "count only when everyone in the household is in the FIP group. "
        "If one household in a run enters it, the others read zero, so enter it "
        "for all of them."
    )

    def formula(spm_unit, period, parameters):
        year = period.this_year
        person = spm_unit.members
        rate = parameters(period).gov.local.tax.assessment_rate.MI
        in_group = person("mi_fip_is_in_financial_group", period)

        def amount(variable):
            return max_(person(variable, year), 0) * in_group

        assessed = amount("assessed_property_value")
        primary_home = amount("primary_residence_value")
        second_home = amount("second_residence_value")
        # Without an entry, assessed_property_value is the assessed share of the
        # primary home's market value. The act tests the assessment, so an
        # entered one decides, and market values fill in only without it.
        calculated = person("primary_residence_value", year) * rate
        has_assessment = (assessed > 0) & (
            person("assessed_property_value", year) != calculated
        )
        person_total = spm_unit.sum(
            where(has_assessment, assessed, (primary_home + second_home) * rate)
        )

        whole_household = spm_unit.sum(in_group) == spm_unit.household(
            "household_size", year
        )
        household_reports = whole_household * max_(
            spm_unit.household("household_other_real_estate_value", year),
            spm_unit.household("household_rental_property_value", year),
        )
        non_homestead = max_(spm_unit.sum(second_home), household_reports)
        household_total = (spm_unit.sum(primary_home) + non_homestead) * rate
        return where(
            spm_unit.any(has_assessment),
            person_total,
            max_(person_total, household_total),
        )
