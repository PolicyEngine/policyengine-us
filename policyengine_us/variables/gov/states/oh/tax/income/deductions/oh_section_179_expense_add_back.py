from policyengine_us.model_api import *


class oh_section_179_expense_add_back(Variable):
    value_type = float
    entity = Person
    label = "Ohio deduction of prior-year Section 168(k) and 179 depreciation add-backs"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Ohio deducts in later years the Internal Revenue Code Section 168(k) "
        "bonus depreciation and Section 179 depreciation expense that it "
        "required the taxpayer to add back in a prior year: 1/5 of a 5/6 "
        "add-back, 1/2 of a 2/3 add-back or 1/6 of a full add-back "
        "(R.C. 5747.01(A)(18)). Reported as the Ohio depreciation deduction on "
        "the Ohio Schedule of Adjustments (Sections 168(k) and 179 depreciation "
        "adjustments)."
    )
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-5747.01",
        # PDF pages 22-23: Schedule of Adjustments, Line 27, Ohio Depreciation Deduction
        "https://dam.assets.ohio.gov/image/upload/v1767095693/tax.ohio.gov/forms/ohio_individual/individual/2025/it1040-booklet.pdf#page=22",
    )
    defined_for = StateCode.OH
    # use federal variables if they are added later
