from policyengine_us.model_api import *


class oh_other_subtractions(Variable):
    value_type = float
    entity = Person
    label = "Ohio other deductions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OH
    documentation = (
        "Ohio Schedule of Adjustments deductions (lines 13-46; lines 13-45 in 2024) "
        "not otherwise modeled, entered as a positive amount. Do not include "
        "Social Security, military retirement, 529 deductions, educator "
        "expenses, disability benefits, medical expenses, U.S. government interest, "
        "state tax refunds, business income deductions, capital gain deductions, or "
        "repayments of income reported in a prior year (line 29 in 2025; see "
        "oh_claim_of_right_deduction), which PolicyEngine computes separately. "
        "Do include the part of a Pell Grant or Ohio College Opportunity Grant "
        "that is in federal adjusted gross income and paid for room and board, "
        "meal plans included, that the school furnished (line 38 in 2025), even "
        "if that is the whole grant. PolicyEngine does not compute it. Leave out "
        "grant money that paid for housing or food from anyone else."
    )
    reference = (
        "https://dam.assets.ohio.gov/image/upload/v1767095693/tax.ohio.gov/forms/ohio_individual/individual/2025/it1040-booklet.pdf#page=20",
        # Line 38
        "https://dam.assets.ohio.gov/image/upload/v1767095693/tax.ohio.gov/forms/ohio_individual/individual/2025/it1040-booklet.pdf#page=25",
        "https://codes.ohio.gov/ohio-revised-code/section-5747.01",  # (A)(27)
    )
