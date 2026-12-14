from policyengine_us.model_api import *


class mo_ptc_gross_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Missouri property tax credit gross income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://dor.mo.gov/forms/MO-PTS_2021.pdf",
        "https://dor.mo.gov/forms/4711_2021.pdf",
        # Line 7, nonbusiness losses ignored by the negative-FAGI floor.
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2025.pdf#page=18",
        "https://revisor.mo.gov/main/OneSection.aspx?section=135.010&bid=6435&hl=property+tax+credit%u2044",
    )
    defined_for = StateCode.MO

    def formula(tax_unit, period, parameters):
        # line numbers in comments below refer to 2021 Form MO-PTS
        person = tax_unit.members
        # compute core person-level income included in PTC gross income
        sources = [
            "mo_adjusted_gross_income",  # line 1
            "tax_exempt_pension_income",  # line 3
            "tax_exempt_interest_income",  # line 3
        ]
        core_income = tax_unit.sum(add(person, period, sources))
        # compute social security included in PTC gross income (line 2)
        exempt_socsec_benefits = tax_unit("tax_exempt_social_security", period)
        # compute veterans benefits included in PTC gross income (line 5)
        veterans_benefits = person("veterans_benefits", period)
        exclude = person("is_fully_disabled_service_connected_veteran", period)
        included_veterans_benefits = ~exclude * veterans_benefits
        veterans_benefits_income = tax_unit.sum(included_veterans_benefits)
        # compute person-level public assistance included in PTC gross income
        pa_sources = parameters(
            period
        ).gov.states.mo.tax.income.credits.property_tax.public_assistance_types
        public_assistance_income = tax_unit.sum(
            add(person, period, pa_sources)  # line 6
        )
        # compute nonbusiness capital losses in PTC gross income (line 7)
        nonbusiness_losses = tax_unit("limited_capital_loss", period)
        if parameters(
            period
        ).gov.states.mo.tax.income.federal_agi.negative_floor_applies:
            # Only the part of the loss that reduced federal AGI down to $0
            # reduced Line 1 (2025 MO-1040 instructions, page 18): "The
            # portion of a nonbusiness loss that was effectively ignored by
            # the disallowance of FAGI below zero ($0) should not be added
            # back on MO-PTS, Line 7."
            federal_agi = tax_unit("adjusted_gross_income", period)
            nonbusiness_losses = max_(0, nonbusiness_losses + min_(0, federal_agi))
        return (  # line 8
            core_income
            + exempt_socsec_benefits
            + veterans_benefits_income
            + public_assistance_income
            + nonbusiness_losses
        )
