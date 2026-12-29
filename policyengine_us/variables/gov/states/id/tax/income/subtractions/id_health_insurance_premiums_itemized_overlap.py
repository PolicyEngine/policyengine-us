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
        "https://www.irs.gov/pub/irs-prior/f7206--2025.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        filer_premiums = tax_unit_non_dep_sum(
            "medical_expense_health_insurance_premiums", tax_unit, period
        )
        simulation = tax_unit.simulation
        supplied_subtotal = has_input_for_period(
            simulation, "itemized_medical_expenses", period
        )
        if not supplied_subtotal:
            # Form 7206 line 2 premiums do not reduce Form 39R line 1.
            # Attribute the medical and long-term care parts as in
            # id_qualified_health_insurance_premiums, but calculate the
            # federal component independently of that overridable state pool.
            person = tax_unit.members
            filer = not_(person("is_tax_unit_dependent", period))
            own_deduction = max_(
                0, person("self_employed_health_insurance_ald_person", period)
            )
            own_long_term_care_part = person(
                "self_employed_health_insurance_ald_long_term_care_part", period
            )
            medical_parts = tax_unit.sum(
                (own_deduction - own_long_term_care_part) * filer
            )
            deduction = max_(0, tax_unit("self_employed_health_insurance_ald", period))
            long_term_care_taken = min_(
                tax_unit.sum(own_long_term_care_part * filer),
                max_(0, deduction - medical_parts),
            )
            excluded = deduction - long_term_care_taken
        elif has_input_for_period(
            simulation, "itemized_medical_expenses_applied_exclusion", period
        ):
            excluded = tax_unit("itemized_medical_expenses_applied_exclusion", period)
        else:
            excluded = tax_unit("itemized_medical_expenses_excluded_premiums", period)
            # A marked actual subtotal uses the applied exclusion, which
            # defaults to zero when the caller omits it. A supplied aggregate
            # exclusion does not identify its medical and long-term care parts.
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
