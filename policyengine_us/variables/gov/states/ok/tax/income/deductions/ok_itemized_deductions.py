from policyengine_us.model_api import *


class ok_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=553297",
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/software-developers/Dev511-26NoGrid.pdf",
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2021/511-Pkt-2021.pdf",
        # 2026 Form 511 instructions, Schedule 511-D
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=23",
    )
    defined_for = StateCode.OK

    def formula(tax_unit, period, parameters):
        itm_deds_less_salt = tax_unit("itemized_deductions_less_salt", period)
        capped_property_taxes = tax_unit("capped_property_taxes", period)
        # 68 O.S. § 2358(A)(23) removes sales or income tax, leaving both
        # kinds of property tax within the federal SALT cap.
        # Neither the statute nor Schedule 511-D specifies an order, so we
        # assume real estate and personal property taxes fill the cap first.
        cap_left = max_(tax_unit("salt_cap", period) - capped_property_taxes, 0)
        personal_property_taxes = min_(
            tax_unit("personal_property_tax_deduction", period), cap_left
        )
        ok_itm_deds = (
            itm_deds_less_salt + capped_property_taxes + personal_property_taxes
        )

        EXEMPT_ITEMS = [
            "medical_expense_deduction",
            "charitable_deduction",
        ]
        exempt_deds = add(tax_unit, period, EXEMPT_ITEMS)
        p = parameters(period).gov
        limit = p.states.ok.tax.income.deductions.itemized.limit

        if p.irs.deductions.itemized.limitation.obbb.applies:
            # Schedule 511-D line 3 includes the section 68 reduction.
            reduction = tax_unit("itemized_taxable_income_deductions_reduction", period)
            line_3 = ok_itm_deds - reduction
            # If line 6 exceeds the cap, use the cap plus medical and gifts.
            return max_(0, min_(line_3, limit + exempt_deds))

        net_deds = max_(0, ok_itm_deds - exempt_deds)
        return exempt_deds + min_(net_deds, limit)
