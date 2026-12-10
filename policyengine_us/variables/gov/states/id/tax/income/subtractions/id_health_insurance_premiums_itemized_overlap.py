from policyengine_us.model_api import *


class id_health_insurance_premiums_itemized_overlap(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho qualifying health premiums used in the itemized deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3022P/",
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=49",
    )

    def formula(tax_unit, period, parameters):
        filer_premiums = tax_unit_non_dep_sum(
            "medical_expense_health_insurance_premiums", tax_unit, period
        )
        simulation = tax_unit.simulation
        supplied_subtotal = has_input_for_period(
            simulation, "itemized_medical_expenses", period
        )
        if supplied_subtotal and has_input_for_period(
            simulation, "itemized_medical_expenses_applied_exclusion", period
        ):
            excluded = tax_unit("itemized_medical_expenses_applied_exclusion", period)
        else:
            excluded = tax_unit("itemized_medical_expenses_excluded_premiums", period)
            if supplied_subtotal:
                # A marked actual subtotal uses the applied exclusion, which
                # defaults to zero when the caller omits it.
                excluded = where(
                    tax_unit("itemized_medical_expenses_is_schedule_a", period),
                    tax_unit("itemized_medical_expenses_applied_exclusion", period),
                    excluded,
                )
        schedule_a_premiums = max_(0, filer_premiums - max_(0, excluded))
        medical_deduction = tax_unit(
            "id_health_insurance_premiums_medical_deduction", period
        )
        # Form 39R line 8 is the lesser of lines 1 and 6. Itemizing can only
        # reduce the subtraction by the premiums still available after line 9.
        line_8 = min_(schedule_a_premiums, max_(0, medical_deduction))
        qualifying = tax_unit("id_qualified_health_insurance_premiums", period)
        return min_(line_8, qualifying)
